"""Vypise pripojene RealSense kamery, jejich senzory a dostupne stream profily."""
import sys

import pyrealsense2 as rs


def info(dev, key):
    return dev.get_info(key) if dev.supports(key) else "n/a"


def main():
    print("pyrealsense2", rs.__version__)
    devices = rs.context().query_devices()
    print("Pocet zarizeni:", len(devices))
    if not len(devices):
        return 1

    for dev in devices:
        print("\n===", info(dev, rs.camera_info.name), "===")
        for label, key in [
            ("Serial", rs.camera_info.serial_number),
            ("Product ID", rs.camera_info.product_id),
            ("Product line", rs.camera_info.product_line),
            ("Firmware", rs.camera_info.firmware_version),
            ("Doporuceny FW", rs.camera_info.recommended_firmware_version),
            ("USB", rs.camera_info.usb_type_descriptor),
            ("Connection", rs.camera_info.connection_type),
            ("Physical port", rs.camera_info.physical_port),
        ]:
            print(f"{label:15}: {info(dev, key)}")

        for sensor in dev.query_sensors():
            print(f"\n-- {info(sensor, rs.camera_info.name)}")
            rows = set()
            for p in sensor.get_stream_profiles():
                if p.is_video_stream_profile():
                    v = p.as_video_stream_profile()
                    rows.add((p.stream_name(), str(p.format()).split(".")[-1], v.width(), v.height(), p.fps()))
                else:
                    rows.add((p.stream_name(), str(p.format()).split(".")[-1], 0, 0, p.fps()))
            for name, fmt, w, h, fps in sorted(rows):
                size = f"{w}x{h}" if w else "-"
                print(f"   {name:12} {fmt:8} {size:>10} @ {fps}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
