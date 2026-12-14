"""Casovy posun kamer A a B bez hardwarove synchronizace: mereni, drift, viditelnost druheho vzoru, nastaveni.

Kamery D457 bezi kazda podle svych hodin a posun mezi nimi se nastavi nahodne pri kazdem spusteni streamu.
Projektor sviti jen behem expozice sve kamery, proto je druhy vzor videt jen pri nekterych posunech
(LOG 2026-12-11: pri |posunu| <= 5,4 ms ne, od 8 ms ano). Pro zivy obraz je navic dulezite, aby snimky A a B
byly ze stejneho okamziku (pas 0,5 m/s ujede za 16 ms 8 mm).

Posun = cas snimku B minus cas snimku A, zabaleny do <-T/2, T/2), T = 1000 / fps (33,3 ms pri 30 FPS), v ms.
Casy jsou z frame.get_timestamp(); se zapnutym global_time_enabled jsou obe kamery v case pocitace.

Rezimy na notebooku (kamery pripojene):
  info      verze, podporovane volby synchronizace a emitoru (inter_cam_sync_mode, emitter_always_on ...),
            domena casu, metadata snimku
  posun     N restartu kamery B; po kazdem posun a jeho rozptyl a par z obou kamer s emitory AB, kdyz to kamera
            umi i s emitter_always_on = 1; na zacatku navic par jen s emitorem A a jen s B (pocet vlastnich tecek)
  drift     jak se posun meni v case pri souvislem streamu (bez ukladani snimku)
  nastav    restartuje kameru B, dokud |posun| neni v zadanem pasmu, pak posun jeste chvili sleduje
Rezim na serveru (kamery netreba):
  vyhodnot  pocet tecek v levem IR kamery A a B pro kazdy par z rezimu posun, tabulka a graf podle posunu

Vystup: captures/<cas>_sync_<rezim>/ (meta.json, u rezimu posun i snimky), vyhodnot zapise
<slozka>/results/sync_posun.json a vystupy/<slozka>/sync_posun.png.

Spusteni:
  python tools/sync_kamer.py info
  python tools/sync_kamer.py posun -n 12
  python tools/sync_kamer.py drift --sekund 300
  python tools/sync_kamer.py nastav --pasmo 8,12
  python tools/sync_kamer.py vyhodnot captures/<cas>_sync_posun

Klavesy: zadne; Ctrl+C mereni prerusi, uz ulozene snimky a meta.json zustanou.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pyrealsense2 as rs

from capture_2cam import Session, close_pair, grab, open_camera, open_pair, set_emitters, switch_emitters
from common import (IR_FORMATS, ROOT, SETTLE_FRAMES, camera_info, enum_name, frame_metadata, new_capture_folder,
                    read_options, set_option)

SYNC_OPTIONS = ("inter_cam_sync_mode", "emitter_always_on", "emitter_on_off", "global_time_enabled",
                "output_trigger_enabled", "frames_queue_size")
SNIMKU_POSUN = 60   # snimku z kazde kamery na jedno mereni posunu (2 s pri 30 FPS)
MIN_VYSKA_TECKY = 8  # jako dots3d --min-height


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rezim", choices=("info", "posun", "drift", "nastav", "vyhodnot"))
    p.add_argument("slozka", nargs="?", type=Path, help="jen pro vyhodnot: slozka z rezimu posun")
    p.add_argument("--serials", help="seriova cisla kamer A,B; vychozi: serazene podle cisla")
    p.add_argument("--format", choices=IR_FORMATS, default="y8", help="vychozi: %(default)s")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--exposure", type=int, default=12000, help="us, obe kamery, vychozi: %(default)s")
    p.add_argument("--gain", type=int, default=16, help="vychozi: %(default)s")
    p.add_argument("--laser-power", type=int, default=360, help="mW, vychozi: %(default)s")
    p.add_argument("--settle", type=float, default=0.8, help="s po prepnuti emitoru, vychozi: %(default)s")
    p.add_argument("-n", "--restartu", type=int, default=12, help="posun: pocet spusteni B, vychozi: %(default)s")
    p.add_argument("--sekund", type=float, default=300, help="drift: delka mereni v s, vychozi: %(default)s")
    p.add_argument("--krok", type=float, default=5, help="drift, nastav: s mezi merenimi, vychozi: %(default)s")
    p.add_argument("--pasmo", default="8,12",
                   help="nastav: povolene |posun| min,max v ms, vychozi: %(default)s")
    p.add_argument("--max-pokusu", type=int, default=40, help="nastav: nejvic restartu B, vychozi: %(default)s")
    p.add_argument("--note", default="", help="poznamka do meta.json (sestava, scena)")
    return p.parse_args()


# --- mereni posunu ----------------------------------------------------------------------------------------------

def zabal(d, T):
    """Rozdil casu do <-T/2, T/2)."""
    return (np.asarray(d) + T / 2) % T - T / 2


def zmer_posun(cams, fps, n=SNIMKU_POSUN):
    """Posun B proti A z n snimku kazde kamery. Prumer pres kruh (posun je periodicky), rozptyl kolem nej."""
    T = 1000.0 / fps
    casy = [[], []]
    domena = [None, None]
    for _ in range(n):
        for k, (cam, t) in enumerate(zip(cams, casy)):
            fs = cam.pipe.wait_for_frames(5000)
            t.append(fs.get_timestamp())
            domena[k] = enum_name(fs.get_frame_timestamp_domain())
    tA, tB = np.array(casy[0]), np.array(casy[1])
    d = zabal(tB[:, None] - tA[None, :], T).ravel()
    uhel = np.angle(np.mean(np.exp(2j * np.pi * d / T)))
    posun = T * uhel / (2 * np.pi)
    odchylky = zabal(zabal(tB - tA, T) - posun, T)
    return {"posun_ms": round(float(posun), 3), "rozptyl_ms": round(float(np.std(odchylky)), 3),
            "perioda_A_ms": round(float(np.median(np.diff(tA))), 4),
            "perioda_B_ms": round(float(np.median(np.diff(tB))), 4),
            "domena_casu": "/".join(domena), "cas_s": round(time.time(), 3)}


def zapni_global_time(cams):
    for cam in cams:
        set_option(cam.sensor, "global_time_enabled", 1)


def restart_b(cams, args):
    """Zastavi a znovu spusti stream kamery B (novy nahodny posun). Emitory AB, ustaleni."""
    cams[1].pipe.stop()
    cams[1] = open_camera(cams[1].dev, args)
    zapni_global_time(cams[1:])
    set_emitters(cams, "AB", args.exposure, args)
    grab(cams, skip=SETTLE_FRAMES)


def vypis(text, m):
    a, _, b = m["domena_casu"].partition("/")
    if a != b and not getattr(vypis, "varovano", False):
        vypis.varovano = True
        print(f"POZOR: casy A ({a}) a B ({b}) nejsou ve stejne domene. system_time = prichod snimku do pocitace "
              "(bez metadat kamery), posun je pak posunuty o zpozdeni prenosu (~50 ms, tj. ~16 ms mod 33,3). "
              "Na Windows zapnout metadata (realsense_metadata_win10.ps1), viz HANDOFF.")
    print(f"{text}: posun {m['posun_ms']:+7.2f} ms  rozptyl {m['rozptyl_ms']:.2f} ms  "
          f"perioda A {m['perioda_A_ms']:.3f} B {m['perioda_B_ms']:.3f} ms  ({m['domena_casu']})")


def always_on(cams, hodnota):
    """Nastavi emitter_always_on na obou kamerach. Vrati True, kdyz to obe umi."""
    vysledek = [set_option(cam.sensor, "emitter_always_on", hodnota) for cam in cams]
    return all(v is not None for v in vysledek)


# --- rezimy s kamerami ------------------------------------------------------------------------------------------

def popis_volby(sensor, name):
    option = getattr(rs.option, name, None)
    if option is None or not sensor.supports(option):
        return {"podporuje": False}
    r = sensor.get_option_range(option)
    rec = {"podporuje": True, "min": r.min, "max": r.max, "krok": r.step, "vychozi": r.default,
           "popis": sensor.get_option_description(option)}
    try:
        rec["hodnota"] = sensor.get_option(option)
    except RuntimeError:
        pass
    return rec


def teploty(dev):
    """Vsechny teplotni a bezpecnostni volby na vsech senzorech kamery: hodnota, nebo proc nejde cist."""
    vysledek = {}
    for sensor in dev.query_sensors():
        jmeno = sensor.get_info(rs.camera_info.name)
        for n in rs.option.__members__:
            if not any(k in n for k in ("temperature", "thermal", "safety")):
                continue
            option = getattr(rs.option, n)
            if not sensor.supports(option):
                continue
            try:
                vysledek[f"{jmeno}/{n}"] = sensor.get_option(option)
            except RuntimeError as e:
                vysledek[f"{jmeno}/{n}"] = f"CHYBA: {e}"
    return vysledek


def rezim_info(cams, session, args):
    zapni_global_time(cams)
    grab(cams, skip=SETTLE_FRAMES)
    info = {}
    for role, cam in zip("AB", cams):
        left, _ = grab([cam])[0]
        info[role] = {"kamera": camera_info(cam.dev), "pyrealsense2": rs.__version__,
                      "volby": {n: popis_volby(cam.sensor, n) for n in SYNC_OPTIONS},
                      "domena_casu": enum_name(left.get_frame_timestamp_domain()),
                      "metadata": sorted(frame_metadata(left)), "teploty": teploty(cam.dev)}
        print(f"\nKamera {role} {info[role]['kamera']['serial']} FW {info[role]['kamera']['firmware']}, "
              f"cas: {info[role]['domena_casu']}")
        for n, v in info[role]["volby"].items():
            if v["podporuje"]:
                print(f"  {n:24s} {v.get('hodnota')}  (rozsah {v['min']:g}..{v['max']:g}, vychozi {v['vychozi']:g})"
                      f"  {v['popis']}")
            else:
                print(f"  {n:24s} NEPODPORUJE")
        print(f"  metadata: {', '.join(info[role]['metadata']) or 'zadna'}")
        for n, v in info[role]["teploty"].items():
            print(f"  {n:40s} {v}")
        if not info[role]["teploty"]:
            print("  teploty: kamera zadnou teplotni volbu nenabizi")
    session.meta["sync_info"] = info
    session.write()
    vypis("\nPosun", zmer_posun(cams, args.fps))


def uloz_par(cams, session, state, **extra):
    record = session.save(grab(cams), state, **extra)
    print(f"    ulozen par {record['index']} (emitory {state}{', always_on' if extra.get('always_on') else ''})")


def rezim_posun(cams, session, args):
    zapni_global_time(cams)
    set_emitters(cams, "AB", args.exposure, args)
    grab(cams, skip=SETTLE_FRAMES)
    umi_always = always_on(cams, 0)
    print(f"emitter_always_on: {'obe kamery umi' if umi_always else 'NEUMI, jen AB'}")
    session.meta["sync"] = {"volby": {r: read_options(c.sensor, SYNC_OPTIONS) for r, c in zip("AB", cams)},
                            "umi_always_on": umi_always, "mereni": []}
    for r in range(args.restartu):
        if r:
            restart_b(cams, args)
        if r == 0:  # vlastni vzor kazde kamery zvlast, pro srovnani poctu tecek
            for state in ("A", "B"):
                switch_emitters(cams, state, args.exposure, args)
                uloz_par(cams, session, state, step="vlastni", restart=r)
        switch_emitters(cams, "AB", args.exposure, args)
        m = zmer_posun(cams, args.fps)
        vypis(f"restart {r:2d}", m)
        session.meta["sync"]["mereni"].append({"restart": r, "always_on": 0, **m})
        uloz_par(cams, session, "AB", step="posun", restart=r, always_on=0, **m)
        if umi_always:
            always_on(cams, 1)
            grab(cams, skip=SETTLE_FRAMES)
            m = zmer_posun(cams, args.fps, n=30)
            session.meta["sync"]["mereni"].append({"restart": r, "always_on": 1, **m})
            uloz_par(cams, session, "AB", step="posun", restart=r, always_on=1, **m)
            always_on(cams, 0)
            grab(cams, skip=SETTLE_FRAMES)
    posuny = [m["posun_ms"] for m in session.meta["sync"]["mereni"] if not m["always_on"]]
    print(f"\nPosuny po restartech: {', '.join(f'{p:+.1f}' for p in posuny)} ms")


def rezim_drift(cams, session, args):
    zapni_global_time(cams)
    set_emitters(cams, "AB", args.exposure, args)
    grab(cams, skip=SETTLE_FRAMES)
    mereni = session.meta.setdefault("drift", [])
    start = time.monotonic()
    while time.monotonic() - start < args.sekund:
        m = zmer_posun(cams, args.fps, n=30)
        m["od_startu_s"] = round(time.monotonic() - start, 2)
        mereni.append(m)
        session.write()
        vypis(f"{m['od_startu_s']:6.0f} s", m)
        konec = time.monotonic() + args.krok
        while time.monotonic() < konec:  # stream bezi dal, snimky se jen zahazuji
            grab(cams)
    p = np.unwrap(np.array([m["posun_ms"] for m in mereni]) * 2 * np.pi * args.fps / 1000) * 1000 / (
        2 * np.pi * args.fps)
    t = np.array([m["od_startu_s"] for m in mereni])
    if len(t) > 1:
        sklon = np.polyfit(t, p, 1)[0] * 60
        session.meta["drift_ms_za_min"] = round(float(sklon), 4)
        session.write()
        print(f"\nDrift posunu: {sklon:+.3f} ms/min, rozsah {p.min():+.2f} .. {p.max():+.2f} ms za {t[-1]:.0f} s")


def rezim_nastav(cams, session, args):
    lo, hi = (float(x) for x in args.pasmo.split(","))
    zapni_global_time(cams)
    set_emitters(cams, "AB", args.exposure, args)
    grab(cams, skip=SETTLE_FRAMES)
    pokusy = session.meta.setdefault("pokusy", [])
    start = time.monotonic()
    for k in range(args.max_pokusu):
        if k:
            restart_b(cams, args)
        m = zmer_posun(cams, args.fps, n=30)
        pokusy.append({"pokus": k, **m})
        session.write()
        vypis(f"pokus {k:2d}", m)
        if lo <= abs(m["posun_ms"]) <= hi:
            break
    else:
        print(f"POZOR: posun v pasmu {lo:g}..{hi:g} ms se za {args.max_pokusu} pokusu nepodaril")
    session.meta["nastaveni"] = {"pasmo_ms": [lo, hi], "pokusu": len(pokusy),
                                 "trvalo_s": round(time.monotonic() - start, 1)}
    print(f"Pokusu {len(pokusy)}, trvalo {session.meta['nastaveni']['trvalo_s']} s; sleduji posun 30 s ...")
    sledovani = session.meta.setdefault("sledovani", [])
    for _ in range(6):
        konec = time.monotonic() + args.krok
        while time.monotonic() < konec:
            grab(cams)
        m = zmer_posun(cams, args.fps, n=30)
        sledovani.append(m)
        vypis("  potom", m)
    session.write()


# --- vyhodnoceni na serveru -------------------------------------------------------------------------------------

def rezim_vyhodnot(folder):
    from dots3d import detect_dots
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    serial = {v["role"]: s for s, v in meta["cameras"].items()}
    T = 1000.0 / next(iter(meta["cameras"].values()))["fps"]
    radky = []
    for f in meta["frames"]:
        pocty = {}
        for role in "AB":
            img = cv2.imread(str(folder / f"{serial[role]}_ir1_{f['index']:03d}.png"), cv2.IMREAD_UNCHANGED)
            if img.dtype != np.uint8:
                img = (img >> 8).astype(np.uint8)
            pocty[role] = len(detect_dots(img, MIN_VYSKA_TECKY)[0])
        tA = f["cameras"][serial["A"]]["ir1"]["timestamp_ms"]
        tB = f["cameras"][serial["B"]]["ir1"]["timestamp_ms"]
        radky.append({"index": f["index"], "step": f.get("step"), "emitory": f["emitters"],
                      "restart": f.get("restart"), "always_on": f.get("always_on", 0),
                      "posun_ms": f.get("posun_ms", round(float(zabal(tB - tA, T)), 3)),
                      "tecek_A": pocty["A"], "tecek_B": pocty["B"]})
    print(f"{'par':>4} {'krok':8} {'emit':4} {'rest':>4} {'alw':>3} {'posun ms':>9} {'tecek A':>8} {'tecek B':>8}")
    for r in radky:
        print(f"{r['index']:4d} {r['step'] or '':8} {r['emitory']:4} {r['restart'] if r['restart'] is not None else '':>4} "
              f"{r['always_on']:3d} {r['posun_ms']:+9.2f} {r['tecek_A']:8d} {r['tecek_B']:8d}")
    (folder / "results").mkdir(exist_ok=True)
    (folder / "results" / "sync_posun.json").write_text(json.dumps(radky, indent=2), encoding="utf-8")
    out = ROOT / "vystupy" / folder.name
    out.mkdir(parents=True, exist_ok=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 5))
    for role, barva in (("A", "tab:blue"), ("B", "tab:orange")):
        for alw, znacka in ((0, "o"), (1, "x")):
            sel = [r for r in radky if r["step"] == "posun" and r["always_on"] == alw]
            ax.scatter([abs(r["posun_ms"]) for r in sel], [r[f"tecek_{role}"] for r in sel], c=barva,
                       marker=znacka, label=f"kamera {role}, AB{' + always_on' if alw else ''}")
        for r in radky:
            if r["step"] == "vlastni" and r["emitory"] == role:  # jen vlastni vzor vlastni kamery
                ax.axhline(r[f"tecek_{role}"], color=barva, ls=":", lw=1)
    ax.set_xlabel("|posun B - A| [ms]")
    ax.set_ylabel("tecek v levem IR")
    ax.set_title(f"{folder.name}: tecky podle posunu (tecky = jen vlastni emitor)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "sync_posun.png", dpi=120)
    print(f"\n{folder / 'results' / 'sync_posun.json'}\n{out / 'sync_posun.png'}")


def main():
    args = parse_args()
    if args.rezim == "vyhodnot":
        if not args.slozka:
            print("vyhodnot potrebuje slozku z rezimu posun", file=sys.stderr)
            return 1
        rezim_vyhodnot(args.slozka)
        return 0
    if args.exposure > 1e6 / args.fps:
        print(f"Expozice {args.exposure} us je na {args.fps} FPS moc dlouha.", file=sys.stderr)
        return 1
    args.test = f"sync_{args.rezim}"
    try:
        cams = open_pair(args)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    try:
        session = Session(args, cams)
        print(f"Slozka: {session.folder}")
        {"info": rezim_info, "posun": rezim_posun, "drift": rezim_drift, "nastav": rezim_nastav}[args.rezim](
            cams, session, args)
        session.write()
    except KeyboardInterrupt:
        print("\nPreruseno, ulozene zustava.")
    except RuntimeError as e:
        print(f"Stream se prerusil: {e}", file=sys.stderr)
        return 1
    finally:
        close_pair(cams)
    return 0


if __name__ == "__main__":
    sys.exit(main())
