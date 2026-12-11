"""EXPERIMENTALNI: obrazek fitu modelu ve dvou kamerach. V levem IR kazde kamery hrany modelu z jejiho
vlastniho fitu (zelene) a vedle toho navic fit druhe kamery prevedeny kalibraci z desky (cervene).
Body pouzite ve fitu (label 4 v _points.npz) obarvene podle rezidua: do 2 mm, 2-5 mm, nad 5 mm.
Model je soumerny, hrany soumernych variant jsou stejne, proto se soumernost neresi.

Priklad:
  python tools/experimental/fit_2cam_view.py captures/20261203_111216_maketa2_A captures/20261203_111121_maketa2_B \
      --calib captures/20261203_110720_charuco_p2_A/results/calib_pair_kriz.json --index 0 \
      --fit-suffix _735 --model test_object/test_object_model_735.stl --name kriz

Vystup: vystupy/<slozka A>/fit_2cam_view_<index><fit-suffix>.png
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit_stl as F  # noqa: E402


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder_a", type=Path)
    p.add_argument("folder_b", type=Path)
    p.add_argument("--calib", type=Path, required=True, help="json z calib_pair.py (pole vysledek)")
    p.add_argument("--index", type=int, default=0, help="par, vychozi: %(default)s")
    p.add_argument("--fit-suffix", default="", help="pripona fit_<i><suffix> z fit_stl.py")
    p.add_argument("--fit-suffix-b", help="pripona fitu kamery B, kdyz jsou obe kamery v jedne slozce; vychozi: jako A")
    p.add_argument("--model", type=Path, default=F.ROOT / "test_object" / "test_object_model.stl")
    p.add_argument("--name", default="", help="popisek v obrazku (napr. kriz)")
    return p.parse_args()


def load_pose(folder, i, suffix):
    rep = json.loads((folder / "results" / f"fit_{i:03d}{suffix}.json").read_text(encoding="utf-8"))
    pts = np.load(folder / "results" / f"fit_{i:03d}{suffix}_points.npz")
    fit = rep["fit"]
    return np.array(fit["rotation_model_to_camera"]), np.array(fit["translation_mm"]), pts, fit


def draw_edges(img, edges, R, t, K, col):
    uv = (edges @ R.T + t) @ K.T
    uv = uv[:, :2] / uv[:, 2:3] * 2  # obraz je zvetseny 2x
    for p, q in uv.reshape(-1, 2, 2):
        cv2.line(img, tuple(np.round(p).astype(int)), tuple(np.round(q).astype(int)), col, 2, cv2.LINE_AA)


def panel(folder, serial, i, edges, R, t, pts, other, title):
    serial, (fx, cx, cy, _) = F.camera_params(folder, serial)
    K = np.array([[fx, 0, cx], [0, fx, cy], [0, 0, 1]])
    gray = cv2.imread(str(folder / f"{serial}_ir1_{i:03d}.png"), cv2.IMREAD_GRAYSCALE)
    img = cv2.cvtColor(cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), cv2.COLOR_GRAY2BGR)
    img = (img * 0.7).astype(np.uint8)
    used = pts["label"] == 4
    for (u, v), r in zip(pts["px"][used], pts["resid"][used]):
        col = (0, 200, 255) if abs(r) < 2 else (0, 140, 255) if abs(r) < 5 else (255, 0, 255)
        cv2.circle(img, (int(u * 2), int(v * 2)), 3, col, -1, cv2.LINE_AA)
    if other is not None:
        draw_edges(img, edges, *other, K, (60, 60, 255))
    draw_edges(img, edges, R, t, K, (0, 255, 0))
    x0, y0, x1, y1 = (int(v) for v in pts["bbox"])
    pad = 60
    crop = img[max(0, 2 * (y0 - pad)):2 * (y1 + pad), max(0, 2 * (x0 - pad)):2 * (x1 + pad)]
    crop = cv2.resize(crop, (int(crop.shape[1] * 900 / crop.shape[0]), 900))
    cv2.putText(crop, title, (15, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    return crop


def legend(width, model_name):
    bar = np.zeros((70, width, 3), np.uint8)
    items = [((0, 255, 0), f"{model_name}, vlastni fit kamery"),
             ((60, 60, 255), "fit druhe kamery prevedeny kalibraci z desky"),
             ((0, 200, 255), "bod do 2 mm"), ((0, 140, 255), "2-5 mm"), ((255, 0, 255), "nad 5 mm")]
    x = 15
    for col, txt in items:
        cv2.rectangle(bar, (x, 25), (x + 30, 45), col, -1)
        cv2.putText(bar, txt, (x + 40, 43), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        x += 50 + cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0][0]
    return bar


def main():
    args = parse_args()
    i = args.index
    edges = F.sharp_edges(F.load_stl(args.model)).reshape(-1, 3)
    cb = json.loads(args.calib.read_text(encoding="utf-8"))["vysledek"]
    Rd, td = np.array(cb["R_B_do_A"]), np.array(cb["t_B_do_A_mm"])
    Ra, ta, pa, fa = load_pose(args.folder_a, i, args.fit_suffix)
    Rb, tb, pb, fb = load_pose(args.folder_b, i, args.fit_suffix if args.fit_suffix_b is None else args.fit_suffix_b)
    b_in_a = (Rd @ Rb, Rd @ tb + td)
    a_in_b = (Rd.T @ Ra, Rd.T @ (ta - td))
    both = list(F.load_meta(args.folder_a)["cameras"]) if args.folder_a == args.folder_b else [None, None]
    rows = []
    for folder, R, t, pts, fit, other, cam, oth in ((args.folder_a, Ra, ta, pa, fa, b_in_a, "A", "B"),
                                                   (args.folder_b, Rb, tb, pb, fb, a_in_b, "B", "A")):
        head = f"{args.name} {cam}, par {i}: {fit['inliers_pct']:.0f} % do 5 mm, RMS {fit['rms_mm']:.1f}"
        rows.append(np.hstack([panel(folder, both["AB".index(cam)], i, edges, R, t, pts, None, head),
                               panel(folder, both["AB".index(cam)], i, edges, R, t, pts, other, f"{args.name} {cam} + fit z {oth}")]))
    w = max(r.shape[1] for r in rows)
    rows = [cv2.copyMakeBorder(r, 0, 6, 0, w - r.shape[1], cv2.BORDER_CONSTANT) for r in rows]
    out = np.vstack(rows + [legend(w, args.model.stem)])
    dst = F.vystupy_dir(args.folder_a) / f"fit_2cam_view_{i:03d}{args.fit_suffix}.png"
    cv2.imwrite(str(dst), out)
    print(f"Ulozeno: {dst}")


if __name__ == "__main__":
    main()
