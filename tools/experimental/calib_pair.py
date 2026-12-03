"""EXPERIMENTALNI: vzajemna poloha dvou D457 z desky ChArUco snimane kazdou kamerou zvlast (deska se mezi
snimky nehybe).

Znacky ChArUco jsou na ~1 m prilis male na precteni, proto se hledaji jen rohy sachovnice (10 x 7 vnitrnich):
znacky se odfiltruji uzavrenim (morfologie) a adaptivnim prahem, rohy se zpresni na puvodnim obraze.
Poradi rohu se sjednoti: deska 11 x 8 ma cerne pole jen v hornich rozich (pri pohledu na tisk), osa z desky
mira od kamery.

Pro kazdou polohu desky: poloha desky v kamere A a v kamere B (solvePnP, tovarni intrinsika leveho IR),
z nich poloha kamery B v souradnicich kamery A. Kontroly: reprojekce, rozmer desky ze sterea kazde kamery,
shoda polohy B mezi polohami desky (kdyz se kamera mezi snimky pohnula, nesouhlasi).

Vystup: <prvni slozka A>/results/calib_pair.json a vypis.

Spusteni:
  python tools/experimental/calib_pair.py --pose captures/..._charuco_p1_A,captures/..._charuco_p1_B --pose ...
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capture_meta import camera, load_meta  # noqa: E402
from common import CHARUCO  # noqa: E402

NX, NY = CHARUCO["squares"][0] - 1, CHARUCO["squares"][1] - 1


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pose", action="append", required=True, help="slozka kamery A,slozka kamery B (stejna poloha desky)")
    p.add_argument("--square-mm", type=float, default=CHARUCO["square_mm"], help="vychozi: %(default)s")
    p.add_argument("--index", type=int, default=0, help="index snimku ve slozce, vychozi: %(default)s")
    return p.parse_args()


def board_points(sq):
    return np.array([[(i + 1) * sq, (j + 1) * sq, 0] for j in range(NY) for i in range(NX)], np.float64)


def find_corners(img):
    im = cv2.morphologyEx(img, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    th = cv2.adaptiveThreshold(im, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 51, -5)
    ok, c = cv2.findChessboardCornersSB(th, (NX, NY), cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY)
    if not ok:
        ok, c = cv2.findChessboardCorners(th, (NX, NY), cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE)
    if not ok:
        return None
    c = cv2.cornerSubPix(img, c.astype(np.float32), (4, 4), (-1, -1),
                         (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.01))
    return c.reshape(NY, NX, 2)


def orderings(grid):
    yield grid
    yield grid[::-1, ::-1]
    yield grid[::-1, :]
    yield grid[:, ::-1]


def board_pose(img, grid, K, sq):
    """Poloha desky (R, t) s jednoznacnym poradim rohu, reprojekce RMS, serazene rohy."""
    obj = board_points(sq)
    best = None
    for g in orderings(grid):
        pts = g.reshape(-1, 2).astype(np.float64)
        ok, rv, tv = cv2.solvePnP(obj, pts, K, None, flags=cv2.SOLVEPNP_IPPE)
        R, _ = cv2.Rodrigues(rv)
        if R[:, 2] @ tv.ravel() <= 0:  # osa z desky (do papiru) musi mirit od kamery
            continue
        # pole za rohem (0, 0) musi byt cerne (levy horni roh tisku)
        q, _ = cv2.projectPoints(np.array([[0.5 * sq, 0.5 * sq, 0.0]]), rv, tv, K, None)
        x, y = np.round(q.ravel()).astype(int)
        dark = img[y - 1:y + 2, x - 1:x + 2].mean()
        proj, _ = cv2.projectPoints(obj, rv, tv, K, None)
        err = np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - pts) ** 2, 1)))
        cand = (dark, err, R, tv.ravel(), g)
        if best is None or dark < best[0]:
            best = cand
    return best


def load(folder, index):
    meta = load_meta(folder)
    serial, cam = camera(meta)
    k = cam["intrinsics"]["ir1"]
    K = np.array([[k["fx"], 0, k["ppx"]], [0, k["fy"], k["ppy"]], [0, 0, 1]])
    base = abs(cam["extrinsics_ir1_to_ir2"]["translation_m"][0]) * 1000
    il = cv2.imread(str(Path(folder) / f"{serial}_ir1_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    ir = cv2.imread(str(Path(folder) / f"{serial}_ir2_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    return serial, K, base, il, ir


def stereo_size(gl, img_r, K, base, sq):
    """Rozmer desky ze sterea jedne kamery (nezavisle na PnP): uhlopricka a roztec rohu v mm."""
    gr = find_corners(img_r)
    if gr is None:
        return None
    gl2 = gl.reshape(-1, 2)
    best = min(orderings(gr), key=lambda g: np.abs(g.reshape(-1, 2) - gl2 - [-50, 0]).sum() if False else
               np.abs(g.reshape(-1, 2)[:, 1] - gl2[:, 1]).sum() + np.abs(np.sign(gl2[:, 0] - g.reshape(-1, 2)[:, 0]) - 1).sum())
    r = best.reshape(-1, 2)
    d = gl2[:, 0] - r[:, 0]
    Z = K[0, 0] * base / d
    P = np.c_[(gl2[:, 0] - K[0, 2]) * Z / K[0, 0], (gl2[:, 1] - K[1, 2]) * Z / K[1, 1], Z].reshape(NY, NX, 3)
    pitch = np.r_[np.linalg.norm(np.diff(P, axis=1), axis=2).ravel(), np.linalg.norm(np.diff(P, axis=0), axis=2).ravel()]
    return {"uhlopricka_mm": round(float(np.linalg.norm(P[0, 0] - P[-1, -1])), 1),
            "uhlopricka_ma_byt_mm": round(float(np.hypot((NX - 1) * sq, (NY - 1) * sq)), 1),
            "roztec_mm": round(float(pitch.mean()), 2), "roztec_sd_mm": round(float(pitch.std()), 2)}


def rot_angle(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))))


def main():
    args = parse_args()
    poses = []
    for spec in args.pose:
        fa, fb = [Path(s) for s in spec.split(",")]
        rec = {"A": fa.name, "B": fb.name}
        T = {}
        for role, folder in (("A", fa), ("B", fb)):
            serial, K, base, il, ir = load(folder, args.index)
            grid = find_corners(il)
            if grid is None:
                print(f"{folder.name}: deska nenalezena")
                rec[role + "_chyba"] = "deska nenalezena"
                break
            dark, err, R, t, g = board_pose(il, grid, K, args.square_mm)
            T[role] = (R, t)
            rec[role + "_serial"] = serial
            rec[role + "_reprojekce_px"] = round(err, 3)
            rec[role + "_deska_vzdalenost_mm"] = round(float(np.linalg.norm(t)), 0)
            rec[role + "_stereo"] = stereo_size(g, ir, K, base, args.square_mm)
        if len(T) == 2:
            (Ra, ta), (Rb, tb) = T["A"], T["B"]
            R_ab = Ra @ Rb.T  # bod v B -> v A
            t_ab = ta - R_ab @ tb
            rec["R_B_do_A"] = R_ab.round(6).tolist()
            rec["t_B_do_A_mm"] = t_ab.round(2).tolist()
            rec["vzdalenost_kamer_mm"] = round(float(np.linalg.norm(t_ab)), 1)
            rec["uhel_mezi_kamerami_st"] = round(rot_angle(R_ab), 2)
        poses.append(rec)

    ok = [p for p in poses if "t_B_do_A_mm" in p]
    out = {"poses": poses}
    if len(ok) > 1:
        ts = np.array([p["t_B_do_A_mm"] for p in ok])
        Rs = [np.array(p["R_B_do_A"]) for p in ok]
        out["shoda_poloh"] = {
            "rozptyl_polohy_B_mm": round(float(np.linalg.norm(ts - ts.mean(0), axis=1).max()), 2),
            "max_rozdil_natoceni_st": round(max(rot_angle(Rs[0].T @ R) for R in Rs[1:]), 3),
        }
    for p in poses:
        print(json.dumps(p, ensure_ascii=False))
    if "shoda_poloh" in out:
        print("shoda mezi polohami desky:", out["shoda_poloh"])
    dst = Path(args.pose[0].split(",")[0]) / "results"
    dst.mkdir(exist_ok=True)
    (dst / "calib_pair.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Ulozeno: {dst / 'calib_pair.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
