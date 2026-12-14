"""3D body vzoru projektoru z jednoho IR paru (levy + pravy) jedne kamery.

Postup:
  1. tecky vzoru v obou snimcich: jas nad medianem okoli, lokalni maxima, subpixelovy stred,
  2. parovani po radcich (Y8 je rektifikovany, tecka je v obou snimcich na stejnem y),
     kandidati v rozsahu disparit, vyber podle NCC okoli, kontrola zleva-doprava i zprava-doleva,
  3. zpresneni disparity: NCC okoli tecky (--refine px) pro posuny -1,5..+1,5 px a parabola kolem maxima;
     stred jedne tecky je zatizen laserovou zrnitosti (speckle), okoli s vice teckami ji prumeruje,
  4. triangulace: Z = f * B / d, X = (x - cx) * Z / f, Y = (y - cy) * Z / f, v mm v souradnicich leveho IR,
  5. kontrola: RANSAC rovina na nejvetsi rovne plose ve scene, RMS odchylek bodu od roviny.
     Pro skutecnou kontrolu presnosti musi byt nejvetsi plochou znama rovna deska.

Kroky 1-4 dela tecky_z_paru() nad obrazy v pameti: jediny vypocet 3D tecek pro ulozene snimky
(tento skript, experimental/fit_stl.py, mezipamet results/tecky.npz) i pro zive kamery.

Zpracovava ulozena data ze serveru, kamera neni potreba.
Vystup do <slozka>/results/: dots3d_<index>.ply (body), dots3d_<index>.json (cisla), dots3d_<index>.png (nahled).

Spusteni:
  python tools/dots3d.py captures/20261201_140636_laser360 --index 15
  python tools/dots3d.py captures/20261201_140636_laser360 --index 15 --zmin 0.5 --zmax 2.5
"""
import argparse
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from capture_meta import camera, frame_settings, load_meta

PATCH = 11  # polovina okna pro NCC, okno 23 x 23 px: obsahuje i sousedni tecky, jejich usporadani je jednoznacne


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path, help="slozka mereni v captures/")
    p.add_argument("--index", type=int, default=0, help="index paru, vychozi: %(default)s")
    p.add_argument("--serial", help="kamera ve slozce se 2 kamerami, vychozi: prvni (A)")
    p.add_argument("--zmin", type=float, default=0.4, help="nejblizsi vzdalenost v m, vychozi: %(default)s")
    p.add_argument("--zmax", type=float, default=4.0, help="nejvzdalenejsi vzdalenost v m, vychozi: %(default)s")
    p.add_argument("--center", choices=("box5", "gauss"), default="gauss",
                   help="vypocet stredu tecky, vychozi: %(default)s (box5 = puvodni, skace o 0,3-0,6 px)")
    p.add_argument("--min-height", type=float, default=8, help="min. jas tecky nad okolim, vychozi: %(default)s")
    p.add_argument("--min-ncc", type=float, default=0.6, help="min. podobnost okoli L a P, vychozi: %(default)s")
    p.add_argument("--row-tol", type=float, default=1.0, help="max. rozdil y v px, vychozi: %(default)s")
    p.add_argument("--refine", type=int, default=41,
                   help="okno zpresneni disparity v px (liche), 0 = jen stredy tecek, vychozi: %(default)s")
    p.add_argument("--plane-tol", type=float, default=5.0, help="RANSAC prah roviny v mm, vychozi: %(default)s")
    return p.parse_args()


def detect_dots(image, min_height, center="gauss"):
    """Subpixelove stredy tecek (N x 2, x y) a jejich vyska nad okolim.
    center: "box5" = vazeny prumer v okne 5 x 5 kolem nejjasnejsiho pixelu (puvodni; kdyz je tecka mezi
    dvema pixely, okno skace o 1 px a stred o 0,3-0,6 px, LOG 2026-12-02), "gauss" = iterovany prumer
    s gaussovskou vahou (sigma 1,5 px) vystredenou na odhad stredu, bez skoku."""
    img = image.astype(np.float32)
    hp = img - cv2.medianBlur(image, 9).astype(np.float32)
    peaks = (hp == cv2.dilate(hp, np.ones((5, 5), np.uint8))) & (hp > min_height)
    peaks[:PATCH + 1, :] = peaks[-PATCH - 1:, :] = False
    peaks[:, :PATCH + 1] = peaks[:, -PATCH - 1:] = False
    ys, xs = np.nonzero(peaks)
    # stred jako vazeny prumer jasu nad okolim v okne 5 x 5
    w = np.clip(hp, 0, None)
    offsets = np.arange(-2, 3)
    sx, sy, sw = np.zeros(len(xs)), np.zeros(len(xs)), np.zeros(len(xs))
    for dy in offsets:
        for dx in offsets:
            v = w[ys + dy, xs + dx]
            sx += v * dx
            sy += v * dy
            sw += v
    pts = np.column_stack([xs + sx / sw, ys + sy / sw])
    if center == "gauss":
        pts = gauss_centers(w, pts)
    return pts, hp[ys, xs]


def gauss_centers(w, pts, sigma=1.5, half=3, iters=5):
    """Iterovany vazeny prumer: vaha = jas nad okolim x gauss(sigma) kolem aktualniho odhadu, okno 7 x 7."""
    c = pts.copy()
    off = np.arange(-half, half + 1)
    for _ in range(iters):
        bx, by = np.round(c[:, 0]).astype(int), np.round(c[:, 1]).astype(int)
        sx, sy, sw = np.zeros(len(c)), np.zeros(len(c)), np.zeros(len(c))
        for dy in off:
            for dx in off:
                x, y = bx + dx, by + dy
                g = np.exp(-((x - c[:, 0]) ** 2 + (y - c[:, 1]) ** 2) / (2 * sigma ** 2))
                v = w[np.clip(y, 0, w.shape[0] - 1), np.clip(x, 0, w.shape[1] - 1)] * g
                sx += v * x
                sy += v * y
                sw += v
        c = np.column_stack([sx / sw, sy / sw])
    return c


def patches(image, pts):
    """Normalizovana okna kolem bodu pro NCC (N x okno)."""
    img = image.astype(np.float32)
    size = 2 * PATCH + 1
    out = np.empty((len(pts), size * size), np.float32)
    for i, (x, y) in enumerate(pts):
        # subpixelovy vyrez, aby NCC nezhorsovalo zaokrouhleni na cele pixely
        p = cv2.getRectSubPix(img, (size, size), (float(x), float(y))).ravel()
        p -= p.mean()
        out[i] = p / (np.linalg.norm(p) + 1e-6)
    return out


def match(left, right, pl, pr, dmin, dmax, row_tol, min_ncc):
    """Indexy paru (iL, iR) a jejich NCC. Kazdy bod nejvyse v jednom paru."""
    def best(src, dst, sp, dp, sign):
        # sign = +1: hledame v pravem pro levy (xR = xL - d), -1 naopak
        dst_order = np.argsort(dst[:, 1])
        dst_y = dst[dst_order, 1]
        res = np.full(len(src), -1)
        score = np.full(len(src), -1.0)
        for i, (x, y) in enumerate(src):
            lo, hi = np.searchsorted(dst_y, [y - row_tol, y + row_tol])
            cand = dst_order[lo:hi]
            if not len(cand):
                continue
            d = sign * (x - dst[cand, 0])
            cand = cand[(d >= dmin) & (d <= dmax)]
            if not len(cand):
                continue
            ncc = dp[cand] @ sp[i]
            k = np.argmax(ncc)
            res[i], score[i] = cand[k], ncc[k]
        return res, score

    l2r, s_l2r = best(left, right, pl, pr, +1)
    r2l, _ = best(right, left, pr, pl, -1)

    il = np.nonzero(l2r >= 0)[0]
    ok = (r2l[l2r[il]] == il) & (s_l2r[il] >= min_ncc)
    il = il[ok]
    return il, l2r[il], s_l2r[il]


def refine_disparity(image_l, image_r, left, right, size, step=0.25, span=1.5):
    """Posun x praveho bodu, ve kterem je NCC okoli size x size px nejvyssi (parabola mezi kroky)."""
    a_img, b_img = image_l.astype(np.float32), image_r.astype(np.float32)
    offsets = np.arange(-span, span + 1e-9, step)
    shift = np.zeros(len(left))
    for i, ((xl, yl), (xr, _)) in enumerate(zip(left, right)):
        a = cv2.getRectSubPix(a_img, (size, size), (float(xl), float(yl))).ravel()
        a -= a.mean()
        scores = []
        for o in offsets:
            # pravy vyrez na radku leveho bodu: snimky jsou rektifikovane
            b = cv2.getRectSubPix(b_img, (size, size), (float(xr + o), float(yl))).ravel()
            b -= b.mean()
            scores.append(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))
        k = int(np.clip(np.argmax(scores), 1, len(offsets) - 2))
        y0, y1, y2 = scores[k - 1:k + 2]
        den = y0 - 2 * y1 + y2
        shift[i] = offsets[k] + (0.5 * (y0 - y2) / den * step if den < 0 else 0)
    return shift


def triangulate(left, right, fx, cx, cy, baseline_mm):
    d = left[:, 0] - right[:, 0]
    z = fx * baseline_mm / d
    x = (left[:, 0] - cx) * z / fx
    y = (left[:, 1] - cy) * z / fx
    return np.column_stack([x, y, z]), d


@dataclass
class TeckyParu:
    """3D tecky jednoho IR paru: sparovane tecky v levem IR a jejich 3D body (mm, souradnice leveho IR)."""
    px: np.ndarray          # N x 2, stredy tecek v levem IR (x y)
    xyz: np.ndarray         # N x 3, mm
    vyska: np.ndarray       # N, jas tecky v levem IR nad okolim
    ncc: np.ndarray         # N, podobnost okoli L a P
    dy: np.ndarray          # N, rozdil y stredu L - P v px (kontrola rektifikace)
    pocet_l: int            # detekovanych tecek v levem IR
    pocet_p: int            # detekovanych tecek v pravem IR
    cas_ms: dict            # detekce, parovani, zpresneni


def tecky_z_paru(levy, pravy, geo, refine=0, center="gauss", zmin_mm=300, zmax_mm=4000, min_height=8,
                 row_tol=1.0, min_ncc=0.6):
    """3D tecky vzoru z IR paru jedne kamery v pameti (uint8 obrazy L a P), geo = (K leveho IR, zakladna mm).
    Jediny vypocet tecek pro ulozene i zive snimky. Vychozi parametry = mezipamet results/tecky.npz
    (otaceni_fit.py, lokalizator): bez zpresneni disparity, Z 300-4000 mm."""
    K, base = geo
    fx, cx, cy = K[0, 0], K[0, 2], K[1, 2]
    t0 = time.perf_counter()
    left, h_l = detect_dots(levy, min_height, center)
    right, _ = detect_dots(pravy, min_height, center)
    t1 = time.perf_counter()
    il, ir, ncc = match(left, right, patches(levy, left), patches(pravy, right), fx * base / zmax_mm,
                        fx * base / zmin_mm, row_tol, min_ncc)
    t2 = time.perf_counter()
    matched_r = right[ir].copy()
    if refine:
        matched_r[:, 0] += refine_disparity(levy, pravy, left[il], matched_r, refine)
    t3 = time.perf_counter()
    xyz, _ = triangulate(left[il], matched_r, fx, cx, cy, base)
    return TeckyParu(px=left[il], xyz=xyz, vyska=h_l[il], ncc=ncc, dy=left[il, 1] - right[ir, 1],
                     pocet_l=len(left), pocet_p=len(right),
                     cas_ms={"detekce": 1000 * (t1 - t0), "parovani": 1000 * (t2 - t1),
                             "zpresneni": 1000 * (t3 - t2)})


def ransac_plane(xyz, threshold_mm, iterations=500, seed=0):
    """Rovina s nejvice body do threshold_mm; vrati normalu, d a masku inlieru (n . p + d = 0)."""
    rng = np.random.default_rng(seed)
    best_mask = None
    for _ in range(iterations):
        a, b, c = xyz[rng.choice(len(xyz), 3, replace=False)]
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-9:
            continue
        n /= np.linalg.norm(n)
        mask = np.abs(xyz @ n - n @ a) < threshold_mm
        if best_mask is None or mask.sum() > best_mask.sum():
            best_mask = mask
    # zpresneni nejmensimi ctverci na inlierech
    pts = xyz[best_mask]
    centroid = pts.mean(0)
    n = np.linalg.svd(pts - centroid)[2][2]
    d = -n @ centroid
    mask = np.abs(xyz @ n + d) < threshold_mm
    return n, d, mask


def write_ply(path, xyz, values):
    gray = np.clip(values, 0, 255).astype(np.uint8)
    with open(path, "w", encoding="ascii") as f:
        f.write(f"ply\nformat ascii 1.0\nelement vertex {len(xyz)}\n"
                "property float x\nproperty float y\nproperty float z\n"
                "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n")
        for (x, y, z), g in zip(xyz, gray):
            f.write(f"{x:.2f} {y:.2f} {z:.2f} {g} {g} {g}\n")


def main():
    args = parse_args()
    meta = load_meta(args.folder)
    serial, cam = camera(meta, args.serial)
    if any(cam["intrinsics"]["ir1"][key] != cam["intrinsics"]["ir2"][key] for key in ("fx", "ppx", "ppy")):
        print("Pozor: intrinsiky L a P se lisi, snimky asi nejsou rektifikovane.", file=sys.stderr)
    k = cam["intrinsics"]["ir1"]
    baseline_mm = abs(cam["extrinsics_ir1_to_ir2"]["translation_m"][0]) * 1000
    fx, cx, cy = k["fx"], k["ppx"], k["ppy"]
    K = np.array([[fx, 0, cx], [0, fx, cy], [0, 0, 1]])
    frame = meta["frames"][args.index]

    img_l = cv2.imread(str(args.folder / f"{serial}_ir1_{args.index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    img_r = cv2.imread(str(args.folder / f"{serial}_ir2_{args.index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    t = tecky_z_paru(img_l, img_r, (K, baseline_mm), refine=args.refine, center=args.center,
                     zmin_mm=args.zmin * 1000, zmax_mm=args.zmax * 1000, min_height=args.min_height,
                     row_tol=args.row_tol, min_ncc=args.min_ncc)
    xyz, ncc, dy = t.xyz, t.ncc, t.dy

    n, d, inliers = ransac_plane(xyz, threshold_mm=args.plane_tol)
    dist = xyz[inliers] @ n + d
    z_plane = np.median(xyz[inliers, 2])
    # ocekavany sum hloubky pro chybu disparity 0,1 px: dZ = Z^2 / (f B) * 0,1
    dz_01 = z_plane ** 2 / (fx * baseline_mm) * 0.1

    out = args.folder / "results"
    out.mkdir(exist_ok=True)
    stem = f"dots3d_{args.index:03d}"
    write_ply(out / f"{stem}.ply", xyz, t.vyska * 2)
    view = cv2.cvtColor(img_l, cv2.COLOR_GRAY2BGR)
    for (x, y), inl in zip(t.px, inliers):
        cv2.circle(view, (int(round(x)), int(round(y))), 2, (0, 200, 0) if inl else (0, 140, 255), -1)
    cv2.imwrite(str(out / f"{stem}.png"), view)

    report = {
        "source": {"folder": args.folder.name, "index": args.index, "serial": serial, "settings": frame_settings(frame, serial)},
        "params": {k_: v for k_, v in vars(args).items() if k_ not in ("folder",)},
        "calibration": {"fx": fx, "cx": cx, "cy": cy, "baseline_mm": baseline_mm},
        "dots": {"left": t.pocet_l, "right": t.pocet_p, "matched": len(t.xyz),
                 "ncc_median": round(float(np.median(ncc)), 3),
                 "row_diff_px": {"median_abs": round(float(np.median(np.abs(dy))), 3),
                                 "p95_abs": round(float(np.percentile(np.abs(dy), 95)), 3)}},
        "depth_mm": {"min": round(float(xyz[:, 2].min()), 1), "median": round(float(np.median(xyz[:, 2])), 1),
                     "max": round(float(xyz[:, 2].max()), 1)},
        "plane": {"points": int(inliers.sum()), "normal": [round(float(v), 4) for v in n],
                  "distance_mm": round(float(-d), 1), "z_median_mm": round(float(z_plane), 1),
                  "rms_mm": round(float(np.sqrt(np.mean(dist ** 2))), 3),
                  "p95_abs_mm": round(float(np.percentile(np.abs(dist), 95)), 3),
                  "expected_dz_for_0.1px_mm": round(float(dz_01), 3)},
        "time_ms": {"detect": round(t.cas_ms["detekce"], 1), "match": round(t.cas_ms["parovani"], 1),
                    "refine": round(t.cas_ms["zpresneni"], 1)},
    }
    (out / f"{stem}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    r = report
    print(f"Tecky: L {r['dots']['left']}, P {r['dots']['right']}, sparovano {r['dots']['matched']} "
          f"(NCC median {r['dots']['ncc_median']}, |dy| median {r['dots']['row_diff_px']['median_abs']} px)")
    print(f"Hloubka: {r['depth_mm']['min']} .. {r['depth_mm']['max']} mm, median {r['depth_mm']['median']} mm")
    p = r["plane"]
    print(f"Rovina: {p['points']} bodu v Z ~{p['z_median_mm']} mm, RMS {p['rms_mm']} mm, 95 % do {p['p95_abs_mm']} mm "
          f"(0,1 px disparity = {p['expected_dz_for_0.1px_mm']} mm)")
    print(f"Cas: detekce {r['time_ms']['detect']} ms, parovani {r['time_ms']['match']} ms, "
          f"zpresneni {r['time_ms']['refine']} ms")
    print("Ulozeno:", out / stem)
    return 0


if __name__ == "__main__":
    sys.exit(main())
