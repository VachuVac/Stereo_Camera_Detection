"""EXPERIMENTALNI: lokalizator bloku jen z 3D tecek obou kamer (spec .scratch/detekce-live), jedina hranice.

Lokalizator se vytvori s modelem a kalibraci A-B a dostava jen 3D tecky kamery A (v A, mm) a kamery B (v B, mm)
jednoho okamziku. Vraci Vysledek: polohu bloku (R, t v souradnicich A, mm; x_A = R @ x_model + t) nebo
"blok tu neni", druh ("detekce" / "sledovani") a kvalitu. Mezi volanimi si pamatuje jen posledni polohu.
Fit je prevzaty beze zmeny z otaceni_fit.py (fit_near), bez vyberu bodu u desky ChArUco.

Detekce (parametry DET, pevne): podlaha RANSAC -> vrstvy rovnobezne s podlahou -> shluky ve vrstve velikosti
horni plochy bloku -> hlavni osa -> 9 startu na kandidata (stoceni -10/0/+10 st x napric -25/0/+25 mm) -> fit ->
od fitu s nejvic body do 5 mm prvni, ktery ma >= 150 takovych bodu a >= 70 % a malo bodu v rozporu s blokem
(vedle horni plochy, pred modelem, za modelem) -> jinak "blok tu neni". Ze dvou soumernych poloh vraci tu, kde
osa +y modelu miri vic doprava v obraze kamery A.

Sledovani (parametry SLED): fit ze startu v posledni poloze, ze dvou soumernych poloh ta blizsi k posledni.
Ztrata (< 100 bodu, < 70 % do 5 mm, nebo okoli + za modelem > 65; body pred modelem se nepocitaji kvuli rukam
na bloku) -> detekce na tomtez snimku.

Vedome odchylky od spec (zavery ukolu 01 a 02, zdokumentovane v ticketu 02):
  - vyber fitu podle poctu bodu do 5 mm (bodu5) a kontrola rozporu misto robustni chyby (cost): ukol 01 ukazal,
    ze podil do 5 mm ani robustni chyba sama nevybere spravne, a ukol 02, ze bez kontroly rozporu vyhraje
    falesna poloha na desce kulateho stolu;
  - starty jen v jednom smeru delky (druhy smer je soumerna poloha, normalizuje se az po fitu) a bez posunu
    dolu (povodi svisle 30 mm = 100 %, ukol 01);
  - kontrola rozporu je navic ke kriteriu ztraty (to samo falesnou polohu na stole nepozna).

Modul nema vlastni spusteni; vyhodnoceni na zaznamech je v detekce_live.py.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import otaceni_fit as O  # noqa: E402
from calib_pair import rot_angle  # noqa: E402
from common import kalibrace_ab  # noqa: E402
from dots3d import ransac_plane  # noqa: E402
from fit_stl import load_stl, sample_surface  # noqa: E402

SYM = np.diag([-1.0, -1.0, 1.0])                # soumerna poloha: 180 st kolem svisle osy modelu (z)
# Kriterium ztraty jako ve videu: otaceni_fit.run_video ho ma jako literal (row["bodu"] < 100 or do5mm_pct < 70),
# ne jako konstantu, proto je zde opsane.
ZTRATA_BODU, ZTRATA_PCT = 100, 70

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


@dataclass
class Vysledek:
    R: np.ndarray | None        # None = blok tu neni
    t: np.ndarray | None
    druh: str                   # "detekce" nebo "sledovani"
    kvalita: dict               # bodu, do5mm_pct, rms_mm, bodu5, rozpor ...

    @property
    def nalezen(self):
        return self.R is not None


def mrak(a, b, Rc, tc):
    """Mrak bodu A (v A) a B prevedenych do A."""
    return O.Cloud(np.asarray(a, np.float32), np.asarray(b, np.float32), Rc, tc)


def fit_ze_startu(model, Rc, tc, a, b, R0, t0):
    """Fit bez desky ze startu (R0, t0): spolecny posledni krok detekce i sledovani. Neni soucast hranice
    lokalizatoru (ma polohu na vstupu); slouzi vyhodnoceni k vypoctu (b) = fit ze startu v referenci.
    Vraci (R, t, kvalita)."""
    return O.fit_near(mrak(a, b, Rc, tc), model, np.asarray(R0, float), np.asarray(t0, float), None)


class Lokalizator:
    """Poloha bloku jen z 3D tecek obou kamer. Hranice je lokalizuj(a, b); mezi volanimi si pamatuje jen
    posledni polohu."""

    def __init__(self, model_path, R_BA, t_BA):
        self.model = O.Model(model_path)
        self.povrch = sample_surface(load_stl(model_path), DET["povrch_bodu"], seed=1)   # volny prostor
        self.Rc, self.tc = np.asarray(R_BA, float), np.asarray(t_BA, float)
        self._posledni = None

    @classmethod
    def ze_souboru(cls, model_path, otaceni_json):
        """Kalibrace A-B z otaceni.json (jen kalibrace, nic dalsiho ze sceny)."""
        k = kalibrace_ab(otaceni_json)
        return cls(model_path, k["R_B_do_A"], k["t_B_do_A_mm"])

    def zapomen(self):
        """Zapomene posledni polohu: dalsi lokalizuj zacne detekci (jako novy lokalizator)."""
        self._posledni = None

    def lokalizuj(self, a, b):
        """Jeden okamzik ziveho obrazu: sledovani od posledni polohy, kdyz je; pri ztrate (nebo bez posledni
        polohy) detekce. Pamatuje si jen posledni polohu."""
        v = self._sledovani(a, b) if self._posledni is not None else None
        if v is None or not v.nalezen:
            ztraceno = v.kvalita if v is not None else None
            v = self._detekce(a, b)
            if ztraceno is not None:
                v.kvalita["sledovani_ztraceno"] = ztraceno
        self._posledni = (v.R, v.t) if v.nalezen else None
        return v

    def _sledovani(self, a, b):
        """Fit ze startu v posledni poloze; ze dvou soumernych poloh ta blizsi k posledni. Ztrata (kriterium
        jako ve videu: < SLED["bodu"] bodu nebo < SLED["pct"] % do 5 mm, nebo rozpor za modelem / vedle horni
        plochy nad SLED["rozpor_max"]) -> nenalezeno. Body pred modelem se nepocitaji (ruce na bloku)."""
        R0, t0 = self._posledni
        cl = mrak(a, b, self.Rc, self.tc)
        R, t, q = O.fit_near(cl, self.model, R0, t0, None)
        if rot_angle(R0.T @ (R @ SYM)) < rot_angle(R0.T @ R):
            R = R @ SYM
        q = dict(q, bodu5=bodu5(q))
        if SLED["rozpor_max"] is not None:
            q.update(rozpor(cl.xyz, a, b, self.model, self.povrch, R, t, self.Rc, self.tc))
            q["rozpor_sled"] = q["okoli"] + q["za_modelem"]
        if (q["bodu"] < SLED["bodu"] or q.get("do5mm_pct", 0) < SLED["pct"]
                or (SLED["rozpor_max"] is not None and q["rozpor_sled"] > SLED["rozpor_max"])):
            return Vysledek(None, None, "sledovani", q)
        return Vysledek(R, t, "sledovani", q)

    def _detekce(self, a, b):
        """Poloha bez jakekoli predchozi znalosti: podlaha -> vrstvy nad podlahou -> shluk velikosti horni plochy
        bloku -> hlavni osa -> starty -> fit -> od fitu s nejvic body do 5 mm prvni, ktery projde prahem kvality
        a kontrolou rozporu (body vedle horni plochy, pred modelem, za modelem). Zadny -> blok tu neni."""
        cl = mrak(a, b, self.Rc, self.tc)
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

def bodu5(q):
    """Pocet bodu fitu do 5 mm od modelu: kriterium vyberu (ukol 01: samotny do5mm_pct vybira spatne)."""
    return int(round(q["bodu"] * q.get("do5mm_pct", 0) / 100))


def rot(axis, deg):
    """Rotacni matice o deg stupnu kolem osy axis."""
    v = np.asarray(axis, float)
    return cv2.Rodrigues((v / np.linalg.norm(v) * np.radians(deg)).reshape(3, 1))[0]


def podlaha(xyz):
    """Normala nahoru (ke kamere A) a vyska bodu nad podlahou."""
    n, d, _ = ransac_plane(xyz, DET["podlaha_prah_mm"], iterations=500, seed=0)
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
    """Kriterium ztraty z videa (bez kontroly rozporu)."""
    return kvalita["bodu"] < ZTRATA_BODU or kvalita.get("do5mm_pct", 0) < ZTRATA_PCT


def odchylka(p, q):
    """(stred mm, natoceni st) mezi polohami p a q, modulo soumerna poloha (blizsi z obou)."""
    return min(((float(np.linalg.norm(p[1] - q[1])), rot_angle(R.T @ q[0])) for R in (p[0], p[0] @ SYM)),
               key=lambda g: g[1])
