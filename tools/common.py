"""Spolecne funkce pro skripty s kamerami RealSense: vyhledani kamery, kalibrace, nastaveni, slozky dat."""
from datetime import datetime
from pathlib import Path

import pyrealsense2 as rs

ROOT = Path(__file__).resolve().parent.parent
CAPTURES = ROOT / "captures"
IR_FORMATS = {"y8": rs.format.y8, "y16": rs.format.y16}
TEMPERATURES = ("asic_temperature", "projector_temperature")
IR_OPTIONS = ("enable_auto_exposure", "exposure", "gain", "emitter_enabled", "laser_power")


def enum_name(value):
    return str(value).split(".")[-1]


def info(dev, key):
    return dev.get_info(key) if dev.supports(key) else None


def find_device(serial=None):
    """Kamera podle serioveho cisla, bez nej prvni nalezena. Vyhodi RuntimeError, kdyz neni."""
    devices = list(rs.context().query_devices())
    if not devices:
        raise RuntimeError("Zadna RealSense kamera nenalezena.")
    if serial is None:
        return devices[0]
    for dev in devices:
        if info(dev, rs.camera_info.serial_number) == serial:
            return dev
    found = ", ".join(info(d, rs.camera_info.serial_number) for d in devices)
    raise RuntimeError(f"Kamera {serial} nenalezena, pripojene jsou: {found}")


def camera_info(dev):
    return {
        "serial": info(dev, rs.camera_info.serial_number),
        "name": info(dev, rs.camera_info.name),
        "firmware": info(dev, rs.camera_info.firmware_version),
        "recommended_firmware": info(dev, rs.camera_info.recommended_firmware_version),
        "usb": info(dev, rs.camera_info.usb_type_descriptor),
        "physical_port": info(dev, rs.camera_info.physical_port),
    }


def read_options(sensor, names):
    values = {}
    for name in names:
        option = getattr(rs.option, name, None)
        if option is not None and sensor.supports(option):
            try:
                values[name] = sensor.get_option(option)
            except RuntimeError:
                pass  # nektere volby nejdou za behu cist
    return values


def set_option(sensor, name, value):
    """Nastavi volbu, pokud ji senzor ma. Vrati skutecne nastavenou hodnotu nebo None."""
    option = getattr(rs.option, name)
    if not sensor.supports(option):
        return None
    sensor.set_option(option, value)
    return sensor.get_option(option)


def intrinsics(profile):
    i = profile.as_video_stream_profile().get_intrinsics()
    return {"width": i.width, "height": i.height, "fx": i.fx, "fy": i.fy, "ppx": i.ppx, "ppy": i.ppy,
            "model": enum_name(i.model), "coeffs": list(i.coeffs)}


def ir_calibration(started):
    """Tovarni kalibrace leveho a praveho IR z bezici pipeline (pipeline_profile)."""
    left = started.get_stream(rs.stream.infrared, 1)
    right = started.get_stream(rs.stream.infrared, 2)
    e = left.get_extrinsics_to(right)
    return {
        "intrinsics": {"ir1": intrinsics(left), "ir2": intrinsics(right)},
        "extrinsics_ir1_to_ir2": {"rotation": list(e.rotation), "translation_m": list(e.translation)},
    }


def frame_metadata(frame):
    meta = {}
    for name, key in rs.frame_metadata_value.__members__.items():
        if frame.supports_frame_metadata(key):
            meta[name] = frame.get_frame_metadata(key)
    return meta


def new_capture_folder(test):
    """captures/<YYYYMMDD_HHMMSS>_<test>/, viz docs/DATA.md."""
    folder = CAPTURES / f"{datetime.now():%Y%m%d_%H%M%S}_{test}"
    folder.mkdir(parents=True)
    return folder
