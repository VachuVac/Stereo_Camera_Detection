"""PIPELINE 2: vzajemna poloha dvou pevnych kamer z desky ChArUco (vychozi A3, 11 x 8 poli po 32 mm).

Deska se drzi v ruce nebo opre tak, aby ji CELOU videly obe kamery; emitory jsou zhasnute. Kamery nejsou hardwarove
synchronizovane, proto se par ulozi sam, az kdyz se deska v obou kamerach prestane hybat. Pak je potreba desku
posunout nebo naklonit jinam. Prsty nesmi zakryvat pole desky.

Prubeh:
  1. nahled bez desky: mezernik = ulozit referencni snimek sceny (p3 podle nej pozna, jestli se kamery pohnuly);
  2. prikladat desku do ruznych mist a naklonu (cil --target poloh). Klavesy: + / - expozice, s = ulozit hned,
     z = zahodit posledni polohu, q = hotovo;
  3. samo: spolecny fit vsech poloh, kontroly a verdikt.

Vystup: captures/<cas>_kalibrace/ a v ni results/calib_pair.json (cte ho p3 a fit_2cam.py).

Spusteni:
  python tools/p2_kalibrace.py                        deska A3, pole 32 mm
  python tools/p2_kalibrace.py --square-mm 32.05      zmereny rozmer pole (delsi strana / 11)
  python tools/p2_kalibrace.py --board A4             mala deska 9 x 6 poli po 29 mm
Vypocet znovu z ulozenych dat: python tools/calib2cam.py captures/<cas>_kalibrace
"""
import argparse
import sys
import time

import cv2
import numpy as np

import rig2cam as R
from calib2cam import C, calibrate_folder, print_report
from capture_2cam import EXPOSURE_STEP, Session, close_pair, grab, open_pair, set_emitters
from common import BOARDS, SETTLE_FRAMES, camera_info

WINDOW = "Kalibrace: kamera A | kamera B"
STILL_FRAMES = 3       # tolik detekci po sobe bez pohybu
NEW_POSE_PX = 40       # o tolik se musi deska pohnout aspon v jedne kamere, aby to byla nova poloha


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    R.add_stream_args(p)
    p.add_argument("--board", choices=BOARDS, default="A3", help="vychozi: %(default)s")
    p.add_argument("--square-mm", type=float, help="zmereny rozmer pole, vychozi podle --board")
    p.add_argument("--exposure", type=float, default=15, help="ms, vychozi: %(default)s")
    p.add_argument("--target", type=int, default=15, help="cilovy pocet poloh, vychozi: %(default)s")
    p.add_argument("--still-px", type=float, default=0.4, help="deska stoji, kdyz se rohy hybou mene, vychozi: %(default)s")
    return p.parse_args()


def motion(a, b):
    """Stredni posun rohu v px; poradi rohu se mezi detekcemi muze otocit."""
    return min(float(np.linalg.norm(a - g, axis=2).mean()) for g in C.orderings(b))


class StillBoard:
    """Pozna, ze deska v obou kamerach stoji a ze je to nova poloha."""

    def __init__(self, still_px):
        self.still_px = still_px
        self.last, self.held, self.count = None, None, 0
        self.saved = []

    def update(self, corners, pairs):
        """corners: [rohy A, rohy B] nebo None. Vraci (stav, dvojice k ulozeni nebo None)."""
        if any(c is None for c in corners):
            seen = "".join(r for r, c in zip("AB", corners) if c is not None)
            self.last, self.count = None, 0
            return (f"desku vidi jen {seen}" if seen else "deska neni videt"), None
        steady = self.last is not None and all(motion(a, b) < self.still_px for a, b in zip(self.last, corners))
        self.count = self.count + 1 if steady else 0
        ready, self.held = self.held, pairs  # ulozi se snimek PRED posledni detekci: pred nim i po nem deska stala
        self.last = corners
        if not steady:
            return "deska se hybe", None
        if any(all(motion(a, b) < NEW_POSE_PX for a, b in zip(old, corners)) for old in self.saved):
            return "ULOZENO, posun desku jinam", None
        if self.count < STILL_FRAMES:
            return "drz ...", None
        self.saved.append(corners)
        return "ULOZENO, posun desku jinam", ready


def draw(view, offset, corners, color, radius):
    for x, y in corners.reshape(-1, 2):
        cv2.circle(view, (int(x) + offset, int(y)), radius, color, -1, cv2.LINE_AA)


def key_exposure(key, exposure, fps):
    if key == ord("+"):
        return min(round(exposure * EXPOSURE_STEP), round(1e6 / fps))
    if key == ord("-"):
        return max(round(exposure / EXPOSURE_STEP), 100)
    return exposure


def closed():
    return cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1


def collect(cams, session, args, spec):
    """Referencni snimek a polohy desky. Vraci pocet ulozenych poloh."""
    shape = (spec["squares"][0] - 1, spec["squares"][1] - 1)
    exposure = round(args.exposure * 1000)
    set_emitters(cams, "0", exposure, args)
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, args.width, args.height // 2)
    grab(cams, skip=SETTLE_FRAMES)
    print("1) Uklid desku a ruce ze zaberu, mezernik = ulozit referencni snimek sceny")
    tracker, reference, flash = StillBoard(args.still_px), False, 0.0
    while True:
        pairs = grab(cams)
        left = [im[0] for im in R.images(pairs)]
        view = cv2.cvtColor(np.hstack(left), cv2.COLOR_GRAY2BGR)
        save = None
        if reference:
            corners = [C.find_corners(im, shape=shape) for im in left]
            state, save = tracker.update(corners, pairs)
            for old in tracker.saved:
                for i in range(2):
                    draw(view, i * args.width, old[i], (160, 110, 0), 2)
            for i, g in enumerate(corners):
                if g is not None:
                    draw(view, i * args.width, g, R.GREEN, 4)
            text = f"poloh {len(tracker.saved)} / {args.target}   {state}   exp {exposure / 1000:.1f} ms   q = hotovo"
        else:
            corners, text = [None, None], "BEZ DESKY: mezernik = referencni snimek, + / - expozice"
        if save is not None:
            flash = time.monotonic()
        R.label(view, text, (20, 60), R.GREEN if time.monotonic() - flash < 0.7 else R.WHITE, 1.6)
        cv2.imshow(WINDOW, view)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27) or closed():
            return len(tracker.saved)
        if not reference:
            if key == ord(" "):
                session.save(pairs, "0", step="reference")
                reference = True
                print(f"2) Prikladej desku, cil {args.target} poloh: cela v obou kamerach, ruzna mista a naklony")
        elif key == ord("s") and save is None and None not in corners:
            tracker.saved.append(corners)
            save = pairs
        elif key == ord("z") and tracker.saved:
            tracker.saved.pop()
            last = [f for f in session.frames if f["step"] == "deska"][-1]
            last["step"] = "zahozeno"  # surova data zustavaji, jen se nepouziji
            session.write()
            print(f"poloha {last['index']:03d} zahozena")
        if save is not None:
            record = session.save(save, "0", step="deska")
            print(f"poloha {len(tracker.saved)}: par {record['index']:03d}")
        changed = key_exposure(key, exposure, args.fps)
        if changed != exposure:
            exposure = changed
            set_emitters(cams, "0", exposure, args)


def main():
    args = parse_args()
    R.load_setup(args)
    args.test = "kalibrace"
    spec = {**BOARDS[args.board], "squares": list(BOARDS[args.board]["squares"])}
    if args.square_mm:
        spec["square_mm"] = args.square_mm
    print(f"Deska {args.board}: {spec['squares'][0]} x {spec['squares'][1]} poli, pole {spec['square_mm']} mm")
    try:
        cams = open_pair(args)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    session = None
    try:
        R.check_usb([camera_info(c.dev) for c in cams])
        session = Session(args, cams)
        session.meta["deska"] = spec
        count = collect(cams, session, args, spec)
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        count = sum(f.get("step") == "deska" for f in session.frames) if session else 0
    finally:
        close_pair(cams)
        cv2.destroyAllWindows()
        if session:
            session.write()
    print(f"Ulozeno {count} poloh do {session.folder if session else '-'}")
    if not count:
        return 1
    print("Pocitam ...")
    out = calibrate_folder(session.folder)
    print_report(out)
    if out.get("v_poradku"):
        print("Dalsi krok: python tools/p3_mereni.py  (kamerami nehybat)")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
