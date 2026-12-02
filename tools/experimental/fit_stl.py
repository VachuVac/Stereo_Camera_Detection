"""EXPERIMENTALNI: fit STL modelu na 3D body vzoru z jednoho IR paru (prvni pokus, 2026-12-01).

Postup:
  1. 3D body vzoru jako v tools/dots3d.py (tecky, parovani NCC 23 px, zpresneni 41 px, triangulace),
  2. pozadi = nejvetsi rovina (zed nebo podlaha), objekt = body aspon --min-offset mm pred ni
     uvnitr --bbox v obraze, izolovane body pryc,
  3. model: body na povrchu STL (plosne vazene) s normalami,
  4. ICP bod-rovina s orezem rezidui 80 -> 40 -> 20 -> 10 -> 5 mm, jen plochy modelu natocene ke kamere,
     2 pocatecni natoceni kolem svisle osy (objekt je symetricky pri otoceni o 180 st) x posuny podel
     delky (--shifts), hrube s ridsim modelem, 3 nejlepsi jemne; vybere se nejvic inlieru.
  5. znovu-segmentace (--regrow): vsechny body do 10 mm od modelu, jemny fit znovu (vyradi pozadi
     v bbox, vrati body vyrazene filtrem izolovanych).
     Do 2026-12-02 byla polovina startu zrcadlova (det -1), vysledky s sx=-1 z 2026-12-01 neplatne.
Vystup: <slozka>/results/fit_<index>.json, vystupy/<slozka>/detail/fit_<index>_hrany.png (hrany modelu v levem IR)
a fit_<index>_points.npz (body, tridy, rezidua pro tools/experimental/fit_residuals.py).

Znamy limit: kdyz kamera vidi jen jednu rovnou plochu, posun v jeji rovine a natoceni kolem normaly
nejsou urcene (viz docs/LOG.md 2026-12-01). Spravny vysledek najde jen start do ~50 mm od spravne polohy
podel delky, proto --shifts po 50 mm. Nejblizsi body hrubou silou, 25-50 s na par.
Na sikmych plochach zhorsuje zpresneni disparity oknem vysledek, pouzit --refine 0 (LOG 2026-12-02).

Spusteni:
  python tools/experimental/fit_stl.py captures/20261201_144146_prazec --index 7 --bbox 200,300,1110,560
  python tools/experimental/fit_stl.py ... --index 5,6,7 --weight-z0 700   (3 snimky, vahy podle Z)
  python tools/experimental/fit_stl.py captures/20261202_142250_prazec_sikmo --index 7 --bbox 520,230,930,570       --up 0.08,-0.82,-0.56 --model-up x --iso 3,40 --refine 0 \n      --shifts=-300,-250,-200,-150,-100,-50,0,50,100,150,200,250,300
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import dots3d as D  # noqa: E402
from capture_meta import camera, load_meta  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TRIMS = (80, 40, 20, 10, 5)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--index", default="0",
                   help="index paru, nebo vic paru 0,1,2: kazda tecka = median 3D polohy pres snimky (objekt stoji)")
    p.add_argument("--center", choices=("box5", "gauss"), default="gauss",
                   help="stred tecky (dots3d.detect_dots), vychozi: %(default)s")
    p.add_argument("--serial", help="kamera ve slozce se 2 kamerami, vychozi: prvni (A)")
    p.add_argument("--zmin", type=float, default=400, help="nejblizsi bod v mm (maketa: 250), vychozi: %(default)s")
    p.add_argument("--suffix", default="", help="pripona vystupnich souboru (varianty), napr. _w700")
    p.add_argument("--weight-z0", type=float, default=0,
                   help="vaha bodu (z0/Z)^2 podle ocekavaneho sumu (sigma ~ Z^2), z0 v mm; 0 = bez vah, vychozi: %(default)s")
    p.add_argument("--model", type=Path, default=ROOT / "test_object" / "test_object_model.stl")
    p.add_argument("--bbox", default="0,0,99999,99999", help="x0,y0,x1,y1 oblast objektu v levem IR")
    p.add_argument("--min-offset", type=float, default=30, help="mm pred rovinou pozadi, vychozi: %(default)s")
    p.add_argument("--model-up", choices=("x", "z"), default="z",
                   help="osa modelu, ktera miri nahoru (--up): z = objekt lezi na plose, x = na boku, vychozi: %(default)s")
    p.add_argument("--shifts", default="0",
                   help="posuny startu podel delky v mm, napr. -300,-150,0,150,300, vychozi: %(default)s")
    p.add_argument("--refine", type=int, default=41, help="okno zpresneni disparity v px (0 = bez), vychozi: %(default)s")
    p.add_argument("--regrow", type=float, default=10,
                   help="po fitu vzit vsechny body do tolika mm od modelu (ne u podlahy) a fit zopakovat; 0 = ne, "
                        "vychozi: %(default)s")
    p.add_argument("--iso", default="5,25",
                   help="izolovany bod: k-ty soused dal nez d mm, 'k,d', vychozi: %(default)s (sikmy pohled: 3,40)")
    p.add_argument("--samples", type=int, default=40000, help="bodu na povrchu modelu")
    p.add_argument("--up", default="0,-1,0", help="priblizny smer 'nahoru' objektu v kamere, vychozi: %(default)s")
    return p.parse_args()


def load_stl(path):
    with open(path, "rb") as f:
        f.read(80)
        n = int(np.frombuffer(f.read(4), "<u4")[0])
        dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        return np.frombuffer(f.read(n * dt.itemsize), dt)["v"].astype(np.float64)


def sample_surface(tri, count, seed=0):
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    cross = np.cross(e1, e2)
    area = np.linalg.norm(cross, axis=1) / 2
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(tri), count, p=area / area.sum())
    u, v = rng.random(count), rng.random(count)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    pts = tri[pick, 0] + u[:, None] * e1[pick] + v[:, None] * e2[pick]
    return pts, cross[pick] / (2 * area[pick][:, None])


def nearest(x, y):
    idx = np.empty(len(x), int)
    for s in range(0, len(x), 500):
        idx[s:s + 500] = ((x[s:s + 500, None, :] - y[None, :, :]) ** 2).sum(-1).argmin(1)
    return idx


def icp(points, model, normals, rot, t, iters, trim, pw=None):
    """Poloha modelu v kamere: x_cam = rot @ x_model + t. Bod se paruje jen s plochou natocenou ke kamere.
    pw: vaha bodu (1/sigma), None = stejne vahy."""
    for _ in range(iters):
        q = (points - t) @ rot
        j = nearest(q, model)
        n = normals[j]
        r = ((q - model[j]) * n).sum(1)
        facing = ((n @ rot.T) * points).sum(1) < 0
        w = ((np.abs(r) < trim) & facing).astype(float)
        if pw is not None:
            w = w * pw
        a = np.hstack([np.cross(q, n), n]) * w[:, None]
        x = np.linalg.lstsq(a, -r * w, rcond=None)[0]
        d_rot = cv2.Rodrigues(x[:3].reshape(3, 1))[0]
        rot = rot @ d_rot.T
        t = t - rot @ x[3:]
        if np.linalg.norm(x) < 1e-6:
            break
    q = (points - t) @ rot
    j = nearest(q, model)
    r = ((q - model[j]) * normals[j]).sum(1)
    r[((normals[j] @ rot.T) * points).sum(1) >= 0] = 1e3  # odvracene plochy = neshoda
    return rot, t, r


def sharp_edges(tri, angle_deg=30):
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    edges = {}
    for i, t3 in enumerate(np.round(tri, 3)):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges.setdefault(tuple(sorted((tuple(t3[a]), tuple(t3[b])))), []).append(i)
    limit = np.cos(np.radians(angle_deg))
    return np.array([e for e, ts in edges.items() if len(ts) == 2 and nrm[ts[0]] @ nrm[ts[1]] < limit])


def vystupy_dir(folder, detail=False):
    """Slozka pro obrazky a 3D pohledy k prohlizeni: vystupy/<mereni>/ v koreni projektu (mimo git),
    obrazky k jednotlivym parum do podslozky detail/. Cisla a mezivysledky zustavaji v <mereni>/results/."""
    out = ROOT / "vystupy" / Path(folder).name / ("detail" if detail else "")
    out.mkdir(parents=True, exist_ok=True)
    return out


def camera_params(folder, serial=None):
    """Seriove cislo a (fx, cx, cy, zakladna mm) leveho IR z meta.json; bez serial prvni kamera."""
    serial, cam = camera(load_meta(folder), serial)
    k = cam["intrinsics"]["ir1"]
    return serial, (k["fx"], k["ppx"], k["ppy"], abs(cam["extrinsics_ir1_to_ir2"]["translation_m"][0]) * 1000)


def frame_points(folder, serial, idx, cam, refine, center="gauss", zmin=400):
    """3D body vzoru z jednoho paru: (px v levem IR, xyz mm). cam = (fx, cx, cy, zakladna mm)."""
    fx, cx, cy, base = cam
    im_l = cv2.imread(str(folder / f"{serial}_ir1_{idx:03d}.png"), cv2.IMREAD_GRAYSCALE)
    im_r = cv2.imread(str(folder / f"{serial}_ir2_{idx:03d}.png"), cv2.IMREAD_GRAYSCALE)
    left, _ = D.detect_dots(im_l, 8, center)
    right, _ = D.detect_dots(im_r, 8, center)
    il, ir, _ = D.match(left, right, D.patches(im_l, left), D.patches(im_r, right),
                        fx * base / 4000, fx * base / zmin, 1.0, 0.6)
    px = left[il]
    rr = right[ir].copy()
    if refine:
        rr[:, 0] += D.refine_disparity(im_l, im_r, px, rr, refine)
    xyz, _ = D.triangulate(px, rr, fx, cx, cy, base)
    return px, xyz


def track_dots(px0, others, tol=1.5):
    """Tecky referencniho snimku (px0) v dalsich snimcich: nejblizsi detekce do tol px v levem obraze.
    others = [(px, xyz), ...]; vrati pole (len(others), len(px0), 3) s nan, kde tecka chybi."""
    out = np.full((len(others), len(px0), 3), np.nan)
    for f_i, (px_f, xyz_f) in enumerate(others):
        d2 = ((px0[:, None] - px_f[None]) ** 2).sum(-1)
        j = d2.argmin(1)
        ok = d2[np.arange(len(px0)), j] < tol ** 2
        out[f_i, ok] = xyz_f[j[ok]]
    return out


def main():
    args = parse_args()
    serial, (fx, cx, cy, base) = camera_params(args.folder, args.serial)
    indices = [int(v) for v in str(args.index).split(",")]
    t0 = time.perf_counter()
    frames = []
    for idx in indices:
        frames.append(frame_points(args.folder, serial, idx, (fx, cx, cy, base), args.refine, args.center, args.zmin))
    img_l = cv2.imread(str(args.folder / f"{serial}_ir1_{indices[0]:03d}.png"), cv2.IMREAD_GRAYSCALE)
    px, xyz = frames[0]
    if len(frames) > 1:
        # tecka v dalsich snimcich = nejblizsi detekce do 1,5 px v levem obraze; median 3D pres snimky,
        # tecka musi byt aspon v polovine snimku
        stack = np.concatenate([xyz[None], track_dots(px, frames[1:])])
        seen = np.isfinite(stack[:, :, 2]).sum(0)
        keep = seen * 2 >= len(frames)
        px, xyz = px[keep], np.nanmedian(stack[:, keep], axis=0)
        print(f"Snimky {indices}: tecek v prvnim {len(frames[0][0])}, v aspon polovine snimku {keep.sum()}")

    n_bg, d_bg, mask_bg = D.ransac_plane(xyz, 8)
    if n_bg[2] > 0:
        n_bg, d_bg = -n_bg, -d_bg  # normala pozadi ke kamere
    x0, y0, x1, y1 = (float(v) for v in args.bbox.split(","))
    inbox = (px[:, 0] > x0) & (px[:, 0] < x1) & (px[:, 1] > y0) & (px[:, 1] < y1)
    obj = inbox & (xyz @ n_bg + d_bg > args.min_offset)
    pts = xyz[obj]
    dist = np.linalg.norm(pts[:, None] - pts[None], axis=2)
    np.fill_diagonal(dist, 1e9)
    iso_k, iso_d = int(args.iso.split(",")[0]), float(args.iso.split(",")[1])
    keep = np.sort(dist, 1)[:, iso_k] < iso_d
    pts = pts[keep]
    used = np.flatnonzero(obj)[keep]  # indexy bodu objektu v xyz
    print(f"Body: celkem {len(xyz)}, pozadi {mask_bg.sum()}, objekt {obj.sum()} -> po odstraneni izolovanych {len(pts)}")

    tri = load_stl(args.model)
    model, normals = sample_surface(tri, args.samples)

    c = pts.mean(0)
    axis_long = np.linalg.svd(pts - c)[2][0]
    up = np.array([float(v) for v in args.up.split(",")])
    y_ax = axis_long - up * (axis_long @ up)
    y_ax /= np.linalg.norm(y_ax)
    z_ax = up - y_ax * (up @ y_ax)
    z_ax /= np.linalg.norm(z_ax)
    coarse = np.random.default_rng(1).choice(len(model), min(len(model), 8000), replace=False)
    shifts = [float(v) for v in args.shifts.split(",")]
    starts = []
    # jen vlastni rotace (det +1): dve orientace kolem svisle osy (symetrie 180 st), zadne zrcadleni
    for sy in (1, -1):
        if args.model_up == "z":
            rot = np.column_stack([np.cross(y_ax * sy, z_ax), y_ax * sy, z_ax])
        else:  # osa x modelu nahoru, osa z modelu vodorovne napric
            rot = np.column_stack([z_ax, y_ax * sy, np.cross(z_ax, y_ax * sy)])
        assert np.linalg.det(rot) > 0
        for sh in shifts:
            rot_f, t_f = rot, c + y_ax * sh - rot @ model.mean(0)
            for trim in TRIMS[:-1]:  # hrube: ridsi model
                rot_f, t_f, r = icp(pts, model[coarse], normals[coarse], rot_f, t_f, 15, trim)
            inl = np.abs(r) < 10
            starts.append({"sy": sy, "shift": sh, "inliers": float(inl.mean()), "rot": rot_f, "t": t_f})
            print(f"start sy={sy:+d} posun {sh:+.0f}: hrube inlieru (10 mm) {inl.mean() * 100:.0f} %")
    starts.sort(key=lambda s_: -s_["inliers"])
    for st in starts[:3]:  # jemne: plny model pro 3 nejlepsi
        rot_f, t_f = st["rot"], st["t"]
        for trim in TRIMS[-3:]:
            rot_f, t_f, r = icp(pts, model, normals, rot_f, t_f, 15, trim)
        inl = np.abs(r) < 5
        st.update(rot=rot_f, t=t_f, r=r, inliers=float(inl.mean()),
                  rms=float(np.sqrt((r[inl] ** 2).mean())) if inl.any() else float("nan"))
        print(f"jemne sy={st['sy']:+d} posun {st['shift']:+.0f}: inlieru {inl.mean() * 100:.0f} %, RMS {st['rms']:.2f} mm")
    starts = starts[:3] + [dict(s_, rms=float("nan"), r=None) for s_ in starts[3:]]
    best = max(starts[:3], key=lambda s: s["inliers"])
    rot, t, r = best["rot"], best["t"], best["r"]
    first = {"points": int(len(pts)), "inliers_pct": round(100 * float((np.abs(r) < 5).mean()), 1),
             "rms_mm": round(best["rms"], 3)}
    used_first = used
    if args.regrow > 0:
        # znovu segmentace podle modelu: body kdekoli v obraze do --regrow mm od natocene plochy modelu,
        # aspon 5 mm nad pozadim (podlahou); pak jemny fit znovu
        cand = np.flatnonzero(xyz @ n_bg + d_bg > 5)
        _, _, r_all = icp(xyz[cand], model, normals, rot, t, 0, 0)
        used = cand[np.abs(r_all) < args.regrow]
        pts = xyz[used]
        pw = (args.weight_z0 / pts[:, 2]) ** 2 if args.weight_z0 > 0 else None
        for trim in (args.regrow, 5):
            rot, t, r = icp(pts, model, normals, rot, t, 30, trim, pw)
        inl_ = np.abs(r) < 5
        best = dict(best, rms=float(np.sqrt((r[inl_] ** 2).mean())) if inl_.any() else float("nan"))
        print(f"Po znovu-segmentaci ({args.regrow:.0f} mm): bodu {len(pts)} (bylo {first['points']}), "
              f"pridano {len(np.setdiff1d(used, used_first))}, ubrano {len(np.setdiff1d(used_first, used))}")
    inl = np.abs(r) < 5
    q = (pts - t) @ rot
    if not inl.any():
        print("Fit selhal: zadny bod modelu do 5 mm")
        return 1
    elapsed = time.perf_counter() - t0

    out = args.folder / "results"
    out.mkdir(exist_ok=True)
    stem = "fit_" + "-".join(f"{i:03d}" for i in indices) + args.suffix
    report = {
        "source": {"folder": args.folder.name, "index": "-".join(f"{i:03d}" for i in indices),
                   "model": args.model.name, "weight_z0": args.weight_z0, "center": args.center},
        "points": {"object": int(len(pts)), "inliers_5mm": int(inl.sum())},
        "first_fit": first, "regrow_mm": args.regrow,
        "fit": {"inliers_pct": round(100 * float(inl.mean()), 1), "rms_mm": round(best["rms"], 3),
                "median_abs_mm": round(float(np.median(np.abs(r))), 3),
                "rotation_model_to_camera": rot.round(6).tolist(), "translation_mm": t.round(3).tolist()},
        "coverage_model_mm": {ax: [round(float(v), 1) for v in np.percentile(q[inl, i], [1, 99])]
                              for i, ax in enumerate("xyz")},
        "starts": [{k_: s[k_] for k_ in ("sy", "shift", "inliers", "rms")} for s in starts],
        "time_s": round(elapsed, 1),
    }
    (out / f"{stem}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    # body pro rozbor (fit_residuals.py): label 0 = mimo bbox, 1 = pozadi, 2 = v bbox u pozadi,
    # 3 = objekt izolovany (vyrazen), 4 = pouzity v konecnem fitu, 5 = v prvnim fitu, po znovu-segmentaci
    # vyrazen (dal nez --regrow od modelu); resid jen u 4 (jinak nan)
    label = np.zeros(len(xyz), np.int8)
    label[inbox] = 2
    label[mask_bg] = 1
    label[obj] = 3
    label[used_first] = 5
    label[used] = 4
    resid = np.full(len(xyz), np.nan)
    resid[used] = r
    np.savez_compressed(out / f"{stem}_points.npz", xyz=xyz, px=px, label=label, resid=resid,
                        rot=rot, t=t, plane=np.append(n_bg, d_bg), bbox=np.array([x0, y0, x1, y1]))

    view = cv2.cvtColor(img_l, cv2.COLOR_GRAY2BGR)
    kmat = np.array([[fx, 0, cx], [0, fx, cy], [0, 0, 1]])  # D457 rektifikovane: fy = fx
    edges = sharp_edges(tri).reshape(-1, 3) @ rot.T + t
    uv = edges @ kmat.T
    uv = uv[:, :2] / uv[:, 2:3]
    for p_, q_ in uv.reshape(-1, 2, 2):
        cv2.line(view, tuple(np.round(p_).astype(int)), tuple(np.round(q_).astype(int)), (0, 255, 0), 1, cv2.LINE_AA)
    cv2.imwrite(str(vystupy_dir(args.folder, detail=True) / f"{stem}_hrany.png"), view)

    cov = report["coverage_model_mm"]
    print(f"Nejlepsi: inlieru {report['fit']['inliers_pct']} %, RMS {report['fit']['rms_mm']} mm")
    print(f"Pokryti modelu body (1.-99. percentil): x {cov['x']}, y {cov['y']}, z {cov['z']} mm")
    print(f"Cas {elapsed:.0f} s, ulozeno {out / stem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
