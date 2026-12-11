"""Kolik sparovanych tecek vzoru lezi opravdu na betonu (bez podlahy a podstavce) a jak presna je jejich hloubka,
pro kazdou expozici a stav emitoru AB / A / B. Porovnani usporadani kamer z dat p1_viditelnost.py.

Postup: rovina podlahy z okoli objektu, vyska kazde tecky nad ni, horni plocha objektu = nejvic tecek ve vysce nad
60 mm. Na betonu jsou tecky od horni plochy dolu o --thickness (okraj 12 mm u podstavce se vynecha).

Sloupce: beton = tecek na betonu (prumer na par), horni = z toho na horni plose, sum Z = kolisani stejne tecky mezi
snimky (1 sigma, robustni), rovinnost = RMS horni plochy od prolozene roviny (body do 10 mm), chybne = podil tecek
v oblasti, ktere vysly pod podlahou nebo nad objektem, tedy jiste spatne sparovane.

Vystup: <slozka>/results/beton_tecky.json, vystupy/<slozka>/beton_tecky.png (zelena horni plocha, oranzova boky).

Spusteni:
  python tools/experimental/beton_tecky.py captures/20261211_150000_viditelnost
  python tools/experimental/beton_tecky.py captures/<slozka> --thickness 735      blok stoji na cele
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import rig2cam as R  # noqa: E402
from calib2cam import camera_geometry  # noqa: E402
from capture_meta import load_meta  # noqa: E402
from common import ROOT  # noqa: E402
from dots3d import ransac_plane  # noqa: E402

STATES = ("AB", "A", "B")
MARGIN_PX = 15       # oznaceni mysi byva tesne
FLOOR_PX = 200       # okoli objektu, ze ktereho se bere podlaha
SAME_DOT_PX = 1.5


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--thickness", type=float, default=103, help="vyska objektu v mm, vychozi: %(default)s (nalezato)")
    p.add_argument("--top", type=float, help="vyska horni plochy nad podlahou v mm, vychozi: najde se sama")
    return p.parse_args()


def grow(roi, px, shape):
    return [max(0, roi[0] - px), max(0, roi[1] - px), min(shape[1], roi[2] + px), min(shape[0], roi[3] + px)]


def depth_noise(frames):
    """1 sigma Z stejne tecky mezi po sobe jdoucimi snimky v mm (robustne z MAD rozdilu)."""
    dz = []
    for a, b in zip(frames, frames[1:]):
        if len(a["px"]) and len(b["px"]):
            dist = np.linalg.norm(a["px"][:, None] - b["px"][None], axis=2)
            j = dist.argmin(1)
            ok = dist[np.arange(len(j)), j] < SAME_DOT_PX
            dz.append(a["xyz"][ok, 2] - b["xyz"][j[ok], 2])
    dz = np.concatenate(dz) if dz else np.zeros(0)
    return float(1.4826 * np.median(np.abs(dz - np.median(dz))) / 2 ** 0.5) if len(dz) > 10 else float("nan")


def flatness(xyz):
    if len(xyz) < 20:
        return float("nan")
    n, off, mask = ransac_plane(xyz, 10)
    return float(np.sqrt(np.mean((xyz[mask] @ n + off) ** 2)))


def main():
    args = parse_args()
    meta = load_meta(args.folder)
    frames = [f for f in meta["frames"] if f.get("step") == "expozice"]
    if not frames or "roi" not in meta:
        print("Slozka nema serii expozic a oznaceny objekt z p1_viditelnost.py", file=sys.stderr)
        return 1
    exposures = sorted({f["exposure_us"] for f in frames})
    best = min(exposures, key=lambda e: abs(e - 12000))
    rows, views, info = [], [], {}
    for role, serial in zip("AB", meta["cameras"]):
        geo = camera_geometry(meta["cameras"][serial])

        def dots(f, roi_px):
            left, right = (cv2.imread(str(args.folder / f"{serial}_{n}_{f['index']:03d}.png"), cv2.IMREAD_GRAYSCALE)
                           for n in ("ir1", "ir2"))
            return left, R.dots_in_roi(left, right, geo, grow(meta["roi"][role], roi_px, left.shape))

        ab = next(f for f in frames if f["emitters"] == "AB" and f["exposure_us"] == best)
        wide = dots(ab, FLOOR_PX)[1]["xyz"]
        n, off, _ = ransac_plane(wide, 8)
        if off < 0:  # normala ke kamere: kamera (pocatek) je nad podlahou
            n, off = -n, -off
        if args.top:
            top = args.top
        else:
            h = dots(ab, MARGIN_PX)[1]["xyz"] @ n + off
            centers = np.arange(60, off, 2)
            top = float(centers[np.argmax([(np.abs(h - c) < 10).sum() for c in centers])])
        info[role] = {"kamera_nad_podlahou_mm": round(float(off)), "horni_plocha_mm": round(top)}
        print(f"Kamera {role}: {off:.0f} mm nad podlahou, horni plocha objektu {top:.0f} mm nad podlahou")
        for e in exposures:
            for state in STATES:
                got, bad, total, planes = [], 0, 0, []
                for f in (f for f in frames if f["emitters"] == state and f["exposure_us"] == e):
                    left, d = dots(f, MARGIN_PX)
                    h = d["xyz"] @ n + off
                    on = (h > top - args.thickness + 12) & (h < top + 20)
                    upper = on & (h > top - 15)
                    bad, total = bad + int(((h < -30) | (h > top + 40)).sum()), total + len(h)
                    planes.append(flatness(d["xyz"][upper]))
                    got.append({"px": d["px"][on], "xyz": d["xyz"][on], "horni": int(upper.sum())})
                rows.append({"kamera": role, "emitory": state, "exposure_us": e,
                             "beton": round(float(np.mean([len(g["px"]) for g in got])), 1),
                             "horni": round(float(np.mean([g["horni"] for g in got])), 1),
                             "sum_z_mm": round(depth_noise(got), 2), "rovinnost_mm": round(float(np.mean(planes)), 2),
                             "chybne_pct": round(100 * bad / max(total, 1), 1)})
                if e == best:
                    view = cv2.cvtColor(cv2.convertScaleAbs(left, alpha=3), cv2.COLOR_GRAY2BGR)
                    for p, up in zip(d["px"][on], upper[on]):
                        cv2.circle(view, tuple(int(v) for v in p.round()), 4, R.GREEN if up else (0, 160, 255), 1,
                                   cv2.LINE_AA)
                    x0, y0, x1, y1 = grow(meta["roi"][role], 40, left.shape)
                    crop = cv2.resize(view[y0:y1, x0:x1], (900, round(900 * (y1 - y0) / (x1 - x0))))
                    R.label(crop, f"kamera {role}, emitory {state}, {e / 1000:g} ms: {on.sum()} na betonu")
                    views.append(crop)

    print("\n  kam  emitory  exp ms  beton  horni  sum Z mm  rovinnost mm  chybne %")
    for r in rows:
        print(f"  {r['kamera']:^3s}  {r['emitory']:^7s}  {r['exposure_us'] / 1000:6.1f}  {r['beton']:5.0f}  {r['horni']:5.0f}"
              f"  {r['sum_z_mm']:8.2f}  {r['rovinnost_mm']:12.2f}  {r['chybne_pct']:8.1f}")
    dst = args.folder / "results" / "beton_tecky.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps({"poznamka": meta["note"], "thickness_mm": args.thickness, "kamery": info,
                               "tabulka": rows}, indent=2), encoding="utf-8")
    height = min(v.shape[0] for v in views)
    k = len(STATES)
    image = np.hstack([np.vstack([v[:height] for v in views[i:i + k]]) for i in (0, k)])
    out = ROOT / "vystupy" / args.folder.resolve().name
    out.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out / "beton_tecky.png"), image)
    print(f"\n{dst}\n{out / 'beton_tecky.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
