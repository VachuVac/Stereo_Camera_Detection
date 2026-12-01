"""Test IR streamu jedne kamery: bezi N sekund bez okna, pocita ztracene snimky.

Ulozi do captures/<cas>_ir_stream_test/:
  profiles.txt              vsechny IR profily kamery (format, rozliseni, FPS)
  report.json               nastaveni, pocty snimku, ztraty, synchronizace L/P, teploty, kalibrace
  <serial>_ir1_000.png      prvni par po ustaleni (vzor projektoru je videt, kdyz je emitor zapnuty)
  <serial>_ir2_000.png

Spusteni:
  python tools/ir_stream_test.py                         prvni kamera, Y8 1280x800 @ 30, 60 s, emitor zap.
  python tools/ir_stream_test.py --serial 123456789      konkretni kamera
  python tools/ir_stream_test.py --format y16 --fps 15   neretifikovany format, pokud ho kamera nabizi
  python tools/ir_stream_test.py --emitter off           bez vzoru projektoru

Navratovy kod: 0 = bez ztracenych snimku, 1 = chyba nebo ztraty.
"""
import argparse
import json
import platform
import sys
import time
from datetime import datetime

import cv2
import numpy as np
import pyrealsense2 as rs

from common import (IR_FORMATS, IR_OPTIONS, TEMPERATURES, camera_info, enum_name, find_device, info,
                    ir_calibration, new_capture_folder, read_options)

SETTLE_FRAMES = 30  # rozjezd streamu a expozice


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--serial", help="seriove cislo kamery, vychozi: prvni nalezena")
    p.add_argument("--format", choices=IR_FORMATS, default="y8", help="vychozi: %(default)s")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--emitter", choices=("on", "off"), default="on")
    return p.parse_args()


def ir_profiles(sensor):
    rows = set()
    for p in sensor.get_stream_profiles():
        if p.stream_type() == rs.stream.infrared:
            v = p.as_video_stream_profile()
            rows.add((p.stream_index(), enum_name(p.format()), v.width(), v.height(), p.fps()))
    return sorted(rows)


def main():
    args = parse_args()
    try:
        dev = find_device(args.serial)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    serial = info(dev, rs.camera_info.serial_number)
    sensor = dev.first_depth_sensor()
    profiles = ir_profiles(sensor)

    folder = new_capture_folder("ir_stream_test")
    lines = [f"{serial}  ir{i}  {fmt:6} {w}x{h} @ {fps}" for i, fmt, w, h, fps in profiles]
    (folder / "profiles.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    fmt = IR_FORMATS[args.format]
    label = f"{args.format.upper()} {args.width}x{args.height} @ {args.fps}"
    if sensor.supports(rs.option.emitter_enabled):
        sensor.set_option(rs.option.emitter_enabled, 1 if args.emitter == "on" else 0)

    cfg = rs.config()
    cfg.enable_device(serial)
    for index in (1, 2):
        cfg.enable_stream(rs.stream.infrared, index, args.width, args.height, fmt, args.fps)
    pipe = rs.pipeline()
    try:
        started = pipe.start(cfg)
    except RuntimeError as e:
        print(f"Profil {label} nejde spustit: {e}", file=sys.stderr)
        print(f"Dostupne IR profily jsou v {folder / 'profiles.txt'}", file=sys.stderr)
        return 1

    usb = info(dev, rs.camera_info.usb_type_descriptor)
    print(f"Kamera {serial}, USB {usb}, {label}, emitor {args.emitter}, {args.seconds:.0f} s ...")
    calibration = ir_calibration(started)
    temps_start = read_options(sensor, TEMPERATURES)

    received, dropped, timeouts, incomplete = 0, {1: 0, 2: 0}, 0, 0
    last_number = {1: None, 2: None}
    lr_offsets = []
    t0 = None
    try:
        for _ in range(SETTLE_FRAMES):
            pipe.wait_for_frames(5000)
        while True:
            try:
                frames = pipe.wait_for_frames(1000)
            except RuntimeError:
                timeouts += 1
                if timeouts > 5:
                    raise
                continue
            now = time.perf_counter()
            pair = {1: frames.get_infrared_frame(1), 2: frames.get_infrared_frame(2)}
            if not pair[1] or not pair[2]:
                incomplete += 1
                continue
            if t0 is None:
                t0 = now
                for index, frame in pair.items():
                    cv2.imwrite(str(folder / f"{serial}_ir{index}_000.png"), np.asanyarray(frame.get_data()))
            received += 1
            for index, frame in pair.items():
                number = frame.get_frame_number()
                if last_number[index] is not None and number > last_number[index] + 1:
                    dropped[index] += number - last_number[index] - 1
                last_number[index] = number
            lr_offsets.append(abs(pair[1].get_timestamp() - pair[2].get_timestamp()))
            if now - t0 >= args.seconds:
                break
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        return 1
    finally:
        pipe.stop()

    elapsed = now - t0
    expected = round(elapsed * args.fps)
    report = {
        "test": "ir_stream_test",
        "datetime": datetime.now().isoformat(timespec="seconds"),
        "host": platform.node(),
        "pyrealsense2": rs.__version__,
        "camera": camera_info(dev),
        "settings": {"format": args.format.upper(), "width": args.width, "height": args.height, "fps": args.fps,
                     "emitter": args.emitter, "seconds": args.seconds,
                     "options": read_options(sensor, IR_OPTIONS)},
        "result": {
            "elapsed_s": round(elapsed, 2),
            "pairs_received": received,
            "pairs_expected": expected,
            "measured_fps": round(received / elapsed, 2),
            "dropped_frames": {f"ir{i}": n for i, n in dropped.items()},
            "incomplete_framesets": incomplete,
            "timeouts": timeouts,
            "lr_timestamp_offset_ms_max": round(max(lr_offsets), 3),
        },
        "temperatures": {"start": temps_start, "end": read_options(sensor, TEMPERATURES)},
        **calibration,
    }
    (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    r = report["result"]
    ok = not any(dropped.values()) and not incomplete and not timeouts
    print(f"Paru: {r['pairs_received']} / ocekavano ~{expected}, {r['measured_fps']} FPS")
    print(f"Ztracene snimky: ir1 {dropped[1]}, ir2 {dropped[2]}, neuplne sady {incomplete}, timeouty {timeouts}")
    print(f"Zakladna L-P: {abs(calibration["extrinsics_ir1_to_ir2"]["translation_m"][0]) * 1000:.2f} mm, max posun casu L/P {r['lr_timestamp_offset_ms_max']} ms")
    print("VYSLEDEK:", "OK" if ok else "ZTRATY")
    print("Ulozeno:", folder)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
