"""PIPELINE 5: souvisle snimani (video) otaceneho bloku obema kamerami, emitory sviti porad obe.

Prubeh:
  1. blok stoji v pocatecni poloze: jasny par bez emitoru (deska ChArUco, stejne jako p4_otaceni.py);
  2. nahled, mezernik = start zaznamu, pak pomalu a plynule otacet; mezernik nebo q = konec (nejdele --seconds);
  3. blok stoji v koncove poloze: druhy jasny par. Skript vypise ztracene snimky a casovy posun kamer.

Nejvyssi rozliseni IR u D457 je 1280x800, Y8 pri 30 FPS. Kamery nejsou hardwarove synchronizovane: L a P jedne
kamery jsou soucasne, A a B se lisi az o jeden snimek, proto je u kazdeho snimku cas (timestamp_ms).
Rozmazani pohybem: konec bloku (370 mm od osy) se pri 4 st/s a 12 ms posune o 0,3 mm.

Vystup: captures/<cas>_video_<nazev>/ se stejnymi nazvy PNG jako ostatni mereni, snimky zaznamu maji v meta.json
step = video (jen cisla snimku a casy, nastaveni je u kamery), jasne pary step = deska.

Spusteni:
  python tools/p5_video.py --note "od -60 do 60 st"
  python tools/p5_video.py rychle --fps 15 --exposure 8 --seconds 30
"""
import argparse
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

import rig2cam as R
from capture_2cam import Session, close_pair, grab, open_pair, run_plan, switch_emitters
from common import BOARDS, IR_OPTIONS, SETTLE_FRAMES, camera_info, posun_snimku, read_options

WINDOW = "Video: kamera A | kamera B"
WRITERS = 8
MAX_WAITING = 1200  # obrazu ve fronte na zapis (~1,2 GB); kdyz se naplni, ceka se a snimky se ztrati (vypise se)
SHOW_EVERY = 5


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("name", nargs="?", default="otaceni", help="nazev do jmena slozky, vychozi: %(default)s")
    R.add_stream_args(p)
    p.add_argument("--exposure", type=float, help="ms, vychozi: doporucena z p1")
    p.add_argument("--seconds", type=float, default=120, help="nejdelsi zaznam, vychozi: %(default)s")
    p.add_argument("--bright-exposure", type=float, default=60, help="ms bez emitoru, vychozi: %(default)s")
    p.add_argument("--bright-gain", type=int, default=16, help="gain bez emitoru, vychozi: %(default)s")
    return p.parse_args()


class Writer:
    """Zapis PNG na pozadi, aby snimani necekalo na disk."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(WRITERS)
        self.free = threading.Semaphore(MAX_WAITING)
        self.failed = []

    def _write(self, path, image):
        try:
            if not cv2.imwrite(str(path), image, [cv2.IMWRITE_PNG_COMPRESSION, 1]):
                self.failed.append(path.name)
        finally:
            self.free.release()

    def put(self, path, image):
        self.free.acquire()
        self.pool.submit(self._write, path, image)

    def close(self):
        self.pool.shutdown(wait=True)


def record(cams, session, args):
    """Nahled a zaznam. Vraci seznam snimku videa; prazdny, kdyz uzivatel skoncil pred startem."""
    frames, writer, start, shown = [], Writer(), None, 0
    first = len(session.frames)
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, args.width, args.height // 2)
    print("MEZERNIK = start zaznamu, pak otacej; mezernik nebo q = konec")
    try:
        while True:
            pairs = grab(cams)
            if start is not None:
                index = first + len(frames)
                rec = {"index": index, "emitters": "AB", "step": "video", "cameras": {}}
                for cam, pair in zip(cams, pairs):
                    rec["cameras"][cam.serial] = {}
                    for name, frame in zip(("ir1", "ir2"), pair):
                        writer.put(session.folder / f"{cam.serial}_{name}_{index:03d}.png",
                                   np.asanyarray(frame.get_data()).copy())
                        rec["cameras"][cam.serial][name] = {"frame_number": frame.get_frame_number(),
                                                            "timestamp_ms": frame.get_timestamp()}
                rec["posun_ms"] = posun_snimku(pairs[0][0].get_timestamp(), pairs[1][0].get_timestamp(), args.fps)
                frames.append(rec)
                session.frames.append(rec)
                if time.monotonic() - start > args.seconds:
                    print("Nejdelsi doba zaznamu vyprsela.")
                    return frames
            shown += 1
            if shown % SHOW_EVERY:
                continue
            view = cv2.cvtColor(np.hstack([np.asanyarray(left.get_data())[::2, ::2] for left, _ in pairs]),
                                cv2.COLOR_GRAY2BGR)
            view = cv2.convertScaleAbs(view, alpha=2)
            R.label(view, "MEZERNIK = start" if start is None else
                    f"ZAZNAM {time.monotonic() - start:.0f} s   mezernik = konec", (20, 40),
                    R.WHITE if start is None else R.RED, 1.2)
            cv2.imshow(WINDOW, view)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                return frames
            if key == ord(" "):
                if start is not None:
                    return frames
                start = time.monotonic()
                print("Zaznam bezi ...")
    finally:
        cv2.destroyAllWindows()
        print("Dopisuji snimky na disk ...")
        writer.close()
        if writer.failed:
            print(f"POZOR: {len(writer.failed)} obrazu se neulozilo (plny disk?), prvni {writer.failed[0]}")


def lost_frames(numbers):
    """Kolik snimku chybi v rade cisel snimku."""
    return int(numbers[-1] - numbers[0] + 1 - len(numbers))


def report(frames, serials):
    if len(frames) < 2:
        return
    times = {}
    for role, s in zip("AB", serials):
        left = [f["cameras"][s]["ir1"] for f in frames]
        times[role] = np.array([v["timestamp_ms"] for v in left])
        seconds = (times[role][-1] - times[role][0]) / 1000
        print(f"Kamera {role}: {len(left)} paru za {seconds:.1f} s = {(len(left) - 1) / seconds:.1f} FPS, "
              f"ztraceno {lost_frames([v['frame_number'] for v in left])}")
    shift = np.abs(times["A"] - times["B"])
    print(f"Casovy posun A-B: median {np.median(shift):.1f} ms, nejvic {shift.max():.1f} ms")


def main():
    args = parse_args()
    setup, _ = R.load_setup(args)
    exposure = round(args.exposure * 1000) if args.exposure else setup.get("exposure_us", 12000)
    if exposure > 1e6 / args.fps:
        print(f"Expozice {exposure / 1000:g} ms je na {args.fps} FPS moc dlouha.", file=sys.stderr)
        return 1
    args.test = f"video_{args.name}"
    bright = argparse.Namespace(**{**vars(args), "gain": args.bright_gain})
    bright_us = round(args.bright_exposure * 1000)
    try:
        cams = open_pair(args)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    session, frames, code = None, [], 0
    try:
        R.check_usb([camera_info(c.dev) for c in cams])
        grab(cams, skip=SETTLE_FRAMES)
        session = Session(args, cams)
        session.meta["deska"] = {**BOARDS["A3"], "squares": list(BOARDS["A3"]["squares"])}
        run_plan(cams, session, ["0"], bright, bright_us, step="deska")
        switch_emitters(cams, "AB", exposure, args)
        for cam in cams:
            session.meta["cameras"][cam.serial]["video_settings"] = read_options(cam.sensor, IR_OPTIONS)
        frames = record(cams, session, args)
        if frames:
            print("Nehybej blokem, snimam koncovou polohu ...")
            run_plan(cams, session, ["0"], bright, bright_us, step="deska")
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        code = 1
    finally:
        close_pair(cams)
        if session:
            session.write()
    if not frames:
        print("Zadny zaznam.")
        return 1
    print(f"Ulozeno {len(frames)} snimku videa do {session.folder}")
    report(frames, list(session.meta["cameras"]))
    return code


if __name__ == "__main__":
    sys.exit(main())
