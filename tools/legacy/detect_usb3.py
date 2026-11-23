"""RealSense D455 USB 3: YOLO detekce RGB + zarovnana hloubka.

  python tools/detect_usb3.py --preset balanced
  python tools/detect_usb3.py --preset hd30 --imgsz 960
  python tools/detect_usb3.py --preset vga60 --model yolo11n.pt

USB 2: pouzivejte puvodni detect.py. Konec q/Esc.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyrealsense2 as rs
import torch
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # sdilene presety z tools/

from stream_usb3 import BLACK, DEFAULT_PRESET, PRESETS, WHITE, colorize, put_text, parse_size

MODELS = Path(__file__).resolve().parent / "models"
WINDOW = "RealSense detekce (q = konec)"
BOX_COLORS = ((0, 200, 255), (80, 220, 80), (255, 160, 0), (220, 80, 220), (80, 80, 255), (220, 220, 60))


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--preset", choices=PRESETS, default=DEFAULT_PRESET, help="vychozi: %(default)s")
    p.add_argument("--model", default="yolo11s.pt", help="vychozi: %(default)s")
    p.add_argument("--conf", type=float, default=0.4, help="minimalni jistota, vychozi: %(default)s")
    p.add_argument("--imgsz", type=int, default=640, help="velikost vstupu YOLO, napr. 640, 960 nebo 1280")
    p.add_argument("--depth", type=parse_size, metavar="WxH", help="prepsat depth rozliseni")
    p.add_argument("--color", type=parse_size, metavar="WxH", help="prepsat RGB rozliseni")
    p.add_argument("--fps", type=int, help="prepsat FPS kamery")
    p.add_argument("--max-depth", type=float, default=5.0, help="vzdalenost v metrech pro konec barevne skaly")
    p.add_argument("--seconds", type=float, default=0, help="automaticky konec po N sekundach, 0 = bez limitu")
    return p.parse_args()


def box_distance(depth, box, scale):
    """Median hloubky ve stredni polovine boxu, okraje boxu casto zasahuji do pozadi."""
    x1, y1, x2, y2 = box
    dx, dy = (x2 - x1) // 4, (y2 - y1) // 4
    roi = depth[y1 + dy : y2 - dy, x1 + dx : x2 - dx]
    valid = roi[roi > 0]
    return float(np.median(valid)) * scale if valid.size else None


def draw_detections(view, boxes, names, depth, scale):
    """Kresli do obou poloven nahledu, vraci nazvy nalezenych trid."""
    width = depth.shape[1]
    found = []
    for xyxy, class_id, confidence in zip(boxes.xyxy.int().tolist(), boxes.cls.int().tolist(), boxes.conf.tolist()):
        x1, y1, x2, y2 = xyxy
        distance = box_distance(depth, xyxy, scale)
        label = f"{names[class_id]} {confidence:.0%}" + (f" {distance:.2f} m" if distance else "")
        for offset in (0, width):
            cv2.rectangle(view, (x1 + offset, y1), (x2 + offset, y2), BOX_COLORS[class_id % len(BOX_COLORS)], 2)
        for color, thickness in ((BLACK, 3), (WHITE, 1)):
            cv2.putText(view, label, (x1 + 3, max(y1 - 6, 45)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, thickness, cv2.LINE_AA)
        found.append(names[class_id])
    return found


def main():
    args = parse_args()
    depth_size, color_size, fps_target = PRESETS[args.preset]
    depth_size = args.depth or depth_size
    color_size = args.color or color_size
    fps_target = args.fps or fps_target

    cuda = torch.cuda.is_available()
    device = 0 if cuda else "cpu"
    MODELS.mkdir(exist_ok=True)
    model = YOLO(str(MODELS / args.model))

    def predict(image):
        return model.predict(image, conf=args.conf, imgsz=args.imgsz, device=device, verbose=False)[0]

    predict(np.zeros((color_size[1], color_size[0], 3), np.uint8))  # prvni inference trva radove dele
    print(f"Model {args.model}, confidence {args.conf}, imgsz {args.imgsz}, {torch.cuda.get_device_name(0) if cuda else 'CPU'}")

    cfg = rs.config()
    cfg.enable_stream(rs.stream.depth, *depth_size, rs.format.z16, fps_target)
    cfg.enable_stream(rs.stream.color, *color_size, rs.format.bgr8, fps_target)
    pipe = rs.pipeline()
    try:
        profile = pipe.start(cfg)
    except RuntimeError as e:
        print(f"Stream (preset {args.preset}) nejde spustit: {e}", file=sys.stderr)
        return 1
    scale = profile.get_device().first_depth_sensor().get_depth_scale()
    align = rs.align(rs.stream.color)

    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, color_size[0] * 2, color_size[1])

    total, window_count, fps, infer_seconds = 0, 0, 0.0, 0.0
    counts = {}
    first = now = window_start = None  # merit az od prvniho snimku, bez rozjezdu kamery
    try:
        while True:
            aligned = align.process(pipe.wait_for_frames(5000))
            color_frame, depth_frame = aligned.get_color_frame(), aligned.get_depth_frame()
            if not color_frame or not depth_frame:
                continue
            color = np.asanyarray(color_frame.get_data())
            depth = np.asanyarray(depth_frame.get_data())

            start = time.perf_counter()
            result = predict(color)
            infer_seconds += time.perf_counter() - start

            total += 1
            window_count += 1
            now = time.perf_counter()
            if first is None:
                first = window_start = now
            if now - window_start >= 1.0:
                fps = window_count / (now - window_start)
                window_count, window_start = 0, now

            view = np.hstack((color, colorize(depth, scale, args.max_depth)))
            found = draw_detections(view, result.boxes, result.names, depth, scale)
            for name in found:
                counts[name] = counts.get(name, 0) + 1
            put_text(view, f"{fps:.1f} FPS | objekty: {len(found)}", 25)
            cv2.imshow(WINDOW, view)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break  # okno zavrene krizkem
            if args.seconds and now - first >= args.seconds:
                break
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        return 1
    finally:
        pipe.stop()
        cv2.destroyAllWindows()

    if total > 1 and now > first:
        print(f"Konec: {total} snimku, prumer {(total - 1) / (now - first):.1f} FPS, detekce {1000 * infer_seconds / total:.1f} ms")
        print("Nalezeno (pocet vyskytu):", ", ".join(f"{n} {c}x" for n, c in sorted(counts.items(), key=lambda i: -i[1])) or "nic")
    return 0


if __name__ == "__main__":
    sys.exit(main())
