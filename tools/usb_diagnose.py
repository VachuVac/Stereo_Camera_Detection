"""Sama najde kamery RealSense D400 (vcetne D457) a vypise rychlost USB a cestu k radici.

Kamera se hleda podle jmena ve Windows a v SDK, takze nezalezi na portu ani kabelu.
D457 se v USB rezimu hlasi jako D455.

Spusteni:  python tools/usb_diagnose.py
Navratovy kod: 0 = aspon jedna kamera nalezena a viditelna v SDK, 1 = jinak.
"""
import base64
import json
import re
import subprocess
import sys

import pyrealsense2 as rs

# Vrati JSON: pro kazdou kameru jeji rozhrani a cestu od kamery az po USB radic.
PS_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
function Prop($id, $key) { (Get-PnpDeviceProperty -InstanceId $id -KeyName $key).Data }

$interfaces = @(Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\VID_8086*' -and $_.FriendlyName -match 'RealSense'
})
# Kompatibilni ID vsech USB zarizeni jednim dotazem; po jednom to na pocitaci s mnoha zarizenimi trva minuty.
$usbCompatible = @{}
$usbIds = @(Get-PnpDevice -PresentOnly -Class USB | ForEach-Object { $_.InstanceId })
if ($usbIds.Count) {
    foreach ($p in @(Get-PnpDeviceProperty -InstanceId $usbIds -KeyName 'DEVPKEY_Device_CompatibleIds')) {
        $usbCompatible[$p.InstanceId] = (@($p.Data) -join ' ')
    }
}
$twinByVid = @{}
$cameras = @{}
foreach ($i in $interfaces) {
    $root = Prop $i.InstanceId 'DEVPKEY_Device_Parent'
    if (-not $cameras.ContainsKey($root)) { $cameras[$root] = New-Object System.Collections.ArrayList }
    [void]$cameras[$root].Add($i.InstanceId)
}

$result = foreach ($root in $cameras.Keys) {
    $chain = New-Object System.Collections.ArrayList
    $id = $root
    while ($id -and $chain.Count -lt 12) {
        $device = Get-PnpDevice -InstanceId $id
        $vid = if ($id -match '^USB\\VID_([0-9A-Fa-f]{4})&PID_') { $Matches[1] } else { $null }
        $superSpeedTwin = $false
        if ($vid -and $vid -ne '8086') {
            if (-not $twinByVid.ContainsKey($vid)) {
                $twinByVid[$vid] = [bool]($usbCompatible.Keys | Where-Object {
                    $_ -like "USB\VID_$vid&*" -and $usbCompatible[$_] -match 'USB30_HUB'
                })
            }
            $superSpeedTwin = $twinByVid[$vid]
        }
        [void]$chain.Add([pscustomobject]@{
            name = [string]$device.FriendlyName
            instance = [string]$id
            compatible = (@(Prop $id 'DEVPKEY_Device_CompatibleIds') -join ' ')
            location = [string](Prop $id 'DEVPKEY_Device_LocationInfo')
            superSpeedTwin = $superSpeedTwin
        })
        if ($id -notlike 'USB\*') { break }
        $id = Prop $id 'DEVPKEY_Device_Parent'
    }
    [pscustomobject]@{ interfaces = @($cameras[$root]); chain = @($chain) }
}
ConvertTo-Json -InputObject @($result) -Depth 5 -Compress
"""


def query_windows():
    """Cesty kamer k radicum z Windows. Pri chybe vrati [], udaje z SDK se vypisou i tak."""
    encoded = base64.b64encode(PS_SCRIPT.encode("utf-16-le")).decode("ascii")
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        print("Dotaz na Windows nedobehl do 120 s, cesta k radici nebude znama.\n", file=sys.stderr)
        return []
    if proc.returncode != 0:
        print("Dotaz na Windows selhal:", proc.stderr.decode("utf-8", "replace"), file=sys.stderr)
        return []
    return json.loads(proc.stdout.decode("utf-8-sig") or "[]")


def query_sdk():
    devices = []
    for dev in rs.context().query_devices():
        if not dev.supports(rs.camera_info.product_line):
            continue
        if dev.get_info(rs.camera_info.product_line) != "D400":
            continue
        devices.append(dev)
    return devices


def info(dev, key):
    return dev.get_info(key) if dev and dev.supports(key) else "n/a"


def interface_key(dev):
    """Prevede fyzicky port z SDK na Windows instance ID rozhrani."""
    match = re.search(r"usb#([^#]+)#([^#]+)#", info(dev, rs.camera_info.physical_port), re.I)
    return f"USB\\{match[1]}\\{match[2]}".upper() if match else None


def classify(node):
    instance, compatible = node["instance"].upper(), node["compatible"]
    if not instance.startswith("USB\\"):
        return "radic"
    if "ROOT_HUB30" in instance:
        return "korenovy hub USB 3"
    if "ROOT_HUB" in instance:
        return "korenovy hub USB 2"
    if "USB30_HUB" in compatible:
        return "hub SuperSpeed"
    if re.search(r"USB\d\d_HUB", compatible):
        return "hub, USB 2 cast" if node["superSpeedTwin"] else "hub USB 2"
    return "kamera"


def verdict(usb_type, kinds):
    if usb_type == "n/a":
        return "Rychlost neznama: SDK kameru nevidi nebo ji nepodporuje."
    if usb_type.startswith("3"):
        return f"OK: kamera bezi na USB {usb_type}."
    head = f"Kamera bezi jen na USB {usb_type}."
    if "korenovy hub USB 3" not in kinds:
        return f"{head} Radic USB 3 v ceste neni, zapoj kameru do USB 3 portu."
    if "hub USB 2" in kinds:
        return f"{head} V ceste je hub jen pro USB 2, zapoj kameru primo do USB 3 portu."
    if "hub, USB 2 cast" in kinds:
        return (
            f"{head} Radic i hub USB 3 umi, ale kamera je na USB 2 casti hubu. "
            "Moznosti: kabel jen USB 2, port hubu jen USB 2, nebo omezeni debug portu."
        )
    return (
        f"{head} Kamera je primo na radici USB 3. "
        "Moznosti: kabel jen USB 2, port jen USB 2, nebo omezeni debug portu."
    )


def print_camera(dev, camera):
    title = info(dev, rs.camera_info.name) if dev else "RealSense (SDK ji nevidi)"
    usb_type = info(dev, rs.camera_info.usb_type_descriptor)
    print(f"=== {title} ===")
    print(f"Seriove cislo : {info(dev, rs.camera_info.serial_number)}")
    print(f"Product ID    : {info(dev, rs.camera_info.product_id)}")
    print(f"Firmware      : {info(dev, rs.camera_info.firmware_version)}")
    print(f"Pripojeni     : {info(dev, rs.camera_info.connection_type)}")
    print(f"USB           : {usb_type}")

    kinds = []
    if camera:
        print("Cesta k radici:")
        for node in camera["chain"]:
            kind = classify(node)
            kinds.append(kind)
            location = f" [{node['location']}]" if node["location"] else ""
            print(f"  {kind:20} {node['name']}{location}")
            print(f"  {'':20} {node['instance']}")
    else:
        print("Cesta k radici: Windows ji neposkytl")
    print(f"Vysledek      : {verdict(usb_type, kinds)}")
    print()


def main():
    sys.stdout.reconfigure(errors="replace")
    cameras = query_windows()
    devices = query_sdk()
    print(f"Kamery ve Windows: {len(cameras)}, kamery D400 v SDK: {len(devices)}\n")

    unmatched = list(cameras)
    for dev in devices:
        key = interface_key(dev)
        camera = next(
            (c for c in unmatched if key in (i.upper() for i in c["interfaces"])),
            None,
        )
        if camera:
            unmatched.remove(camera)
        print_camera(dev, camera)
    for camera in unmatched:
        print_camera(None, camera)

    if not cameras and not devices:
        print("Kamera nenalezena. Zkontroluj kabel, napajeni a to, ze je zapnuty USB rezim.")
    return 0 if devices else 1


if __name__ == "__main__":
    sys.exit(main())
