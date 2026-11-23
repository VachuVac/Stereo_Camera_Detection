"""Kratky test streamu: zmeri FPS, hloubku uprostred a ulozi snimek color+depth."""
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyrealsense2 as rs

OUT = Path(__file__).resolve().parent.parent / "captures"
W, H, FPS = 640, 480, 15
SECONDS = 5


def main():
    OUT.mkdir(exist_ok=True)
    cfg = rs.config()
    cfg.enable_stream(rs.stream.depth, W, H, rs.format.z16, FPS)
    cfg.enable_stream(rs.stream.color, W, H, rs.format.bgr8, FPS)
    pipe = rs.pipeline()
    profile = pipe.start(cfg)
    align = rs.align(rs.stream.color)
    scale = profile.get_device().first_depth_sensor().get_depth_scale()
    print(f"Stream {W}x{H}@{FPS}, depth scale {scale}")
    try:
        for _ in range(30):  # autoexpozice se musi ustalit
            pipe.wait_for_frames(5000)
        n, t0, last = 0, time.perf_counter(), None
        while time.perf_counter() - t0 < SECONDS:
            last = align.process(pipe.wait_for_frames(5000))
            n += 1
        print(f"Namereno {n / (time.perf_counter() - t0):.1f} FPS")

        color = np.asanyarray(last.get_color_frame().get_data())
        depth_frame = last.get_depth_frame()
        depth = np.asanyarray(depth_frame.get_data())
        print(f"Vzdalenost uprostred: {depth_frame.get_distance(W // 2, H // 2):.3f} m")
        print(f"Validni hloubka: {100 * np.count_nonzero(depth) / depth.size:.1f} % pixelu")
        print(f"Jas color (mean): {color.mean():.1f}")
        colored = cv2.applyColorMap(cv2.convertScaleAbs(depth, alpha=255 * scale / 5.0), cv2.COLORMAP_TURBO)
        path = OUT / "smoke_test.png"
        cv2.imwrite(str(path), np.hstack((color, colored)))
        print("Ulozeno:", path)
    finally:
        pipe.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
