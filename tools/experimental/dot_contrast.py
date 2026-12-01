"""EXPERIMENTALNI: kontrast vzoru projektoru v serii z capture_ir.py (emitor x expozice).

Pro kazde nastaveni s emitorem: pocet tecek, "vyska tecky" (jas tecky nad medianem okoli 9x9),
pomer k casovemu sumu (std pres opakovane snimky), max. pixel, saturovane vrcholy tecek.
Volitelne oblasti v obraze (--region jmeno=x0,y0,x1,y1) se vyhodnoti zvlast.

Spusteni:
  python tools/experimental/dot_contrast.py captures/20261201_141833_beton_emitor --region beton=658,458,694,592
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--region", action="append", default=[], help="jmeno=x0,y0,x1,y1, lze opakovat")
    return p.parse_args()


def dots(img):
    hp = img.astype(np.float32) - cv2.medianBlur(img, 9)
    return (hp == cv2.dilate(hp, np.ones((5, 5)))) & (hp > 8), hp


def main():
    args = parse_args()
    meta = json.loads((args.folder / "meta.json").read_text(encoding="utf-8"))
    serial = next(iter(meta["cameras"]))
    regions = {"cely": (slice(None), slice(None))}
    for spec in args.region:
        name, box = spec.split("=")
        x0, y0, x1, y1 = (int(v) for v in box.split(","))
        regions[name] = (slice(y0, y1), slice(x0, x1))
    groups = {}
    for f in meta["frames"]:
        s = f["settings"]
        key = (int(s.get("emitter_enabled", 1)), round(s["exposure"] / 1000, 1), s.get("laser_power"))
        groups.setdefault(key, []).append(cv2.imread(str(args.folder / f"{serial}_ir1_{f['index']:03d}.png"), 0))
    for key in sorted(k for k in groups if k[0] == 1):
        imgs = groups[key]
        noise = np.stack(imgs).astype(np.float32).std(0) if len(imgs) > 1 else None
        pk, hp = dots(imgs[0])
        parts = []
        for name, r in regions.items():
            h = hp[r][pk[r]]
            top = imgs[0][r][pk[r]]
            ratio = f", /sum {np.median(h) / noise[r].mean():.0f}" if noise is not None and len(h) else ""
            parts.append(f"{name}: tecek {pk[r].sum()}, vyska {np.median(h) if len(h) else 0:.0f}{ratio}, "
                         f"max {imgs[0][r].max()}, sat. tecek {(top >= 255).sum()}")
        print(f"{key[1]:5} ms, laser {key[2]}: " + " | ".join(parts))


if __name__ == "__main__":
    main()
