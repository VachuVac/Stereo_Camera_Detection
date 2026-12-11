"""PIPELINE 4: blok na otocne stolicce, za nim stojici deska ChArUco. Jedno spusteni = jeden uhel natoceni.

Nic se neoznacuje a nekresli, jen se snima (scena musi stat):
  1. jasny par bez emitoru (dlouha expozice): deska ChArUco a hrany bloku;
  2. tecky: --count paru pro kazdy stav emitoru AB, A, B, expozice doporucena z p1;
  3. jasny par bez emitoru znovu: kontrola, ze se behem snimani nic nepohnulo.
Nakonec vypise, ktera kamera vidi celou desku. Vystup: captures/<cas>_otaceni_<uhel>/ (jasne pary maji
step = deska, takze je umi precist calib2cam.py) a vystupy/<slozka>/jasny.png.

Spusteni:
  python tools/p4_otaceni.py 0
  python tools/p4_otaceni.py 10 --note "kompas 10 st"
  python tools/p4_otaceni.py -10
"""
import argparse
import sys

import cv2
import numpy as np

import rig2cam as R
from calib2cam import camera_geometry, observe
from capture_2cam import Session, close_pair, grab, open_pair, run_plan
from common import BOARDS, ROOT, SETTLE_FRAMES, camera_info

STATES = ("AB", "A", "B")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("angle", type=float, help="natoceni stolicky ve stupnich (priblizne), 0 = kolmo na kamery")
    R.add_stream_args(p)
    p.add_argument("-n", "--count", type=int, default=10, help="paru na stav emitoru, vychozi: %(default)s")
    p.add_argument("--exposure", type=float, help="ms pro tecky, vychozi: doporucena z p1")
    p.add_argument("--bright-exposure", type=float, default=60, help="ms bez emitoru, vychozi: %(default)s")
    p.add_argument("--bright-gain", type=int, default=16, help="gain bez emitoru, vychozi: %(default)s")
    return p.parse_args()


def report(session, spec):
    """Deska v obou jasnych parech, posun mezi nimi a obrazek k prohlednuti."""
    folder, meta = session.folder, session.meta
    bright = [f["index"] for f in session.frames if f["step"] == "deska"]
    views, shifts = [], {}
    for role, (serial, cam) in zip("AB", meta["cameras"].items()):
        seen = []
        for i in bright:
            pair = [cv2.imread(str(folder / f"{serial}_{n}_{i:03d}.png"), cv2.IMREAD_GRAYSCALE) for n in ("ir1", "ir2")]
            seen.append(observe(*pair, *camera_geometry(cam), spec))
        print(f"Kamera {role}: deska " + ("nalezena" if None not in seen else "NENALEZENA"))
        left = [R.read_left(folder, serial, i) for i in bright]
        shifts[role] = R.camera_shift(*left)
        view = cv2.cvtColor(left[0], cv2.COLOR_GRAY2BGR)
        if seen[0]:
            for x, y in seen[0]["pl"]:
                cv2.circle(view, (round(x), round(y)), 3, R.GREEN, -1, cv2.LINE_AA)
        views.append(view)
    if R.report_shift("Behem snimani", shifts):
        print("Neco se pohnulo, zopakuj tento uhel.")
    dst = ROOT / "vystupy" / folder.name / "jasny.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst), np.hstack(views))
    print(f"Obrazek: {dst}")


def main():
    args = parse_args()
    setup, _ = R.load_setup(args)
    exposure = round(args.exposure * 1000) if args.exposure else setup.get("exposure_us", 12000)
    args.test = f"otaceni_{args.angle:g}"
    spec = {**BOARDS["A3"], "squares": list(BOARDS["A3"]["squares"])}
    bright = argparse.Namespace(**{**vars(args), "gain": args.bright_gain})
    try:
        cams = open_pair(args)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    try:
        R.check_usb([camera_info(c.dev) for c in cams])
        grab(cams, skip=SETTLE_FRAMES)
        session = Session(args, cams)
        session.meta.update(deska=spec, uhel_st=args.angle)
        run_plan(cams, session, ["0"], bright, round(args.bright_exposure * 1000), step="deska")
        run_plan(cams, session, [s for s in STATES for _ in range(args.count)], args, exposure, step="serie")
        run_plan(cams, session, ["0"], bright, round(args.bright_exposure * 1000), step="deska")
    except RuntimeError as e:
        print(f"Stream se prerusil, zopakuj tento uhel: {e}", file=sys.stderr)
        return 1
    finally:
        close_pair(cams)
    R.warn_unsettled(session.frames)
    print(f"Ulozeno {len(session.frames)} paru do {session.folder}")
    report(session, spec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
