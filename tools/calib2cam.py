"""Vzajemna poloha dvou D457 z mnoha poloh desky snimane obema kamerami najednou (jedna slozka mereni).

Pouziva ji tools/p2_kalibrace.py hned po snimani; samostatne jde spustit znovu na ulozena data:
  python tools/calib2cam.py captures/<cas>_kalibrace
  python tools/calib2cam.py captures/<cas>_kalibrace --square-mm 28.9      (zmereny rozmer pole)

Postup: rohy sachovnice a poloha desky v kazde kamere (experimental/calib_pair.py), pak spolecny fit vsech
poloh: nezname jsou poloha kamery B vuci A (jedna pro vsechny) a poloha desky v kazdem snimku, chyba = reprojekce
do vsech 4 obrazu (A levy, A pravy, B levy, B pravy). Polohy, kde se deska mezi kamerami pohnula, maji velkou
reprojekci a vyradi se.

Kontroly: reprojekce, rozdil mezi kalibraci z lichych a ze sudych poloh (opakovatelnost v miste desky),
meritko desky pri volnem fitu (1 = tovarni zakladna kamer a rozmer desky souhlasi).

Vystup: <slozka>/results/calib_pair.json, pole "vysledek" jako u calib_pair.py (cte ho fit_2cam.py).
X_A = R_B_do_A @ X_B + t_B_do_A_mm, delky v mm, uhly ve stupnich.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "experimental"))
import calib_pair as C  # noqa: E402
from capture_meta import load_meta  # noqa: E402

MIN_POSES = 4
REPRO_BAD_PX = 0.6      # poloha s vetsi reprojekci se vyradi (kdyz je i 2,5x horsi nez median)
LIMITS = {"reprojekce_px": 0.5, "pulky_mm": 2.0, "pulky_st": 0.15}


def camera_geometry(cam):
    """K leveho IR a zakladna v mm ze zaznamu kamery v meta.json."""
    k = cam["intrinsics"]["ir1"]
    K = np.array([[k["fx"], 0, k["ppx"]], [0, k["fy"], k["ppy"]], [0, 0, 1]])
    return K, abs(cam["extrinsics_ir1_to_ir2"]["translation_m"][0]) * 1000


def observe(left, right, K, base, spec):
    """Deska v jedne kamere: {pl, pr, R, t, mono_px, meritko} nebo None, kdyz neni v obou obrazech cela."""
    shape = (spec["squares"][0] - 1, spec["squares"][1] - 1)
    gl = C.find_corners(left, shape=shape)
    gr = C.find_corners(right, shape=shape) if gl is not None else None
    if gl is None or gr is None:
        return None
    pose = C.board_pose(left, gl, K, spec["square_mm"])
    if pose is None:
        return None
    _, err, R, t, g = pose
    pl, pr = g.reshape(-1, 2), C.match_right(g, gr).reshape(-1, 2)
    obj = C.board_points(spec["square_mm"], shape)
    R, t, _, _ = C.pose_stereo(obj, pl, pr, K, base, R, t)
    return {"pl": pl, "pr": pr, "R": R, "t": t, "mono_px": err, **C.stereo_checks(pl, pr, K, base)}


def rodrigues(v):
    return cv2.Rodrigues(np.asarray(v, float).reshape(3, 1))[0]


def joint_fit(poses, obj, geo, free_scale=False, iters=20):
    """Gauss-Newton pres vsechny polohy. poses: [(obsA, obsB)], geo: ((K, zakladna) A, (K, zakladna) B).
    Vraci R, t (B do A), RMS kazde polohy v px, meritko desky."""
    Rs = [a["R"] @ b["R"].T for a, b in poses]
    R = C.mean_rotation(Rs)
    t = np.median([a["t"] - R @ b["t"] for a, b in poses], axis=0)
    head = np.r_[cv2.Rodrigues(R)[0].ravel(), t, [1.0] if free_scale else []]
    boards = [np.r_[cv2.Rodrigues(a["R"])[0].ravel(), a["t"]] for a, _ in poses]
    nh = len(head)

    def residual(h, b, obs):
        X = (obj * (h[6] if free_scale else 1.0)) @ rodrigues(b[:3]).T + b[3:6]     # v kamere A
        XB = (X - h[3:6]) @ rodrigues(h[:3])                                        # v kamere B
        out = []
        for P, o, (K, base) in ((X, obs[0], geo[0]), (XB, obs[1], geo[1])):
            out += [C.project(P, K) - o["pl"], C.project(P - [base, 0, 0], K) - o["pr"]]
        return np.concatenate(out).ravel()

    step_h = np.r_[[1e-6] * 3, [1e-3] * 3, [1e-6] if free_scale else []]
    step_b = np.r_[[1e-6] * 3, [1e-3] * 3]
    for _ in range(iters):
        # normalni rovnice se Schurovym doplnkem: poloha desky zavisi jen na svem snimku
        H, g, parts = np.zeros((nh, nh)), np.zeros(nh), []
        for b, obs in zip(boards, poses):
            r = residual(head, b, obs)
            Jh = np.stack([(residual(head + np.eye(nh)[k] * step_h[k], b, obs) - r) / step_h[k] for k in range(nh)], 1)
            Jb = np.stack([(residual(head, b + np.eye(6)[k] * step_b[k], obs) - r) / step_b[k] for k in range(6)], 1)
            V = np.linalg.inv(Jb.T @ Jb)
            W = Jh.T @ Jb
            H += Jh.T @ Jh - W @ V @ W.T
            g += Jh.T @ r - W @ V @ (Jb.T @ r)
            parts.append((V, W, Jb.T @ r))
        dh = -np.linalg.solve(H, g)
        boards = [b - V @ (gb + W.T @ dh) for b, (V, W, gb) in zip(boards, parts)]
        head = head + dh
        if np.abs(dh[:3]).max() < 1e-8 and np.abs(dh[3:6]).max() < 1e-4:
            break
    rms = [float(np.sqrt(2 * np.mean(residual(head, b, obs) ** 2))) for b, obs in zip(boards, poses)]
    return rodrigues(head[:3]), head[3:6], rms, float(head[6]) if free_scale else 1.0


def solve(poses, geo, spec):
    """Kalibrace z [(index, obsA, obsB)]. Vraci slovnik pro json; "vysledek" chybi, kdyz je poloh malo."""
    obj = C.board_points(spec["square_mm"], (spec["squares"][0] - 1, spec["squares"][1] - 1))
    out = {"deska": spec, "poloh_nalezeno": len(poses), "vyrazeno": []}
    if len(poses) < MIN_POSES:
        out["chyba"] = f"jen {len(poses)} poloh desky v obou kamerach, potreba aspon {MIN_POSES}"
        return out
    keep = list(poses)
    while True:
        R, t, rms, _ = joint_fit([p[1:] for p in keep], obj, geo)
        worst = int(np.argmax(rms))
        if rms[worst] < max(REPRO_BAD_PX, 2.5 * np.median(rms)) or len(keep) <= MIN_POSES:
            break
        out["vyrazeno"].append({"index": keep[worst][0], "reprojekce_px": round(rms[worst], 2)})
        keep.pop(worst)
    out["vysledek"] = {"R_B_do_A": R.round(7).tolist(), "t_B_do_A_mm": t.round(3).tolist(),
                       "vzdalenost_kamer_mm": round(float(np.linalg.norm(t)), 1),
                       "uhel_mezi_kamerami_st": round(C.rot_angle(R), 2), "poloh_desky": len(keep)}
    total = float(np.sqrt(np.mean(np.square(rms))))
    checks = {"reprojekce_px": round(total, 3),
              "reprojekce_poloh_px": {str(p[0]): round(v, 3) for p, v in zip(keep, rms)}}
    place = np.mean([b["t"] for _, _, b in keep], axis=0)  # stred poloh desky v B
    Rf, tf, _, scale = joint_fit([p[1:] for p in keep], obj, geo, free_scale=True)
    checks["meritko_desky"] = round(scale, 4)
    checks["zmena_pri_volnem_meritku_mm"] = round(float(np.linalg.norm((Rf - R) @ place + tf - t)), 2)
    if len(keep) >= 2 * 3:
        (R1, t1, _, _), (R2, t2, _, _) = (joint_fit([p[1:] for p in keep[k::2]], obj, geo) for k in (0, 1))
        checks["pulky_mm"] = round(float(np.linalg.norm((R1 - R2) @ place + t1 - t2)), 2)
        checks["pulky_st"] = round(C.rot_angle(R1.T @ R2), 3)
    out["kontroly"] = checks
    out["v_poradku"] = all(checks.get(k, np.inf) <= lim for k, lim in LIMITS.items())
    return out


def calibrate_folder(folder, square_mm=None):
    """Kalibrace z ulozene slozky p2_kalibrace.py; zapise results/calib_pair.json a vrati slovnik."""
    folder = Path(folder)
    meta = load_meta(folder)
    spec = dict(meta["deska"])
    if square_mm:
        spec["square_mm"] = square_mm
    serials = list(meta["cameras"])
    geo = [camera_geometry(meta["cameras"][s]) for s in serials]
    poses, missing = [], []
    for frame in meta["frames"]:
        if frame.get("step") != "deska":
            continue
        obs = []
        for s, (K, base) in zip(serials, geo):
            left, right = (cv2.imread(str(folder / f"{s}_{n}_{frame['index']:03d}.png"), cv2.IMREAD_GRAYSCALE)
                           for n in ("ir1", "ir2"))
            obs.append(observe(left, right, K, base, spec))
        if None in obs:
            missing.append(frame["index"])
        else:
            poses.append((frame["index"], *obs))
    out = {"slozka": folder.name, "kamery": dict(zip("AB", serials)), "deska_nenalezena": missing,
           **solve(poses, geo, spec)}
    dst = folder / "results" / "calib_pair.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def print_report(out):
    if "chyba" in out:
        print("KALIBRACE SE NEPOVEDLA:", out["chyba"])
        return
    r, k = out["vysledek"], out["kontroly"]
    print(f"Poloh desky: {r['poloh_desky']} pouzito, {len(out['vyrazeno'])} vyrazeno, "
          f"{len(out['deska_nenalezena'])} bez desky")
    print(f"Kamera B vuci A: t = {r['t_B_do_A_mm']} mm, vzdalenost kamer {r['vzdalenost_kamer_mm']} mm "
          f"(zkontroluj metrem mezi stredy levych IR cocek), uhel {r['uhel_mezi_kamerami_st']} st")
    print(f"Reprojekce {k['reprojekce_px']} px (ma byt do {LIMITS['reprojekce_px']})")
    if "pulky_mm" in k:
        print(f"Liche vs. sude polohy: {k['pulky_mm']} mm, {k['pulky_st']} st "
              f"(ma byt do {LIMITS['pulky_mm']} mm, {LIMITS['pulky_st']} st)")
    else:
        print("Liche vs. sude polohy: malo poloh (potreba 6)")
    print(f"Meritko desky {k['meritko_desky']} (1 = sedi; jinak zmer tisk a zadej --square-mm)")
    print("KALIBRACE V PORADKU" if out["v_poradku"] else "POZOR: kalibrace neprosla kontrolou, zopakuj ji")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--square-mm", type=float, help="zmereny rozmer pole, vychozi: z meta.json")
    args = p.parse_args()
    out = calibrate_folder(args.folder, args.square_mm)
    print_report(out)
    print("Ulozeno:", args.folder / "results" / "calib_pair.json")
    return 0 if out.get("v_poradku") else 1


if __name__ == "__main__":
    sys.exit(main())
