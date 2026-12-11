"""PIPELINE 3: mereni betonu dvema kamerami ve trech variantach emitoru: AB, jen A, jen B.
Expozice a oblasti objektu bere z p1, kalibraci z p2.

Pro kazdou polohu objektu (nazev se zada do konzole, objekt behem mereni stoji):
  1. par bez emitoru a kontrola, ze se kamery od kalibrace nepohnuly;
  2. AB: sviti obe kamery, --count paru;
  3. A: kamera A sviti, B zhasnuta;
  4. B: kamera A zhasnuta, B sviti;   (snimaji vzdy obe kamery)
  5. par bez emitoru a znovu kontrola pohybu;
  6. vyhodnoceni: sparovane tecky na objektu a sum hloubky stejne tecky mezi snimky pro kazdy stav emitoru.
S --interleave navic stridani AB, A, B snimek po snimku (vylouci pomalou zmenu v case).
Pak se da objekt posunout a zmerit dalsi poloha, prazdny nazev = konec.

Vystup: captures/<cas>_mereni_<nazev>/ (snimky, results/souhrn.json, kopie kalibrace results/calib_pair.json).
Nakonec vypise prikazy pro fit modelu.

Spusteni:
  python tools/p3_mereni.py
  python tools/p3_mereni.py -n 20 --note "blok 735 mm, na velke plose"
  python tools/p3_mereni.py --exposure 8                    jina expozice nez doporucena z p1
  python tools/p3_mereni.py --folder captures/<slozka>      jen znovu vyhodnotit
"""
import argparse
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

import rig2cam as R
from calib2cam import camera_geometry
from capture_meta import load_meta
from common import CAPTURES
from dots3d import ransac_plane

STATES = ("AB", "A", "B")
SAME_DOT_PX = 1.5


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    R.add_stream_args(p)
    p.add_argument("-n", "--count", type=int, default=10, help="paru na stav emitoru, vychozi: %(default)s")
    p.add_argument("--interleave", action="store_true", help="navic stridani variant snimek po snimku")
    p.add_argument("--exposure", type=float, help="ms, vychozi: doporucena z p1")
    p.add_argument("--setup", type=Path, help="setup.json, vychozi: nejnovejsi z p1")
    p.add_argument("--calib", type=Path, help="calib_pair.json, vychozi: nejnovejsi z p2")
    p.add_argument("--folder", type=Path, help="jen vyhodnotit ulozenou slozku")
    return p.parse_args()


def reference_frame(calib):
    """(slozka, zaznam) referencniho snimku sceny z p2, (slozka, None) kdyz neni."""
    folder = CAPTURES / calib.get("slozka", "")
    frames = load_meta(folder)["frames"] if (folder / "meta.json").exists() else []
    return folder, next((f for f in frames if f.get("step") == "reference"), None)


def check_shift(calib, folder, serials, rois, index):
    """Posun kamer proti referencnimu snimku z p2 ({role: (px, bodu)}), {} kdyz reference neni."""
    ref_folder, ref = reference_frame(calib)
    if ref is None:
        return {}
    return {role: R.camera_shift(R.read_left(ref_folder, s, ref["index"]), R.read_left(folder, s, index), rois[role])
            for role, s in zip("AB", serials)}


def depth_noise(frames):
    """Median smerodatne odchylky Z stejne tecky mezi snimky v mm; tecka musi byt aspon v 80 % snimku."""
    if len(frames) < 3 or not len(frames[0]["px"]):
        return None
    base = frames[0]["px"]
    z = np.full((len(frames), len(base)), np.nan)
    for k, f in enumerate(frames):
        if not len(f["px"]):
            continue
        dist = np.linalg.norm(base[:, None] - f["px"][None], axis=2)
        j = dist.argmin(1)
        ok = dist[np.arange(len(base)), j] < SAME_DOT_PX
        z[k, ok] = f["xyz"][j[ok], 2]
    seen = np.isfinite(z).sum(0) >= 0.8 * len(frames)
    return round(float(np.median(np.nanstd(z[:, seen], axis=0, ddof=1))), 2) if seen.any() else None


def floor_up(folder, meta, serial, index):
    """Normala nejvetsi roviny sceny ke kamere (smer 'nahoru' pro fit_stl.py --up)."""
    left, right = (cv2.imread(str(Path(folder) / f"{serial}_{n}_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)
                   for n in ("ir1", "ir2"))
    d = R.dots_in_roi(left, right, camera_geometry(meta["cameras"][serial]))
    if len(d["xyz"]) < 50:
        return None
    n, off, _ = ransac_plane(d["xyz"], 8)
    return (n if off > 0 else -n).round(4).tolist()


def evaluate(folder):
    folder = Path(folder)
    meta = load_meta(folder)
    serials, rois = list(meta["cameras"]), meta["roi"]
    frames = [f for f in meta["frames"] if f.get("step") in ("serie", "stridani")]
    R.warn_unsettled(frames)
    print(f"Vyhodnocuji {len(frames)} paru ...")
    data = {}
    for f in frames:
        for role, s in zip("AB", serials):
            left, right = (cv2.imread(str(folder / f"{s}_{n}_{f['index']:03d}.png"), cv2.IMREAD_GRAYSCALE)
                           for n in ("ir1", "ir2"))
            data.setdefault((f["step"], f["emitters"], role), []).append(
                R.dots_in_roi(left, right, camera_geometry(meta["cameras"][s]), rois[role]))
    rows = []
    print("\n  sekvence  emitory  kamera  tecek  (rozptyl)  sum Z mm  saturace %")
    for (step, state, role), v in data.items():
        n = [len(d["px"]) for d in v]
        row = {"sekvence": step, "emitory": state, "kamera": role, "paru": len(v),
               "sparovano": round(float(np.mean(n)), 1), "sparovano_sd": round(float(np.std(n)), 1),
               "sum_z_mm": depth_noise(v), "sat_pct": round(float(np.mean([d["sat_pct"] for d in v])), 2)}
        rows.append(row)
        noise = "-" if row["sum_z_mm"] is None else f"{row['sum_z_mm']:.2f}"
        print(f"  {step:9s} {state:^7s} {role:^7s} {row['sparovano']:6.0f}  {row['sparovano_sd']:8.1f}  {noise:>8s}"
              f"  {row['sat_pct']:9.2f}")
    first = next(f["index"] for f in frames if f["emitters"] == "AB")
    up = {role: floor_up(folder, meta, s, first) for role, s in zip("AB", serials)}
    out = {"slozka": folder.name, "kamery": dict(zip("AB", serials)), "roi": rois, "up": up, "stavy": rows,
           "indexy": {f"{step}_{s}": [f["index"] for f in frames if f["step"] == step and f["emitters"] == s]
                      for step in ("serie", "stridani") for s in STATES if any(f["step"] == step for f in frames)},
           "posun_kamer": meta.get("posun_kamer")}
    dst = folder / "results" / "souhrn.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Souhrn: {dst}")
    print("\nFit modelu (index = par; zde prvni par AB, dalsi indexy v souhrn.json):")
    for role, s in zip("AB", serials):
        if up[role]:
            print(f"  python tools/experimental/fit_stl.py {folder.as_posix()} --serial {s} --index {first} "
                  f"--suffix _{role} --bbox {','.join(str(v) for v in rois[role])} "
                  f"--up={','.join(str(v) for v in up[role])} --model-up z --refine 0 --weight-z0 800 --iso 3,40 "
                  f"--shifts=-150,-100,-50,0,50,100,150 --zmin {R.ZMIN_MM} --model test_object/mesh_v2026_osy.stl")
    print(f"  python tools/experimental/fit_2cam.py {folder.as_posix()} {folder.as_posix()} --fit-suffix _A "
          f"--fit-suffix-b _B --index {first} --calib {folder.as_posix()}/results/calib_pair.json "
          "--model test_object/mesh_v2026_osy.stl")
    return out


def measure(cams, args, name, setup, calib, calib_path):
    """Jedna poloha objektu. Vraci slozku, nebo None kdyz uzivatel po varovani o pohybu prerusil."""
    from capture_2cam import Session, run_plan
    serials = [c.serial for c in cams]
    args.test = f"mereni_{name}"
    session = Session(args, cams)
    session.meta.update(roi=setup["roi"], poloha=name, kalibrace=str(calib_path), setup=setup["slozka"])
    exposure = args.exposure_us
    session.write()
    (session.folder / "results").mkdir()
    (session.folder / "results" / "calib_pair.json").write_text(json.dumps(calib, indent=2), encoding="utf-8")
    shifts = session.meta["posun_kamer"] = {}
    # stejna expozice a gain jako reference z p2, jinak je snimek bez emitoru ve tme cerny
    ref = reference_frame(calib)[1]
    dark = ref["cameras"][serials[0]]["settings"] if ref else {"exposure": 15000, "gain": args.gain}
    dark_args = argparse.Namespace(**{**vars(args), "gain": dark["gain"]})

    def still(moment):
        run_plan(cams, session, ["0"], dark_args, dark["exposure"], step=f"bez_emitoru_{moment}")
        shift = check_shift(calib, session.folder, serials, setup["roi"], len(session.frames) - 1)
        shifts[moment] = shift
        session.write()
        if not shift:
            print("Pohyb kamer nelze overit: ke kalibraci chybi referencni snimek.")
        return R.report_shift(f"Kontrola ({moment})", shift)

    if still("pred") and input("Kamery se od kalibrace pohnuly. Spravne je zopakovat p2. Presto merit? [a/N] ") != "a":
        return None
    run_plan(cams, session, [s for s in STATES for _ in range(args.count)], args, exposure, step="serie")
    if args.interleave:
        run_plan(cams, session, [s for _ in range(args.count) for s in STATES], args, exposure, step="stridani")
    if still("po"):
        print("POZOR: kamery se behem mereni pohnuly, data z teto polohy nejsou spolehliva.")
    return session.folder


def main():
    args = parse_args()
    if args.folder:
        evaluate(args.folder)
        return 0
    setup, setup_path = R.load_setup(args, args.setup)
    if not setup:
        print("Chybi setup.json, nejdriv spust python tools/p1_viditelnost.py", file=sys.stderr)
        return 1
    calib_path = args.calib or R.latest("calib_pair.json", "*_kalibrace")
    if calib_path is None:
        print("Chybi kalibrace, nejdriv spust python tools/p2_kalibrace.py", file=sys.stderr)
        return 1
    calib = json.loads(Path(calib_path).read_text(encoding="utf-8"))
    if "vysledek" not in calib:
        print(f"Kalibrace {calib_path} se nepovedla, zopakuj p2.", file=sys.stderr)
        return 1
    if calib.get("kamery", setup["kamery"]) != setup["kamery"]:
        print("Kalibrace a setup maji jine kamery nebo prohozene role A a B, zopakuj p2.", file=sys.stderr)
        return 1
    args.exposure_us = round(args.exposure * 1000) if args.exposure else setup["exposure_us"]
    print(f"Setup: {setup_path}\nKalibrace: {calib_path}")
    if not calib.get("v_poradku", True):
        print("POZOR: tato kalibrace neprosla kontrolou.")
    print(f"Expozice {args.exposure_us / 1000:g} ms, gain {args.gain}, laser {args.laser_power} mW")

    from capture_2cam import SETTLE_FRAMES, close_pair, grab, open_pair
    from common import camera_info
    try:
        cams = open_pair(args)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    folders = []
    try:
        R.check_usb([camera_info(c.dev) for c in cams])
        grab(cams, skip=SETTLE_FRAMES)
        while True:
            name = input("\nNazev polohy objektu (napr. p1), prazdny = konec: ").strip()
            if not name:
                break
            folder = measure(cams, args, re.sub(r"[^A-Za-z0-9_-]+", "_", name), setup, calib, calib_path)
            if folder is None:
                break
            folders.append(folder)
            print("Zmereno, objekt muzes presunout (kamery ne).")
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
    finally:
        close_pair(cams)
    for folder in folders:
        print(f"\n=== {folder.name}")
        evaluate(folder)
    return 0 if folders else 1


if __name__ == "__main__":
    sys.exit(main())
