"""Snimani IR paru ze dvou D457 najednou, emitor kazde kamery rizeny zvlast.

Kamery A a B (--serials A,B, vychozi: pripojene dve serazene podle serioveho cisla, role se tedy neprohodi). Stav emitoru:
  AB = sviti obe, A = jen A, B = jen B, 0 = zadny.
Vzor kterehokoli projektoru je textura pro stereo obou kamer: kazda kamera pocita hloubku ze svych dvou
IR snimku, vlastni projektor nepotrebuje. Test ruseni proto porovnava stavy AB, A, B na stejne scene.

Dva rezimy:
1) Nahled (--preview): levy IR kamery A | levy IR kamery B. Klavesy:
     a / b   emitor A / B zap/vyp        + / -   expozice obou x1,4 / /1,4
     s       ulozit par z obou kamer      q / Esc konec
2) Serie: pro kazdy stav emitoru N paru z obou kamer.
   --order series:     AB AB AB ... A A A ... B B B ...
   --order interleave: AB A B AB A B ... (stridani snimek po snimku)

Vystup podle docs/DATA.md: captures/<cas>_<test>/<serial>_ir1_<index>.png a _ir2_ pro obe kamery;
stejny index = obe kamery ve stejnem stavu emitoru. meta.json: obe kamery s tovarni kalibraci, u snimku stav
emitoru, nastaveni a metadata obou kamer. Kamery nejsou hardwarove synchronizovane (snimky tesne po sobe),
scena musi stat.

Spusteni:
  python tools/capture_2cam.py --preview
  python tools/capture_2cam.py --test ruseni --emitters AB,A,B -n 10
  python tools/capture_2cam.py --test stridani --emitters A,B --order interleave -n 10
  python tools/capture_2cam.py --serials 342622302764,<druhe> --test charuco --emitters 0 -n 1 --preview
"""
import argparse
import json
import sys
import time
from datetime import datetime
from types import SimpleNamespace

import cv2
import numpy as np
import pyrealsense2 as rs

from common import (IR_FORMATS, IR_OPTIONS, SETTLE_FRAMES, TEMPERATURES, apply_ir, camera_info, find_device,
                    frame_metadata, image_stats, info, ir_calibration, new_capture_folder, read_options, wait_pair)

STATES = ("AB", "A", "B", "0")
EXPOSURE_STEP = 2 ** 0.5
SETTLE_S = 0.8          # nejkratsi cekani po prepnuti emitoru nebo expozice (emitor nabiha se zpozdenim)
SETTLE_TIMEOUT_S = 4.0  # dyl se na zmenu v obraze neceka, snimek se oznaci ustaleno = false
WINDOW = "IR levy: kamera A | kamera B"
WHITE, BLACK, RED = (255, 255, 255), (0, 0, 0), (0, 0, 255)


def state_list(text):
    states = text.split(",")
    if any(s not in STATES for s in states):
        raise argparse.ArgumentTypeError("stavy emitoru: AB, A, B, 0, napr. AB,A,B")
    return states


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--serials", help="seriova cisla kamer A,B; vychozi: serazene podle cisla")
    p.add_argument("--test", default="2cam", help="nazev mereni do jmena slozky, vychozi: %(default)s")
    p.add_argument("--preview", action="store_true", help="zivy nahled obou kamer, s = ulozit")
    p.add_argument("--emitters", type=state_list, default=["AB", "A", "B"], help="vychozi: AB,A,B")
    p.add_argument("--order", choices=("series", "interleave"), default="series", help="vychozi: %(default)s")
    p.add_argument("--format", choices=IR_FORMATS, default="y8", help="vychozi: %(default)s")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--exposure", type=int, default=12000, help="us, obe kamery, vychozi: %(default)s")
    p.add_argument("--gain", type=int, default=16, help="vychozi: %(default)s (minimum)")
    p.add_argument("--laser-power", type=int, default=360, help="mW, 0-360, vychozi: %(default)s")
    p.add_argument("-n", "--count", type=int, default=10, help="paru na kazdy stav emitoru, vychozi: %(default)s")
    p.add_argument("--settle", type=float, default=SETTLE_S, help="s po prepnuti emitoru, vychozi: %(default)s")
    p.add_argument("--note", default="", help="poznamka do meta.json (sestava, vzdalenosti)")
    return p.parse_args()


def open_camera(dev, args):
    serial = camera_info(dev)["serial"]
    cfg = rs.config()
    cfg.enable_device(serial)
    for index in (1, 2):
        cfg.enable_stream(rs.stream.infrared, index, args.width, args.height, IR_FORMATS[args.format], args.fps)
    pipe = rs.pipeline()
    started = pipe.start(cfg)
    return SimpleNamespace(dev=dev, serial=serial, sensor=dev.first_depth_sensor(), pipe=pipe, started=started)


def open_pair(args):
    """Obe kamery spustene, poradi A, B. Vyhodi RuntimeError se srozumitelnou zpravou."""
    if args.serials:
        devs = [find_device(s) for s in args.serials.split(",")]
    else:
        devs = sorted(rs.context().query_devices(), key=lambda d: info(d, rs.camera_info.serial_number))
    if len(devs) != 2:
        raise RuntimeError(f"Potreba 2 kamery, nalezeno {len(devs)}.")
    cams = []
    for dev in devs:
        try:
            cams.append(open_camera(dev, args))
        except RuntimeError as e:
            close_pair(cams)
            raise RuntimeError(f"Kamera {info(dev, rs.camera_info.serial_number)}: IR {args.format.upper()} "
                               f"{args.width}x{args.height} @ {args.fps} nejde spustit: {e}") from e
    return cams


def close_pair(cams):
    for cam in cams:
        cam.pipe.stop()


def set_emitters(cams, state, exposure, args):
    for name, cam in zip("AB", cams):
        apply_ir(cam.sensor, exposure, args.gain, "on" if name in state else "off", args.laser_power)
        cam.emitter = name in state


def changed_part(a, b, level=12):
    """Podil pixelu, ktere se mezi dvema snimky zmenily o vic nez level."""
    return float((cv2.absdiff(a, b) > level).mean())


def switch_emitters(cams, state, exposure, args):
    """Prepne emitory a pocka, az je zmena opravdu videt v obraze a obraz je ustaleny. Emitor nabiha a zhasina se
    zpozdenim, bez toho by prvni snimky patrily k predchozimu stavu. Vraci True, kdyz se to povedlo overit."""
    def left_images():
        return [to_view(np.asanyarray(left.get_data())).copy() for left, _ in grab(cams)]

    before = left_images()
    toggled = [getattr(cam, "emitter", None) not in (None, name in state) for name, cam in zip("AB", cams)]
    set_emitters(cams, state, exposure, args)
    start = time.monotonic()
    last = None
    while True:
        now = left_images()
        elapsed = time.monotonic() - start
        if elapsed >= args.settle and last is not None:
            # level 6: pri 4 ms jsou tecky slabe (zmena 4 % pixelu), sum mezi snimky dela nejvys 1 %
            seen = all(changed_part(b, n, 6) > 0.015 for b, n, t in zip(before, now, toggled) if t)
            steady = all(changed_part(p, n) < 0.01 for p, n in zip(last, now))
            if seen and steady:
                return True
            if elapsed > SETTLE_TIMEOUT_S:
                why = "zmena emitoru neni v obraze videt" if not seen else "obraz se porad meni (pohyb ve scene?)"
                print(f"POZOR: emitory {state}: {why}")
                return False
        last = now


def grab(cams, skip=0):
    """Par (levy, pravy) z kazde kamery, tesne po sobe."""
    return [wait_pair(cam.pipe, skip)[:2] for cam in cams]


class Session:
    """Slozka mereni, ukladani paru obou kamer a meta.json."""

    def __init__(self, args, cams):
        self.folder = new_capture_folder(args.test)
        self.cams = cams
        self.frames = []
        self.meta = {
            "test": args.test,
            "datetime": datetime.now().isoformat(timespec="seconds"),
            "note": args.note,
            "pyrealsense2": rs.__version__,
            "cameras": {cam.serial: {"role": role, **camera_info(cam.dev), "format": args.format.upper(),
                                     "width": args.width, "height": args.height, "fps": args.fps,
                                     **ir_calibration(cam.started)}
                        for role, cam in zip("AB", cams)},
            "frames": self.frames,
        }

    def save(self, pairs, state, **extra):
        """extra: dalsi udaje ke snimku (napr. step="series")."""
        index = len(self.frames)
        record = {"index": index, "emitters": state, **extra, "cameras": {}}
        for cam, (left, right) in zip(self.cams, pairs):
            rec = {"settings": read_options(cam.sensor, IR_OPTIONS),
                   "temperatures": read_options(cam.sensor, TEMPERATURES)}
            for name, frame in (("ir1", left), ("ir2", right)):
                image = np.asanyarray(frame.get_data())
                cv2.imwrite(str(self.folder / f"{cam.serial}_{name}_{index:03d}.png"), image)
                rec[name] = {"frame_number": frame.get_frame_number(), "timestamp_ms": frame.get_timestamp(),
                             **image_stats(image), "metadata": frame_metadata(frame)}
            record["cameras"][cam.serial] = rec
        self.frames.append(record)
        self.write()
        return record

    def write(self):
        (self.folder / "meta.json").write_text(json.dumps(self.meta, indent=2), encoding="utf-8")


def to_view(image):
    return (image >> 8).astype(np.uint8) if image.dtype == np.uint16 else image


def preview(cams, session, args):
    """Zivy nahled, vrati posledni expozici v us."""
    exposure, on = args.exposure, {"A": True, "B": True}
    state = "AB"
    set_emitters(cams, state, exposure, args)
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, args.width, args.height // 2)
    while True:
        pairs = grab(cams)
        images = [to_view(np.asanyarray(left.get_data())) for left, _ in pairs]
        view = cv2.cvtColor(np.hstack(images), cv2.COLOR_GRAY2BGR)
        view[np.hstack(images) >= 255] = RED  # saturovane pixely cervene
        for i, (role, image) in enumerate(zip("AB", images)):
            s = image_stats(image)
            text = (f"{role} {cams[i].serial[-4:]}: emitor {'zap' if on[role] else 'vyp'}, exp {exposure / 1000:.1f} ms,"
                    f" jas {s['mean']:.0f}, sat {s['saturated_pct']:.2f} %")
            for color, thickness in ((BLACK, 4), (WHITE, 1)):
                cv2.putText(view, text, (10 + i * args.width, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, thickness,
                            cv2.LINE_AA)
        cv2.imshow(WINDOW, view)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            cv2.destroyAllWindows()  # okno bez waitKey Windows oznaci za zamrzle a muze ukoncit cely skript
            return exposure
        if key == ord("s"):
            record = session.save(pairs, state)
            print(f"Ulozen par {record['index']:03d}: emitory {state}, exp {exposure / 1000:.1f} ms")
            continue
        if key == ord("a"):
            on["A"] = not on["A"]
        elif key == ord("b"):
            on["B"] = not on["B"]
        elif key == ord("+"):
            exposure = min(round(exposure * EXPOSURE_STEP), 165000)
        elif key == ord("-"):
            exposure = max(round(exposure / EXPOSURE_STEP), 1)
        else:
            continue
        state = "".join(r for r in "AB" if on[r]) or "0"
        set_emitters(cams, state, exposure, args)


def run_plan(cams, session, plan, args, exposure=None, **extra):
    """Ulozi par z obou kamer pro kazdy stav emitoru v plan; po zmene stavu ceka na ustaleni."""
    exposure = exposure or args.exposure
    current = None
    for state in plan:
        if state != current:
            settled = switch_emitters(cams, state, exposure, args)
            current = state
        pairs = grab(cams)
        record = session.save(pairs, state, ustaleno=settled, **extra)
        s = [record["cameras"][c.serial]["ir1"]["mean"] for c in cams]
        print(f"par {record['index']:03d}: emitory {state:2s}, exp {exposure / 1000:.1f} ms, "
              f"jas L  A {s[0]:.0f}  B {s[1]:.0f}")


def series(cams, session, args):
    if args.order == "series":
        plan = [s for s in args.emitters for _ in range(args.count)]
    else:
        plan = [s for _ in range(args.count) for s in args.emitters]
    run_plan(cams, session, plan, args)


def main():
    args = parse_args()
    try:
        cams = open_pair(args)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    print("Kamera A:", cams[0].serial, " kamera B:", cams[1].serial)

    session = Session(args, cams)
    try:
        grab(cams, skip=SETTLE_FRAMES)
        if args.preview:
            preview(cams, session, args)
        else:
            series(cams, session, args)
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        return 1
    finally:
        close_pair(cams)
        cv2.destroyAllWindows()
        session.write()
    if not session.frames:
        for f in session.folder.iterdir():
            f.unlink()
        session.folder.rmdir()  # z nahledu se nic neulozilo
        print("Nic neulozeno.")
        return 0
    print(f"Ulozeno {len(session.frames)} paru z obou kamer do {session.folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
