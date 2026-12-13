"""EXPERIMENTALNI: poloha bloku z hran v obraze (jasny par bez emitoru), porovnani s fitem a s rucni anotaci.

Model se nemeni, hleda se jen poloha (posun a natoceni). Viditelne hrany modelu (obrys horni plochy, obrys dolni plochy
tam, kde je k ni privraceny bok, svisle hrany v rozich) se promitnou do leveho IR obou kamer. Pro kazdy bod hrany se
kolmo na promitnutou hranu hleda nejvetsi gradient jasu (subpixelove). Poloha se upravi tak, aby promitnute hrany
lezely na nalezenych hranach (vazene nejmensi ctverce, robustni vahy, opakovane hledani s mensim dosahem).
Jako u rucni anotace se nepouziva hloubka z tecek, jen 2D obraz, intrinsiky a kalibrace A-B.

Start: poloha z kliku (kdyz jsou) a zvlast z fitu; obe musi skoncit stejne. Pocita se z obou kamer, z A a z B.
Vystup: vystupy/anotace/hrany.json a hrany_<snimek>.png (vyrez s hranami: zelene poloha z hran, zlute fit,
fialove kliky).

Spusteni:
  python tools/experimental/anotace_hrany.py vystupy/anotace/anotace.json
  python tools/experimental/anotace_hrany.py vystupy/anotace/anotace.json --snimky serie_+000.0
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import anotace as A  # noqa: E402

STEP_MM = 2.0      # rozestup bodu na hranach modelu
CORNER_GAP = 4.0   # mm od rohu se body vynechaji (zaobleni)
SEARCH = (8, 5, 3, 3, 3)   # dosah hledani hrany v px v jednotlivych kolech
TUKEY = 1.5        # px, robustni vaha


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("anotace", type=Path, help="anotace.json z prohlizece (obsahuje model, kamery, kalibraci, snimky)")
    p.add_argument("--snimky", help="id snimku oddelena carkou, vychozi: vsechny serie s kliky")
    p.add_argument("--sigma", type=float, default=1.0, help="vyhlazeni obrazu pred gradientem, px")
    return p.parse_args()


# ---------- hrany modelu ----------

def model_edges(geo):
    """Body na hranach modelu: (P bod, D smer hrany, typ, normaly bocnich ploch vlevo/vpravo) v souradnicich modelu.
    typ 0 = horni obrys, 1 = dolni obrys, 2 = svisla hrana v rohu."""
    o = np.array(geo["obrys"], float)
    area = np.sum(o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1]) / 2
    corners = np.array([v[:2] for k, v in geo["rohy"].items() if k.startswith("H")])
    pts, dirs, kind, n1, n2 = [], [], [], [], []
    for i in range(len(o)):
        a, b = o[i], o[(i + 1) % len(o)]
        d = b - a
        length = np.linalg.norm(d)
        if length < 1e-6:
            continue
        d /= length
        out = np.array([d[1], -d[0]]) * np.sign(area)       # vnejsi normala boku
        out3 = np.array([out[0], out[1], 0])
        for s in np.arange(STEP_MM / 2, length, STEP_MM):
            q = a + d * s
            if np.min(np.linalg.norm(corners - q, axis=1)) < CORNER_GAP:
                continue
            for z, k in ((geo["z_horni"], 0), (geo["z_dolni"], 1)):
                pts.append([q[0], q[1], z])
                dirs.append([d[0], d[1], 0])
                kind.append(k)
                n1.append(out3)
                n2.append([0, 0, 1.0] if k == 0 else [0, 0, -1.0])
    for c in corners:   # svisle hrany: bocni plochy pred a za rohem
        j = np.argmin(np.linalg.norm(o - c, axis=1))
        faces = []
        for a, b in ((o[j - 2], o[j - 1]), (o[(j + 1) % len(o)], o[(j + 2) % len(o)])):
            d = (b - a) / np.linalg.norm(b - a)
            out = np.array([d[1], -d[0]]) * np.sign(area)
            faces.append([out[0], out[1], 0])
        for z in np.arange(geo["z_dolni"] + CORNER_GAP, geo["z_horni"] - CORNER_GAP, STEP_MM):
            pts.append([c[0], c[1], z])
            dirs.append([0, 0, 1.0])
            kind.append(2)
            n1.append(faces[0])
            n2.append(faces[1])
    return np.array(pts), np.array(dirs), np.array(kind), np.array(n1), np.array(n2)


def to_cam(X, cam, calib):
    return X if cam == "A" else (X - calib[1]) @ calib[0]


def visible(R, t, edges, cam, calib):
    """Hrana je videt, kdyz je aspon jedna ze sousednich ploch natocena ke kamere (u horniho obrysu horni plocha)."""
    P, _, kind, n1, n2 = edges
    X = P @ R.T + t
    eye = np.zeros(3) if cam == "A" else calib[1]
    view = X - eye
    f1 = ((n1 @ R.T) * view).sum(1) < 0
    f2 = ((n2 @ R.T) * view).sum(1) < 0
    return np.where(kind == 0, f2, np.where(kind == 1, f1, f1 | f2))


def project(X, K):
    return X[:, :2] / X[:, 2:] * K[0] + K[1:]


# ---------- hledani hran v obraze ----------

def find_edges(grad_img, uv, nrm, reach):
    """Pro body uv hleda podel normaly nrm (+-reach px) maximum |derivace jasu|. Vraci posun s (px) a silu, nan = nic."""
    img = grad_img
    s = np.arange(-reach - 1, reach + 1.01, 0.25)
    xs = (uv[:, None, 0] + s[None] * nrm[:, None, 0]).astype(np.float32)
    ys = (uv[:, None, 1] + s[None] * nrm[:, None, 1]).astype(np.float32)
    prof = cv2.remap(img, xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    der = np.abs(prof[:, 2:] - prof[:, :-2]) / 0.5           # derivace jasu podel normaly, na 1 px
    ss = s[1:-1]
    inside = np.abs(ss) <= reach
    der[:, ~inside] = 0
    k = der.argmax(1)
    peak = der[np.arange(len(k)), k]
    off = ss[k].copy()
    ok = (k > 0) & (k < der.shape[1] - 1)
    y0, y1, y2 = der[ok, k[ok] - 1], peak[ok], der[ok, k[ok] + 1]
    den = y0 - 2 * y1 + y2
    off[ok] += np.where(den < 0, 0.5 * (y0 - y2) / np.where(den < 0, den, -1) * 0.25, 0)
    return off, peak


# ---------- poloha z hran ----------

def edge_fit(R0, t0, images, cams, edges, calib, use=("A", "B"), verbose=False):
    """Poloha modelu z hran. images[cam] = vyhlazeny obraz float32. Vraci R, t, statistiky."""
    P, D = edges[0], edges[1]
    R, t = R0.copy(), t0.copy()
    for reach in SEARCH:
        rows = []   # (kamera, index bodu, cilovy bod v obraze, normala v obraze)
        for cam in use:
            K = (cams[cam]["fx"], np.array([cams[cam]["cx"], cams[cam]["cy"]]))
            vis = visible(R, t, edges, cam, calib)
            X = to_cam(P[vis] @ R.T + t, cam, calib)
            X2 = to_cam((P[vis] + D[vis]) @ R.T + t, cam, calib)
            uv, uv2 = project(X, K), project(X2, K)
            tan = uv2 - uv
            tan /= np.linalg.norm(tan, axis=1, keepdims=True)
            nrm = np.column_stack([-tan[:, 1], tan[:, 0]])
            off, peak = find_edges(images[cam], uv, nrm, reach)
            good = peak > 2.0
            for i, o, n, u in zip(np.flatnonzero(vis)[good], off[good], nrm[good], uv[good]):
                rows.append((cam, i, u + o * n, n))
        if len(rows) < 30:
            break
        cam_m = np.array([r[0] == "B" for r in rows])
        idx = np.array([r[1] for r in rows])
        target = np.array([r[2] for r in rows])
        nrm = np.array([r[3] for r in rows])

        def res(x, R=R, t=t):
            Rn = A.rodrigues(x[:3]) @ R
            X = P[idx] @ Rn.T + t + x[3:]
            out = np.empty((len(idx), 2))
            for cam, m in (("A", ~cam_m), ("B", cam_m)):
                if m.any():
                    K = (cams[cam]["fx"], np.array([cams[cam]["cx"], cams[cam]["cy"]]))
                    out[m] = project(to_cam(X[m], cam, calib), K)
            return ((out - target) * nrm).sum(1)

        x = np.zeros(6)
        for _ in range(10):   # IRLS s Tukey vahami
            r = res(x)
            w = np.where(np.abs(r) < TUKEY * 3, (1 - (r / (TUKEY * 3)) ** 2) ** 2, 0)
            J = np.column_stack([(res(x + e) - r) / 1e-6 for e in np.eye(6) * 1e-6])
            Jw = J * w[:, None]
            dx = -np.linalg.lstsq(Jw.T @ J + 1e-9 * np.eye(6), Jw.T @ r, rcond=None)[0]
            x = x + dx
            if np.abs(dx).max() < 1e-7:
                break
        R, t = A.rodrigues(x[:3]) @ R, t + x[3:]
        if verbose:
            print(f"    dosah {reach} px: bodu {len(r)}, pouzito {(w > 0.1).sum()}, RMS {np.sqrt(np.mean(r[w > 0.1] ** 2)):.2f} px")
    inl = w > 0.1
    stats = {"bodu": int(len(r)), "pouzito": int(inl.sum()), "rms_px": round(float(np.sqrt(np.mean(r[inl] ** 2))), 3),
             "pouzito_A": int((inl & ~cam_m).sum()), "pouzito_B": int((inl & cam_m).sum())}
    return R, t, stats, (cam_m, idx, target, nrm, r, w)


# ---------- obrazek ----------

def overlay(images_raw, poses, cams, calib, geo, clicks, path):
    """Vyrez kolem bloku, 3x zvetseny: zelene hrany, zlute fit, fialove kliky."""
    parts = []
    edges = list(A_edges(geo))
    for cam in "AB":
        K = (cams[cam]["fx"], np.array([cams[cam]["cx"], cams[cam]["cy"]]))
        img = cv2.cvtColor(np.clip(images_raw[cam].astype(np.float32) * 1.0, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        R, t = poses["hrany"]
        corners = project(to_cam(np.array(list(geo["rohy"].values())) @ R.T + t, cam, calib), K)
        x0, y0 = np.maximum(corners.min(0) - 30, 0).astype(int)
        x1, y1 = np.minimum(corners.max(0) + 30, [img.shape[1], img.shape[0]]).astype(int)
        z = 3
        crop = cv2.resize(img[y0:y1, x0:x1], None, fx=z, fy=z, interpolation=cv2.INTER_NEAREST)

        def pt(u):
            return tuple(np.round((u - [x0, y0] + 0.5) * z).astype(int))
        for name, col in (("fit", (0, 210, 255)), ("hrany", (0, 255, 0))):
            R, t = poses[name]
            for a, b in edges:
                ua, ub = (project(to_cam(np.array([v]) @ R.T + t, cam, calib), K)[0] for v in (a, b))
                cv2.line(crop, pt(ua), pt(ub), col, 1, cv2.LINE_AA)
        for c in clicks:
            if c["kamera"] == cam:
                p = pt(np.array(c["uv"]))
                cv2.drawMarker(crop, p, (255, 80, 255), cv2.MARKER_CROSS, 14, 2)
        cv2.putText(crop, cam, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        parts.append(crop)
    h = max(p.shape[0] for p in parts)
    parts = [cv2.copyMakeBorder(p, 0, h - p.shape[0], 0, 4, cv2.BORDER_CONSTANT) for p in parts]
    cv2.imwrite(str(path), np.hstack(parts))


def A_edges(geo):
    """Useky pro kresleni: horni a dolni obrys, svisle hrany v rozich."""
    o = geo["obrys"]
    for z in (geo["z_horni"], geo["z_dolni"]):
        for i in range(len(o)):
            yield [*o[i], z], [*o[(i + 1) % len(o)], z]
    for i in range(1, len(geo["rohy"]) // 2 + 1):
        yield geo["rohy"][f"H{i}"], geo["rohy"][f"D{i}"]


def main():
    args = parse_args()
    ann = json.loads(args.anotace.read_text(encoding="utf-8"))
    geo, cams = ann["geometrie"], ann["kamery"]
    calib = (np.array(ann["kalibrace"]["R"]), np.array(ann["kalibrace"]["t"]))
    marks = {k: np.array(v) for k, v in geo["rohy"].items()}
    edges = model_edges(geo)
    want = set(args.snimky.split(",")) if args.snimky else None
    out = []
    keys = ("napric_mm", "podel_mm", "vyska_mm", "stoceni_st", "rot_kolem_delky_st", "rot_kolem_napric_st", "celkem_mm",
            "celkem_st")
    for fr in ann["snimky"]:
        if (want and fr["id"] not in want) or (not want and (not fr["kliky"] or not fr["id"].startswith("serie"))):
            continue
        raw = {c: cv2.imread(str(args.anotace.parent / "img" / f"{fr['id']}_{c}.png"), cv2.IMREAD_GRAYSCALE) for c in "AB"}
        imgs = {c: cv2.GaussianBlur(raw[c].astype(np.float32), (0, 0), args.sigma) for c in "AB"}
        fit = {w: (np.array(p["R"]), np.array(p["t"])) for w, p in fr["fit"].items()}
        poses = {"fit": fit["AB"]}
        if len(fr["kliky"]) >= 4:
            R, t, _, _ = A.solve(fr["kliky"], marks, cams, calib, *fit["AB"])
            poses["kliky"] = (R, t)
        print(f"{fr['id']}:")
        res = {}
        for start in [s for s in ("kliky", "fit") if s in poses]:
            for use in (("A", "B"), ("A",), ("B",)):
                R, t, st, _ = edge_fit(*poses[start], imgs, cams, edges, calib, use, verbose=(use == ("A", "B")))
                res[(start, "".join(use))] = (R, t, st)
                print(f"  hrany {''.join(use):2s} (start {start:5s}): {st}")
        main_start = "kliky" if "kliky" in poses else "fit"
        poses["hrany"] = res[(main_start, "AB")][:2]
        row = {"snimek": fr["id"], "hrany": {f"{k[1]}_start_{k[0]}": {"R": v[0].tolist(), "t": v[1].tolist(), **v[2]}
                                             for k, v in res.items()}, "rozdily": {}}
        ref = poses["hrany"]
        # vsechno proti poloze z hran (AB) v osach bloku; kladne = dana poloha minus hrany
        cmp = {f"fit_{w}": p for w, p in fit.items()}
        if "kliky" in poses:
            cmp["kliky"] = poses["kliky"]
        cmp.update({f"hrany_{k[1]}_start_{k[0]}": v[:2] for k, v in res.items() if k != (main_start, "AB")})
        P = np.array(list(marks.values()))
        print(f"  {'proti hranam AB':28s} " + " ".join(f"{k:>10s}" for k in ("napric", "podel", "vyska", "stoceni",
                                                                               "k_delky", "k_napric")) + "  rohy prumer/max mm")
        for name, (Rx, tx) in cmp.items():
            d = A.block_diff(*ref, Rx, tx)
            dc = np.linalg.norm(P @ Rx.T + tx - (P @ ref[0].T + ref[1]), axis=1)
            row["rozdily"][name] = {**{k: round(float(d[k]), 3) for k in keys},
                                    "rohy_prumer_mm": round(float(dc.mean()), 2), "rohy_max_mm": round(float(dc.max()), 2)}
            print(f"  {name:28s} " + " ".join(f"{d[k]:+10.2f}" for k in keys[:6]) + f"  {dc.mean():5.2f} / {dc.max():5.2f}")
        out.append(row)
        overlay(raw, poses, cams, calib, geo, fr["kliky"], args.anotace.parent / f"hrany_{fr['id']}.png")
    dst = args.anotace.parent / "hrany.json"
    dst.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Ulozeno: {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
