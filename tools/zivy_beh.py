"""Zivy beh lokalizatoru na dvou kamerach D457 (spec .scratch/zivy-beh, ukol 03).

Spusti obe kamery (IR Y8 1280 x 800, 30 FPS, emitory AB, emitter_always_on = 0), nastavi posun kamer B-A do pasma
--sync-pasmo (vychozi 0-2 ms, restart B jako capture_2cam.py), pak opakuje: posledni soucasny par (starsi snimky
se zahodi) -> 3D tecky A a B (dots3d.tecky_z_paru) -> lokalizator (tools/experimental/lokalizator.py, beze zmeny,
model test_object/mesh_v2026_osy.stl) -> ulozeni okamziku -> nahled. Posun se meri u kazdeho okamziku; mimo pasmo
jen varovani a zapis (posun_mimo_pasmo), B se behem behu nerestartuje.

Kalibrace A-B: nejnovejsi vysledek p2 (captures/<cas>_kalibrace/results/calib_pair.json). Kdyz chybi, nepovedla
se nebo neprosla kontrolou, beh nezacne. Role kamer A, B se berou z kalibrace.

Vystup: captures/<YYYYMMDD_HHMMSS>_live_<nazev>/ podle docs/DATA.md (oddil Zivy beh): meta.json (kamery,
nastaveni posunu, kalibrace, lokalizator, parametry behu), IR snimky, tecky_<index>.npz, okamziky.jsonl,
konec.json. Kazdy okamzik jde hned na disk, data zustanou i pri preruseni. Prehrani a vyhodnoceni na serveru:
  python tools/experimental/prehrani.py captures/<slozka behu>

Nahled: IR A | IR B (zesvetlene), zeleny obrys modelu v nalezene poloze, druh vysledku (detekce / sledovani /
blok tu neni), kvalita (bodu, % do 5 mm, RMS), posun kamer, okamziky za sekundu.
Klavesy: q / Esc = konec (zavreni okna take). Ctrl+C v konzoli take ukonci beh, ulozene okamziky zustanou.

Ukazka (--demo): stejny beh a nahled, ale nic se neuklada (zadna slozka, zadne snimky ani tecky), --nazev neni
potreba. Neni to mereni: vysledek nejde prehrat ani vyhodnotit. Aby ukazka nabehla hned, posun kamer se v ni
nenastavuje (jako --sync-pasmo vyp, posun se jen zmeri); nastaveni jde zapnout zadanim --sync-pasmo 0,2.

Snimkovani kamer: --fps (vychozi 30; 15 a 6 nebo 5 podle toho, co kamera pri 1280 x 800 Y8 nabidne). Zpracovani
je pomalejsi nez snimkovani, takze nizsi fps vypocet nezrychli, jen ubere zahozenych snimku. Pozor: nastaveni
posunu do pasma 0-2 ms je pri nizsim fps pomalejsi (delsi perioda, mene pravdepodobny zasah pri restartu B).

Spusteni (notebook, kamery pripojene, nejdriv p2_kalibrace.py):
  python tools/zivy_beh.py --nazev stoji
  python tools/zivy_beh.py --nazev otaceni --max-s 60
  python tools/zivy_beh.py --nazev zkouska --max-okamziku 20 --bez-nahledu
  python tools/zivy_beh.py --demo                          ukazka, nic se neuklada, konec q
  python tools/zivy_beh.py --demo --fps 15
Bez kamer (server): napodobene kamery prehravaji IR snimky zaznamu v realnem case, vystup do vystupy/:
  python tools/zivy_beh.py --nazev sim --data F:/beton_snimani --simulace F:/beton_snimani/captures/20261211_170505_video_otaceni --kalibrace-serie --max-okamziku 20
"""
import argparse
import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

import okamziky
import common
from common import MODEL, ROOT, KalibraceChyba, geometrie_kamer, posun_snimku
from dots3d import tecky_z_paru

sys.path.insert(0, str(Path(__file__).resolve().parent / "experimental"))

JAS = 3.0                       # zesvetleni IR v nahledu
NAHLED_SKALA = 0.5              # zmenseni nahledu (2 x 1280 x 800 -> 1280 x 400)


def kalibrace_p2(captures, cesta=None):
    """Kalibrace A-B z nejnovejsiho vysledku p2 (captures/<cas>_kalibrace/results/calib_pair.json) nebo ze zadane
    cesty (common.kalibrace_p2). Vraci {"R_B_do_A", "t_B_do_A_mm", "zdroj", "kamery", "kontroly", "v_poradku"};
    kdyz vysledek chybi, nema kalibraci nebo neprosel kontrolou (v_poradku), vyhodi KalibraceChyba (zivy beh
    nepokracuje). Starsi vysledek se nepouzije."""
    out, cesta = common.kalibrace_p2(captures, cesta, jen_v_poradku=True)
    v = out["vysledek"]
    return {"R_B_do_A": v["R_B_do_A"], "t_B_do_A_mm": v["t_B_do_A_mm"], "zdroj": str(cesta),
            "kamery": out.get("kamery"), "kontroly": out.get("kontroly"), "v_poradku": True}


# ---------- kamery: posledni soucasny par ----------

class Snimek:
    """Levy a pravy IR jedne kamery ze stejne sady snimku, casova znacka (ms, SDK) a cislo snimku. Obrazy muzou
    byt misto poli funkce, ktera je nacte az pri pouziti (napodobena kamera: cteni PNG az po sparovani)."""

    def __init__(self, ir1, ir2, cas_ms, frame_number, nacti=None):
        self._ir, self._nacti = (ir1, ir2), nacti
        self.cas_ms, self.frame_number = cas_ms, frame_number

    def _obrazy(self):
        if self._nacti is not None:
            self._ir, self._nacti = self._nacti(), None
        return self._ir

    @property
    def ir1(self):
        return self._obrazy()[0]

    @property
    def ir2(self):
        return self._obrazy()[1]


class KameraRS:
    """Bezici kamera z capture_2cam.open_pair (pipeline s levym a pravym IR)."""

    def __init__(self, cam):
        self.cam = cam

    @staticmethod
    def _snimek(fs):
        left, right = fs.get_infrared_frame(1), fs.get_infrared_frame(2)
        return Snimek(np.asanyarray(left.get_data()).copy(), np.asanyarray(right.get_data()).copy(),
                      left.get_timestamp(), left.get_frame_number())

    def posledni(self):
        """Nejnovejsi sada snimku z fronty, starsi se zahodi; None, kdyz od minule neni nova."""
        posl = None
        while True:
            fs = self.cam.pipe.poll_for_frames()
            if not fs or fs.size() == 0:
                break
            posl = fs
        return self._snimek(posl) if posl is not None else None

    def dalsi(self):
        """Pocka na dalsi sadu snimku."""
        return self._snimek(self.cam.pipe.wait_for_frames(5000))


class SimKamera:
    """Napodobena kamera bez pyrealsense2 (overeni na serveru): snimek k ma cas cas0_ms + k * perioda + posun_ms,
    obrazy se berou dokola ze seznamu snimky [(ir1, ir2)]. Stejne rozhrani jako KameraRS."""

    def __init__(self, snimky, fps, posun_ms, hodiny=time.monotonic, cekej=time.sleep, cas0_ms=0.0):
        self.snimky, self.T, self.posun = snimky, 1000.0 / fps, posun_ms
        self.hodiny, self.cekej, self.cas0 = hodiny, cekej, cas0_ms
        self.k = -1                                      # posledni vydany snimek

    def _snimek(self, k):
        return Snimek(None, None, self.cas0 + k * self.T + self.posun, k,
                      nacti=lambda: self.snimky[k % len(self.snimky)])

    def _hotovy(self):
        """Posledni snimek, ktery uz kamera nasnimala."""
        return math.floor((self.hodiny() * 1000 - self.cas0 - self.posun) / self.T + 1e-9)

    def posledni(self):
        k = self._hotovy()
        if k <= self.k:
            return None
        self.k = k
        return self._snimek(k)

    def dalsi(self):
        k = max(self.k + 1, self._hotovy())
        self.cekej(max((self.cas0 + k * self.T + self.posun) / 1000 - self.hodiny(), 0.0))
        self.k = k
        return self._snimek(k)


class _ObrazyZaznamu:
    """IR snimky jedne kamery ze zaznamu, nacitane az pri pouziti: [k] = (ir1, ir2) okamziku k."""

    def __init__(self, ok, role):
        self.ok, self.role = ok, role

    def __len__(self):
        return len(self.ok)

    def __getitem__(self, k):
        return self.ok[k].ir(self.role, 1), self.ok[k].ir(self.role, 2)


def sim_kamery(slozka, posun_ms=1.0, hodiny=time.monotonic, cekej=time.sleep):
    """Napodobene kamery A a B ze zaznamu (zdroj okamziku z prehrani): snimek k = IR okamziku k, v realnem case
    od ted, B posunuta o posun_ms. Vraci ([A, B], meta bez snimku) jako po spusteni kamer."""
    zdroj = okamziky.prehrani(slozka)
    ok = list(zdroj.okamziky())
    cas0 = hodiny() * 1000
    kamery = [SimKamera(_ObrazyZaznamu(ok, r), zdroj.fps, p, hodiny, cekej, cas0) for r, p in (("A", 0.0),
                                                                                              ("B", posun_ms))]
    meta = {k: v for k, v in zdroj.meta.items() if k not in ("frames", "deska")}
    meta.update(test="live_simulace", datetime=datetime.now().isoformat(timespec="seconds"),
                note=f"napodobene kamery: IR snimky {Path(slozka).name}",
                sync={"simulace": True, "posun_ms": posun_ms, "domena_casu": "simulace"})
    return kamery, meta


def soucasny_par(kamery, fps):
    """Posledni soucasny par (snimek A, snimek B): z kazde kamery nejnovejsi snimek, starsi se zahodi; kdyz je
    jedna kamera o snimek pozadu (rozdil casu > pul periody), pocka se na jeji dalsi snimek."""
    A, B = kamery
    a, b = A.posledni() or A.dalsi(), B.posledni() or B.dalsi()
    T = 1000.0 / fps
    for _ in range(10):
        d = b.cas_ms - a.cas_ms
        if d > T / 2:
            a = A.dalsi()
        elif d < -T / 2:
            b = B.dalsi()
        else:
            break
    return a, b


# ---------- beh: okamzik po okamziku ----------

def beh(kamery, lokalizator, zapis, geo, fps, pasmo, max_okamziku=0, max_s=0.0, nahled=None, tisk=print,
        hodiny=time.monotonic):
    """Zivy beh: posledni soucasny par -> 3D tecky A a B (tecky_z_paru) -> lokalizator -> zapis okamziku (hned na
    disk pres ZapisBehu) -> nahled. Posun kamer mimo pasmo (min, max) ms jen varuje a zapise; pasmo None = posun
    se nenastavoval (--sync-pasmo vyp), nic se neoznacuje a souhrn ma posun_mimo_pasmo None. Konec: nahled vrati
    "konec" (klavesa), max_okamziku, max_s, Ctrl+C nebo vypadek streamu; souhrn jde vzdy do konec.json.
    geo = {"A": (K, zakladna mm), "B": ...}. nahled: objekt s __call__(a, b, v, radek, za_s) a pumpa() (obsluha
    okna behem vypoctu), obe vraci "konec" pro ukonceni. Vraci souhrn."""
    start = hodiny()
    duvod, mimo, druhy, predchozi, casy = "?", 0, {}, None, []

    def vypocet(a, b):
        t0 = hodiny()
        # float32 jako v ulozenych teckach: prehrani dostane presne stejny vstup
        ta = tecky_z_paru(a.ir1, a.ir2, geo["A"]).xyz.astype(np.float32)
        tb = tecky_z_paru(b.ir1, b.ir2, geo["B"]).xyz.astype(np.float32)
        t1 = hodiny()
        v = lokalizator.lokalizuj(ta, tb)
        return ta, tb, v, round(t1 - t0, 3), round(hodiny() - t1, 3)

    vlakno = ThreadPoolExecutor(1) if nahled is not None else None
    try:
        while True:
            a, b = soucasny_par(kamery, fps)
            konec = False
            if vlakno is None:
                ta, tb, v, cas_tecek, cas_lok = vypocet(a, b)
            else:                                         # okno se obsluhuje i behem dlouhe detekce
                f = vlakno.submit(vypocet, a, b)
                while not f.done():
                    konec = nahled.pumpa() == "konec" or konec
                ta, tb, v, cas_tecek, cas_lok = f.result()
            extra = {"cas_tecek_s": cas_tecek, "cas_lokalizace_s": cas_lok,
                     "frame_number": {"A": a.frame_number, "B": b.frame_number}}
            if predchozi is not None:
                extra["zahozeno"] = {r: n - predchozi[r] - 1 for r, n in extra["frame_number"].items()}
            predchozi = extra["frame_number"]
            posun = posun_snimku(a.cas_ms, b.cas_ms, fps)
            if abs(b.cas_ms - a.cas_ms) > 500.0 / fps:       # posun je zabaleny, tohle by v nem nebylo videt
                extra["par_nesoucasny_ms"] = round(b.cas_ms - a.cas_ms, 3)
                tisk(f"POZOR: par neni soucasny, B - A {b.cas_ms - a.cas_ms:+.1f} ms (okamzik {zapis.index})")
            if pasmo is not None and not pasmo[0] <= abs(posun) <= pasmo[1]:
                extra["posun_mimo_pasmo"] = True
                if mimo % 30 == 0:
                    tisk(f"POZOR: posun kamer B-A {posun:+.2f} ms mimo pasmo {pasmo[0]:g}-{pasmo[1]:g} ms "
                         f"(okamzik {zapis.index}); beh pokracuje, B se nerestartuje")
                mimo += 1
            radek = zapis.uloz({"A": (a.ir1, a.ir2), "B": (b.ir1, b.ir2)}, ta, tb,
                               {"A": a.cas_ms, "B": b.cas_ms}, okamziky.vysledek_json(v), **extra)
            druhy[stav(radek)] = druhy.get(stav(radek), 0) + 1
            casy.append(hodiny())
            tisk(popis(radek))
            if nahled is not None and (nahled(a, b, v, radek, okamziku_za_s(casy)) == "konec" or konec):
                duvod = "klavesa"
                break
            if max_okamziku and zapis.index >= max_okamziku:
                duvod = "pocet okamziku"
                break
            if max_s and hodiny() - start >= max_s:
                duvod = "cas behu"
                break
    except KeyboardInterrupt:
        duvod = "Ctrl+C"
    except RuntimeError as e:
        duvod = f"stream se prerusil: {e}"
        tisk(duvod)
    except BaseException as e:
        duvod = f"chyba: {e!r}"
        raise
    finally:
        if vlakno is not None:
            vlakno.shutdown(wait=True)
        souhrn = {"duvod": duvod, "okamziku": zapis.index, "delka_s": round(hodiny() - start, 1),
                  "okamziku_za_s": round((len(casy) - 1) / max(casy[-1] - casy[0], 1e-6), 2) if len(casy) > 1
                  else None, "druhy": druhy, "posun_mimo_pasmo": None if pasmo is None else mimo}
        zapis.konec(souhrn)
    return dict(souhrn, okamziku=zapis.index)


def stav(radek):
    v = radek["vysledek"]
    return v["druh"] if v["nalezen"] else "blok tu neni"


def popis(radek):
    """Jeden radek vypisu okamziku."""
    q = radek["vysledek"]["kvalita"]
    return (f"okamzik {radek['index']:4d}  {stav(radek):12s} bodu {q.get('bodu')}, do 5 mm {q.get('do5mm_pct')} %, "
            f"RMS {q.get('rms_mm')} mm  posun {radek['posun_ms']:+.2f} ms  tecky {radek['tecek']['A']}/"
            f"{radek['tecek']['B']}  cas tecky {radek['cas_tecek_s']:.2f} s, lokalizace "
            f"{radek['cas_lokalizace_s']:.2f} s")


def okamziku_za_s(casy, n=10):
    """Zpracovanych okamziku za sekundu z poslednich n."""
    c = casy[-n:]
    return (len(c) - 1) / (c[-1] - c[0]) if len(c) > 1 and c[-1] > c[0] else 0.0


# ---------- nahled ----------

class Nahled:
    """Okno IR A | IR B s obrysem modelu v nalezene poloze a stavem. q / Esc nebo zavreni okna = konec."""
    OKNO = "Zivy beh: IR A | IR B   (q = konec)"

    def __init__(self, model_path, kalibrace, geo, pasmo):
        import otaceni_grafika as GR
        GR.init(str(model_path), kalibrace, geo)
        self.GR, self.geo, self.pasmo = GR, geo, pasmo
        cv2.namedWindow(self.OKNO, cv2.WINDOW_NORMAL)

    def _konec(self, key):
        return key in (ord("q"), 27) or cv2.getWindowProperty(self.OKNO, cv2.WND_PROP_VISIBLE) < 1

    def pumpa(self):
        return "konec" if self._konec(cv2.waitKey(30) & 0xFF) else None

    def panel(self, s, role, v):
        img = cv2.cvtColor(np.clip(s.ir1.astype(np.float32) * JAS, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        if v.nalezen:
            R, t = self.GR.to_camera(np.asarray(v.R, float), np.asarray(v.t, float), role)
            contours, ridge = self.GR.outline(R, t, self.geo[role][0], (img.shape[1], img.shape[0]))
            img[ridge] = (60, 200, 60)
            cv2.drawContours(img, contours, -1, (0, 255, 0), 2, cv2.LINE_AA)
        cv2.putText(img, role, (20, img.shape[0] - 30), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 3, cv2.LINE_AA)
        return img

    def __call__(self, a, b, v, radek, za_s):
        view = np.hstack([self.panel(a, "A", v), self.panel(b, "B", v)])
        view = cv2.resize(view, None, fx=NAHLED_SKALA, fy=NAHLED_SKALA, interpolation=cv2.INTER_AREA)
        q = v.kvalita
        posun_ok = "posun_mimo_pasmo" not in radek
        radky = [(f"okamzik {radek['index']}: {stav(radek).upper()}   bodu {q.get('bodu')}, do 5 mm "
                  f"{q.get('do5mm_pct')} %, RMS {q.get('rms_mm')} mm", (0, 255, 0) if v.nalezen else (0, 0, 255)),
                 (f"posun B-A {radek['posun_ms']:+.2f} ms" + ("" if posun_ok else " MIMO PASMO") +
                  f"   {za_s:.2f} okamziku/s   tecky {radek['tecek']['A']} / {radek['tecek']['B']}   lokalizace "
                  f"{radek['cas_lokalizace_s']:.2f} s   q = konec", (255, 255, 255) if posun_ok else (0, 200, 255))]
        bar = np.full((70, view.shape[1], 3), 30, np.uint8)
        for j, (text, barva) in enumerate(radky):
            cv2.putText(bar, text, (10, 27 + 30 * j), cv2.FONT_HERSHEY_SIMPLEX, 0.6, barva, 1, cv2.LINE_AA)
        cv2.imshow(self.OKNO, np.vstack([bar, view]))
        return "konec" if self._konec(cv2.waitKey(1) & 0xFF) else None


# ---------- spusteni ----------

def spust(kamery, meta, kalibrace, model_path, slozka, fps, pasmo, max_okamziku=0, max_s=0.0, nahled=False,
          parametry=None, tisk=print):
    """Lokalizator s modelem a kalibraci A-B, zapis do slozka (ZapisBehu, meta doplnena o kalibraci, lokalizator
    a parametry behu) a beh. slozka None = ukazka bez ukladani (BezZapisu). meta = meta.json kamer (cameras
    v poradi A, B, sync ...). Vraci souhrn behu."""
    from lokalizator import DET, SLED, Lokalizator
    meta = dict(meta, kalibrace={k: kalibrace[k] for k in ("R_B_do_A", "t_B_do_A_mm", "zdroj", "kamery", "kontroly")
                                 if k in kalibrace},
                lokalizator={"model": (MODEL.parent / Path(model_path).name).as_posix(), "DET": DET, "SLED": SLED},
                zivy_beh=dict(parametry or {}, pasmo_ms=None if pasmo is None else list(pasmo), fps=fps,
                              max_okamziku=max_okamziku, max_s=max_s))
    zapis = okamziky.BezZapisu(meta) if slozka is None else okamziky.ZapisBehu(slozka, meta)
    _, geo = geometrie_kamer(meta)
    lok = Lokalizator(model_path, kalibrace["R_B_do_A"], kalibrace["t_B_do_A_mm"])
    okno = Nahled(model_path, kalibrace, geo, pasmo) if nahled else None
    tisk("Ukazka: nic se neuklada" if slozka is None else f"Beh: {slozka}")
    try:
        return beh(kamery, lok, zapis, geo, fps, pasmo, max_okamziku, max_s, okno, tisk)
    finally:
        if okno is not None:
            cv2.destroyAllWindows()


def parse_args():
    from capture_2cam import add_sync_args
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--nazev", help="nazev mereni: slozka captures/<cas>_live_<nazev> (povinny krome --demo)")
    p.add_argument("--demo", action="store_true", help="ukazka: beh a nahled bez ukladani, nic na disk")
    p.add_argument("--note", default="", help="poznamka do meta.json (cast testu, sestava)")
    p.add_argument("--data", type=Path, default=ROOT,
                   help="koren s captures/ a test_object/, vychozi: repozitar (%(default)s)")
    p.add_argument("--kalibrace", type=Path, help="calib_pair.json, vychozi: nejnovejsi z p2 v <data>/captures")
    p.add_argument("--serials", help="seriova cisla A,B; vychozi: z kalibrace (jine nez v kalibraci = chyba)")
    p.add_argument("--fps", type=int, default=30,
                   help="snimkovani kamer, vychozi: %(default)s (nizsi = pomalejsi nastaveni posunu)")
    p.add_argument("--exposure", type=float, default=12, help="ms, obe kamery, vychozi: %(default)s")
    p.add_argument("--gain", type=int, default=16, help="vychozi: %(default)s")
    p.add_argument("--laser-power", type=int, default=360, help="mW, vychozi: %(default)s")
    p.add_argument("--max-okamziku", type=int, default=0, help="konec po N okamzicich (0 = az klavesou)")
    p.add_argument("--max-s", type=float, default=0, help="konec po N sekundach (0 = az klavesou)")
    p.add_argument("--bez-nahledu", action="store_true", help="bez okna (konec Ctrl+C nebo --max-*)")
    p.add_argument("--simulace", type=Path,
                   help="bez kamer: napodobene kamery prehravaji IR snimky zaznamu (slozka v captures/), vystup "
                        "do <data>/vystupy/<cas>_live_sim_<nazev>/")
    p.add_argument("--sim-posun", type=float, default=1.0, help="simulace: posun B-A v ms, vychozi: %(default)s")
    p.add_argument("--kalibrace-serie", action="store_true",
                   help="simulace: kalibrace A-B ze zaznamu (video 2026-12-11: serie), ne z p2")
    add_sync_args(p)
    args = p.parse_args()
    if not args.demo and not args.nazev:
        p.error("--nazev je povinny (nebo --demo pro ukazku bez ukladani)")
    args.nazev = args.nazev or "demo"
    if args.demo and not any(a.startswith("--sync-pasmo") for a in sys.argv[1:]):
        args.sync_pasmo = "vyp"             # ukazka: hned nabehnout, posun se jen zmeri
    return args


def kamery_rs(args, serials):
    """Spustene kamery A a B (capture_2cam.open_pair: global_time, emitter_always_on = 0, nastaveni posunu),
    emitory AB, nastaveni IR. serials = "A,B" nebo None. args se nemeni (open_pair dostane kopii s formatem a
    rozlisenim). Pri --sync-pasmo vyp se posun nenastavuje, jen jednou zmeri: meta.sync.nastaveno = false,
    pasmo_ms = null. Vraci (cams, [KameraRS A, B], meta kamer)."""
    import pyrealsense2 as rs
    from capture_2cam import close_pair, grab, meta_kamer, open_pair, set_emitters
    from common import IR_OPTIONS, SETTLE_FRAMES, read_options, zmer_posun
    nast = argparse.Namespace(**dict(vars(args), serials=serials, format="y8", width=1280, height=800))
    cams = open_pair(nast)
    try:
        set_emitters(cams, "AB", round(nast.exposure * 1000), nast)
        grab(cams, skip=SETTLE_FRAMES)
        meta = {"test": f"live_{nast.nazev}", "datetime": datetime.now().isoformat(timespec="seconds"),
                "note": nast.note, "pyrealsense2": rs.__version__, "cameras": meta_kamer(nast, cams)}
        for cam in cams:
            meta["cameras"][cam.serial]["nastaveni"] = read_options(
                cam.sensor, IR_OPTIONS + ("emitter_always_on", "global_time_enabled"))
        if getattr(cams[0], "sync", None):
            meta["sync"] = dict(cams[0].sync, nastaveno=True)
        else:                               # --sync-pasmo vyp: posun nahodny, jen zmereny (a domena casu)
            m = zmer_posun([c.pipe for c in cams], nast.fps, n=30)
            meta["sync"] = {"nastaveno": False, "pasmo_ms": None, "posun_ms": m["posun_ms"],
                            "domena_casu": m["domena_casu"]}
            print(f"Posun kamer se nenastavuje (--sync-pasmo vyp): B-A {m['posun_ms']:+.2f} ms, pasmo neplati")
    except BaseException:
        close_pair(cams)
        raise
    return cams, [KameraRS(c) for c in cams], meta


def main():
    args = parse_args()
    pasmo = None if args.sync_pasmo == "vyp" else tuple(float(x) for x in args.sync_pasmo.split(","))
    model_path = args.data / MODEL
    if not model_path.exists():
        print(f"Chybi model {model_path}: zkopiruj slozku test_object/ ze serveru (F:\\beton_snimani\\test_object)",
              file=sys.stderr)
        return 1
    try:
        if args.simulace and args.kalibrace_serie:
            zaznam = okamziky.prehrani(args.simulace)
            kal = dict(zaznam.kalibrace, zdroj=zaznam.kalibrace_zdroj)
        else:
            kal = kalibrace_p2(args.data / "captures", args.kalibrace)
    except KalibraceChyba as e:
        print(e, file=sys.stderr)
        return 1
    print(f"Kalibrace A-B: {kal['zdroj']}")
    parametry = {"nazev": args.nazev, "exposure_ms": args.exposure, "gain": args.gain,
                 "laser_power_mw": args.laser_power, "emitory": "AB", "sync_pasmo": args.sync_pasmo}
    cams = None
    if args.simulace:
        kamery, meta = sim_kamery(args.simulace, args.sim_posun)
        parametry.update(simulace=str(args.simulace), sim_posun_ms=args.sim_posun)
        slozka = args.data / "vystupy" / f"{datetime.now():%Y%m%d_%H%M%S}_live_sim_{args.nazev}"
    else:
        kamery_kal = kal.get("kamery") or {}
        serials = args.serials
        if serials is None and kamery_kal:
            serials = ",".join(kamery_kal[r] for r in "AB")
        elif kamery_kal and serials.split(",") != [kamery_kal[r] for r in "AB"]:
            print(f"--serials {serials} nesouhlasi s kalibraci {kamery_kal}, zopakuj p2 nebo uprav --serials",
                  file=sys.stderr)
            return 1
        try:
            cams, kamery, meta = kamery_rs(args, serials)
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 1
        slozka = args.data / "captures" / f"{datetime.now():%Y%m%d_%H%M%S}_live_{args.nazev}"
    if args.demo:
        slozka = None
    parametry["nastaveni_posunu"] = meta.get("sync")
    print("Parametry behu:", json.dumps(parametry, ensure_ascii=True))
    print(f"Model {model_path}, kamery A {list(meta['cameras'])[0]}, B {list(meta['cameras'])[1]}")
    try:
        s = spust(kamery, meta, kal, model_path, slozka, args.fps, pasmo, args.max_okamziku, args.max_s,
                  not args.bez_nahledu, parametry)
    finally:
        if cams is not None:
            from capture_2cam import close_pair
            close_pair(cams)
    mimo = ("pasmo posunu neplati (--sync-pasmo vyp)" if s["posun_mimo_pasmo"] is None else
            f"posun mimo pasmo {s['posun_mimo_pasmo']}x")
    print(f"Konec ({s['duvod']}): {s['okamziku']} okamziku za {s['delka_s']} s, {s['okamziku_za_s']} okamziku/s, "
          f"druhy {s['druhy']}, {mimo}")
    if slozka is None:
        print("Ukazka: nic se neulozilo")
    else:
        print(f"Ulozeno: {slozka}")
        print(f"Na serveru: python tools/experimental/prehrani.py captures/{slozka.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
