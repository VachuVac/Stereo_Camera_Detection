"""EXPERIMENTALNI: opakovatelnost polohy modelu mezi pary (vystupy fit_stl.py).

Nacte results/fit_<i>.json ze slozky mereni a porovna polohu modelu mezi pary:
  - stred kvadru modelu a body na koncich podelne osy (y = 0 a y = max) v kamere [mm],
  - natoceni vuci prumerne poloze [st].
Objekt je symetricky pri otoceni o 180 st; poloha otocena o 180 st kolem svisle osy (osa nahoru
z --model-up) se pred porovnanim prevede na polohu blizsi prvnimu paru a zapise se, kolik paru se
otocilo.

Spusteni:
  python tools/experimental/fit_compare.py captures/20261202_142250_prazec_sikmo --model-up x
  python tools/experimental/fit_compare.py captures/20261202_142250_prazec_sikmo --index 5,6,7,8,9
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit_stl import load_stl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--index", default="", help="indexy paru, napr. 5,6,7, nebo vicesnimkove fity 000-001-002,003-004-005; "
                                              "vychozi: vsechny fit_*.json")
    p.add_argument("--model", type=Path, default=ROOT / "test_object" / "test_object_model.stl")
    p.add_argument("--suffix", default="", help="pripona souboru varianty (jako u fit_stl.py)")
    p.add_argument("--model-up", choices=("x", "z"), default="z", help="osa modelu nahoru, vychozi: %(default)s")
    return p.parse_args()


def main():
    args = parse_args()
    res = args.folder / "results"
    if args.index:
        files = [res / (f"fit_{tok}{args.suffix}.json" if "-" in tok else f"fit_{int(tok):03d}{args.suffix}.json")
                 for tok in args.index.split(",")]
    else:
        files = sorted(res.glob("fit_*.json"))
    tri = load_stl(args.model).reshape(-1, 3)
    lo, hi = tri.min(0), tri.max(0)
    ctr = (lo + hi) / 2
    ends = np.array([[ctr[0], lo[1], ctr[2]], [ctr[0], hi[1], ctr[2]]])
    up = 0 if args.model_up == "x" else 2
    # otoceni o 180 st kolem svisle osy modelu pres stred kvadru
    flip = -np.eye(3)
    flip[up, up] = 1.0

    rows = []
    ref = None
    for f in files:
        r = json.loads(f.read_text(encoding="utf-8"))
        rot = np.array(r["fit"]["rotation_model_to_camera"])
        if np.linalg.det(rot) < 0:
            print(f"{f.name}: zrcadlova poloha (det -1), vynechano")
            continue
        t = np.array(r["fit"]["translation_mm"])
        flipped = False
        if ref is not None and np.linalg.norm(rot @ flip - ref) < np.linalg.norm(rot - ref):
            t = t + rot @ ctr - rot @ flip @ ctr  # stejny kvadr, otocene osy
            rot = rot @ flip
            flipped = True
        if ref is None:
            ref = rot
        rows.append({"index": r["source"]["index"], "rot": rot, "t": t, "flipped": flipped,
                     "inl": r["fit"]["inliers_pct"], "rms": r["fit"]["rms_mm"]})

    pts = np.array([[row["rot"] @ p + row["t"] for p in np.vstack([ctr, ends])] for row in rows])
    mean = pts.mean(0)
    r_mean = np.linalg.svd(sum(row["rot"] for row in rows))
    r_mean = r_mean[0] @ np.diag([1, 1, np.linalg.det(r_mean[0] @ r_mean[2])]) @ r_mean[2]
    print("        par  otoc  inl %  RMS mm   stred dX dY dZ [mm]      konec0 |d| konec1 |d| [mm]  uhel [st]")
    angles = []
    for row, p in zip(rows, pts):
        d = p - mean
        ang = np.degrees(np.linalg.norm(cv2.Rodrigues(row["rot"] @ r_mean.T)[0]))
        angles.append(ang)
        print(f"{str(row['index']):>11s}  {'ano' if row['flipped'] else 'ne ':3s}  {row['inl']:5.1f}  {row['rms']:6.3f}"
              f"   {d[0, 0]:+6.2f} {d[0, 1]:+6.2f} {d[0, 2]:+6.2f}"
              f"      {np.linalg.norm(d[1]):6.2f}     {np.linalg.norm(d[2]):6.2f}    {ang:6.3f}")
    sd = pts.std(0, ddof=1) if len(rows) > 1 else np.zeros_like(pts[0])
    print(f"sigma stredu X Y Z: {sd[0].round(2)} mm, sigma 3D: stred {np.linalg.norm(sd[0]):.2f}, "
          f"konec0 {np.linalg.norm(sd[1]):.2f}, konec1 {np.linalg.norm(sd[2]):.2f} mm")
    print(f"natoceni od prumeru: RMS {np.sqrt(np.mean(np.square(angles))):.3f} st, max {max(angles):.3f} st")
    print(f"otocenych o 180 st proti prvnimu paru: {sum(r_['flipped'] for r_ in rows)} z {len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
