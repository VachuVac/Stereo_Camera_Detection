"""Sama najde kamery RealSense D400 (vcetne D457) a vypise rychlost USB a USB radic kazde kamery.

Kamera se hleda podle jmena ve Windows a v SDK, takze nezalezi na portu ani kabelu.
D457 se v USB rezimu hlasi jako D455. Kamery na jednom radici se deli o jeho propustnost.

Spusteni:
  python tools/usb_diagnose.py          rychle: rychlost USB a radic kazde kamery
  python tools/usb_diagnose.py --hubs   navic cesta pres huby (pomale, hodi se, kdyz kamera jede na USB 2)
Navratovy kod: 0 = aspon jedna kamera nalezena a viditelna v SDK, 1 = jinak.
"""
import argparse
import base64
import json
import re
import subprocess
import sys

import pyrealsense2 as rs

# Vrati JSON: pro kazde USB zarizeni jeho radic. Jeden dotaz, trva zlomek sekundy.
PS_CONTROLLERS = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$names = @{}
Get-CimInstance Win32_USBController | ForEach-Object { $names[$_.DeviceID] = $_.Name }
$rows = Get-CimInstance Win32_USBControllerDevice | ForEach-Object {
    $c = $_.Antecedent.DeviceID
    [pscustomobject]@{ device = [string]$_.Dependent.DeviceID; controller = [string]$c; name = [string]$names[$c] }
}
ConvertTo-Json -InputObject @($rows) -Compress
"""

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


def run_powershell(script, timeout, what):
    """Vrati JSON z PowerShellu. Pri chybe vrati [], udaje z SDK se vypisou i tak."""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        print(f"Dotaz na Windows ({what}) nedobehl do {timeout} s.\n", file=sys.stderr)
        return []
    if proc.returncode != 0:
        print(f"Dotaz na Windows ({what}) selhal:", proc.stderr.decode("utf-8", "replace"), file=sys.stderr)
        return []
    return json.loads(proc.stdout.decode("utf-8-sig") or "[]")


def query_controllers():
    """Slovnik: instance ID USB zarizeni (velkymi pismeny) -> (ID radice, jmeno radice)."""
    rows = run_powershell(PS_CONTROLLERS, 60, "radice")
    return {r["device"].upper(): (r["controller"], r["name"]) for r in rows}


def query_windows():
    """Cesty kamer pres huby az k radicum."""
    return run_powershell(PS_SCRIPT, 300, "cesta pres huby")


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


def print_camera(dev, camera, controller, hubs):
    title = info(dev, rs.camera_info.name) if dev else "RealSense (SDK ji nevidi)"
    usb_type = info(dev, rs.camera_info.usb_type_descriptor)
    print(f"=== {title} ===")
    print(f"Seriove cislo : {info(dev, rs.camera_info.serial_number)}")
    print(f"Product ID    : {info(dev, rs.camera_info.product_id)}")
    print(f"Firmware      : {info(dev, rs.camera_info.firmware_version)}")
    print(f"Doporuceny FW : {info(dev, rs.camera_info.recommended_firmware_version)}")
    print(f"Pripojeni     : {info(dev, rs.camera_info.connection_type)}")
    print(f"USB           : {usb_type}")
    if controller:
        print(f"Radic         : {controller[1]}")
        print(f"                {controller[0]}")
    else:
        print("Radic         : Windows ho neposkytl")

    kinds = []
    if camera:
        print("Cesta k radici:")
        for node in camera["chain"]:
            kind = classify(node)
            kinds.append(kind)
            location = f" [{node['location']}]" if node["location"] else ""
            print(f"  {kind:20} {node['name']}{location}")
            print(f"  {'':20} {node['instance']}")
    elif hubs:
        print("Cesta k radici: Windows ji neposkytl")
    print(f"Vysledek      : {verdict(usb_type, kinds) if hubs else verdict_fast(usb_type)}")
    print()


def verdict_fast(usb_type):
    if usb_type == "n/a" or usb_type.startswith("3"):
        return verdict(usb_type, [])
    return f"Kamera bezi jen na USB {usb_type}. Pricinu v ceste pres huby ukaze --hubs."


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hubs", action="store_true", help="vypsat celou cestu pres huby (pomale)")
    args = p.parse_args()
    sys.stdout.reconfigure(errors="replace")

    devices = query_sdk()
    controllers = query_controllers()
    cameras = query_windows() if args.hubs else []
    print(f"Kamery D400 v SDK: {len(devices)}" + (f", kamery ve Windows: {len(cameras)}" if args.hubs else ""))
    print()

    used = {}
    unmatched = list(cameras)
    for dev in devices:
        key = interface_key(dev)
        camera = next(
            (c for c in unmatched if key in (i.upper() for i in c["interfaces"])),
            None,
        )
        if camera:
            unmatched.remove(camera)
        controller = controllers.get(key) if key else None
        if controller:
            used.setdefault(controller[0], []).append(info(dev, rs.camera_info.serial_number))
        print_camera(dev, camera, controller, args.hubs)
    for camera in unmatched:
        print_camera(None, camera, None, args.hubs)

    for serials in used.values():
        if len(serials) > 1:
            print(f"Pozor: kamery {', '.join(serials)} jsou na stejnem USB radici a deli se o jeho propustnost.")
    if len(devices) > 1 and len(used) == len(devices):
        print("Kazda kamera je na vlastnim USB radici.")
    firmwares = {info(d, rs.camera_info.firmware_version) for d in devices}
    if len(firmwares) > 1:
        print(f"Pozor: kamery maji ruzny firmware ({', '.join(sorted(firmwares))}).")

    if not cameras and not devices:
        print("Kamera nenalezena. Zkontroluj kabel, napajeni a to, ze je zapnuty USB rezim.")
    return 0 if devices else 1


if __name__ == "__main__":
    sys.exit(main())
