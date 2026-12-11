"""EXPERIMENTALNI: blok na otocne stolicce s deskou ChArUco za nim. Vyhodnoti serii po uhlech (p4_otaceni.py)
a video (p5_video.py) bez oznacovani bloku a porovna je.

Serie:
  1. kalibrace A-B spolecne ze vsech poloh, kde desku vidi obe kamery (calib2cam.solve);
  2. beton v prvni slozce (0 st) se vyrizne ve 3D: pred rovinou desky, od horni plochy dolu; fit z vice startu;
  3. dalsi uhly startuji z polohy desky (deska je vuci bloku pevna). Fit z A, z B a spolecny (body B prevedene
     kalibraci do A, kazdy bod se paruje jen s plochou natocenou k jeho kamere).
Video: start z polohy serie nejblizsi zacatku, pak sledovani snimek po snimku (predchozi poloha + rychlost), bez
desky. K leve kamere A se bere snimek B nejblizsi casem. Natoceni desky ve videu = rovina tecek na desce.

Uhel = natoceni kolem svisle osy (normala podlahy) proti prvni slozce serie. Vse v souradnicich kamery A, mm a st.

Vystup: <prvni slozka serie>/results/calib_pair.json a otaceni.json, <video>/results/otaceni_video.json a
tecky.npz (3D body vsech snimku, aby se znovu nepocitaly).

Spusteni:
  python tools/experimental/otaceni_fit.py --serie captures/20261211_163245_otaceni_0 captures/..._otaceni_10 ...
      --video captures/20261211_170505_video_otaceni
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import calib_pair as C  # noqa: E402
import dots3d as D  # noqa: E402
import fit_stl as F  # noqa: E402
from calib2cam import camera_geometry, observe, solve  # noqa: E402
from capture_meta import load_meta  # noqa: E402

HEIGHT = 104        # vyska bloku v mm
Z0 = 800            # vahy (Z0/Z)^2 podle vzdalenosti od vlastni kamery
SAMPLES = 40000
BOARD_GAP = 6       # body blizko roviny desky se k betonu nepocitaji


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--serie", type=Path, nargs="+", required=True, help="slozky z p4, prvni = 0 st")
    p.add_argument("--video", type=Path, help="slozka z p5")
    p.add_argument("--workers", type=int, default=8, help="vychozi: %(default)s")
    return p.parse_args()


# ---------- body ----------

def dots(job):
    folder, serial, index, cam = job
    px, xyz = F.frame_points(Path(folder), serial, index, cam, 0, zmin=300)
    return xyz.astype(np.float32)


def all_dots(folder, meta, indices, pool):
    """{(role, index): body v souradnicich sve kamery}"""
    keys, jobs = [], []
    for role, s in zip("AB", meta["cameras"]):
        K, base = camera_geometry(meta["cameras"][s])
        for i in indices:
            keys.append((role, i))
            jobs.append((str(folder), s, i, (K[0, 0], K[0, 2], K[1, 2], base)))
    return dict(zip(keys, pool.map(dots, jobs, chunksize=4)))


class Cloud:
    """Body obou kamer v souradnicich A, se stredem vlastni kamery a vahou."""

    def __init__(self, a, b, R, t):
        self.xyz = np.r_[a, b @ R.T + t].astype(float)
        self.cam = np.r_[np.zeros(len(a), int), np.ones(len(b), int)]
        self.eye = np.array([np.zeros(3), t])[self.cam]
        self.w = (Z0 / np.r_[a[:, 2], b[:, 2]].astype(float)) ** 2

    def take(self, mask):
        out = object.__new__(Cloud)
        out.xyz, out.cam, out.eye, out.w = self.xyz[mask], self.cam[mask], self.eye[mask], self.w[mask]
        return out


# ---------- fit ----------

class Model:
    def __init__(self, path):
        tri = F.load_stl(path)
        v = tri.reshape(-1, 3)
        self.lo, self.hi = v.min(0), v.max(0)
        self.center = (self.lo + self.hi) / 2
        self.pts, self.nrm = F.sample_surface(tri, SAMPLES)
        self.levels = {n: (self.pts[:n].astype(np.float32), self.nrm[:n]) for n in (8000, SAMPLES)}
        self.sq = {n: (p ** 2).sum(1) for n, (p, _) in self.levels.items()}

    def nearest(self, q, n):
        p = self.levels[n][0]
        return (self.sq[n] - 2 * (q.astype(np.float32) @ p.T)).argmin(1)


def residuals(cl, model, R, t, n=SAMPLES):
    q = (cl.xyz - t) @ R
    j = model.nearest(q, n)
    p, nrm = model.levels[n]
    r = ((q - p[j]) * nrm[j]).sum(1)
    far = np.linalg.norm(q - p[j], axis=1)
    facing = ((nrm[j] @ R.T) * (cl.xyz - cl.eye)).sum(1) < 0
    return q, nrm[j], r, facing, far


def icp(cl, model, R, t, trims, iters=15, n=SAMPLES):
    for trim in trims:
        for _ in range(iters):
            q, nrm, r, facing, _ = residuals(cl, model, R, t, n)
            w = np.where((np.abs(r) < trim) & facing, cl.w, 0)
            if (w > 0).sum() < 20:
                return R, t
            a = np.hstack([np.cross(q, nrm), nrm]) * w[:, None]
            x = np.linalg.lstsq(a, -r * w, rcond=None)[0]
            R = R @ cv2.Rodrigues(x[:3].reshape(3, 1))[0].T
            t = t - R @ x[3:]
            if np.abs(x[:3]).max() < 1e-6 and np.abs(x[3:]).max() < 1e-3:
                break
    return R, t


def near_model(cl, model, R, t, reach, board=None):
    """Body do reach mm od plochy modelu natocene ke kamere; board = (R, t) desky, body u ni se vynechaji."""
    q = (cl.xyz - t) @ R
    box = ((q > model.lo - reach) & (q < model.hi + reach)).all(1)
    if board is not None:
        box &= (cl.xyz - board[1]) @ board[0][:, 2] < -BOARD_GAP
    c = cl.take(box)
    if not len(c.xyz):
        return c
    _, _, r, facing, far = residuals(c, model, R, t)
    return c.take((np.abs(r) < reach) & facing & (far < reach + 5))


def quality(cl, model, R, t):
    if len(cl.xyz) < 20:
        return {"bodu": int(len(cl.xyz))}
    _, _, r, facing, _ = residuals(cl, model, R, t)
    ok = (np.abs(r) < 5) & facing
    return {"bodu": int(len(r)), "do5mm_pct": round(100 * float(ok.mean()), 1),
            "rms_mm": round(float(np.sqrt(np.mean(r[ok] ** 2))), 2) if ok.any() else None}


def fit_near(cl, model, R, t, board=None, start=(40, 20, 10)):
    """Fit od priblizne polohy: hrube z bodu do start[0] mm, pak znovu vybrane body do 10 mm."""
    R, t = icp(near_model(cl, model, R, t, start[0], board), model, R, t, start, n=8000)
    for _ in range(2):
        pts = near_model(cl, model, R, t, 10, board)
        R, t = icp(pts, model, R, t, (10, 5))
    return R, t, quality(pts, model, R, t)


def first_fit(cl, model, board, up, off):
    """Beton vyriznuty podle desky a podlahy, starty podel delky po 50 mm."""
    Rb, tb = board
    h = cl.xyz @ up + off
    b = (cl.xyz - tb) @ Rb
    near = (b[:, 2] < -BOARD_GAP) & (b[:, 2] > -350) & (np.abs(b[:, 0] - 176) < 450)
    levels = np.arange(300, 700, 2)
    top = levels[np.argmax([(np.abs(h[near] - v) < 8).sum() for v in levels])]
    c = cl.take(near & (h > top - HEIGHT + 12) & (h < top + 15))
    y = Rb[:, 0] - up * (Rb[:, 0] @ up)
    y /= np.linalg.norm(y)
    R0 = np.column_stack([np.cross(y, up), y, up])
    mid = c.xyz.mean(0)
    mid = mid + up * (top - HEIGHT / 2 - (mid @ up + off))
    best = None
    for sh in range(-150, 151, 50):
        R, t = icp(c, model, R0, mid + y * sh - R0 @ model.center, (80, 40, 20, 10), n=8000)
        q = quality(c, model, R, t)
        if best is None or q["do5mm_pct"] > best[0]:
            best = (q["do5mm_pct"], R, t, sh)
    print(f"0 st: horni plocha {top} mm nad podlahou, {len(c.xyz)} bodu na betonu, nejlepsi start {best[3]:+d} mm")
    return fit_near(cl, model, best[1], best[2], board)


# ---------- uhly ----------

def yaw(R, R0, up):
    """Natoceni R proti R0 kolem svisle osy, st."""
    r = cv2.Rodrigues(R @ R0.T)[0].ravel()
    return float(np.degrees(r @ up))


def plane_yaw(cl, board, up, ref_normal, cam):
    """Uhel desky z roviny tecek na ni (jedna kamera): (uhel proti ref_normal, bodu) nebo None."""
    Rb, tb = board
    b = (cl.xyz - tb) @ Rb
    m = (cl.cam == cam) & (np.abs(b[:, 2]) < 25) & (b[:, 0] > -40) & (b[:, 0] < 390) & (b[:, 1] > -60) & (b[:, 1] < 250)
    P, eye = cl.xyz[m], cl.eye[m]
    if len(P) < 60:
        return None
    for lim in (25, 12, 6, 6):
        c = P.mean(0)
        n = np.linalg.svd(P - c, full_matrices=False)[2][2]
        r = (P - c) @ n
        if (np.abs(r) < lim).sum() < 60:
            return None
        P, eye = P[np.abs(r) < lim], eye[np.abs(r) < lim]
    n = n if n @ Rb[:, 2] > 0 else -n
    view = P.mean(0) - eye[0]
    if n @ view / np.linalg.norm(view) < 0.35:  # deska skoro z boku
        return None
    a, b_ = (v - up * (v @ up) for v in (ref_normal, n))
    return float(np.degrees(np.arctan2(np.cross(a, b_) @ up, a @ b_))), len(P)


def relative(pose, base):
    """Poloha pose v souradnicich base: (R, t)."""
    return base[0].T @ pose[0], base[0].T @ (pose[1] - base[1])


def compose(base, rel):
    return base[0] @ rel[0], base[0] @ rel[1] + base[1]


def gap(p, q, model):
    """Rozdil dvou poloh bloku: (stred mm, natoceni st)."""
    return (round(float(np.linalg.norm(p[0] @ model.center + p[1] - q[0] @ model.center - q[1])), 2),
            round(C.rot_angle(p[0].T @ q[0]), 2))


# ---------- serie ----------

def calibrate(folders, metas):
    """Kalibrace ze vsech slozek a polohy desky v obou kamerach [{role: (R, t) nebo None}]."""
    serials = list(metas[0]["cameras"])
    geo = [camera_geometry(metas[0]["cameras"][s]) for s in serials]
    boards, poses = [], []
    for k, (f, m) in enumerate(zip(folders, metas)):
        i = next(x["index"] for x in m["frames"] if x["step"] == "deska")
        obs = [observe(*(cv2.imread(str(f / f"{s}_{n}_{i:03d}.png"), cv2.IMREAD_GRAYSCALE) for n in ("ir1", "ir2")),
                       *g, m["deska"]) for s, g in zip(serials, geo)]
        boards.append(obs)
        if None not in obs:
            poses.append((k, *obs))
    out = {"slozka": folders[0].name, "kamery": dict(zip("AB", serials)), "slozky": [f.name for f in folders],
           **solve(poses, geo, metas[0]["deska"])}
    # vynechat jednu polohu: o kolik se zmeni misto desky (kalibrace jen z par poloh)
    R, t = np.array(out["vysledek"]["R_B_do_A"]), np.array(out["vysledek"]["t_B_do_A_mm"])
    loo = []
    for k in range(len(poses)):
        o = solve(poses[:k] + poses[k + 1:], geo, metas[0]["deska"])["vysledek"]
        R1, t1 = np.array(o["R_B_do_A"]), np.array(o["t_B_do_A_mm"])
        loo.append((round(float(np.linalg.norm((R1 - R) @ poses[k][2]["t"] + t1 - t)), 2), round(C.rot_angle(R.T @ R1), 3)))
    out["vynechana_poloha_mm_st"] = loo
    return out, R, t, boards


def run_series(folders, metas, model, pool):
    calib, Rc, tc, boards = calibrate(folders, metas)
    dst = folders[0] / "results"
    dst.mkdir(exist_ok=True)
    (dst / "calib_pair.json").write_text(json.dumps(calib, indent=2, ensure_ascii=False), encoding="utf-8")
    v, k = calib["vysledek"], calib["kontroly"]
    print(f"Kalibrace z {v['poloh_desky']} poloh: vzdalenost kamer {v['vzdalenost_kamer_mm']} mm, uhel "
          f"{v['uhel_mezi_kamerami_st']} st, reprojekce {k['reprojekce_px']} px, meritko desky {k['meritko_desky']}, "
          f"vynechani jedne polohy (mm, st) {calib['vynechana_poloha_mm_st']}")
    rel = up = R0 = normal0 = None
    rows = []
    for f, m, obs in zip(folders, metas, boards):
        in_a = [None if o is None else ((o["R"], o["t"]) if r == "A" else (Rc @ o["R"], Rc @ o["t"] + tc))
                for r, o in zip("AB", obs)]
        board = in_a[0] if in_a[1] is None else in_a[1] if in_a[0] is None else (
            C.mean_rotation([in_a[0][0], in_a[1][0]]), (in_a[0][1] + in_a[1][1]) / 2)
        ab = [x["index"] for x in m["frames"] if x["step"] == "serie" and x["emitters"] == "AB"]
        d = all_dots(f, m, ab, pool)
        clouds = [Cloud(d["A", i], d["B", i], Rc, tc) for i in ab]
        if up is None:
            floors = [D.ransac_plane(d[r, ab[0]].astype(float), 8)[:2] for r in "AB"]
            ups = [n if o > 0 else -n for n, o in floors]
            off = abs(floors[0][1])
            up = ups[0]
            print(f"Podlaha: kamera A {off:.0f} mm, B {abs(floors[1][1]):.0f} mm nad ni; smer svisle z A a z B se lisi "
                  f"o {np.degrees(np.arccos(min(1, ups[0] @ (Rc @ ups[1])))):.2f} st")
            R, t, _ = first_fit(clouds[0], model, board, up, off)
            rel, R0, normal0, board0 = relative((R, t), board), R, board[0][:, 2], board[0]
        start = compose(board, rel)
        fits = {w: [] for w in ("AB", "A", "B")}
        for cl in clouds:
            for w, c in (("AB", cl), ("A", cl.take(cl.cam == 0)), ("B", cl.take(cl.cam == 1))):
                fits[w].append(fit_near(c, model, *start, board))
        row = {"slozka": f.name, "zadany_uhel": m["uhel_st"], "deska_vidi": "".join(r for r, o in zip("AB", obs) if o),
               "uhel_deska": round(yaw(board[0], board0, up), 2)}
        mean = {w: (C.mean_rotation([x[0] for x in v_]), np.mean([x[1] for x in v_], axis=0)) for w, v_ in fits.items()}
        for w, v_ in fits.items():
            row[w] = {"uhel": round(yaw(mean[w][0], R0, up), 2), "bodu": round(np.mean([x[2]["bodu"] for x in v_])),
                      "do5mm_pct": round(float(np.mean([x[2].get("do5mm_pct", 0) for x in v_])), 1),
                      "rms_mm": round(float(np.mean([x[2].get("rms_mm") or np.nan for x in v_])), 2),
                      "opak_mm": round(float(np.sqrt(np.mean([gap(x, mean[w], model)[0] ** 2 for x in v_]))), 2),
                      "opak_st": round(float(np.sqrt(np.mean([gap(x, mean[w], model)[1] ** 2 for x in v_]))), 2)}
        row["rozdil_A_B_mm_st"] = gap(mean["A"], mean["B"], model)
        row["rozdil_od_desky_mm_st"] = gap(mean["AB"], start, model)
        row["rovina_desky"] = {r: p and [round(p[0], 2), p[1]] for k_, r in enumerate("AB")
                               for p in [plane_yaw(clouds[0], board, up, normal0, k_)]}
        row["R"], row["t"] = mean["AB"][0].tolist(), mean["AB"][1].tolist()
        rows.append(row)
        j = row["AB"]
        print(f"{m['uhel_st']:+4.0f}: deska {row['uhel_deska']:+7.2f} ({row['deska_vidi']:2s})  fit AB {j['uhel']:+7.2f}  A "
              f"{row['A']['uhel']:+7.2f}  B {row['B']['uhel']:+7.2f} | bodu {j['bodu']:3d} do5 {j['do5mm_pct']:.0f} % RMS "
              f"{j['rms_mm']:.2f} opak {j['opak_mm']:.2f} mm {j['opak_st']:.2f} st | A-B {row['rozdil_A_B_mm_st']} "
              f"| AB-deska {row['rozdil_od_desky_mm_st']} | rovina {row['rovina_desky']}", flush=True)
    out = {"kalibrace": calib["vysledek"], "svisle_v_A": up.tolist(), "podlaha_mm": float(off),
           "R0": R0.tolist(), "normala_desky_0": normal0.tolist(),
           "blok_v_desce": {"R": rel[0].tolist(), "t": rel[1].tolist()}, "uhly": rows}
    (dst / "otaceni.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Ulozeno: {dst / 'otaceni.json'}")
    return out


# ---------- video ----------

def run_video(folder, series, model, pool):
    meta = load_meta(folder)
    frames = [f for f in meta["frames"] if f["step"] == "video"]
    sa, sb = meta["cameras"]
    index = [f["index"] for f in frames]
    cache = folder / "results" / "tecky.npz"
    cache.parent.mkdir(exist_ok=True)
    if cache.exists():
        z = np.load(cache)
        d = {(k[0], int(k[1:])): z[k] for k in z.files}
    else:
        t0 = time.time()
        d = all_dots(folder, meta, index, pool)
        np.savez(cache, **{f"{r}{i}": v for (r, i), v in d.items()})
        print(f"3D body {len(index)} snimku: {time.time() - t0:.0f} s")
    ta = np.array([f["cameras"][sa]["ir1"]["timestamp_ms"] for f in frames])
    tb = np.array([f["cameras"][sb]["ir1"]["timestamp_ms"] for f in frames])
    Rc, tc = np.array(series["kalibrace"]["R_B_do_A"]), np.array(series["kalibrace"]["t_B_do_A_mm"])
    up, R0, normal0 = (np.array(series[k]) for k in ("svisle_v_A", "R0", "normala_desky_0"))
    rel = tuple(np.array(series["blok_v_desce"][k]) for k in "Rt")
    inv = (rel[0].T, -rel[0].T @ rel[1])  # deska v bloku
    def cloud(k):
        j = int(np.abs(tb - ta[k]).argmin())
        return Cloud(d["A", index[k]], d["B", index[j]], Rc, tc), float(tb[j] - ta[k])

    # start: poloha ze serie, ktera na prvni snimek sedi nejlip
    cl, _ = cloud(0)
    best = None
    for row in series["uhly"]:
        R, t, q = fit_near(cl, model, np.array(row["R"]), np.array(row["t"]))
        score = q.get("do5mm_pct", 0) * q["bodu"]
        if best is None or score > best[0]:
            best = (score, R, t, row["zadany_uhel"])
    R, t = best[1:3]
    print(f"Video startuje u polohy {best[3]:+.0f} st")
    rows, prev = [], None
    t0 = time.time()
    for k in range(len(frames)):
        cl, dt = cloud(k)
        guess = (R, t)
        if prev is not None:  # konstantni rychlost
            step = R @ prev[0].T
            guess = (step @ R, step @ (t - prev[1]) + t)
        prev = (R, t)
        board = compose(guess, inv)
        pts = near_model(cl, model, *guess, 15, board)
        Rn, tn = icp(pts, model, *guess, (15, 5), iters=8)
        pts = near_model(cl, model, Rn, tn, 10, board)
        Rn, tn = icp(pts, model, Rn, tn, (5,), iters=8)
        q = quality(pts, model, Rn, tn)
        R, t = Rn, tn
        board = compose((R, t), inv)
        row = {"cas_s": round((ta[k] - ta[0]) / 1000, 4), "posun_B_ms": round(dt, 1), "uhel": yaw(R, R0, up), **q,
               "R": R.tolist(), "t": t.tolist()}
        for n, r in enumerate("AB"):
            one = pts.take(pts.cam == n)
            if len(one.xyz) >= 40:
                Ro, to = icp(one, model, R, t, (10, 5), iters=8)
                row["uhel_" + r] = yaw(Ro, R0, up)
                row["pos_" + r] = (Ro @ model.center + to).tolist()
            p = plane_yaw(cl, board, up, normal0, n)
            if p:
                row["deska_" + r] = p[0]
        rows.append(row)
        if k % 100 == 0:
            print(f"snimek {k:4d}  {row['cas_s']:5.1f} s  uhel {row['uhel']:+7.2f}  bodu {q['bodu']:3d}  do5 "
                  f"{q.get('do5mm_pct', 0):.0f} %  RMS {q.get('rms_mm')}  deska A {row.get('deska_A', np.nan):+.2f} "
                  f"B {row.get('deska_B', np.nan):+.2f}", flush=True)
    print(f"Sledovani {len(rows)} snimku: {time.time() - t0:.0f} s")
    dst = folder / "results" / "otaceni_video.json"
    dst.write_text(json.dumps({"serie": series["uhly"][0]["slozka"], "snimky": rows}), encoding="utf-8")
    print(f"Ulozeno: {dst}")


def main():
    args = parse_args()
    model = Model(F.ROOT / "test_object" / "mesh_v2026_osy.stl")
    with ProcessPoolExecutor(args.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        series = run_series(args.serie, [load_meta(f) for f in args.serie], model, pool)
        if args.video:
            run_video(args.video, series, model, pool)
    return 0


if __name__ == "__main__":
    sys.exit(main())
