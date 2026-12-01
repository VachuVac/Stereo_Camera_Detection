"""Snimani IR paru (levy + pravy) jedne kamery s rucni expozici a rizenym emitorem.

Dva rezimy:

1) Nahled pro namireni a nastaveni (--preview). Okno ukazuje L | P, expozici, emitor,
   prumerny jas a podil saturovanych pixelu. Klavesy:
     + / -   expozice x1,4 / /1,4    g / G   gain -/+ 16
     e       emitor zap/vyp          s       ulozit par s aktualnim nastavenim
     q / Esc konec
2) Automaticka serie: pro kazdy stav emitoru a kazdou expozici N paru.

Vystup podle docs/DATA.md: captures/<cas>_<test>/<serial>_ir1_<index>.png, _ir2_, (_depth_), meta.json.
V meta.json je u kazdeho snimku jeho nastaveni, jas a saturace, a tovarni kalibrace kamery.

Spusteni:
  python tools/capture_ir.py --preview --exposure 8000
  python tools/capture_ir.py --test emitor_zap_vyp --emitter off,on --exposure 4000,8000,12000,16000 -n 3
  python tools/capture_ir.py --serial 342622302764 --test beton_z1000 --emitter on --exposure 8000 -n 10
  python tools/capture_ir.py --test deska --height 720 --depth -n 5    s vestavenou hloubkou D457
"""
import argparse
import json
import sys
from datetime import datetime

import cv2
import numpy as np
import pyrealsense2 as rs

from common import (IR_FORMATS, IR_OPTIONS, TEMPERATURES, camera_info, find_device, frame_metadata,
                    ir_calibration, new_capture_folder, read_options, set_option)

EXPOSURE_STEP = 2 ** 0.5  # dva kroky = dvojnasobek
SETTLE_FRAMES = 10  # po zmene expozice nebo emitoru se nastaveni projevi az po nekolika snimcich
WINDOW = "IR levy | pravy"
WHITE, BLACK, RED = (255, 255, 255), (0, 0, 0), (0, 0, 255)


def int_list(text):
    return [int(v) for v in text.split(",")]


def emitter_list(text):
    states = text.split(",")
    if any(s not in ("on", "off") for s in states):
        raise argparse.ArgumentTypeError("emitor: on, off nebo off,on")
    return states


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--serial", help="seriove cislo kamery, vychozi: prvni nalezena")
    p.add_argument("--test", default="ir", help="nazev mereni do jmena slozky, vychozi: %(default)s")
    p.add_argument("--preview", action="store_true", help="zivy nahled s ovladanim, s = ulozit par")
    p.add_argument("--format", choices=IR_FORMATS, default="y8", help="vychozi: %(default)s")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--fps", type=int, default=30, help="pri 30 FPS je nejdelsi expozice ~33 ms")
    p.add_argument("--exposure", type=int_list, default=[8000], help="us, i seznam: 2000,4000,8000")
    p.add_argument("--gain", type=int, default=16, help="vychozi: %(default)s (minimum)")
    p.add_argument("--emitter", type=emitter_list, default=["on"], help="on, off nebo off,on")
    p.add_argument("--laser-power", type=int, default=360, help="mW, 0-360, vychozi: %(default)s (K2a)")
    p.add_argument("--depth", action="store_true",
                   help="ukladat i vestavenou hloubku D457 (pro srovnani); hloubka umi max. 1280x720, pouzij --height 720")
    p.add_argument("-n", "--count", type=int, default=3, help="paru na kazde nastaveni")
    p.add_argument("--note", default="", help="poznamka do meta.json (co je ve scene, vzdalenost)")
    return p.parse_args()


def image_stats(image):
    top = 65535 if image.dtype == np.uint16 else 255
    return {"mean": round(float(image.mean()), 1), "saturated_pct": round(100 * float((image >= top).mean()), 3)}


class Session:
    """Slozka mereni, ukladani paru a meta.json."""

    def __init__(self, args, dev, sensor, started):
        self.folder = new_capture_folder(args.test)
        self.serial = camera_info(dev)["serial"]
        self.sensor = sensor
        self.frames = []
        self.meta = {
            "test": args.test,
            "datetime": datetime.now().isoformat(timespec="seconds"),
            "note": args.note,
            "pyrealsense2": rs.__version__,
            "cameras": {self.serial: {
                **camera_info(dev),
                "format": args.format.upper(), "width": args.width, "height": args.height, "fps": args.fps,
                **ir_calibration(started),
                "depth_scale_m": sensor.get_depth_scale() if args.depth else None,
            }},
            "frames": self.frames,
        }

    def save(self, left, right, depth=None):
        index = len(self.frames)
        record = {"index": index, "settings": read_options(self.sensor, IR_OPTIONS),
                  "temperatures": read_options(self.sensor, TEMPERATURES)}
        for name, frame in (("ir1", left), ("ir2", right)):
            image = np.asanyarray(frame.get_data())
            cv2.imwrite(str(self.folder / f"{self.serial}_{name}_{index:03d}.png"), image)
            record[name] = {"frame_number": frame.get_frame_number(), "timestamp_ms": frame.get_timestamp(),
                            **image_stats(image), "metadata": frame_metadata(frame)}
        if depth:
            image = np.asanyarray(depth.get_data())
            cv2.imwrite(str(self.folder / f"{self.serial}_depth_{index:03d}.png"), image)
            record["depth"] = {"frame_number": depth.get_frame_number(), "timestamp_ms": depth.get_timestamp(),
                               "valid_pct": round(100 * float((image > 0).mean()), 2)}
        self.frames.append(record)
        self.write()
        return record

    def write(self):
        (self.folder / "meta.json").write_text(json.dumps(self.meta, indent=2), encoding="utf-8")


def wait_pair(pipe, skip=0):
    """Levy IR, pravy IR a hloubka (None, kdyz neni zapnuta) ze stejne sady snimku."""
    for _ in range(skip):
        pipe.wait_for_frames(5000)
    while True:
        frames = pipe.wait_for_frames(5000)
        left, right = frames.get_infrared_frame(1), frames.get_infrared_frame(2)
        if left and right:
            return left, right, frames.get_depth_frame() or None


def apply(sensor, exposure, gain, emitter, laser_power):
    set_option(sensor, "enable_auto_exposure", 0)
    set_option(sensor, "exposure", exposure)
    set_option(sensor, "gain", gain)
    set_option(sensor, "emitter_enabled", 1 if emitter == "on" else 0)
    if emitter == "on":
        set_option(sensor, "laser_power", laser_power)


def describe(sensor):
    o = read_options(sensor, IR_OPTIONS)
    emitter = "zap" if o.get("emitter_enabled") else "vyp"
    return f"exp {o.get('exposure', 0) / 1000:.1f} ms, gain {o.get('gain', 0):.0f}, emitor {emitter}"


def to_view(image):
    return (image >> 8).astype(np.uint8) if image.dtype == np.uint16 else image


def preview(pipe, sensor, session, args):
    exposure, gain, emitter = args.exposure[0], args.gain, args.emitter[0]
    apply(sensor, exposure, gain, emitter, args.laser_power)
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, args.width, args.height // 2)
    while True:
        left, right, depth = wait_pair(pipe)
        images = [to_view(np.asanyarray(f.get_data())) for f in (left, right)]
        view = cv2.cvtColor(np.hstack(images), cv2.COLOR_GRAY2BGR)
        view[np.hstack(images) >= 255] = RED  # saturovane pixely cervene
        for i, image in enumerate(images):
            s = image_stats(image)
            text = f"{describe(sensor)} | jas {s['mean']:.0f}, saturace {s['saturated_pct']:.2f} %"
            for color, thickness in ((BLACK, 4), (WHITE, 1)):
                cv2.putText(view, text, (10 + i * args.width, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, thickness,
                            cv2.LINE_AA)
        cv2.imshow(WINDOW, view)
        key = cv2.waitKey(1) & 0xFF
        changed = True
        if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            return
        elif key == ord("+"):
            exposure = min(round(exposure * EXPOSURE_STEP), 165000)
        elif key == ord("-"):
            exposure = max(round(exposure / EXPOSURE_STEP), 1)
        elif key == ord("g"):
            gain = max(gain - 16, 16)
        elif key == ord("G"):
            gain = min(gain + 16, 248)
        elif key == ord("e"):
            emitter = "off" if emitter == "on" else "on"
        elif key == ord("s"):
            changed = False
            record = session.save(left, right, depth)
            print(f"Ulozen par {record['index']:03d}: {describe(sensor)}")
        else:
            changed = False
        if changed:
            apply(sensor, exposure, gain, emitter, args.laser_power)


def series(pipe, sensor, session, args):
    for emitter in args.emitter:
        for exposure in args.exposure:
            apply(sensor, exposure, args.gain, emitter, args.laser_power)
            left, right, depth = wait_pair(pipe, skip=SETTLE_FRAMES)
            for i in range(args.count):
                record = session.save(left, right, depth)
                if i + 1 < args.count:
                    left, right, depth = wait_pair(pipe)
            s1 = record["ir1"]
            print(f"{describe(sensor)}: jas L {s1['mean']:.0f}, saturace L {s1['saturated_pct']:.2f} %")


def main():
    args = parse_args()
    try:
        dev = find_device(args.serial)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    sensor = dev.first_depth_sensor()
    cfg = rs.config()
    cfg.enable_device(camera_info(dev)["serial"])
    for index in (1, 2):
        cfg.enable_stream(rs.stream.infrared, index, args.width, args.height, IR_FORMATS[args.format], args.fps)
    if args.depth:
        cfg.enable_stream(rs.stream.depth, args.width, args.height, rs.format.z16, args.fps)
    pipe = rs.pipeline()
    try:
        started = pipe.start(cfg)
    except RuntimeError as e:
        print(f"IR {args.format.upper()} {args.width}x{args.height} @ {args.fps} nejde spustit: {e}", file=sys.stderr)
        return 1

    session = Session(args, dev, sensor, started)
    try:
        wait_pair(pipe, skip=SETTLE_FRAMES)
        if args.preview:
            preview(pipe, sensor, session, args)
        else:
            series(pipe, sensor, session, args)
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        return 1
    finally:
        pipe.stop()
        cv2.destroyAllWindows()
        session.write()
    if not session.frames:
        for f in session.folder.iterdir():
            f.unlink()
        session.folder.rmdir()  # z nahledu se nic neulozilo
        print("Nic neulozeno.")
        return 0
    print(f"Ulozeno {len(session.frames)} paru do {session.folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
