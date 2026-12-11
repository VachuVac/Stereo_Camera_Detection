"""EXPERIMENTALNI: vzajemna poloha dvou D457 z desky ChArUco snimane kazdou kamerou zvlast (deska se mezi
snimky nehybe).

Znacky ChArUco jsou na ~1 m prilis male na precteni, proto se hledaji jen rohy sachovnice (10 x 7 vnitrnich):
1. cerna pole = samostatne ctyruhelniky po adaptivnim prahu (znacky lezi v bilych polich a s cernymi poli
   nesplyvaji); vnitrni roh = misto, kde se dotykaji rohy dvou cernych poli; mrizka se seradi homografii;
2. zpresneni: kazda cara mrizky se prolozi primkou hranami poli (obraz je rektifikovany a deska rovna, cary
   jsou primky; vliv znacek se podel cary strida na obe strany a rusi), rohy = pruseciky primek.
   Puvodni cornerSubPix (--corners subpix) tahnou znacky ~2 px od rohu (reprojekce 0,4-0,7 px proti 0,15 px).
Poradi rohu se sjednoti: deska 11 x 8 ma cerne pole jen v hornich rozich tisku, osa z desky mira od kamery.

Poloha desky v kazde kamere: PnP z leveho IR jako start, pak spolecny fit na levy i pravy IR se znamou
zakladnou (tovarni kalibrace, obrazy Y8 rektifikovane). Z poloh desky v A a v B poloha kamery B v A.
Kontroly: reprojekce, rozdil y stejneho rohu v L a P (ma byt ~0), rovinnost desky ze sterea, meritko desky
z fitu s volnym meritkem (1 = deska ma zadany rozmer), shoda polohy B mezi polohami desky.
Vic poloh desky (stejna poloha kamer) se prumeruje.

Vystup: --out (vychozi <prvni slozka A>/results/calib_pair.json) a vypis. Translace v mm, uhly ve stupnich.

Spusteni:
  python tools/experimental/calib_pair.py --pose captures/..._p2_A,captures/..._p2_B --pose captures/..._p3_A,captures/..._p3_B
  python tools/experimental/calib_pair.py --pose ... --corners subpix   (puvodni zpresneni pro srovnani)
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

SHAPE = (CHARUCO["squares"][0] - 1, CHARUCO["squares"][1] - 1)  # vnitrnich rohu (NX, NY) desky A3


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pose", action="append", required=True, help="slozka kamery A,slozka kamery B (stejna poloha desky)")
    p.add_argument("--square-mm", type=float, default=CHARUCO["square_mm"], help="vychozi: %(default)s")
    p.add_argument("--index", type=int, default=0, help="index snimku ve slozce, vychozi: %(default)s")
    p.add_argument("--corners", choices=("lines", "subpix"), default="lines", help="zpresneni rohu, vychozi: %(default)s")
    p.add_argument("--mono", action="store_true", help="poloha desky jen z leveho IR (PnP), bez praveho")
    p.add_argument("--out", help="vystupni json")
    return p.parse_args()


def board_points(sq, shape=SHAPE):
    NX, NY = shape
    return np.array([[(i + 1) * sq, (j + 1) * sq, 0] for j in range(NY) for i in range(NX)], np.float64)


# okno adaptivniho prahu musi byt vetsi nez pole, jinak je stred cerneho pole dira; velka okna = deska blizko
THRESHOLDS = ((15, 10), (15, 15), (21, 15), (31, 15), (61, 15), (101, 15), (161, 15))


def black_squares(img, win, c):
    """Cerna pole desky jako ctyruhelniky (rohy v px). Znacky ChArUco lezi v bilych polich a s cernymi
    poli nesplyvaji (bily okraj), takze cerna pole jsou samostatne konvexni utvary podobne velikosti."""
    th = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, win, c)
    n, lab, st, _ = cv2.connectedComponentsWithStats(th, connectivity=4)
    cand = []
    w, h, a = st[:, 2], st[:, 3], st[:, 4]
    size_ok = (a >= 40) & (a <= 20000) & (w <= 200) & (h <= 200) & (a > 0.3 * w * h)
    for i in np.flatnonzero(size_ok[1:]) + 1:
        x, y, w, h, a = st[i]
        m = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = cv2.convexHull(max(cs, key=cv2.contourArea))
        ha = cv2.contourArea(hull)
        if ha <= 0 or a / ha < 0.85:
            continue
        q = cv2.approxPolyDP(hull, 0.08 * cv2.arcLength(hull, True), True)
        if len(q) == 4:
            cand.append((a, (q.reshape(-1, 2) + [x, y]).astype(np.float64)))
    if len(cand) < 10:
        return [], 0.0
    med = np.median([a for a, _ in cand])
    return [q for a, q in cand if 0.5 * med < a < 2.0 * med], float(np.sqrt(med))


def largest_cluster(pts, reach):
    """Nejvetsi skupina bodu, kde ma kazdy souseda do reach; zahodi nahodne dvojice ctyruhelniku jinde ve scene."""
    near = np.linalg.norm(pts[:, None] - pts[None], axis=2) < reach
    free, best = np.ones(len(pts), bool), np.zeros(len(pts), bool)
    while free.any():
        group = np.zeros(len(pts), bool)
        group[np.argmax(free)] = True
        while True:
            grown = near[group].any(0)
            if grown.sum() == group.sum():
                break
            group = grown
        free &= ~group
        if group.sum() > best.sum():
            best = group
    return pts[best]


def grid_from_squares(img, win, c, shape=SHAPE, min_part=1.0):
    """Vnitrni rohy = mista, kde se dotykaji rohy dvou cernych poli (uhloprickou). Serazeni do mrizky
    NY x NX homografii z obrysu (konvexni obal rohu je ctyruhelnik). S min_part < 1 staci tato cast rohu
    a chybejici se dopocitaji z homografie (pak je musi zpresnit refine_lines)."""
    NX, NY = shape
    need = int(np.ceil(min_part * NX * NY))
    sqs, side = black_squares(img, win, c)
    if len(sqs) < 10:
        return None
    P = np.concatenate(sqs)
    owner = np.repeat(np.arange(len(sqs)), 4)
    D = np.linalg.norm(P[:, None] - P[None], axis=2)
    D[owner[:, None] == owner[None]] = np.inf
    pts = []
    for i in range(len(P)):
        j = int(np.argmin(D[i]))
        # nejblizsi cizi roh, ktery k paru nepatri, je >= 1 strana pole
        if i < j and D[i, j] < 0.6 * side and int(np.argmin(D[j])) == i:
            pts.append((P[i] + P[j]) / 2)
    pts = np.array(pts, np.float32)
    if len(pts) >= need:
        pts = largest_cluster(pts, 2.0 * side)
    if len(pts) < need:
        return None
    hull = cv2.convexHull(pts)
    q = cv2.approxPolyDP(hull, 0.05 * cv2.arcLength(hull, True), True).reshape(-1, 2)
    if len(q) != 4:
        return None
    for nx, ny in ((NX, NY), (NY, NX)):
        dst = np.array([[0, 0], [nx - 1, 0], [nx - 1, ny - 1], [0, ny - 1]], np.float32)
        H = cv2.getPerspectiveTransform(q.astype(np.float32), dst)
        uv = cv2.perspectiveTransform(pts[None], H)[0]
        r = np.round(uv)
        ok = (np.abs(uv - r).max(1) < 0.25) & (r[:, 0] >= 0) & (r[:, 0] < nx) & (r[:, 1] >= 0) & (r[:, 1] < ny)
        g = np.full((ny, nx, 2), np.nan)
        if min_part < 1:
            for _ in range(5):  # bez rohoveho bodu je obrys krivy, prirazeni se zpresni z nalezenych bodu
                if ok.sum() < 0.4 * NX * NY:
                    break
                H, _ = cv2.findHomography(pts[ok].astype(np.float64), r[ok], cv2.RANSAC, 0.1)
                if H is None:
                    ok[:] = False
                    break
                uv = cv2.perspectiveTransform(pts[None].astype(np.float64), H)[0]
                r = np.round(uv)
                ok = (np.abs(uv - r).max(1) < 0.25) & (r >= 0).all(1) & (r[:, 0] < nx) & (r[:, 1] < ny)
            # v kazde krajni rade musi byt aspon 2 nalezene rohy, jinak by mrizka mohla byt o pole posunuta
            edges = [(r[ok, k] == v).sum() for k, v in ((0, 0), (0, nx - 1), (1, 0), (1, ny - 1))]
            if len(np.unique(r[ok], axis=0)) < need or min(edges) < 2:
                continue
            H, _ = cv2.findHomography(r[ok], pts[ok].astype(np.float64), cv2.RANSAC, 1.0)
            cells = np.array([[[u, v] for u in range(nx)] for v in range(ny)], np.float64)
            g = cv2.perspectiveTransform(cells, H)
            if np.median(np.linalg.norm(g[r[ok, 1].astype(int), r[ok, 0].astype(int)] - pts[ok], axis=1)) > 0.05 * side:
                continue
            return g if nx == NX else g.transpose(1, 0, 2)
        for p, (u, v) in zip(pts[ok], r[ok].astype(int)):
            g[v, u] = p
        if not np.isnan(g).any():
            return g if nx == NX else g.transpose(1, 0, 2)
    return None


def refine_lines(img, grid, half=3.0):
    """Rohy jako pruseciky primek mrizky. Na kazde care (vnitrni vodorovne a svisle, v jednotkach poli) se ve
    stredni polovine kazdeho useku mezi rohy hleda hrana jako teziste |gradientu| napric carou v +-half px;
    body se prolozi primkou (robustne, 3 kola)."""
    NY, NX = grid.shape[:2]
    obj = np.array([[i + 1, j + 1] for j in range(NY) for i in range(NX)], np.float64)
    H, _ = cv2.findHomography(obj, grid.reshape(-1, 2).astype(np.float64))
    f = img.astype(np.float32)
    gx = cv2.Sobel(f, cv2.CV_32F, 1, 0, ksize=3) / 8
    gy = cv2.Sobel(f, cv2.CV_32F, 0, 1, ksize=3) / 8
    offs = np.arange(-half, half + 1e-9, 0.25)

    def to_img(b):
        return cv2.perspectiveTransform(b.reshape(-1, 1, 2), H).reshape(-1, 2)

    lines = {}
    for kind, count, length in (("h", NY, NX + 2), ("v", NX, NY + 2)):
        for k in range(1, count + 1):
            pts = []
            for s in range(length - 1):  # usek s..s+1 v polich, 0 a length-1 = vnejsi okraj desky
                ts = np.arange(s + 0.25, s + 0.75, 0.02)
                b = np.c_[ts, np.full_like(ts, k)] if kind == "h" else np.c_[np.full_like(ts, k), ts]
                p = to_img(b)
                n = to_img(b + ([0, 0.01] if kind == "h" else [0.01, 0])) - p
                n /= np.linalg.norm(n, axis=1, keepdims=True)
                X = (p[:, None, 0] + offs * n[:, None, 0]).astype(np.float32)
                Y = (p[:, None, 1] + offs * n[:, None, 1]).astype(np.float32)
                w = np.abs(cv2.remap(gx, X, Y, cv2.INTER_LINEAR) * n[:, None, 0]
                           + cv2.remap(gy, X, Y, cv2.INTER_LINEAR) * n[:, None, 1])
                w = np.maximum(w - 0.3 * w.max(1, keepdims=True), 0)
                ok = w.sum(1) > 1e-3
                o = (w * offs).sum(1) / np.maximum(w.sum(1), 1e-9)
                pts.append((p + o[:, None] * n)[ok])
            P = np.concatenate(pts)
            for _ in range(3):
                c = P.mean(0)
                nn = np.linalg.svd(P - c)[2][1]
                r = (P - c) @ nn
                P = P[np.abs(r) < max(3 * 1.4826 * np.median(np.abs(r)), 0.3)]
            c = P.mean(0)
            lines[(kind, k)] = (c, np.linalg.svd(P - c)[2][1])
    out = np.zeros((NY, NX, 2))
    for j in range(NY):
        for i in range(NX):
            (c1, n1), (c2, n2) = lines[("h", j + 1)], lines[("v", i + 1)]
            out[j, i] = np.linalg.solve(np.array([n1, n2]), [n1 @ c1, n2 @ c2])
    return out


def find_corners(img, method="lines", shape=SHAPE):
    """Rohy sachovnice NY x NX (px) nebo None."""
    for win, c, part in [(*th, 1.0) for th in THRESHOLDS] + [(*th, 0.85) for th in THRESHOLDS]:
        g = grid_from_squares(img, win, c, shape, part)
        if g is not None:
            break
    else:
        return None
    if method == "lines":
        return refine_lines(img, g)
    g = cv2.cornerSubPix(img, g.reshape(-1, 1, 2).astype(np.float32), (4, 4), (-1, -1),
                         (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.01))
    return g.reshape(shape[1], shape[0], 2).astype(np.float64)


def orderings(grid):
    yield grid
    yield grid[::-1, ::-1]
    yield grid[::-1, :]
    yield grid[:, ::-1]


def board_pose(img, grid, K, sq):
    """Poloha desky (R, t) z jednoho obrazu s jednoznacnym poradim rohu: (tmavost, reprojekce, R, t, rohy)."""
    obj = board_points(sq, (grid.shape[1], grid.shape[0]))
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


def match_right(gl, gr):
    """Rohy praveho obrazu ve stejnem poradi jako levy: stejne y, kladna disparita (rektifikovane obrazy)."""
    l = gl.reshape(-1, 2)

    def mismatch(g):
        r = g.reshape(-1, 2)
        return np.abs(r[:, 1] - l[:, 1]).mean() + 100 * np.sum(l[:, 0] - r[:, 0] <= 0)

    return min(orderings(gr), key=mismatch)


def project(X, K):
    return np.c_[K[0, 0] * X[:, 0] / X[:, 2] + K[0, 2], K[1, 1] * X[:, 1] / X[:, 2] + K[1, 2]]


def pose_stereo(obj, pl, pr, K, base, R, t, free_scale=False):
    """Poloha desky z leveho i praveho obrazu (Gauss-Newton). Pravy IR = levy posunuty o base v +x
    (bod v pravem = bod v levem - [base, 0, 0]). Vraci R, t, reprojekce RMS (px), meritko desky."""
    rv, _ = cv2.Rodrigues(R)
    x = np.r_[rv.ravel(), t, [1.0] if free_scale else []]

    def res(x):
        Rx, _ = cv2.Rodrigues(x[:3])
        X = (obj * (x[6] if free_scale else 1.0)) @ Rx.T + x[3:6]
        return np.r_[(project(X, K) - pl).ravel(), (project(X - [base, 0, 0], K) - pr).ravel()]

    steps = np.r_[[1e-6] * 3, [1e-4] * 3, [1e-7] if free_scale else []]
    for _ in range(30):
        r = res(x)
        J = np.stack([(res(x + np.eye(len(x))[k] * steps[k]) - r) / steps[k] for k in range(len(x))], 1)
        dx = np.linalg.lstsq(J, -r, rcond=None)[0]
        x = x + dx
        if np.abs(dx).max() < 1e-9:
            break
    Rx, _ = cv2.Rodrigues(x[:3])
    r = res(x).reshape(-1, 2)
    return Rx, x[3:6].copy(), float(np.sqrt(np.mean(np.sum(r ** 2, 1)))), float(x[6]) if free_scale else 1.0


def stereo_checks(pl, pr, K, base):
    """Kontroly ze sterea jedne kamery, nezavisle na rozmeru desky: rozdil y v L a P, rovinnost rohu."""
    dy = pr[:, 1] - pl[:, 1]
    d = pl[:, 0] - pr[:, 0]
    Z = K[0, 0] * base / d
    P = np.c_[(pl[:, 0] - K[0, 2]) * Z / K[0, 0], (pl[:, 1] - K[1, 2]) * Z / K[1, 1], Z]
    c = P.mean(0)
    flat = (P - c) @ np.linalg.svd(P - c)[2][2]
    return {"dy_LP_px": [round(float(dy.mean()), 3), round(float(dy.std()), 3)],
            "disparita_px": [round(float(d.min()), 1), round(float(d.max()), 1)],
            "rovinnost_sd_mm": round(float(flat.std()), 2)}


def load(folder, index):
    meta = load_meta(folder)
    serial, cam = camera(meta)
    k = cam["intrinsics"]["ir1"]
    K = np.array([[k["fx"], 0, k["ppx"]], [0, k["fy"], k["ppy"]], [0, 0, 1]])
    base = abs(cam["extrinsics_ir1_to_ir2"]["translation_m"][0]) * 1000  # SDK v m
    il = cv2.imread(str(Path(folder) / f"{serial}_ir1_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    ir = cv2.imread(str(Path(folder) / f"{serial}_ir2_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    return serial, K, base, il, ir


def rot_angle(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))))


def mean_rotation(Rs):
    U, _, Vt = np.linalg.svd(sum(Rs))
    R = U @ Vt
    if np.linalg.det(R) < 0:
        R = U @ np.diag([1, 1, -1]) @ Vt
    return R


def camera_board(folder, args):
    """Poloha desky v kamere (R, t v mm) a zaznam kontrol, nebo (None, zaznam)."""
    serial, K, base, il, ir = load(folder, args.index)
    rec = {"serial": serial}
    gl = find_corners(il, args.corners)
    gr = find_corners(ir, args.corners)
    if gl is None or gr is None:
        rec["chyba"] = "deska nenalezena (" + ("L" if gl is None else "") + ("P" if gr is None else "") + ")"
        return None, rec
    obj = board_points(args.square_mm)
    _, err, R, t, g = board_pose(il, gl, K, args.square_mm)
    pl, pr = g.reshape(-1, 2), match_right(g, gr).reshape(-1, 2)
    rec["reprojekce_L_px"] = round(err, 3)
    rec.update(stereo_checks(pl, pr, K, base))
    _, _, _, scale = pose_stereo(obj, pl, pr, K, base, R, t, free_scale=True)
    rec["meritko_desky_stereo"] = round(scale, 4)
    if not args.mono:
        R, t, err, _ = pose_stereo(obj, pl, pr, K, base, R, t)
        rec["reprojekce_LP_px"] = round(err, 3)
    rec["deska_vzdalenost_mm"] = round(float(np.linalg.norm(t)), 0)
    return (R, t), rec


def main():
    args = parse_args()
    poses, Ts = [], []
    for spec in args.pose:
        fa, fb = [Path(s) for s in spec.split(",")]
        rec = {"A": fa.name, "B": fb.name}
        ta_, rec["kamera_A"] = camera_board(fa, args)
        tb_, rec["kamera_B"] = camera_board(fb, args)
        if ta_ and tb_:
            (Ra, ta), (Rb, tb) = ta_, tb_
            R_ab = Ra @ Rb.T  # bod v B -> v A: X_A = R_ab X_B + t_ab
            t_ab = ta - R_ab @ tb
            Ts.append((R_ab, t_ab))
            rec["R_B_do_A"] = R_ab.round(6).tolist()
            rec["t_B_do_A_mm"] = t_ab.round(2).tolist()
            rec["vzdalenost_kamer_mm"] = round(float(np.linalg.norm(t_ab)), 1)
            rec["uhel_mezi_kamerami_st"] = round(rot_angle(R_ab), 2)
        poses.append(rec)
        print(json.dumps(rec, ensure_ascii=False))

    out = {"nastaveni": {"corners": args.corners, "mono": args.mono, "square_mm": args.square_mm}, "poses": poses}
    if Ts:
        R = mean_rotation([r for r, _ in Ts])
        t = np.mean([t for _, t in Ts], axis=0)
        out["vysledek"] = {"R_B_do_A": R.round(6).tolist(), "t_B_do_A_mm": t.round(2).tolist(),
                           "vzdalenost_kamer_mm": round(float(np.linalg.norm(t)), 1), "poloh_desky": len(Ts)}
    if len(Ts) > 1:
        out["shoda_poloh"] = {
            "odchylka_t_od_prumeru_mm": [round(float(np.linalg.norm(ti - t)), 2) for _, ti in Ts],
            "odchylka_R_od_prumeru_st": [round(rot_angle(R.T @ Ri), 3) for Ri, _ in Ts],
        }
        print("shoda mezi polohami desky:", out["shoda_poloh"])
    dst = Path(args.out) if args.out else Path(args.pose[0].split(",")[0]) / "results" / "calib_pair.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Ulozeno: {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
