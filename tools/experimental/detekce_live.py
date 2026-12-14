"""EXPERIMENTALNI: detekce a fit bloku v zivem obrazu jen z 3D tecek obou kamer (spec .scratch/detekce-live).

Jedina hranice je Lokalizator: vytvori se s modelem a kalibraci A-B, dostava jen 3D tecky kamery A (v A) a
kamery B (v B) a vraci polohu bloku (R, t v souradnicich A, mm; x_A = R @ x_model + t) nebo "blok tu neni".
Fit je prevzaty beze zmeny z otaceni_fit.py (fit_near), bez vyberu bodu u desky ChArUco.

Rezimy:
  povodi  Povodi konvergence fitu (ticket 01): v kazde z 13 poloh serie z 2026-12-11 fit z nahodne
          posunutych a natocenych startu kolem reference, podil uspechu (do 5 mm a 1 st, modulo 180 st)
          podle velikosti poruchy. Porovnava se (a) s referenci serie (prumer 10 fitu AB s deskou) a
          (b) s "dosazitelnou referenci" = fit bez desky ze startu v referenci na stejnem paru. Zaver
          o povodi se dela z (b).
  serie   Detekce na 13 polohach serie (ticket 02): kazdy par AB samostatne novym lokalizatorem (bez pameti),
          uspech do 5 mm a 1 st (modulo 180 st) od (b), vedle toho odchylka od (a). Tabulka serie.md/json
          a obrazky (obrys modelu z lokalizatoru pres IR obraz A a B) pro prvni par kazde polohy a pro kazdou
          falesnou polohu nebo nenalezeni (--bez-obrazku vypne).
  video   Prehrani videa z 2026-12-11 (ticket 03): 1030 snimku v poradi do jednoho lokalizatoru (nevidi budouci
          snimky, pamatuje si jen posledni polohu): prvni snimek a po ztrate detekce, jinak sledovani. Uspech do
          5 mm a 1 st (modulo 180 st) od dosavadniho fitu videa (otaceni_video.json), vedle toho od (b). Navic
          samostatna detekce na kazdem N-tem snimku (--detekce-krok). video.md/json/png a obrazky (zacatek, stred,
          konec, nejhorsi snimky, detekce, falesne polohy, nenalezeni).

  bez_bloku  Blok tu neni (ticket 04): snimky bez bloku se stejnou kalibraci z 2026-12-11 nejsou, proto se body
          bloku (do D mm od modelu v poloze (b)) z 3D tecek umele odeberou: 130 paru serie a kazdy --video-krok
          snimek videa (blok v rukou). Uplne odebrani musi dat "blok tu neni"; castecne (nahodny podil, cast delky,
          jen nektere steny) ukaze, kdy se poloha vrati a jestli je spravna.

Detekce (Lokalizator.detekce, parametry DET pevne a vypsane ve vystupu): podlaha RANSAC -> vrstvy rovnobezne
s podlahou -> shluky ve vrstve velikosti horni plochy bloku -> hlavni osa -> 9 startu na kandidata (stoceni
-10/0/+10 st x napric -25/0/+25 mm) -> fit -> od fitu s nejvic body do 5 mm prvni, ktery ma >= 150 takovych bodu
a >= 70 % a malo bodu v rozporu s blokem (vedle horni plochy, pred modelem, za modelem) -> jinak "blok tu neni".
Ze dvou soumernych poloh vraci tu, kde osa +y modelu miri vic doprava v obraze kamery A.

Sledovani (Lokalizator.sledovani, parametry SLED): fit ze startu v posledni poloze, ze dvou soumernych poloh ta
blizsi k posledni. Ztrata (< 100 bodu, < 70 % do 5 mm, nebo okoli + za modelem > 65; body pred modelem se
nepocitaji kvuli rukam na bloku) -> detekce na tomtez snimku.

Data se ctou z --data (koren s captures/ a test_object/), jen z mezipameti 3D tecek results/tecky.npz;
surova data se nemeni. Vystup: <data>/vystupy/detekce_live/<rezim>/.

Spusteni:
  python tools/experimental/detekce_live.py povodi --data F:/beton_snimani
  python tools/experimental/detekce_live.py povodi --data F:/beton_snimani --starty 5 --workers 16   (rychla zkouska)
  python tools/experimental/detekce_live.py serie --data F:/beton_snimani
  python tools/experimental/detekce_live.py serie --data F:/beton_snimani --pary 1 --bez-obrazku   (rychla zkouska)
  python tools/experimental/detekce_live.py video --data F:/beton_snimani
  python tools/experimental/detekce_live.py video --data F:/beton_snimani --snimku 50 --bez-obrazku   (rychla zkouska)
  python tools/experimental/detekce_live.py bez_bloku --data F:/beton_snimani --pary 1 --video-krok 200 --bez-obrazku
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import otaceni_fit as O  # noqa: E402

SERIE0 = "20261211_163245_otaceni_0"            # prvni slozka serie, v ni otaceni.json (kalibrace, reference)
MODEL = Path("test_object") / "mesh_v2026_osy.stl"
SYM = np.diag([-1.0, -1.0, 1.0])                # soumerna poloha: 180 st kolem svisle osy modelu (z)
TOL_MM, TOL_ST = 5.0, 1.0                       # uspech: stred do 5 mm a natoceni do 1 st (modulo 180 st)
ZTRATA_BODU, ZTRATA_PCT = 100, 70               # kriterium ztraty jako ve videu (otaceni_fit.py)


# ---------- lokalizator (jedina hranice) ----------

@dataclass
class Vysledek:
    R: np.ndarray | None        # None = blok tu neni
    t: np.ndarray | None
    druh: str                   # "start" (fit z dane polohy), "detekce" nebo "sledovani"
    kvalita: dict               # bodu, do5mm_pct, rms_mm

    @property
    def nalezen(self):
        return self.R is not None


class Lokalizator:
    """Poloha bloku jen z 3D tecek obou kamer. Mezi volanimi si pamatuje jen posledni polohu (self.posledni)."""

    def __init__(self, model_path, R_BA, t_BA):
        self.model = O.Model(model_path)
        self.povrch = O.F.sample_surface(O.F.load_stl(model_path), DET["povrch_bodu"], seed=1)   # volny prostor
        self.Rc, self.tc = np.asarray(R_BA, float), np.asarray(t_BA, float)
        self.posledni = None

    @classmethod
    def ze_souboru(cls, model_path, otaceni_json):
        """Kalibrace A-B z otaceni.json (jen kalibrace, nic dalsiho ze sceny)."""
        k = json.loads(Path(otaceni_json).read_text(encoding="utf-8"))["kalibrace"]
        return cls(model_path, k["R_B_do_A"], k["t_B_do_A_mm"])

    def mrak(self, a, b):
        return O.Cloud(np.asarray(a, np.float32), np.asarray(b, np.float32), self.Rc, self.tc)

    def fit_od(self, a, b, R0, t0):
        """Fit ze startu (R0, t0): spolecny posledni krok detekce i sledovani. Pamet se nemeni."""
        R, t, q = O.fit_near(self.mrak(a, b), self.model, np.asarray(R0, float), np.asarray(t0, float), None)
        return Vysledek(R, t, "start", q)

    def lokalizuj(self, a, b):
        """Jeden okamzik ziveho obrazu: sledovani od posledni polohy, kdyz je; pri ztrate (nebo bez posledni
        polohy) detekce. Pamatuje si jen posledni polohu."""
        v = self.sledovani(a, b) if self.posledni is not None else None
        if v is None or not v.nalezen:
            ztraceno = v.kvalita if v is not None else None
            v = self.detekce(a, b)
            if ztraceno is not None:
                v.kvalita["sledovani_ztraceno"] = ztraceno
        self.posledni = (v.R, v.t) if v.nalezen else None
        return v

    def sledovani(self, a, b):
        """Fit ze startu v posledni poloze; ze dvou soumernych poloh ta blizsi k posledni. Ztrata (kriterium
        jako ve videu: < SLED["bodu"] bodu nebo < SLED["pct"] % do 5 mm, nebo rozpor za modelem / vedle horni
        plochy nad SLED["rozpor_max"]) -> nenalezeno. Body pred modelem se nepocitaji (ruce na bloku).
        Pamet se nemeni."""
        R0, t0 = self.posledni
        cl = self.mrak(a, b)
        R, t, q = O.fit_near(cl, self.model, R0, t0, None)
        if O.C.rot_angle(R0.T @ (R @ SYM)) < O.C.rot_angle(R0.T @ R):
            R = R @ SYM
        q = dict(q, bodu5=bodu5(q))
        if SLED["rozpor_max"] is not None:
            q.update(rozpor(cl.xyz, a, b, self.model, self.povrch, R, t, self.Rc, self.tc))
            q["rozpor_sled"] = q["okoli"] + q["za_modelem"]
        if (q["bodu"] < SLED["bodu"] or q.get("do5mm_pct", 0) < SLED["pct"]
                or (SLED["rozpor_max"] is not None and q["rozpor_sled"] > SLED["rozpor_max"])):
            return Vysledek(None, None, "sledovani", q)
        return Vysledek(R, t, "sledovani", q)

    def detekce(self, a, b):
        """Poloha bez jakekoli predchozi znalosti: podlaha -> vrstvy nad podlahou -> shluk velikosti horni plochy
        bloku -> hlavni osa -> starty -> fit -> od fitu s nejvic body do 5 mm prvni, ktery projde prahem kvality
        a kontrolou rozporu (body vedle horni plochy, pred modelem, za modelem). Zadny -> blok tu neni.
        Pamet se nemeni."""
        cl = self.mrak(a, b)
        kand = kandidati(cl.xyz, self.model)
        fity = []
        for R0, t0 in starty_detekce(kand, self.model.hi[2] - self.model.center[2]):
            R, t, q = O.fit_near(cl, self.model, R0, t0, None)
            fity.append((R, t, dict(q, bodu5=bodu5(q))))
        fity.sort(key=lambda f: -f[2]["bodu5"])                       # stabilni razeni: deterministicke
        info = {"kandidatu": len(kand), "fitu": len(fity), "vyrazeno_rozpor": 0}
        for R, t, q in fity:
            if q["bodu5"] < DET["prah_bodu5"] or q.get("do5mm_pct", 0) < DET["prah_pct"]:
                continue
            q.update(rozpor(cl.xyz, a, b, self.model, self.povrch, R, t, self.Rc, self.tc))
            if q["rozpor"] <= DET["rozpor_max"]:
                return Vysledek(*normalizuj_detekce(R, t), "detekce", dict(q, **info))
            info["vyrazeno_rozpor"] += 1
            info["rozpor_min_vyrazeny"] = min(info.get("rozpor_min_vyrazeny", 10 ** 9), q["rozpor"])
        q = dict(fity[0][2], **info) if fity else dict({"bodu": 0, "bodu5": 0}, **info)
        return Vysledek(None, None, "detekce", q)


# ---------- detekce (pevne parametry, stejne pro vsechny snimky) ----------

DET = {
    "podlaha_prah_mm": 15,        # RANSAC roviny podlahy (nejvetsi rovina), seminko 0, 500 iteraci
    "nad_podlahou_mm": 40,        # body nizsi = podlaha
    "vrstva_krok_mm": 10,         # vrstvy rovnobezne s podlahou: stred po 10 mm, tloustka +-10 mm
    "vrstva_pul_mm": 10,
    "raster_mm": 10,              # shluky ve vrstve: raster v rovine podlahy, spojeni do 30 mm
    "spoj_mm": 30,
    "min_bodu": 30,               # shluk s mene body se nebere
    "delka_mm": (450, 850),       # rozmer shluku (2.-98. percentil podel / napric hlavni osy)
    "sirka_mm": (90, 260),
    "kandidatu": 4,               # nejvic bodu; duplicity (stred do 40 mm, osa do 10 st) vynechany
    "stoceni_st": (-10, 0, 10),   # starty kolem svisle osy (ukol 01) ...
    "napric_mm": (-25, 0, 25),    # ... x posuny napric
    "povrch_bodu": 200000,        # volny prostor: hustota bodu povrchu modelu pro z-buffer
    "uhel_bunka": 0.004,          # volny prostor: bunka z-bufferu modelu v rad (~4,5 mm na 1,1 m)
    "prostor_mm": 15,             # tecka o vic blize / dal nez model = zakryva model / videna skrz model
    "okoli_mm": (10, 60),         # body ve vysce horni plochy (+-15 mm) 10-60 mm vedle jejiho obrysu: blok je
    "okoli_vyska_mm": 15,         # samostatny shluk, ne kus vetsi plochy (stul)
    "rozpor_max": 65,             # okoli + pred + za modelem (bodu); vic = fit se vyradi
    "prah_bodu5": 150,           # blok tu neni: mene bodu do 5 mm od modelu ...
    "prah_pct": 70,               # ... nebo mene nez 70 % bodu fitu do 5 mm
}


SLED = {
    "bodu": ZTRATA_BODU,          # ztrata sledovani: mene bodu fitu ...
    "pct": ZTRATA_PCT,            # ... nebo mene % do 5 mm (kriterium z videa, otaceni_fit.py)
    "rozpor_max": 65,             # ... nebo okoli + za modelem nad prahem (None = nepocitat); pred modelem ne
}


def bodu5(q):
    """Pocet bodu fitu do 5 mm od modelu: kriterium vyberu (ukol 01: samotny do5mm_pct vybira spatne)."""
    return int(round(q["bodu"] * q.get("do5mm_pct", 0) / 100))


def podlaha(xyz):
    """Normala nahoru (ke kamere A) a vyska bodu nad podlahou."""
    n, d, _ = O.D.ransac_plane(xyz, DET["podlaha_prah_mm"], iterations=500, seed=0)
    if d < 0:                     # kamera A (pocatek) je nad podlahou
        n, d = -n, -d
    return n, d, xyz @ n + d


def kandidati(xyz, model):
    """Kandidati horni plochy bloku: [(stred horni plochy v A, osa delky v A, nahoru v A, bodu)]."""
    up, d, h = podlaha(xyz)
    e1 = np.array([1.0, 0, 0]) - up * up[0]
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(up, e1)
    uv = np.c_[xyz @ e1, xyz @ e2]
    hw, r = DET["vrstva_pul_mm"], DET["raster_mm"]
    k = max(1, int(round(DET["spoj_mm"] / r)))
    kern = np.ones((2 * k + 1, 2 * k + 1), np.uint8)
    out = []
    above = h > DET["nad_podlahou_mm"]
    if not above.any():
        return []
    for h0 in np.arange(DET["nad_podlahou_mm"] + hw, h[above].max() + DET["vrstva_krok_mm"], DET["vrstva_krok_mm"]):
        sel = np.flatnonzero(np.abs(h - h0) <= hw)
        if len(sel) < DET["min_bodu"]:
            continue
        p = uv[sel]
        lo = p.min(0)
        ij = np.floor((p - lo) / r).astype(int)
        img = np.zeros((ij[:, 1].max() + 1, ij[:, 0].max() + 1), np.uint8)
        img[ij[:, 1], ij[:, 0]] = 1
        lab = cv2.connectedComponents(cv2.dilate(img, kern), connectivity=8)[1][ij[:, 1], ij[:, 0]]
        for c in np.unique(lab):
            m = lab == c
            if m.sum() < DET["min_bodu"]:
                continue
            q = p[m]
            mu = q.mean(0)
            ax = np.linalg.svd(q - mu, full_matrices=False)[2][0]
            s, w = (q - mu) @ ax, (q - mu) @ np.array([-ax[1], ax[0]])
            (s0, s1), (w0, w1) = np.percentile(s, [2, 98]), np.percentile(w, [2, 98])
            if not (DET["delka_mm"][0] <= s1 - s0 <= DET["delka_mm"][1]
                    and DET["sirka_mm"][0] <= w1 - w0 <= DET["sirka_mm"][1]):
                continue
            c2 = mu + ax * (s0 + s1) / 2 + np.array([-ax[1], ax[0]]) * (w0 + w1) / 2
            top = float(np.median(h[sel[m]]))
            axis = ax[0] * e1 + ax[1] * e2
            center = c2[0] * e1 + c2[1] * e2 + up * (top - d)       # h = x.up + d
            out.append((center, axis, up, int(m.sum())))
    out.sort(key=lambda c: -c[3])
    keep = []
    for c in out:
        if all(np.linalg.norm(c[0] - o[0]) > 40 or abs(c[1] @ o[1]) < np.cos(np.radians(10)) for o in keep):
            keep.append(c)
        if len(keep) == DET["kandidatu"]:
            break
    return keep


def starty_detekce(kand, half_height):
    """Pro kazdeho kandidata: model z nahoru, y podel osy (jeden smer, soumerna poloha se normalizuje az po fitu),
    stred o polovinu vysky pod horni plochou; stoceni x posun napric."""
    for center, axis, up, _ in kand:
        for st in DET["stoceni_st"]:
            y = rot(up, st) @ axis
            y -= up * (y @ up)
            y /= np.linalg.norm(y)
            x = np.cross(y, up)
            R0 = np.c_[x, y, up]
            for s in DET["napric_mm"]:
                yield R0, center - up * half_height + x * s


def volny_prostor(a, b, povrch, R, t, Rc, tc):
    """Kontrola volneho prostoru: model v poloze (R, t) promitnuty do kazde kamery (z-buffer z bodu povrchu
    natocenych ke kamere, bunka DET["uhel_bunka"] rad), kazda tecka kamery, ktera padne na model, se porovna
    s hloubkou modelu. pred = tecka o vic nez DET["prostor_mm"] blize (zakryva model), za = dal (kamera vidi skrz
    model, tj. tam blok neni). Vraci (na_modelu, pred, za)."""
    cell, tol = DET["uhel_bunka"], DET["prostor_mm"]
    out = np.zeros(3, int)
    for xyz, Rk, tk in ((a, R, t), (b, Rc.T @ R, Rc.T @ (t - tc))):
        p = povrch[0] @ Rk.T + tk
        p = p[(povrch[1] @ Rk.T * p).sum(1) < 0]                     # plochy natocene ke kamere
        x = np.asarray(xyz, float)
        x = x[x[:, 2] > 0]
        ip = np.floor(p[:, :2] / p[:, 2:] / cell).astype(np.int64)
        ix = np.floor(x[:, :2] / x[:, 2:] / cell).astype(np.int64)
        lo, hi = ip.min(0), ip.max(0) + 1
        size = hi - lo
        zb = np.full(size[0] * size[1], np.inf)
        np.minimum.at(zb, (ip[:, 0] - lo[0]) * size[1] + ip[:, 1] - lo[1], np.linalg.norm(p, axis=1))
        ins = ((ix >= lo) & (ix < hi)).all(1)
        zm = zb[(ix[ins, 0] - lo[0]) * size[1] + ix[ins, 1] - lo[1]]
        hit = np.isfinite(zm)
        dz = np.linalg.norm(x[ins][hit], axis=1) - zm[hit]
        out += [hit.sum(), (dz < -tol).sum(), (dz > tol).sum()]
    return tuple(int(v) for v in out)


def rozpor(xyz, a, b, model, povrch, R, t, Rc, tc):
    """Body, ktere odporuji bloku v poloze (R, t): vedle horni plochy, pred modelem, za modelem."""
    q = {"okoli": okoli(xyz, model, R, t)}
    q["na_modelu"], q["pred_modelem"], q["za_modelem"] = volny_prostor(a, b, povrch, R, t, Rc, tc)
    q["rozpor"] = q["okoli"] + q["pred_modelem"] + q["za_modelem"]
    return q


def okoli(xyz, model, R, t):
    """Pocet bodu ve vysce horni plochy modelu tesne vedle jejiho obrysu (v osach modelu, obrys = bbox)."""
    q = (xyz - t) @ R
    vrstva = np.abs(q[:, 2] - model.hi[2]) < DET["okoli_vyska_mm"]
    ven = np.max(np.c_[model.lo[:2] - q[:, :2], q[:, :2] - model.hi[:2]], axis=1)
    return int((vrstva & (ven > DET["okoli_mm"][0]) & (ven < DET["okoli_mm"][1])).sum())


def normalizuj_detekce(R, t):
    """Ze dvou soumernych poloh ta, kde osa +y modelu miri vic doprava v obraze kamery A."""
    tip = t + R[:, 1] * 100
    return (R, t) if tip[0] / tip[2] > t[0] / t[2] else (R @ SYM, t)


def ztrata(kvalita):
    return kvalita["bodu"] < ZTRATA_BODU or kvalita.get("do5mm_pct", 0) < ZTRATA_PCT


def odchylka(p, q):
    """(stred mm, natoceni st) mezi polohami p a q, modulo soumerna poloha (blizsi z obou)."""
    return min(((float(np.linalg.norm(p[1] - q[1])), O.C.rot_angle(R.T @ q[0])) for R in (p[0], p[0] @ SYM)),
               key=lambda g: g[1])


def uspech(g):
    return g[0] <= TOL_MM and g[1] <= TOL_ST


# ---------- data ----------

def serie(data):
    """[(slozka, R_ref, t_ref)] 13 poloh serie a cesta k otaceni.json."""
    path = data / "captures" / SERIE0 / "results" / "otaceni.json"
    uhly = json.loads(path.read_text(encoding="utf-8"))["uhly"]
    return path, [(u["slozka"], np.array(u["R"]), np.array(u["t"])) for u in uhly]


def tecky(data, slozka, pary):
    with np.load(data / "captures" / slozka / "results" / "tecky.npz") as z:
        return {i: (z[f"A{i}"], z[f"B{i}"]) for i in pary}


# ---------- povodi konvergence ----------

PARY = range(1, 11)                                 # pary AB serie (oba emitory)
POSUNY = (0, 10, 20, 30, 40, 50, 60, 70, 80)        # mm
NATOCENI = (0, 5, 10, 15, 20, 25, 30)               # st
OSY = {"delka": 1, "napric": 0, "svisle": 2}         # osy modelu: y delka, x sirka, z vyska

G = {}


def init_worker(data, model_path, calib_path):
    cv2.setNumThreads(1)
    data = Path(data)
    G["lok"] = Lokalizator.ze_souboru(model_path, calib_path)
    _, poses = serie(data)
    G["poses"] = poses
    G["tecky"] = [tecky(data, s, PARY) for s, _, _ in poses]


def rot(axis, deg):
    v = np.asarray(axis, float)
    return cv2.Rodrigues((v / np.linalg.norm(v) * np.radians(deg)).reshape(3, 1))[0]


def run_job(job):
    """job: (poloha, par, R0, t0) -> (R, t, kvalita, cas s)"""
    k, i, R0, t0 = job
    a, b = G["tecky"][k][i]
    t1 = time.perf_counter()
    v = G["lok"].fit_od(a, b, R0, t0)
    return v.R, v.t, v.kvalita, time.perf_counter() - t1


def starty(poses, n, seed):
    """Nahodne starty kolem reference. Vraci [(druh, posun mm, natoceni st, poloha, par, R0, t0)].
    Posun v osach modelu (delka/napric/svisle) nebo nahodnym smerem (kombinace), natoceni kolem stredu
    bloku nahodnou osou (rot), kolem svisle osy modelu (stoceni) nebo spolu s posunem (kombinace)."""
    rng = np.random.default_rng(seed)
    out = []

    def add(druh, s, r, k, d, axis):
        R, t = poses[k][1], poses[k][2]
        R0 = rot(axis, r) @ R if r else R
        out.append((druh, s, r, k, int(rng.choice(PARY)), R0, t + R @ d * s))

    for k in range(len(poses)):
        for _ in range(n):
            for osa, j in OSY.items():
                for s in POSUNY:
                    add(osa, s, 0, k, np.eye(3)[j] * rng.choice((-1, 1)), None)
            for r in NATOCENI:
                add("rot", 0, r, k, np.zeros(3), rng.normal(size=3))
                add("stoceni", 0, r, k, np.zeros(3), poses[k][1][:, 2] * rng.choice((-1, 1)))
            for s in POSUNY:
                for r in NATOCENI:
                    d = rng.normal(size=3)
                    add("kombinace", s, r, k, d / np.linalg.norm(d), rng.normal(size=3))
    return out


def hranice(tab, klice, prah=95.0):
    """Nejvetsi uroven, do ktere (vcetne vsech mensich) je uspesnost >= prah."""
    best = None
    for x in klice:
        if tab[x] < prah:
            break
        best = x
    return best


def povodi(args):
    data = args.data
    calib_path, poses = serie(data)
    model_path = data / MODEL
    out = data / "vystupy" / "detekce_live" / "povodi"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with ProcessPoolExecutor(args.workers, initializer=init_worker,
                             initargs=(str(data), str(model_path), str(calib_path))) as pool:
        # (b) dosazitelna reference: fit bez desky ze startu v referenci, kazdy par
        keys = [(k, i) for k in range(len(poses)) for i in PARY]
        dos = dict(zip(keys, pool.map(run_job, [(k, i, poses[k][1], poses[k][2]) for k, i in keys])))
        strop = {k: [odchylka(dos[k, i][:2], poses[k][1:]) for i in PARY] for k in range(len(poses))}
        jobs = starty(poses, args.starty, args.seed)
        print(f"{len(poses)} poloh, {len(jobs)} startu, {args.workers} procesu", flush=True)
        res = list(pool.map(run_job, [j[3:] for j in jobs], chunksize=8))
    print(f"hotovo za {time.time() - t0:.0f} s", flush=True)

    rows = []
    for (druh, s, r, k, i, R0, T0), (R, t, q, dt) in zip(jobs, res):
        ga = odchylka((R, t), poses[k][1:])
        gb = odchylka((R, t), dos[k, i][:2])
        rows.append({"druh": druh, "posun_mm": s, "natoceni_st": r, "poloha": poses[k][0], "par": i,
                     "start_mm_st": [round(x, 2) for x in odchylka((R0, T0), poses[k][1:])],
                     "od_reference_mm_st": [round(x, 2) for x in ga],
                     "od_dosazitelne_mm_st": [round(x, 2) for x in gb],
                     "ok_a": uspech(ga), "ok_b": uspech(gb), "ztrata": ztrata(q),
                     "kvalita": q, "cas_s": round(dt, 3)})

    def pct(sel, key):
        sel = list(sel)
        return 100.0 * sum(r[key] for r in sel) / len(sel) if sel else float("nan")

    lines = [f"# Povodi konvergence fitu ({time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Data: serie `{SERIE0}` ... (13 poloh, pary AB {PARY.start}-{PARY.stop - 1}), model `{MODEL.as_posix()}`, "
             f"bez desky. Startu na polohu a uroven: {args.starty}, seminko {args.seed}, celkem {len(rows)} fitu.",
             f"Uspech: stred do {TOL_MM:g} mm a natoceni do {TOL_ST:g} st, modulo 180 st. "
             "Bunka = uspesnost (b) proti dosazitelne referenci / (a) proti referenci serie, %.", ""]
    lines += ["## Strop: fit bez desky ze startu v referenci, max pres 10 paru (mm / st)", "",
              "| poloha | max mm | max st | uspech (a) |", "|---|---|---|---|"]
    for k, (name, _, _) in enumerate(poses):
        g = np.array(strop[k])
        lines.append(f"| {name.split('_otaceni_')[1]} | {g[:, 0].max():.2f} | {g[:, 1].max():.2f} | "
                     f"{100 * np.mean([uspech(x) for x in strop[k]]):.0f} % |")
    summary = {}
    lines += ["", "## Posun v ose modelu (natoceni 0)", "", "| posun mm | " + " | ".join(OSY) + " |",
              "|---|" + "---|" * len(OSY)]
    for s in POSUNY:
        lines.append(f"| {s} | " + " | ".join(
            f"{pct((r for r in rows if r['druh'] == o and r['posun_mm'] == s), 'ok_b'):.1f} / "
            f"{pct((r for r in rows if r['druh'] == o and r['posun_mm'] == s), 'ok_a'):.1f}" for o in OSY) + " |")
    for o in OSY:
        tab = {s: pct((r for r in rows if r["druh"] == o and r["posun_mm"] == s), "ok_b") for s in POSUNY}
        summary[o + "_mm"] = hranice(tab, POSUNY)
    lines += ["", "## Natoceni kolem stredu bloku (posun 0)", "", "| natoceni st | nahodna osa | svisla osa |",
              "|---|---|---|"]
    for r_ in NATOCENI:
        lines.append(f"| {r_} | " + " | ".join(
            f"{pct((r for r in rows if r['druh'] == d and r['natoceni_st'] == r_), 'ok_b'):.1f} / "
            f"{pct((r for r in rows if r['druh'] == d and r['natoceni_st'] == r_), 'ok_a'):.1f}"
            for d in ("rot", "stoceni")) + " |")
    for d in ("rot", "stoceni"):
        tab = {r_: pct((r for r in rows if r["druh"] == d and r["natoceni_st"] == r_), "ok_b") for r_ in NATOCENI}
        summary[d + "_st"] = hranice(tab, NATOCENI)
    lines += ["", "## Kombinace: posun nahodnym smerem a natoceni nahodnou osou, uspesnost (b) %", "",
              "| posun mm \\ natoceni st | " + " | ".join(map(str, NATOCENI)) + " |",
              "|---|" + "---|" * len(NATOCENI)]
    grid = {}
    for s in POSUNY:
        for r_ in NATOCENI:
            grid[s, r_] = pct((r for r in rows if r["druh"] == "kombinace" and r["posun_mm"] == s
                               and r["natoceni_st"] == r_), "ok_b")
        lines.append(f"| {s} | " + " | ".join(f"{grid[s, r_]:.1f}" for r_ in NATOCENI) + " |")
    lines += ["", "Totez proti referenci serie (a) %:", "",
              "| posun mm \\ natoceni st | " + " | ".join(map(str, NATOCENI)) + " |",
              "|---|" + "---|" * len(NATOCENI)]
    for s in POSUNY:
        lines.append(f"| {s} | " + " | ".join(
            f"{pct((r for r in rows if r['druh'] == 'kombinace' and r['posun_mm'] == s and r['natoceni_st'] == r_), 'ok_a'):.1f}"
            for r_ in NATOCENI) + " |")
    # hranice >= 95 %: pro kazde natoceni nejvetsi posun (vcetne mensich)
    summary["kombinace_posun_mm_podle_natoceni"] = {
        r_: hranice({s: grid[s, r_] for s in POSUNY}, POSUNY) for r_ in NATOCENI}
    # uspesnost po polohach (kombinace do hranice)
    lines += ["", "## Uspesnost po polohach, kombinace s posunem <= 30 mm a natocenim <= 5 st", "",
              "| poloha | uspech (b) % | uspech (a) % |", "|---|---|---|"]
    for name, _, _ in poses:
        sel = [r for r in rows if r["druh"] == "kombinace" and r["poloha"] == name
               and r["posun_mm"] <= 30 and r["natoceni_st"] <= 5]
        lines.append(f"| {name.split('_otaceni_')[1]} | {pct(sel, 'ok_b'):.1f} | {pct(sel, 'ok_a'):.1f} |")
    lines += vice_startu(rows, args.seed)
    # pozna kvalita selhani?
    bad = [r for r in rows if not r["ok_b"]]
    good = [r for r in rows if r["ok_b"]]
    caught = sum(r["ztrata"] for r in bad)
    lines += ["", "## Pozna kvalita selhani fitu?", "",
              f"- Selhani (b): {len(bad)} z {len(rows)}; kriteriem ztraty (<{ZTRATA_BODU} bodu nebo "
              f"<{ZTRATA_PCT} % do 5 mm) zachyceno {caught}, falesne ztraty u uspesnych "
              f"{sum(r['ztrata'] for r in good)} z {len(good)}.",
              "- do5mm_pct uspesnych: median {:.1f}, 1. percentil {:.1f}; selhani: median {:.1f}, 99. percentil {:.1f}."
              .format(*(np.percentile([r["kvalita"].get("do5mm_pct", 0) for r in good], 50),
                        np.percentile([r["kvalita"].get("do5mm_pct", 0) for r in good], 1),
                        np.percentile([r["kvalita"].get("do5mm_pct", 0) for r in bad] or [0], 50),
                        np.percentile([r["kvalita"].get("do5mm_pct", 0) for r in bad] or [0], 99))),
              f"- Cas fitu (1 jadro): median {np.median([r['cas_s'] for r in rows]):.2f} s, "
              f"95. percentil {np.percentile([r['cas_s'] for r in rows], 95):.2f} s."]
    lines += ["", "## Hranice uspesnosti >= 95 % (b)", "", "```", json.dumps(summary, indent=1), "```"]
    text = "\n".join(lines) + "\n"
    (out / "povodi.md").write_text(text, encoding="utf-8")
    (out / "povodi.json").write_text(json.dumps({
        "parametry": {"data": str(data), "serie_otaceni_json": str(calib_path), "model": str(model_path),
                      "starty": args.starty, "seed": args.seed, "posuny_mm": POSUNY, "natoceni_st": NATOCENI,
                      "tolerance_mm_st": [TOL_MM, TOL_ST], "ztrata": [ZTRATA_BODU, ZTRATA_PCT]},
        "strop": {poses[k][0]: [[round(x, 2) for x in g] for g in strop[k]] for k in strop},
        "hranice_95": {k: v for k, v in summary.items()},
        "fity": rows}, indent=0, default=str), encoding="utf-8")
    graf(rows, out / "povodi.png")
    print(text)
    print(f"vystup: {out}")


KRITERIA = {"do5mm_pct": lambda q: q.get("do5mm_pct", 0),
            "bodu do 5 mm": lambda q: q["bodu"] * q.get("do5mm_pct", 0)}


def vice_startu(rows, seed, k_list=(1, 2, 3, 5, 10, 20), opakovani=4000):
    """Simulace detekce s k starty: k nahodnych fitu (kombinace) na stejnem paru, vybere se nejlepsi podle
    kriteria kvality; uspech = vybrany fit je uspesny (b). Starty bud presne v urovni (posun, natoceni),
    nebo rovnomerne ze vsech urovni do ni."""
    rng = np.random.default_rng(seed + 1)
    grp = {}
    for r in rows:
        if r["druh"] == "kombinace":
            grp.setdefault((r["poloha"], r["par"]), []).append(r)
    lines = ["", "## Vyber nejlepsiho z k startu (simulace z fitu vyse, stejny par, uspech (b) %)", "",
             "| starty | kriterium | " + " | ".join(f"k={k}" for k in k_list) + " |",
             "|---|---|" + "---|" * len(k_list)]
    for s, rr, presne in ((30, 5, True), (40, 15, True), (60, 20, True), (80, 30, True), (80, 30, False)):
        def bere(r):
            if presne:
                return r["posun_mm"] == s and r["natoceni_st"] == rr
            return r["posun_mm"] <= s and r["natoceni_st"] <= rr
        sel = {key: [r for r in g if bere(r)] for key, g in grp.items()}
        keys = [key for key, g in sel.items() if g]
        for name, f in KRITERIA.items():
            cells = []
            for k in k_list:
                ok = 0
                for _ in range(opakovani):
                    g = sel[keys[rng.integers(len(keys))]]
                    pick = [g[i] for i in rng.choice(len(g), k, replace=len(g) < k)]
                    ok += max(pick, key=lambda r: f(r["kvalita"]))["ok_b"]
                cells.append(f"{100 * ok / opakovani:.1f}")
            lines.append(f"| {'presne' if presne else 'do'} {s} mm, {rr} st | {name} | " + " | ".join(cells) + " |")
    return lines


def graf(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.8))
    for o in OSY:
        for key, ls in (("ok_b", "-"), ("ok_a", ":")):
            y = [100 * np.mean([r[key] for r in rows if r["druh"] == o and r["posun_mm"] == s]) for s in POSUNY]
            ax[0].plot(POSUNY, y, ls, marker="o", label=f"{o} ({key[-1]})")
    ax[0].set(xlabel="posun startu [mm]", ylabel="uspesnost [%]", title="posun v ose modelu")
    for d in ("rot", "stoceni"):
        for key, ls in (("ok_b", "-"), ("ok_a", ":")):
            y = [100 * np.mean([r[key] for r in rows if r["druh"] == d and r["natoceni_st"] == x]) for x in NATOCENI]
            ax[1].plot(NATOCENI, y, ls, marker="o", label=f"{d} ({key[-1]})")
    ax[1].set(xlabel="natoceni startu [st]", title="natoceni")
    for a in ax[:2]:
        a.axhline(95, color="gray", lw=0.8)
        a.set_ylim(0, 102)
        a.grid(alpha=0.3)
        a.legend(fontsize=8)
    m = np.array([[100 * np.mean([r["ok_b"] for r in rows if r["druh"] == "kombinace" and r["posun_mm"] == s
                                  and r["natoceni_st"] == x]) for x in NATOCENI] for s in POSUNY])
    im = ax[2].imshow(m, origin="lower", vmin=50, vmax=100, cmap="RdYlGn", aspect="auto")
    for (i, j), v in np.ndenumerate(m):
        ax[2].text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7)
    ax[2].set(xticks=range(len(NATOCENI)), xticklabels=NATOCENI, yticks=range(len(POSUNY)), yticklabels=POSUNY,
              xlabel="natoceni [st]", ylabel="posun [mm]", title="kombinace, uspesnost (b) %")
    fig.colorbar(im, ax=ax[2])
    fig.suptitle("Povodi konvergence fitu, serie 2026-12-11 (b = proti dosazitelne referenci, a = proti serii)")
    fig.tight_layout()
    fig.savefig(path, dpi=110)


# ---------- serie: detekce na 13 polohach ----------

def serie_job(job):
    """Detekce jednoho paru novym lokalizatorem (bez pameti). Vraci i fit bez desky ze startu v referenci (b)."""
    data, model_path, calib_path, k, i = job
    cv2.setNumThreads(1)
    data = Path(data)
    _, poses = serie(data)
    name, R_ref, t_ref = poses[k]
    a, b = tecky(data, name, [i])[i]
    lok = Lokalizator.ze_souboru(model_path, calib_path)          # novy lokalizator pro kazdy vstup
    t1 = time.perf_counter()
    v = lok.lokalizuj(a, b)
    dt = time.perf_counter() - t1
    ref_b = Lokalizator.ze_souboru(model_path, calib_path).fit_od(a, b, R_ref, t_ref)
    row = {"poloha": name, "uhel": name.split("_otaceni_")[1], "par": i, "nalezen": v.nalezen, "druh": v.druh,
           "kvalita": v.kvalita, "cas_s": round(dt, 2)}
    if v.nalezen:
        gb, ga = odchylka((v.R, v.t), (ref_b.R, ref_b.t)), odchylka((v.R, v.t), (R_ref, t_ref))
        row.update(R=v.R.round(6).tolist(), t=v.t.round(3).tolist(), od_b=[round(x, 2) for x in gb],
                   od_a=[round(x, 2) for x in ga], ok_b=uspech(gb), ok_a=uspech(ga))
    return row


def obrazek(job):
    """Obrys modelu z lokalizatoru pres IR obraz obou kamer (jasny par bez emitoru, index 0), tecky paru."""
    import otaceni_grafika as GR
    if "model" not in GR.G:
        GR.init(job["model"], job["calib"], job["geo"])
        GR.G["board_A"] = GR.G["board_B"] = None
    parts = []
    for role in "AB":
        img = cv2.imread(str(job["img"][role]), cv2.IMREAD_GRAYSCALE)
        if job["R"] is not None:
            parts.append(GR.panel(img, role, np.array(job["R"]), np.array(job["t"]), job["xyz"][role],
                                  job["origin"][role], job.get("gain", 1.6)))
        else:
            x0, y0 = job["origin"][role]
            cut = np.clip(img[y0:y0 + GR.CROP[1], x0:x0 + GR.CROP[0]].astype(np.float32) * job.get("gain", 1.6), 0, 255)
            cut = cv2.resize(cut.astype(np.uint8), None, fx=GR.SCALE, fy=GR.SCALE)
            parts.append(cv2.cvtColor(cut, cv2.COLOR_GRAY2BGR))
    view = np.hstack([parts[0], np.zeros((parts[0].shape[0], 4, 3), np.uint8), parts[1]])
    bar = np.full((84, view.shape[1], 3), 30, np.uint8)
    for j, line in enumerate(job["text"]):
        cv2.putText(bar, line, (14, 32 + 34 * j), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(job["out"]), np.vstack([bar, view]))
    return job["out"]


def serie_rezim(args):
    data = args.data
    calib_path, poses = serie(data)
    model_path = data / MODEL
    out = data / "vystupy" / "detekce_live" / "serie"
    (out / "obrazky").mkdir(parents=True, exist_ok=True)
    pary = [int(x) for x in args.pary.split(",")] if args.pary else list(PARY)
    print("Parametry detekce (pevne):", json.dumps(DET), flush=True)
    jobs = [(str(data), str(model_path), str(calib_path), k, i) for k in range(len(poses)) for i in pary]
    t0 = time.time()
    with ProcessPoolExecutor(min(args.workers, len(jobs))) as pool:
        rows = list(pool.map(serie_job, jobs))
    print(f"{len(rows)} detekci za {time.time() - t0:.0f} s", flush=True)

    found = [r for r in rows if r["nalezen"]]
    ok_b = [r for r in found if r["ok_b"]]
    falesne = [r for r in found if not r["ok_b"]]
    nenalez = [r for r in rows if not r["nalezen"]]
    cas = np.array([r["cas_s"] for r in rows])
    lines = [f"# Detekce na 13 polohach serie ({time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Data: serie `{SERIE0}` ... (13 poloh), pary AB {pary}, 3D tecky z `results/tecky.npz`, model "
             f"`{MODEL.as_posix()}`. Kazdy par samostatne novym lokalizatorem (jen detekce, bez pameti), lokalizator "
             "dostava jen 3D tecky A a B; kalibrace A-B a model pri vytvoreni.",
             f"Uspech: do {TOL_MM:g} mm a {TOL_ST:g} st (modulo 180 st) od (b) = fit bez desky ze startu v referenci "
             "serie na stejnem paru; (a) = reference serie (prumer 10 fitu AB s deskou) jen pro informaci.", "",
             "Parametry detekce (pevne pro vsechny snimky):", "", "```", *(f"{k}: {v}" for k, v in DET.items()),
             "```", "",
             "## Souhrn", "",
             f"- Uspech (b): {len(ok_b)} z {len(rows)} ({100 * len(ok_b) / len(rows):.1f} %); proti (a): "
             f"{sum(r['ok_a'] for r in found)} z {len(rows)}.",
             f"- Falesne polohy (nalezeno, ale mimo {TOL_MM:g} mm / {TOL_ST:g} st od (b)): {len(falesne)}.",
             f"- Blok tu neni (nenalezeno): {len(nenalez)}.",
             f"- Cas detekce (1 jadro na proces): median {np.median(cas):.1f} s, max {cas.max():.1f} s.", ""]
    lines += ["## Falesne polohy", ""]
    lines += [f"- {r['uhel']} par {r['par']}: od (b) {r['od_b'][0]} mm / {r['od_b'][1]} st, kvalita {r['kvalita']}"
              for r in falesne] or ["- zadne"]
    lines += ["", "## Nenalezeno", ""]
    lines += [f"- {r['uhel']} par {r['par']}: kvalita {r['kvalita']}" for r in nenalez] or ["- zadne"]
    lines += ["", "## Po polohach (max pres pary)", "",
              "| poloha | uspech (b) | max od (b) mm / st | max od (a) mm / st | bodu5 min | do5mm % min | RMS max | "
              "cas max s |", "|---|---|---|---|---|---|---|---|"]
    for name, _, _ in poses:
        rr = [r for r in rows if r["poloha"] == name]
        ff = [r for r in rr if r["nalezen"]]

        def mx(key, j):
            return max(r[key][j] for r in ff) if ff else float("nan")
        lines.append(f"| {name.split('_otaceni_')[1]} | {sum(r.get('ok_b', False) for r in rr)}/{len(rr)} | "
                     f"{mx('od_b', 0):.2f} / {mx('od_b', 1):.2f} | {mx('od_a', 0):.2f} / {mx('od_a', 1):.2f} | "
                     f"{min((r['kvalita']['bodu5'] for r in ff), default=0)} | "
                     f"{min((r['kvalita'].get('do5mm_pct', 0) for r in ff), default=0)} | "
                     f"{max((r['kvalita'].get('rms_mm') or 0 for r in ff), default=0)} | "
                     f"{max(r['cas_s'] for r in rr):.1f} |")
    lines += ["", "## Vsechny detekce", "",
              "| poloha | par | od (b) mm | od (b) st | od (a) mm | od (a) st | bodu | do5mm % | RMS mm | bodu5 | okoli | "
              "pred / za modelem | rozpor | kandidatu | vyrazeno | cas s |", "|---" * 16 + "|"]
    for r in rows:
        q = r["kvalita"]
        if r["nalezen"]:
            g = f"{r['od_b'][0]:.2f} | {r['od_b'][1]:.2f} | {r['od_a'][0]:.2f} | {r['od_a'][1]:.2f}"
        else:
            g = "nenalezen | | |"
        lines.append(f"| {r['uhel']} | {r['par']} | {g} | {q.get('bodu')} | {q.get('do5mm_pct')} | {q.get('rms_mm')} | "
                     f"{q.get('bodu5')} | {q.get('okoli')} | {q.get('pred_modelem')} / {q.get('za_modelem')} | "
                     f"{q.get('rozpor')} | {q.get('kandidatu')} | {q.get('vyrazeno_rozpor')} | {r['cas_s']} |")
    text = "\n".join(lines) + "\n"
    (out / "serie.md").write_text(text, encoding="utf-8")
    (out / "serie.json").write_text(json.dumps({
        "parametry": {"data": str(data), "kalibrace": str(calib_path), "model": str(model_path), "pary": pary,
                      "detekce": DET, "tolerance_mm_st": [TOL_MM, TOL_ST]},
        "detekce": rows}, indent=1), encoding="utf-8")
    print(text)
    if not args.bez_obrazku:
        kresli_serii(data, model_path, calib_path, poses, rows, pary[0], out / "obrazky", args.workers)
    print(f"vystup: {out}")


def kresli_serii(data, model_path, calib_path, poses, rows, par, out, workers):
    """Obrazky pro prvni par kazde polohy a pro kazdou falesnou polohu / nenalezeni."""
    from calib2cam import camera_geometry
    from capture_meta import load_meta
    import otaceni_grafika as GR
    calib = json.loads(Path(calib_path).read_text(encoding="utf-8"))["kalibrace"]
    meta = load_meta(data / "captures" / poses[0][0])
    serials = dict(zip("AB", meta["cameras"]))
    geo = {r: camera_geometry(meta["cameras"][s]) for r, s in serials.items()}
    org = GR.origins([{"R": R, "t": t} for _, R, t in poses], calib, geo, np.zeros(3))
    jobs = []
    for r in (r for r in rows if r["par"] == par or not r.get("ok_b", False)):
        folder = data / "captures" / r["poloha"]
        a, b = tecky(data, r["poloha"], [r["par"]])[r["par"]]
        q = r["kvalita"]
        if r["nalezen"]:
            stav = "OK" if r["ok_b"] else "FALESNA POLOHA"
            t1 = (f"{r['uhel']} st, par {r['par']}: {stav}, od (b) {r['od_b'][0]:.2f} mm / {r['od_b'][1]:.2f} st, "
                  f"od serie (a) {r['od_a'][0]:.2f} mm / {r['od_a'][1]:.2f} st")
        else:
            t1 = f"{r['uhel']} st, par {r['par']}: BLOK TU NENI (nenalezeno)"
        t2 = (f"detekce {r['cas_s']:.1f} s, bodu {q.get('bodu')}, do 5 mm {q.get('do5mm_pct')} % ({q.get('bodu5')}), "
              f"RMS {q.get('rms_mm')} mm, rozpor {q.get('rozpor')} "
              f"(okoli {q.get('okoli')}, pred {q.get('pred_modelem')}, za {q.get('za_modelem')})")
        jobs.append({"model": str(model_path), "calib": calib, "geo": geo, "origin": org,
                     "img": {w: folder / f"{s}_ir1_000.png" for w, s in serials.items()},
                     "xyz": {"A": a, "B": b}, "R": r.get("R"), "t": r.get("t"), "text": [t1, t2],
                     "out": out / f"{r['uhel']}_par{r['par']:02d}.png"})
    with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
        for path in pool.map(obrazek, jobs):
            print(f"obrazek {path}", flush=True)


# ---------- video: detekce + sledovani ----------

VIDEO = "20261211_170505_video_otaceni"


def video_snimky(data):
    """Snimky videa v poradi: [(index A, index B, posun B ms)], snimek A sparovany se snimkem B nejblizsim casem."""
    from capture_meta import load_meta
    meta = load_meta(data / "captures" / VIDEO)
    frames = [f for f in meta["frames"] if f["step"] == "video"]
    sa, sb = meta["cameras"]
    ta = np.array([f["cameras"][sa]["ir1"]["timestamp_ms"] for f in frames])
    tb = np.array([f["cameras"][sb]["ir1"]["timestamp_ms"] for f in frames])
    out = []
    for k, f in enumerate(frames):
        j = int(np.abs(tb - ta[k]).argmin())
        out.append((f["index"], frames[j]["index"], float(tb[j] - ta[k])))
    return meta, out


def init_lok(model_path, calib_path):
    cv2.setNumThreads(1)
    G["lok"] = Lokalizator.ze_souboru(model_path, calib_path)


def video_ref_b(job):
    """(b) pro jeden snimek: fit bez desky ze startu v referenci videa."""
    k, a, b, R, t = job
    v = G["lok"].fit_od(a, b, R, t)
    return k, v.R, v.t


def video_detekce(job):
    """Samostatna detekce jednoho snimku videa (bez pameti): zachranila by detekce sledovani na tomto snimku?"""
    k, a, b = job
    t1 = time.perf_counter()
    v = G["lok"].detekce(a, b)
    return k, v, time.perf_counter() - t1


def video_rezim(args):
    """Prehrani videa snimek po snimku do jednoho lokalizatoru (nevidi budouci snimky, pamatuje si jen posledni
    polohu). Reference = dosavadni fit videa (otaceni_video.json, s deskou), (b) = fit bez desky ze startu v ni."""
    data = args.data
    calib_path, _ = serie(data)
    model_path = data / MODEL
    folder = data / "captures" / VIDEO
    out = data / "vystupy" / "detekce_live" / "video"
    (out / "obrazky").mkdir(parents=True, exist_ok=True)
    if args.sled_rozpor is not None:
        SLED["rozpor_max"] = None if args.sled_rozpor < 0 else args.sled_rozpor
    ref = json.loads((folder / "results" / "otaceni_video.json").read_text(encoding="utf-8"))["snimky"]
    meta, snimky = video_snimky(data)
    n = min(len(snimky), args.snimku or len(snimky))
    with np.load(folder / "results" / "tecky.npz") as z:
        dots = [(z[f"A{ia}"], z[f"B{ib}"]) for ia, ib, _ in snimky[:n]]
    for k in range(n):
        assert (ref[k]["index"], ref[k]["index_B"]) == snimky[k][:2], f"parovani snimku {k} nesouhlasi s referenci"
    print("Parametry detekce (pevne):", json.dumps(DET), flush=True)
    print("Parametry sledovani (pevne):", json.dumps(SLED), flush=True)

    with ProcessPoolExecutor(args.workers, initializer=init_lok, initargs=(str(model_path), str(calib_path))) as pool:
        # (b) a samostatna detekce na kazdem N-tem snimku (bez pameti; funguje i s rukama na bloku?): nezavisle
        # snimky paralelne, dokoncene pred prehravanim, aby nezkreslovaly cas prehravani
        fut = list(pool.map(video_ref_b, [(k, *dots[k], np.array(ref[k]["R"]), np.array(ref[k]["t"]))
                                          for k in range(n)], chunksize=8))
        fut_det = list(pool.map(video_detekce, [(k, *dots[k]) for k in range(0, n, args.detekce_krok)])) \
            if args.detekce_krok > 0 else []
        print(f"(b) a {len(fut_det)} samostatnych detekci hotovo", flush=True)
        cv2.setNumThreads(1)
        lok = Lokalizator.ze_souboru(model_path, calib_path)
        rows = []
        t0 = time.time()
        for k in range(n):                                   # prehravani: lokalizator dostane jen tecky okamziku
            t1 = time.perf_counter()
            v = lok.lokalizuj(*dots[k])
            dt = time.perf_counter() - t1
            row = {"snimek": k, "index": snimky[k][0], "index_B": snimky[k][1], "nalezen": v.nalezen, "druh": v.druh,
                   "kvalita": v.kvalita, "cas_s": round(dt, 3)}
            if v.nalezen:
                g = odchylka((v.R, v.t), (np.array(ref[k]["R"]), np.array(ref[k]["t"])))
                row.update(R=v.R.round(6).tolist(), t=v.t.round(3).tolist(), od_ref=[round(x, 2) for x in g],
                           ok=uspech(g))
            rows.append(row)
            if k % 100 == 0 or v.druh == "detekce" or not row.get("ok", False):
                print(f"snimek {k:4d}  {v.druh:9s} {'nalezen' if v.nalezen else 'NENALEZEN'}  {dt:5.2f} s  "
                      f"od ref {row.get('od_ref')}  bodu {v.kvalita.get('bodu')} do5 {v.kvalita.get('do5mm_pct')}  "
                      f"okoli {v.kvalita.get('okoli')} pred {v.kvalita.get('pred_modelem')} "
                      f"za {v.kvalita.get('za_modelem')}", flush=True)
        print(f"prehrano {n} snimku za {time.time() - t0:.0f} s", flush=True)
        for k, R, t in fut:
            r = rows[k]
            r["ref_b_od_ref"] = [round(x, 2) for x in odchylka((R, t), (np.array(ref[k]["R"]), np.array(ref[k]["t"])))]
            if r["nalezen"]:
                g = odchylka((np.array(r["R"]), np.array(r["t"])), (R, t))
                r["od_b"], r["ok_b"] = [round(x, 2) for x in g], uspech(g)
        samost = []
        for k, v, dt in fut_det:
            s = {"snimek": k, "nalezen": v.nalezen, "kvalita": v.kvalita, "cas_s": round(dt, 2)}
            if v.nalezen:
                g = odchylka((v.R, v.t), (np.array(ref[k]["R"]), np.array(ref[k]["t"])))
                s.update(od_ref=[round(x, 2) for x in g], ok=uspech(g))
            samost.append(s)

    found =[r for r in rows if r["nalezen"]]
    ok = [r for r in found if r["ok"]]
    falesne = [r for r in found if not r["ok"]]
    nenalez = [r for r in rows if not r["nalezen"]]
    det = [r for r in rows if r["druh"] == "detekce"]
    sled = [r for r in rows if r["druh"] == "sledovani"]
    worst = sorted(found, key=lambda r: -max(r["od_ref"][0] / TOL_MM, r["od_ref"][1] / TOL_ST))[:5]

    def cas(rr, f):
        return f"{f([r['cas_s'] for r in rr]):.3f}" if rr else "-"

    def mx(rr, key):
        return max((r["kvalita"].get(key) or 0 for r in rr), default="-")
    lines = [f"# Video: detekce + sledovani ({time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Data: `captures/{VIDEO}`, {n} snimku v poradi, 3D tecky z `results/tecky.npz` (snimek A + snimek B "
             f"nejblizsim casem), model `{MODEL.as_posix()}`. Jeden lokalizator pro cele video, dostava jen tecky "
             "okamziku, pamatuje si jen posledni polohu.",
             f"Reference: `results/otaceni_video.json` (dosavadni fit videa, s deskou). Uspech: do {TOL_MM:g} mm a "
             f"{TOL_ST:g} st (modulo 180 st). (b) = fit bez desky ze startu v referenci na stejnem snimku (informativne).",
             "", "Parametry detekce (pevne):", "", "```", *(f"{k}: {v}" for k, v in DET.items()), "```", "",
             "Parametry sledovani (pevne):", "", "```", *(f"{k}: {v}" for k, v in SLED.items()), "```", "",
             "## Souhrn", "",
             f"- Uspech proti referenci: {len(ok)} z {n} ({100 * len(ok) / n:.1f} %); proti (b): "
             f"{sum(r.get('ok_b', False) for r in found)} z {n}.",
             f"- Falesne polohy (nalezeno, mimo {TOL_MM:g} mm / {TOL_ST:g} st od reference): {len(falesne)}.",
             f"- Nenalezeno (blok tu neni): {len(nenalez)}.",
             f"- Detekci: {len(det)} (snimky {[r['snimek'] for r in det]}), z toho uspesnych "
             f"{sum(r['nalezen'] for r in det)}; sledovani: {len(sled)}.",
             f"- Cas na snimek (1 jadro): detekce median {cas(det, np.median)} s, max {cas(det, np.max)} s; "
             f"sledovani median {cas(sled, np.median)} s, 95. percentil {cas(sled, lambda x: np.percentile(x, 95))} s, "
             f"max {cas(sled, np.max)} s.",
             f"- Odchylka od reference: median {np.median([r['od_ref'][0] for r in found]):.2f} mm / "
             f"{np.median([r['od_ref'][1] for r in found]):.2f} st, max {max(r['od_ref'][0] for r in found):.2f} mm / "
             f"{max(r['od_ref'][1] for r in found):.2f} st.",
             f"- (b) od reference (strop bez desky): max {max(r['ref_b_od_ref'][0] for r in rows):.2f} mm / "
             f"{max(r['ref_b_od_ref'][1] for r in rows):.2f} st, mimo toleranci "
             f"{sum(not uspech(r['ref_b_od_ref']) for r in rows)} snimku.",
             f"- Kvalita sledovani: bodu min {min((r['kvalita']['bodu'] for r in sled), default='-')}, do5mm % min "
             f"{min((r['kvalita'].get('do5mm_pct') or 0 for r in sled), default='-')}; okoli max {mx(sled, 'okoli')}, "
             f"za modelem max {mx(sled, 'za_modelem')}, okoli + za max {mx(sled, 'rozpor_sled')}, pred modelem max "
             f"{mx(sled, 'pred_modelem')}.", ""]
    lines += ["## Falesne polohy", ""]
    lines += [f"- snimek {r['snimek']} ({r['druh']}): od ref {r['od_ref'][0]} mm / {r['od_ref'][1]} st, kvalita "
              f"{r['kvalita']}" for r in falesne] or ["- zadne"]
    lines += ["", "## Nenalezeno", ""]
    lines += [f"- snimek {r['snimek']} ({r['druh']}): kvalita {r['kvalita']}" for r in nenalez] or ["- zadne"]
    lines += ["", "## Detekce", ""]
    lines += [f"- snimek {r['snimek']}: {'nalezen' if r['nalezen'] else 'nenalezen'}, {r['cas_s']} s, od ref "
              f"{r.get('od_ref')}, kvalita {r['kvalita']}" for r in det] or ["- zadne"]
    if samost:
        sn = [s for s in samost if s["nalezen"]]
        sc = np.array([s["cas_s"] for s in samost])
        lines += ["", f"## Samostatna detekce na kazdem {args.detekce_krok}. snimku (bez pameti, soubezne procesy)", "",
                  f"- Uspech {sum(s['ok'] for s in sn)} z {len(samost)}, falesne polohy "
                  f"{sum(not s['ok'] for s in sn)}, nenalezeno {len(samost) - len(sn)}; cas median {np.median(sc):.1f} s, "
                  f"max {sc.max():.1f} s (pri soubeznych procesech).",
                  f"- Max od reference {max((s['od_ref'][0] for s in sn), default=0):.2f} mm / "
                  f"{max((s['od_ref'][1] for s in sn), default=0):.2f} st; rozpor max "
                  f"{max((s['kvalita'].get('rozpor') or 0 for s in sn), default=0)}, pred modelem max "
                  f"{max((s['kvalita'].get('pred_modelem') or 0 for s in sn), default=0)}."]
        lines += [f"- snimek {s['snimek']}: {'FALESNA POLOHA' if s['nalezen'] else 'nenalezen'}, od ref "
                  f"{s.get('od_ref')}, kvalita {s['kvalita']}" for s in samost if not s.get("ok", False)]
    lines += ["", "## Nejhorsi snimky (podle odchylky od reference vztazene k toleranci)", ""]
    lines += [f"- snimek {r['snimek']} ({r['druh']}): od ref {r['od_ref'][0]} mm / {r['od_ref'][1]} st, od (b) "
              f"{r.get('od_b')}, (b) od ref {r['ref_b_od_ref']}" for r in worst]
    text = "\n".join(lines) + "\n"
    (out / "video.md").write_text(text, encoding="utf-8")
    (out / "video.json").write_text(json.dumps({
        "parametry": {"data": str(data), "video": VIDEO, "kalibrace": str(calib_path), "model": str(model_path),
                      "snimku": n, "detekce": DET, "sledovani": SLED, "tolerance_mm_st": [TOL_MM, TOL_ST]},
        "snimky": rows, "samostatna_detekce": samost}, indent=0), encoding="utf-8")
    graf_video(rows, out / "video.png")
    print(text)
    if not args.bez_obrazku:
        vyber = sorted({0, n // 2, n - 1, *(r["snimek"] for r in worst), *(r["snimek"] for r in det),
                        *(r["snimek"] for r in falesne), *(r["snimek"] for r in nenalez[:20])})
        kresli_video(data, model_path, calib_path, meta, rows, ref, vyber, out / "obrazky", args.workers)
    print(f"vystup: {out}")


def graf_video(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(3, 1, figsize=(14, 9), sharex=True)
    k = np.array([r["snimek"] for r in rows])
    for j, (a, tol, unit) in enumerate(((ax[0], TOL_MM, "stred [mm]"), (ax[1], TOL_ST, "natoceni [st]"))):
        a.plot(k, [r["od_ref"][j] if r["nalezen"] else np.nan for r in rows], label="lokalizator od reference")
        a.plot(k, [r["ref_b_od_ref"][j] for r in rows], ":", label="(b) od reference")
        a.axhline(tol, color="r", lw=0.8)
        a.set(ylabel=unit)
        a.legend(fontsize=8)
        a.grid(alpha=0.3)
    ax[2].plot(k, [r["cas_s"] for r in rows], ".", ms=2)
    ax[2].set(ylabel="cas na snimek [s]", xlabel="snimek", yscale="log")
    ax[2].grid(alpha=0.3)
    for r in rows:
        if r["druh"] == "detekce":
            for a in ax:
                a.axvline(r["snimek"], color="orange", lw=0.8)
        if not r["nalezen"]:
            ax[0].axvline(r["snimek"], color="gray", lw=0.5)
    fig.suptitle("Video 2026-12-11: lokalizator proti dosavadnimu fitu (oranzove detekce, sede nenalezeno)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)


def kresli_video(data, model_path, calib_path, meta, rows, ref, vyber, out, workers):
    """Obrys modelu z lokalizatoru pres IR obraz A a B vybranych snimku videa (snimky s emitory, gain 3)."""
    from calib2cam import camera_geometry
    import otaceni_grafika as GR
    calib = json.loads(Path(calib_path).read_text(encoding="utf-8"))["kalibrace"]
    folder = data / "captures" / VIDEO
    serials = dict(zip("AB", meta["cameras"]))
    geo = {r: camera_geometry(meta["cameras"][s]) for r, s in serials.items()}
    org = GR.origins(ref, calib, geo, np.zeros(3))
    jobs = []
    with np.load(folder / "results" / "tecky.npz") as z:
        for k in vyber:
            r = rows[k]
            q = r["kvalita"]
            if r["nalezen"]:
                stav = "OK" if r["ok"] else "FALESNA POLOHA"
                t1 = (f"snimek {k} ({r['druh']}): {stav}, od reference {r['od_ref'][0]:.2f} mm / "
                      f"{r['od_ref'][1]:.2f} st, od (b) {r['od_b'][0]:.2f} mm / {r['od_b'][1]:.2f} st")
            else:
                t1 = f"snimek {k} ({r['druh']}): BLOK TU NENI (nenalezeno)"
            t2 = (f"cas {r['cas_s']:.2f} s, bodu {q.get('bodu')}, do 5 mm {q.get('do5mm_pct')} % ({q.get('bodu5')}), "
                  f"RMS {q.get('rms_mm')} mm, okoli {q.get('okoli')}, pred {q.get('pred_modelem')}, "
                  f"za {q.get('za_modelem')}")
            jobs.append({"model": str(model_path), "calib": calib, "geo": geo, "origin": org,
                         "img": {"A": folder / f"{serials['A']}_ir1_{r['index']:03d}.png",
                                 "B": folder / f"{serials['B']}_ir1_{r['index_B']:03d}.png"},
                         "xyz": {"A": z[f"A{r['index']}"], "B": z[f"B{r['index_B']}"]}, "R": r.get("R"),
                         "t": r.get("t"), "text": [t1, t2], "gain": 3.0, "out": out / f"snimek_{k:04d}.png"})
    with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
        for path in pool.map(obrazek, jobs):
            print(f"obrazek {path}", flush=True)


# ---------- bez bloku: body bloku umele odebrane (ticket 04) ----------

ODEBRANI_MM = (10, 20)                               # uplne odebrani: body do D mm od povrchu modelu nebo uvnitr
PONECHAT = (0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75)    # castecne: nahodny podil ponechanych bodu bloku
DELKA = (0.25, 0.5, 0.75)                            # castecne: ponechana cast delky bloku (od konce -y)
STENY = ("jen_horni", "bez_horni", "jen_boky")       # castecne: podle steny (normala nejblizsiho bodu modelu)


def varianty():
    """[(nazev, druh, parametr)]; uplne odebrani D=20 mm je zaklad pro castecne varianty."""
    out = [(f"bez_bloku_{d}mm", "uplne", d) for d in ODEBRANI_MM]
    out += [(f"ponechano_{int(round(100 * f))}pct", "podil", f) for f in PONECHAT]
    out += [(f"delka_{int(round(100 * f))}pct", "delka", f) for f in DELKA]
    out += [(s, "stena", s) for s in STENY]
    return out


def body_bloku(model, xyz, R, t, d):
    """Maska bodu bloku v poloze (R, t): do d mm od povrchu modelu nebo uvnitr obalu modelu; normala nejblizsiho
    bodu modelu (v osach modelu) a souradnice v osach modelu."""
    q = (xyz - t) @ R
    j = model.nearest(q, O.SAMPLES)
    p, nrm = model.levels[O.SAMPLES]
    far = np.linalg.norm(q - p[j], axis=1)
    inside = ((q > model.lo) & (q < model.hi)).all(1)
    return (far < d) | inside, nrm[j], q


def odeber(model, a, b, Rc, tc, R, t, druh, par, seed):
    """Vrati (a, b) s odebranymi body bloku podle varianty; body mimo blok zustavaji beze zmeny."""
    xyz = np.r_[np.asarray(a, float), np.asarray(b, float) @ Rc.T + tc]
    blok, nrm, q = body_bloku(model, xyz, R, t, par if druh == "uplne" else ODEBRANI_MM[-1])
    keep_blok = np.zeros(len(xyz), bool)
    if druh == "podil":
        keep_blok = np.random.default_rng(seed).random(len(xyz)) < par
    elif druh == "delka":
        keep_blok = q[:, 1] < model.lo[1] + par * (model.hi[1] - model.lo[1])
    elif druh == "stena":
        top = nrm[:, 2] > 0.7
        keep_blok = {"jen_horni": top, "bez_horni": ~top, "jen_boky": np.abs(nrm[:, 0]) > 0.7}[par]
    keep = ~blok | keep_blok
    na = len(a)
    return np.asarray(a)[keep[:na]], np.asarray(b)[keep[na:]], int(blok.sum()), int((blok & keep_blok).sum())


def bez_bloku_vstupy(data, video_krok):
    """[(zdroj, slozka, index A, index B, R_ref, t_ref)]: 130 paru serie (reference serie) a kazdy video_krok-ty
    snimek videa (reference = dosavadni fit videa, otaceni_video.json; B nejblizsi casem)."""
    _, poses = serie(data)
    out = [("serie", name, i, i, R, t) for name, R, t in poses for i in PARY]
    vid = json.loads((data / "captures" / VIDEO / "results" / "otaceni_video.json").read_text(encoding="utf-8"))
    for k, s in enumerate(vid["snimky"]):
        if k % video_krok == 0 and "R" in s:
            out.append(("video", VIDEO, s["index"], s["index_B"], np.array(s["R"]), np.array(s["t"])))
    return out


def bez_bloku_job(job):
    """Pro jeden vstup: (b) fit bez desky ze startu v referenci na plnych datech, pak pro kazdou variantu
    odebrani novy lokalizator (jen detekce). Vraci radky."""
    data, model_path, calib_path, zdroj, slozka, ia, ib, R_ref, t_ref = job
    cv2.setNumThreads(1)
    with np.load(Path(data) / "captures" / slozka / "results" / "tecky.npz") as z:
        a, b = z[f"A{ia}"], z[f"B{ib}"]
    lok = Lokalizator.ze_souboru(model_path, calib_path)
    ref = lok.fit_od(a, b, R_ref, t_ref)                      # (b): spravna poloha na tomto paru
    rows = []
    for k, (nazev, druh, par) in enumerate(varianty()):
        a2, b2, n_blok, n_ponech = odeber(lok.model, a, b, lok.Rc, lok.tc, ref.R, ref.t, druh, par, ia * 100 + k)
        lok = Lokalizator.ze_souboru(model_path, calib_path) if k else lok
        t1 = time.perf_counter()
        v = lok.lokalizuj(a2, b2)
        row = {"zdroj": zdroj, "slozka": slozka, "index_A": ia, "index_B": ib, "varianta": nazev, "druh": druh,
               "bodu_bloku": n_blok, "ponechano_bloku": n_ponech, "bodu_celkem": len(a2) + len(b2),
               "nalezen": v.nalezen, "kvalita": v.kvalita, "cas_s": round(time.perf_counter() - t1, 2),
               "ref_R": ref.R.round(6).tolist(), "ref_t": ref.t.round(3).tolist()}
        if v.nalezen:
            g = odchylka((v.R, v.t), (ref.R, ref.t))
            row.update(R=v.R.round(6).tolist(), t=v.t.round(3).tolist(), od_ref=[round(x, 2) for x in g],
                       spravne=uspech(g))
        rows.append(row)
    return rows


def bez_bloku_rezim(args):
    data = args.data
    calib_path, poses = serie(data)
    model_path = data / MODEL
    out = data / "vystupy" / "detekce_live" / "bez_bloku"
    (out / "obrazky").mkdir(parents=True, exist_ok=True)
    vstupy = bez_bloku_vstupy(data, args.video_krok)
    if args.pary:
        pary = {int(x) for x in args.pary.split(",")}
        vstupy = [v for v in vstupy if v[0] == "video" or v[2] in pary]
    print("Parametry detekce (pevne):", json.dumps(DET), flush=True)
    print(f"{len(vstupy)} vstupu x {len(varianty())} variant", flush=True)
    jobs = [(str(data), str(model_path), str(calib_path), *v) for v in vstupy]
    t0 = time.time()
    with ProcessPoolExecutor(min(args.workers, len(jobs))) as pool:
        rows = [r for rr in pool.map(bez_bloku_job, jobs) for r in rr]
    print(f"{len(rows)} detekci za {time.time() - t0:.0f} s", flush=True)

    def popis(r):
        return f"{r['zdroj']} {r['slozka'].split('_', 2)[-1]} A{r['index_A']}/B{r['index_B']}"

    lines = [f"# Blok tu neni: body bloku umele odebrane ({time.strftime('%Y-%m-%d %H:%M')})", "",
             "Snimky bez bloku se stejnou polohou kamer a kalibraci z 2026-12-11 neexistuji, proto se body bloku "
             "odeberou z 3D tecek (`results/tecky.npz`, surova data beze zmeny). Poloha bloku pro odebrani = (b) fit "
             "bez desky ze startu v referenci na stejnem paru (serie: reference serie; video: `otaceni_video.json`).",
             f"Vstupy: serie `{SERIE0}` ... 13 poloh x pary AB {sorted({v[2] for v in vstupy if v[0] == 'serie'})}; "
             f"video `{VIDEO}` kazdy {args.video_krok}. snimek ({sum(v[0] == 'video' for v in vstupy)} snimku, "
             "blok drzi uzivatel rukama). Kazda varianta novym lokalizatorem (jen detekce, bez pameti).",
             f"Spravne = do {TOL_MM:g} mm a {TOL_ST:g} st (modulo 180 st) od (b). Falesna poloha = nalezeno, ale "
             "ne spravne (u uplneho odebrani je kazde nalezeni falesne).", "",
             "Varianty: `bez_bloku_Dmm` = odebrany body do D mm od povrchu modelu a uvnitr obalu; ostatni z bodu "
             f"bloku do {ODEBRANI_MM[-1]} mm ponechaji: `ponechano_X` nahodny podil X, `delka_X` cast delky od "
             "konce -y modelu, `jen_horni` / `bez_horni` / `jen_boky` podle normaly nejblizsiho bodu modelu.", "",
             "Parametry detekce (pevne):", "", "```", *(f"{k}: {v}" for k, v in DET.items()), "```", "",
             "## Souhrn po variantach", "",
             "| varianta | zdroj | vstupu | ponechano bodu bloku (median) | nalezeno | spravne | falesne | "
             "blok tu neni | max od (b) mm / st | cas median s |", "|---" * 10 + "|"]
    for nazev, druh, _ in varianty():
        for zdroj in ("serie", "video"):
            rr = [r for r in rows if r["varianta"] == nazev and r["zdroj"] == zdroj]
            if not rr:
                continue
            ff = [r for r in rr if r["nalezen"]]
            ok = [r for r in ff if r["spravne"] and druh != "uplne"]
            mx = (f"{max(r['od_ref'][0] for r in ff):.1f} / {max(r['od_ref'][1] for r in ff):.1f}" if ff else "-")
            lines.append(f"| {nazev} | {zdroj} | {len(rr)} | {int(np.median([r['ponechano_bloku'] for r in rr]))} | "
                         f"{len(ff)} | {len(ok)} | {len(ff) - len(ok)} | {len(rr) - len(ff)} | {mx} | "
                         f"{np.median([r['cas_s'] for r in rr]):.1f} |")
    falesne = [r for r in rows if r["nalezen"] and (r["druh"] == "uplne" or not r["spravne"])]
    lines += ["", "## Falesne polohy (kazda zvlast)", ""]
    lines += [f"- {r['varianta']}, {popis(r)}: od (b) {r['od_ref'][0]} mm / {r['od_ref'][1]} st, ponechano bloku "
              f"{r['ponechano_bloku']}, kvalita {r['kvalita']}" for r in falesne] or ["- zadne"]
    uplne = [r for r in rows if r["druh"] == "uplne"]
    lines += ["", "## Uplne odebrani: nejlepsi zamitnuty fit (blizko prahu?)", "",
              f"- bodu5 max {max(r['kvalita'].get('bodu5', 0) for r in uplne)} (prah {DET['prah_bodu5']}), "
              f"kandidatu max {max(r['kvalita'].get('kandidatu', 0) for r in uplne)}, vyrazeno kontrolou rozporu "
              f"celkem {sum(r['kvalita'].get('vyrazeno_rozpor', 0) for r in uplne)} fitu.", "",
              "| varianta | zdroj | vstupu s vyrazenym fitem | rozpor vyrazenych min | bodu5 nejlepsiho min / max |",
              "|---|---|---|---|---|"]
    for nazev in sorted({r["varianta"] for r in uplne}):
        for zdroj in ("serie", "video"):
            rr = [r for r in uplne if r["varianta"] == nazev and r["zdroj"] == zdroj]
            if rr:
                rz = [r["kvalita"]["rozpor_min_vyrazeny"] for r in rr if "rozpor_min_vyrazeny" in r["kvalita"]]
                lines.append(f"| {nazev} | {zdroj} | {len(rz)} | {min(rz) if rz else '-'} | "
                             f"{min(r['kvalita'].get('bodu5', 0) for r in rr)} / "
                             f"{max(r['kvalita'].get('bodu5', 0) for r in rr)} |")
    lines += [""]
    text = "\n".join(lines) + "\n"
    (out / "bez_bloku.md").write_text(text, encoding="utf-8")
    (out / "bez_bloku.json").write_text(json.dumps({
        "parametry": {"data": str(data), "kalibrace": str(calib_path), "model": str(model_path),
                      "video_krok": args.video_krok, "varianty": varianty(), "detekce": DET,
                      "tolerance_mm_st": [TOL_MM, TOL_ST]},
        "detekce": rows}, indent=1, default=str), encoding="utf-8")
    print(text)
    if not args.bez_obrazku:
        kresli_bez_bloku(data, model_path, calib_path, poses, rows, falesne, out / "obrazky", args.workers)
    print(f"vystup: {out}")


def kresli_bez_bloku(data, model_path, calib_path, poses, rows, falesne, out, workers):
    """Obrazky: kazda falesna poloha (obrys z lokalizatoru) a ukazky odebrani (obrys = poloha (b), tecky po odebrani
    do 10 mm od ni: pri uplnem odebrani zadne)."""
    from calib2cam import camera_geometry
    from capture_meta import load_meta
    calib = json.loads(Path(calib_path).read_text(encoding="utf-8"))["kalibrace"]
    Rc, tc = np.array(calib["R_B_do_A"]), np.array(calib["t_B_do_A_mm"])
    meta = load_meta(data / "captures" / poses[0][0])
    serials = dict(zip("AB", meta["cameras"]))
    geo = {r: camera_geometry(meta["cameras"][s]) for r, s in serials.items()}
    import otaceni_grafika as GR
    org = GR.origins([{"R": R, "t": t} for _, R, t in poses], calib, geo, np.zeros(3))
    model = O.Model(model_path)
    ukazky = [r for r in rows if r["varianta"] in ("bez_bloku_20mm", "ponechano_10pct", "delka_50pct", "jen_horni")
              and ((r["zdroj"] == "serie" and r["index_A"] == 1 and r["slozka"].endswith(("_0", "_60", "_-60")))
                   or (r["zdroj"] == "video" and r["index_A"] in (1, 501, 1001)))]
    jobs = []
    for r, druh in [(r, "falesna") for r in falesne] + [(r, "ukazka") for r in ukazky]:
        folder = data / "captures" / r["slozka"]
        with np.load(folder / "results" / "tecky.npz") as z:
            a, b = z[f"A{r['index_A']}"], z[f"B{r['index_B']}"]
        k = [v[0] for v in varianty()].index(r["varianta"])
        _, d, par = varianty()[k]
        a, b, _, _ = odeber(model, a, b, Rc, tc, np.array(r["ref_R"]), np.array(r["ref_t"]), d, par,
                            r["index_A"] * 100 + k)
        R, t = (r["R"], r["t"]) if druh == "falesna" else (r["ref_R"], r["ref_t"])
        stav = (f"FALESNA POLOHA od (b) {r['od_ref'][0]:.1f} mm / {r['od_ref'][1]:.1f} st" if druh == "falesna"
                else "ukazka: obrys = poloha (b), " + (f"nalezeno {r['od_ref']}" if r["nalezen"] else "BLOK TU NENI"))
        q = r["kvalita"]
        idx = r["index_A"] if r["zdroj"] == "video" else 0          # serie: jasny snimek bez emitoru
        jobs.append({"model": str(model_path), "calib": calib, "geo": geo, "origin": org,
                     "img": {w: folder / f"{s}_ir1_{idx if w == 'A' else (r['index_B'] if idx else 0):03d}.png"
                             for w, s in serials.items()},
                     "xyz": {"A": a, "B": b}, "R": R, "t": t,
                     "text": [f"{r['varianta']}, {popis_kratky(r)}: {stav}",
                              f"ponechano bloku {r['ponechano_bloku']} z {r['bodu_bloku']}, bodu {q.get('bodu')}, "
                              f"do 5 mm {q.get('do5mm_pct')} % ({q.get('bodu5')}), rozpor {q.get('rozpor')}"],
                     "out": out / f"{druh}_{r['varianta']}_{popis_kratky(r).replace(' ', '_').replace('/', '-')}.png"})
    if not jobs:
        return
    with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
        for path in pool.map(obrazek, jobs):
            print(f"obrazek {path}", flush=True)


def popis_kratky(r):
    return f"{r['zdroj']} {r['slozka'].split('_')[-1]} A{r['index_A']}"


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rezim", choices=("povodi", "serie", "video", "bez_bloku"))
    p.add_argument("--data", type=Path, default=O.F.ROOT if (O.F.ROOT / "captures").exists() else Path("F:/beton_snimani"),
                   help="koren s captures/, test_object/ a vystupy/, vychozi: %(default)s")
    p.add_argument("--starty", type=int, default=100, help="startu na polohu a uroven poruchy, vychozi: %(default)s")
    p.add_argument("--seed", type=int, default=0, help="seminko nahodnych startu, vychozi: %(default)s")
    p.add_argument("--pary", default="", help="serie: pary AB oddelene carkou, vychozi vsech 10")
    p.add_argument("--bez-obrazku", action="store_true", help="serie, video, bez_bloku: jen cisla, bez obrazku")
    p.add_argument("--snimku", type=int, default=0, help="video: jen prvnich N snimku (rychla zkouska), vychozi vsechny")
    p.add_argument("--detekce-krok", type=int, default=10,
                   help="video: navic samostatna detekce na kazdem N-tem snimku (0 = ne), vychozi: %(default)s")
    p.add_argument("--sled-rozpor", type=int, default=None,
                   help="video: prah rozporu sledovani (okoli + za modelem), -1 = nepocitat; vychozi SLED v kodu")
    p.add_argument("--video-krok", type=int, default=20, help="bez_bloku: kazdy N-ty snimek videa, vychozi: %(default)s")
    p.add_argument("--workers", type=int, default=60, help="vychozi: %(default)s")
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    {"povodi": povodi, "serie": serie_rezim, "video": video_rezim, "bez_bloku": bez_bloku_rezim}[a.rezim](a)
