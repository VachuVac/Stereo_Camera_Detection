"""Zdroj okamziku (spec .scratch/zivy-beh): okamzik = 3D tecky kamery A a B (kazda ve svych souradnicich, mm),
IR snimky obou kamer, casy obou kamer a posun kamer B - A. Lokalizator z okamziku dostava jen tecky A a B.

Tento modul ma prehravani ulozenych dat (server) a zapis ziveho behu (notebook, ukol 03):
  prehrani(slozka)   ulozeny zivy beh (captures/<cas>_live_<nazev>/, tvar v docs/DATA.md) nebo video
                     z 2026-12-11 (captures/20261211_170505_video_otaceni, tecky z mezipameti results/tecky.npz)
  ZapisBehu          zapis ziveho behu okamzik po okamziku (prezije preruseni: kazdy okamzik hned na disk)
  BezZapisu          stejne rozhrani bez ukladani (ukazka --demo v zivy_beh.py, nic na disk)

Bez vlastniho spusteni; vyhodnoceni prehraneho behu je tools/experimental/prehrani.py. Bez pyrealsense2 krome
casoveho posunu z common.py; bezi i na Linuxu.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from common import kalibrace_ab, posun_snimku

OKAMZIKY = "okamziky.jsonl"                  # zivy beh: jeden radek JSON na okamzik
KONEC = "konec.json"                         # zivy beh: souhrn po radnem ukonceni (pri preruseni chybi)
# Video z 2026-12-11: kalibrace A-B ze serie (stejna sestava), jako dosavadni vyhodnoceni (detekce_live.py)
SERIE_20261211 = "20261211_163245_otaceni_0"


@dataclass
class Okamzik:
    index: int                      # poradi okamziku v behu (0, 1, ...)
    a: np.ndarray                   # 3D tecky kamery A v A, mm, float32 (N, 3)
    b: np.ndarray                   # 3D tecky kamery B v B, mm
    cas_ms: dict                    # {"A": cas snimku A, "B": cas snimku B} v ms (casova znacka SDK)
    posun_ms: float                 # posun kamer B - A zabaleny na periodu snimkovani
    slozka: Path | None = None      # slozka s IR snimky
    serials: dict = field(default_factory=dict)   # {"A": serial, "B": serial}
    snimky: dict = field(default_factory=dict)    # {"A": index souboru snimku A, "B": ...}
    vysledek: dict | None = None    # ulozeny vysledek lokalizatoru (zivy beh), jinak None
    zaznam: dict = field(default_factory=dict)    # cely ulozeny radek okamziku (zivy beh)

    def ir_cesta(self, role, kanal=1):
        """Cesta k IR snimku kamery role ("A"/"B"), kanal 1 = levy IR, 2 = pravy."""
        return self.slozka / f"{self.serials[role]}_ir{kanal}_{self.snimky[role]:03d}.png"

    def ir(self, role, kanal=1):
        return cv2.imread(str(self.ir_cesta(role, kanal)), cv2.IMREAD_UNCHANGED)


def kamery_behu(meta):
    """Role kamer a fps z meta.json mereni dvema kamerami: ({"A": serial, "B": serial}, fps). Role z "role"
    kamery, jinak podle poradi v meta["cameras"] (A, B)."""
    serials = {v.get("role", r): s for r, (s, v) in zip("AB", meta["cameras"].items())}
    return serials, next(iter(meta["cameras"].values()))["fps"]


class Prehrani:
    """Ulozeny beh jako zdroj okamziku: meta (meta.json), kalibrace A-B, serials a okamziky() v poradi."""

    def __init__(self, slozka, meta, kalibrace, druh):
        self.slozka, self.meta, self.kalibrace, self.druh = Path(slozka), meta, kalibrace, druh
        self.serials, self.fps = kamery_behu(meta)

    def okamziky(self, n=None):
        """Okamziky v poradi (generator), nejvys n."""
        raise NotImplementedError


class _Video20261211(Prehrani):
    """Video z 2026-12-11: snimek A sparovany se snimkem B nejblizsim casem (jako detekce_live.video_snimky),
    tecky z results/tecky.npz (klice A<index>, B<index>)."""

    def __init__(self, slozka, meta):
        cesta = Path(slozka).parent / SERIE_20261211 / "results" / "otaceni.json"
        super().__init__(slozka, meta, kalibrace_ab(cesta), "video_20261211")
        self.kalibrace_zdroj = str(cesta)
        sa, sb = self.serials["A"], self.serials["B"]
        frames = [f for f in meta["frames"] if f["step"] == "video"]
        ta = np.array([f["cameras"][sa]["ir1"]["timestamp_ms"] for f in frames])
        tb = np.array([f["cameras"][sb]["ir1"]["timestamp_ms"] for f in frames])
        self._pary = []
        for k, f in enumerate(frames):
            j = int(np.abs(tb - ta[k]).argmin())
            self._pary.append((f["index"], frames[j]["index"], float(ta[k]), float(tb[j])))

    def __len__(self):
        return len(self._pary)

    def okamziky(self, n=None):
        with np.load(self.slozka / "results" / "tecky.npz") as z:
            for k, (ia, ib, ta, tb) in enumerate(self._pary[:n]):
                yield Okamzik(k, z[f"A{ia}"], z[f"B{ib}"], {"A": ta, "B": tb}, posun_snimku(ta, tb, self.fps),
                              self.slozka, self.serials, {"A": ia, "B": ib})


class _ZivyBeh(Prehrani):
    """Ulozeny zivy beh (tvar v docs/DATA.md): meta.json, okamziky.jsonl, tecky_<index>.npz, IR snimky."""

    def __init__(self, slozka, meta):
        super().__init__(slozka, meta, meta["kalibrace"], "zivy_beh")
        self.kalibrace_zdroj = meta["kalibrace"].get("zdroj")
        self._radky = []
        with open(self.slozka / OKAMZIKY, encoding="utf-8") as f:
            for line in f:
                try:
                    self._radky.append(json.loads(line))
                except json.JSONDecodeError:            # neuplny posledni radek po preruseni behu
                    break
        konec = self.slozka / KONEC
        self.konec = json.loads(konec.read_text(encoding="utf-8")) if konec.exists() else None

    def __len__(self):
        return len(self._radky)

    def okamziky(self, n=None):
        for r in self._radky[:n]:
            with np.load(self.slozka / tecky_soubor(r["index"])) as z:
                a, b = z["A"], z["B"]
            yield Okamzik(r["index"], a, b, r["cas_ms"], r["posun_ms"], self.slozka, self.serials,
                          {"A": r["index"], "B": r["index"]}, r["vysledek"], r)


def tecky_soubor(index):
    return f"tecky_{index:03d}.npz"


def _json(x):
    """Prevod numpy typu pro json.dumps."""
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, np.generic):
        return x.item()
    raise TypeError(f"nelze ulozit do JSON: {type(x)}")


def vysledek_json(v):
    """Vysledek lokalizatoru (lokalizator.Vysledek) jako dict pro ulozeni: nalezen, druh, R, t (mm), kvalita."""
    return {"nalezen": bool(v.nalezen), "druh": v.druh,
            "R": None if v.R is None else np.asarray(v.R, float).tolist(),
            "t": None if v.t is None else np.asarray(v.t, float).tolist(),
            "kvalita": json.loads(json.dumps(v.kvalita, default=_json))}


class ZapisBehu:
    """Zapis ziveho behu do nove slozky (docs/DATA.md, oddil Zivy beh). meta.json se zapise hned (musi mit
    cameras v poradi A, B s "role" a "fps", kalibrace s R_B_do_A a t_B_do_A_mm). Kazdy okamzik se hned zapise
    na disk (IR snimky, tecky, radek v okamziky.jsonl), takze data zustanou i pri preruseni. Nic neprepisuje."""

    def __init__(self, slozka, meta):
        self.slozka = Path(slozka)
        self.slozka.mkdir(parents=True, exist_ok=True)
        if (self.slozka / "meta.json").exists() or (self.slozka / OKAMZIKY).exists():
            raise FileExistsError(f"{self.slozka}: beh uz existuje, neprepisuje se")
        self.serials, self.fps = kamery_behu(meta)
        (self.slozka / "meta.json").write_text(json.dumps(meta, indent=2, default=_json), encoding="utf-8")
        self.index = 0

    def uloz(self, ir, a, b, cas_ms, vysledek, **extra):
        """Jeden okamzik. ir = {"A": (ir1, ir2), "B": (ir1, ir2)} obrazy, a, b = 3D tecky (mm, kazda kamera ve
        svych souradnicich), cas_ms = {"A", "B"} casove znacky snimku (ms), vysledek = vysledek_json(...) nebo
        dict stejneho tvaru, extra = dalsi udaje okamziku (napr. cas_lokalizace_s, frame_number). Vraci radek."""
        k = self.index
        for role in "AB":
            for kanal, img in enumerate(ir[role], 1):
                cv2.imwrite(str(self.slozka / f"{self.serials[role]}_ir{kanal}_{k:03d}.png"), img)
        np.savez(self.slozka / tecky_soubor(k), A=np.asarray(a, np.float32), B=np.asarray(b, np.float32))
        radek = radek_okamziku(k, a, b, cas_ms, self.fps, vysledek, extra)
        with open(self.slozka / OKAMZIKY, "a", encoding="utf-8") as f:
            f.write(json.dumps(radek, default=_json) + "\n")
            f.flush()
        self.index += 1
        return radek

    def konec(self, souhrn):
        """Souhrn po radnem ukonceni (konec.json): pocty, cas behu, duvod konce ..."""
        (self.slozka / KONEC).write_text(json.dumps(dict(souhrn, okamziku=self.index), indent=2, default=_json),
                                         encoding="utf-8")


def radek_okamziku(k, a, b, cas_ms, fps, vysledek, extra):
    """Radek okamziku v okamziky.jsonl (docs/DATA.md): index, casy, posun B-A, pocty tecek, extra, vysledek."""
    return {"index": k, "cas_ms": {r: float(cas_ms[r]) for r in "AB"},
            "posun_ms": posun_snimku(cas_ms["A"], cas_ms["B"], fps),
            "tecek": {"A": len(a), "B": len(b)}, **extra, "vysledek": vysledek}


class BezZapisu:
    """Rozhrani ZapisBehu bez ukladani (ukazka, zivy_beh.py --demo): radky okamziku se jen vrati, nic na disk."""

    def __init__(self, meta):
        self.serials, self.fps = kamery_behu(meta)
        self.slozka, self.index = None, 0

    def uloz(self, ir, a, b, cas_ms, vysledek, **extra):
        radek = radek_okamziku(self.index, a, b, cas_ms, self.fps, vysledek, extra)
        self.index += 1
        return radek

    def konec(self, souhrn):
        pass


def prehrani(slozka):
    """Zdroj okamziku z ulozenych dat: zivy beh (okamziky.jsonl) nebo video z 2026-12-11."""
    slozka = Path(slozka)
    meta = json.loads((slozka / "meta.json").read_text(encoding="utf-8"))
    if (slozka / OKAMZIKY).exists():
        return _ZivyBeh(slozka, meta)
    if (slozka / "results" / "tecky.npz").exists() and any(f.get("step") == "video" for f in meta["frames"]):
        return _Video20261211(slozka, meta)
    raise SystemExit(f"{slozka}: neznamy tvar dat (ani zivy beh, ani video s results/tecky.npz)")
