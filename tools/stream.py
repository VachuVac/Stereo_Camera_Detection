"""Zivy nahled z kamery a ukladani cistych dat z kazdeho senzoru zvlast.

Okno ukazuje color a hloubku vedle sebe, FPS a vzdalenost uprostred.
Popisky jsou jen v okne, do ulozenych souboru se nedostanou.

Klavesy:  q / Esc = konec, s = ulozit snimek do captures/snap_<cas>/

Soubory ve slozce zacinaji razitkem snimku (snap_<cas>_color.png), takze se po
slouceni vice snimku do jedne slozky neprepisou:
  _color.png            barva, BGR
  _depth.png            surova hloubka, 16 bit, jednotky viz depth_scale v _meta.json
  _depth_aligned.png    hloubka zarovnana na barvu, 16 bit
  _depth_colored.png    obarvena hloubka jen pro prohlizeni
  _ir1.png, _ir2.png    infra kamery, ktere dany profil nabizi (na USB 2 jen ir1)
  _meta.json            akcelerometr, gyroskop, casy, kalibrace a nastaveni senzoru

Spusteni:
  python tools/stream.py                                        vychozi preset vga15
  python tools/stream.py --preset hd5                           jiny preset
  python tools/stream.py --depth 848x480 --color 640x480 --fps 5   rucni volba
Volby --depth, --color a --fps prepisou jen danou cast presetu.

Pripustne kombinace na USB 2.1 (barva, hloubka, leve infra a IMU bezi soucasne).
V kazdem radku jde kombinovat libovolnou hloubku s libovolnou barvou:

  FPS | hloubka + infra                     | barva
  ----+-------------------------------------+---------------------------
    5 | 480x270, 640x480, 848x480, 1280x720 | 424x240, 640x480, 1280x720
   10 | 848x480                             | 1280x720
   15 | 480x270, 640x480                    | 424x240, 640x480, 1280x720
   30 | 480x270, 640x360, 640x480           | 424x240, 640x480
   60 | 480x270                             | 424x240

Na hrane limitu USB 2 (bez nahledu namereno 92 az 97 % cilovych FPS):
  15 FPS s barvou 1280x720, 30 FPS s hloubkou 640x480 a barvou 640x480,
  30 FPS s hloubkou 640x360 a barvou 640x480.

Tabulka plati jen pro USB 2. Na USB 3 pribudou dalsi profily, vypise je
tools/check_camera.py.
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pyrealsense2 as rs

OUT = Path(__file__).resolve().parent.parent / "captures"
WINDOW = "RealSense stream (q = konec, s = snimek)"
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
SETTLE_FRAMES = 30  # autoexpozice se musi ustalit

# nazev: (hloubka + infra, barva, FPS). V komentari FPS namerene s nahledem na USB 2.1 (10 s).
PRESETS = {
    "vga15": ((640, 480), (640, 480), 15),  # 14.7, vychozi, vyvazeny
    "vga30": ((640, 480), (640, 480), 30),  # 28.3, plynulejsi, na hrane USB 2
    "fast30": ((480, 270), (424, 240), 30),  # 30.1, nizke rozliseni
    "fast60": ((480, 270), (424, 240), 60),  # 59.1, nejvyssi FPS
    "hd5": ((1280, 720), (1280, 720), 5),  # 5.0, nejvyssi rozliseni vseho
    "hdcolor10": ((848, 480), (1280, 720), 10),  # 10.1, ostra barva a lepsi hloubka
    "hdcolor15": ((640, 480), (1280, 720), 15),  # 14.0, ostra barva, na hrane USB 2
}
DEFAULT_PRESET = "vga15"


def parse_size(text):
    try:
        width, height = (int(part) for part in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"cekam rozliseni ve tvaru 640x480, ne '{text}'")
    return width, height


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--preset", choices=PRESETS, default=DEFAULT_PRESET, help="vychozi: %(default)s")
    p.add_argument("--depth", type=parse_size, metavar="WxH", help="rozliseni hloubky a infra, prepise preset")
    p.add_argument("--color", type=parse_size, metavar="WxH", help="rozliseni barvy, prepise preset")
    p.add_argument("--fps", type=int, help="snimkova frekvence, prepise preset")
    p.add_argument("--max-depth", type=float, default=5.0, help="vzdalenost v metrech pro konec barevne skaly")
    p.add_argument("--seconds", type=float, default=0, help="automaticky konec po N sekundach, 0 = bez limitu")
    p.add_argument("--snap", action="store_true", help="po ustaleni expozice ulozit jeden snimek a skoncit")
    return p.parse_args()


def enum_name(value):
    return str(value).split(".")[-1]


def colorize(depth, scale, max_depth):
    colored = cv2.applyColorMap(cv2.convertScaleAbs(depth, alpha=255 * scale / max_depth), cv2.COLORMAP_TURBO)
    colored[depth == 0] = BLACK  # pixely bez platne hloubky
    return colored


def put_text(image, text, y):
    for color, thickness in ((BLACK, 3), (WHITE, 1)):
        cv2.putText(image, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, thickness, cv2.LINE_AA)


def render(color, depth_frame, scale, max_depth, fps):
    depth = np.asanyarray(depth_frame.get_data())
    h, w = depth.shape
    center = (w // 2, h // 2)
    distance = depth_frame.get_distance(*center)
    label = f"{distance:.2f} m" if distance else "bez hloubky"
    view = np.hstack((color, colorize(depth, scale, max_depth)))
    for x in (center[0], center[0] + w):
        cv2.drawMarker(view, (x, center[1]), WHITE, cv2.MARKER_CROSS, 20, 1)
    put_text(view, f"{fps:.1f} FPS | stred: {label}", 25)
    return view


def infrared_indexes(device, width, height, fps):
    """Infra kamery dostupne pro dany profil. Na USB 2 chybi prava (index 2)."""
    indexes = set()
    for p in device.first_depth_sensor().get_stream_profiles():
        if p.stream_type() != rs.stream.infrared or p.format() != rs.format.y8 or p.fps() != fps:
            continue
        v = p.as_video_stream_profile()
        if (v.width(), v.height()) == (width, height):
            indexes.add(p.stream_index())
    return sorted(indexes)


def start_motion(serial, latest):
    """IMU bezi ve vlastni pipeline, jinak by jeho vysoka frekvence rozbila synchronizaci videa."""

    def on_motion(frame):
        for f in frame.as_frameset() if frame.is_frameset() else [frame]:
            data = f.as_motion_frame().get_motion_data()
            latest[f.get_profile().stream_name().lower()] = {
                "x": data.x,
                "y": data.y,
                "z": data.z,
                "timestamp_ms": f.get_timestamp(),
            }

    cfg = rs.config()
    cfg.enable_device(serial)
    cfg.enable_stream(rs.stream.accel, rs.format.motion_xyz32f, 100)
    cfg.enable_stream(rs.stream.gyro, rs.format.motion_xyz32f, 200)
    pipe = rs.pipeline()
    try:
        pipe.start(cfg, on_motion)
    except RuntimeError as e:
        print(f"IMU nejde spustit, snimky budou bez nej: {e}", file=sys.stderr)
        return None
    return pipe


def frame_meta(frame, color_profile):
    profile = frame.get_profile()
    i = profile.as_video_stream_profile().get_intrinsics()
    e = profile.get_extrinsics_to(color_profile)
    meta = {
        "timestamp_ms": frame.get_timestamp(),
        "timestamp_domain": enum_name(frame.get_frame_timestamp_domain()),
        "frame_number": frame.get_frame_number(),
        "format": enum_name(profile.format()),
        "intrinsics": {
            "width": i.width,
            "height": i.height,
            "fx": i.fx,
            "fy": i.fy,
            "ppx": i.ppx,
            "ppy": i.ppy,
            "model": enum_name(i.model),
            "coeffs": list(i.coeffs),
        },
        "extrinsics_to_color": {"rotation": list(e.rotation), "translation_m": list(e.translation)},
        "metadata": {},
    }
    for name, key in rs.frame_metadata_value.__members__.items():
        if frame.supports_frame_metadata(key):
            meta["metadata"][name] = frame.get_frame_metadata(key)
    return meta


def sensor_options(sensor):
    options = {}
    for option in sensor.get_supported_options():
        try:
            options[enum_name(option)] = sensor.get_option(option)
        except RuntimeError:
            pass  # nektere volby nejdou za behu cist
    return options


def save_snapshot(raw, aligned, device, scale, motion, max_depth):
    stem = datetime.now().strftime("snap_%Y%m%d_%H%M%S_%f")[:-3]
    folder = OUT / stem
    folder.mkdir(parents=True)

    color = raw.get_color_frame()
    depth = raw.get_depth_frame()
    depth_image = np.asanyarray(depth.get_data())
    images = {
        "color": color,
        "depth": depth,
        "depth_aligned": aligned.get_depth_frame(),
        "ir1": raw.get_infrared_frame(1),
        "ir2": raw.get_infrared_frame(2),
    }
    color_profile = color.get_profile()
    frames_meta = {}
    for name, frame in images.items():
        if frame:
            cv2.imwrite(str(folder / f"{stem}_{name}.png"), np.asanyarray(frame.get_data()))
            frames_meta[name] = frame_meta(frame, color_profile)
    cv2.imwrite(str(folder / f"{stem}_depth_colored.png"), colorize(depth_image, scale, max_depth))

    meta = {
        "device": {
            "name": device.get_info(rs.camera_info.name),
            "serial": device.get_info(rs.camera_info.serial_number),
            "firmware": device.get_info(rs.camera_info.firmware_version),
            "usb": device.get_info(rs.camera_info.usb_type_descriptor),
        },
        "depth_scale": scale,
        "motion": dict(motion),
        "frames": frames_meta,
        "sensor_options": {s.get_info(rs.camera_info.name): sensor_options(s) for s in device.query_sensors()},
    }
    (folder / f"{stem}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Ulozeno:", folder)


def main():
    args = parse_args()
    preset_depth, preset_color, preset_fps = PRESETS[args.preset]
    depth_size = args.depth or preset_depth
    color_size = args.color or preset_color
    fps_target = args.fps or preset_fps
    label = f"hloubka {depth_size[0]}x{depth_size[1]}, barva {color_size[0]}x{color_size[1]} @ {fps_target} FPS"

    devices = rs.context().query_devices()
    if not len(devices):
        print("Kamera nenalezena.", file=sys.stderr)
        return 1
    serial = devices[0].get_info(rs.camera_info.serial_number)
    infrared = infrared_indexes(devices[0], *depth_size, fps_target)

    cfg = rs.config()
    cfg.enable_device(serial)
    cfg.enable_stream(rs.stream.depth, *depth_size, rs.format.z16, fps_target)
    cfg.enable_stream(rs.stream.color, *color_size, rs.format.bgr8, fps_target)
    for index in infrared:
        cfg.enable_stream(rs.stream.infrared, index, *depth_size, rs.format.y8, fps_target)

    pipe = rs.pipeline()
    try:
        profile = pipe.start(cfg)
    except RuntimeError as e:
        print(f"Stream ({label}) nejde spustit: {e}", file=sys.stderr)
        print("Pripustne kombinace vypise --help, profily kamery tools/check_camera.py.", file=sys.stderr)
        return 1

    motion = {}
    motion_pipe = start_motion(serial, motion)
    device = profile.get_device()
    usb = device.get_info(rs.camera_info.usb_type_descriptor)
    scale = device.first_depth_sensor().get_depth_scale()
    align = rs.align(rs.stream.color)
    print(f"Stream: {label}, USB {usb}, infra {infrared}, IMU {bool(motion_pipe)}")

    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, color_size[0] * 2, color_size[1])  # hloubka je v nahledu zarovnana na barvu

    total, window_count, fps = 0, 0, 0.0
    first = last = window_start = None  # cas prvniho a posledniho snimku, bez rozjezdu a zastaveni kamery
    try:
        while True:
            raw = pipe.wait_for_frames(5000)
            aligned = align.process(raw)
            color_frame, depth_frame = aligned.get_color_frame(), aligned.get_depth_frame()
            if not color_frame or not depth_frame:
                continue

            total += 1
            window_count += 1
            now = last = time.perf_counter()
            if first is None:
                first = window_start = now
            if now - window_start >= 1.0:
                fps = window_count / (now - window_start)
                window_count, window_start = 0, now

            color = np.asanyarray(color_frame.get_data())
            view = render(color, depth_frame, scale, args.max_depth, fps)
            cv2.imshow(WINDOW, view)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            auto_snap = args.snap and total == SETTLE_FRAMES
            if key == ord("s") or auto_snap:
                save_snapshot(raw, aligned, device, scale, motion, args.max_depth)
            if auto_snap:
                break
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break  # okno zavrene krizkem
            if args.seconds and now - first >= args.seconds:
                break
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        return 1
    finally:
        if motion_pipe:
            motion_pipe.stop()
        pipe.stop()
        cv2.destroyAllWindows()

    if total > 1:
        elapsed = last - first
        print(f"Konec: {total} snimku za {elapsed:.1f} s, prumer {(total - 1) / elapsed:.1f} FPS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
