"""PIPELINE 1: viditelnost vzoru a expozice pro dve pevne kamery. Objekt lezi na miste mereni.

Prubeh (vse v jednom spusteni):
  1. kontrola kamer (USB 3, seriova cisla);
  2. zivy nahled obou kamer: namirit tak, aby obe videly cely objekt.  a / b = emitor A / B,
     + / - = expozice, saturace je cervena,  q = pokracovat;
  3. v kazde kamere oznacit mysi obdelnik kolem objektu (Enter = potvrdit, c = znovu);
  4. samo: emitory AB, A, B x vsechny expozice, z kazde kombinace --count paru, nakonec par bez emitoru;
  5. samo: pocet sparovanych tecek na objektu, saturace, doporucena expozice (nejkratsi, ktera ma ve vsech
     stavech emitoru a obou kamerach aspon 95 % nejlepsiho poctu tecek a malo saturovanych tecek).

Vystup: captures/<cas>_viditelnost/results/setup.json (kamery, oblasti, expozice; ctou ho p2 a p3) a
vystupy/<cas>_viditelnost/prehled.png.

Spusteni:
  python tools/p1_viditelnost.py --note "kamery na rameni, vyska ... mm"
  python tools/p1_viditelnost.py --folder captures/<cas>_viditelnost     jen znovu vyhodnotit ulozena data
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

import rig2cam as R
from calib2cam import camera_geometry
from capture_meta import load_meta
from common import ROOT

STATES = ("AB", "A", "B")
MAX_SAT_PCT = 5.0  # nejvys tolik % tecek na objektu smi mit saturovany vrchol
KEEP = 0.95


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    R.add_stream_args(p)
    p.add_argument("--exposures", default="4,6,8,12,17,24", help="ms, vychozi: %(default)s")
    p.add_argument("-n", "--count", type=int, default=2, help="paru na kombinaci, vychozi: %(default)s")
    p.add_argument("--folder", type=Path, help="jen vyhodnotit ulozenou slozku")
    return p.parse_args()


def select_roi(image, role):
    """Obdelnik objektu (x0, y0, x1, y1). Prazdny vyber se opakuje: p3 oblast pouziva jako vyrez pro fit."""
    name = f"Kamera {role}: oznac objekt, Enter = potvrdit, c = znovu"
    bright = cv2.convertScaleAbs(image, alpha=min(3.0, 110 / max(image.mean(), 1)))
    while True:
        cv2.namedWindow(name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(name, image.shape[1], image.shape[0])
        x, y, w, h = (int(v) for v in cv2.selectROI(name, bright, showCrosshair=False))
        cv2.destroyWindow(name)
        if w > 20 and h > 20:
            print(f"Kamera {role}: oblast objektu {w} x {h} px")
            return [x, y, x + w, y + h]
        print(f"Kamera {role}: nic neoznaceno, tahni mysi obdelnik kolem objektu a potvrd Enterem")


def capture(args):
    from capture_2cam import Session, close_pair, grab, open_pair, preview, run_plan, switch_emitters
    from common import camera_info
    args.test, args.exposure = "viditelnost", 12000
    exposures = [round(float(v) * 1000) for v in args.exposures.split(",")]
    if max(exposures) > 1e6 / args.fps:
        raise RuntimeError(f"Expozice {max(exposures) / 1000:g} ms je delsi nez snimek pri {args.fps} fps, "
                           "zkrat --exposures nebo sniz --fps na 15.")
    cams = open_pair(args)
    session = None
    try:
        R.check_usb([camera_info(c.dev) for c in cams])
        session = Session(args, cams)
        print("Nahled: namir kamery, q = pokracovat")
        preview(cams, session, args)
        switch_emitters(cams, "AB", args.exposure, args)
        rois = {role: select_roi(left, role) for role, (left, _) in zip("AB", R.images(grab(cams)))}
        session.meta["roi"] = rois
        for exposure in exposures:
            run_plan(cams, session, [s for s in STATES for _ in range(args.count)], args, exposure, step="expozice",
                     exposure_us=exposure)
        run_plan(cams, session, ["0"], args, 12000, step="bez_emitoru")
    finally:
        close_pair(cams)
        cv2.destroyAllWindows()
        if session:
            session.write()
    return session.folder


def choose(table, exposures):
    """Nejkratsi expozice, ktera je ve vsech stavech a kamerach blizko nejlepsiho poctu tecek bez saturace."""
    best = {}
    for (state, role, _), v in table.items():
        best[state, role] = max(best.get((state, role), 1), v["sparovano"])
    score = {}
    for e in exposures:
        rows = [(v["sparovano"] / best[s, r], v["sat_pct"]) for (s, r, x), v in table.items() if x == e]
        score[e] = (min(a for a, _ in rows), max(b for _, b in rows))
    allowed = {e: s for e, (s, sat) in score.items() if sat <= MAX_SAT_PCT}
    warning = None if allowed else "vsechny expozice saturuji, zkus kratsi --exposures"
    allowed = allowed or {min(exposures): score[min(exposures)][0]}
    top = max(allowed.values())
    return min(e for e, s in allowed.items() if s >= KEEP * top), warning


def evaluate(folder):
    meta = load_meta(folder)
    serials = list(meta["cameras"])
    rois = meta["roi"]
    frames = [f for f in meta["frames"] if f.get("step") == "expozice"]
    exposures = sorted({f["exposure_us"] for f in frames})
    R.warn_unsettled(frames)
    print(f"Vyhodnocuji {len(frames)} paru ...")
    raw, sample = {}, {}
    for f in frames:
        for role, s in zip("AB", serials):
            left, right = (cv2.imread(str(Path(folder) / f"{s}_{n}_{f['index']:03d}.png"), cv2.IMREAD_GRAYSCALE)
                           for n in ("ir1", "ir2"))
            d = R.dots_in_roi(left, right, camera_geometry(meta["cameras"][s]), rois[role])
            key = (f["emitters"], role, f["exposure_us"])
            raw.setdefault(key, []).append((d["detekovano"], len(d["px"]), d["vyska"], d["sat_pct"]))
            sample[key] = (left, d["px"])
    table = {k: dict(zip(("detekovano", "sparovano", "vyska", "sat_pct"), np.mean(v, axis=0).round(1).tolist()))
             for k, v in raw.items()}
    exposure, warning = choose(table, exposures)

    print("\nSparovane tecky na objektu (v zavorce % saturovanych), * = doporucena expozice")
    cols = [(s, r) for s in STATES for r in "AB"]
    print("  exp ms " + "".join(f"{'emitory ' + s + ' / kam ' + r:>20}" for s, r in cols))
    for e in exposures:
        cells = "".join(f"{table[s, r, e]['sparovano']:>12.0f} ({table[s, r, e]['sat_pct']:4.1f})" for s, r in cols)
        print(f"{'*' if e == exposure else ' '} {e / 1000:6.1f} {cells}")
    if warning:
        print("POZOR:", warning)
    if exposure == max(exposures):
        print("POZOR: nejlepsi je nejdelsi expozice, pridej delsi (pri --fps 15 jde az 60 ms).")
    for role in "AB":
        n = {s: table[s, role, exposure]["sparovano"] for s in STATES}
        print(f"Kamera {role}: tecek pri AB {n['AB']:.0f}, jen A {n['A']:.0f}, jen B {n['B']:.0f}")
        if max(n.values()) < 100:
            print(f"  POZOR: kamera {role} ma na objektu malo tecek (pod 100), zkontroluj namireni a vzdalenost.")

    opts = frames[0]["cameras"][serials[0]]["settings"]
    setup = {"slozka": Path(folder).name, "kamery": dict(zip("AB", serials)), "roi": rois, "exposure_us": exposure,
             "gain": int(opts.get("gain", 16)), "laser_power": int(opts.get("laser_power", 360)),
             "tabulka": [{"emitory": s, "kamera": r, "exposure_us": e, **v} for (s, r, e), v in sorted(table.items())]}
    dst = Path(folder) / "results" / "setup.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps(setup, indent=2), encoding="utf-8")

    rows = []
    for state in STATES:
        row = []
        for role in "AB":
            left, px = sample[state, role, exposure]
            view = cv2.cvtColor(cv2.convertScaleAbs(left, alpha=1.5), cv2.COLOR_GRAY2BGR)
            for x, y in px:
                cv2.circle(view, (round(x), round(y)), 3, R.GREEN, 1, cv2.LINE_AA)
            x0, y0, x1, y1 = rois[role]
            cv2.rectangle(view, (x0, y0), (x1 - 1, y1 - 1), (0, 200, 255), 2)
            R.label(view, f"kamera {role}, emitory {state}, {exposure / 1000:g} ms: {len(px)} sparovanych tecek",
                    scale=1.0)
            row.append(view)
        rows.append(np.hstack(row))
    out = ROOT / "vystupy" / Path(folder).name
    out.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out / "prehled.png"), np.vstack(rows))
    print(f"\nDoporucena expozice {exposure / 1000:g} ms ulozena do {dst}\nObrazek: {out / 'prehled.png'}")
    return setup


def main():
    args = parse_args()
    try:
        if args.folder is None:
            args.gain, args.laser_power = args.gain or 16, args.laser_power or 360
            args.format, args.width, args.height = "y8", 1280, 800
            args.folder = capture(args)
            print("Data:", args.folder)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    evaluate(args.folder)
    print("Dalsi krok: python tools/p2_kalibrace.py  (kamerami uz nehybat)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
