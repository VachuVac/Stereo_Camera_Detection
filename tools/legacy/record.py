"""Nahravani z kamery: .db3 (surova color + hloubka) a volitelne nahled color do .mp4.

Priklad:  python tools/record.py --seconds 10 --width 640 --height 480 --fps 15 --mp4
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pyrealsense2 as rs

OUT = Path(__file__).resolve().parents[2] / "captures"


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seconds", type=float, default=10)
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--fps", type=int, default=15)
    p.add_argument("--mp4", action="store_true", help="ulozit i color video do MP4")
    return p.parse_args()


def main():
    args = parse_args()
    OUT.mkdir(exist_ok=True)
    stem = OUT / datetime.now().strftime("rec_%Y%m%d_%H%M%S")

    cfg = rs.config()
    cfg.enable_stream(rs.stream.depth, args.width, args.height, rs.format.z16, args.fps)
    cfg.enable_stream(rs.stream.color, args.width, args.height, rs.format.bgr8, args.fps)
    cfg.enable_record_to_file(str(stem.with_suffix(".db3")))

    pipe = rs.pipeline()
    pipe.start(cfg)
    writer = None
    frames_seen = 0
    try:
        if args.mp4:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(stem.with_suffix(".mp4")), fourcc, args.fps, (args.width, args.height))
            if not writer.isOpened():
                raise RuntimeError("MP4 writer se nepodarilo otevrit")
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < args.seconds:
            frames = pipe.wait_for_frames(5000)
            frames_seen += 1
            if writer:
                writer.write(np.asanyarray(frames.get_color_frame().get_data()))
    finally:
        pipe.stop()
        if writer:
            writer.release()
    print(f"Hotovo: {frames_seen} snimku, {stem}.*")
    return 0


if __name__ == "__main__":
    sys.exit(main())
