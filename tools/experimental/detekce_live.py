"""EXPERIMENTALNI: vyhodnoceni lokalizatoru bloku (lokalizator.py) na zaznamech z 2026-12-11 (spec .scratch/detekce-live).

Lokalizator (jedina hranice, tools/experimental/lokalizator.py) dostava jen 3D tecky kamery A a B jednoho okamziku
a vraci polohu bloku nebo "blok tu neni". Tento nastroj ho poustí na ulozenych 3D teckach a porovnava s referenci.
(b) = fit bez desky ze startu v referencni poloze na stejnem paru / snimku (fit_ze_startu, mimo hranici).

Rezimy:
  povodi  Povodi konvergence fitu (ticket 01): v kazde z 13 poloh serie z 2026-12-11 fit z nahodne
          posunutych a natocenych startu kolem reference, podil uspechu (do 5 mm a 1 st, modulo 180 st)
          podle velikosti poruchy. Porovnava se (a) s referenci serie (prumer 10 fitu AB s deskou) a
          (b) s "dosazitelnou referenci". Zaver o povodi se dela z (b).
  serie   Detekce na 13 polohach serie (ticket 02): kazdy par AB samostatne novym lokalizatorem (bez pameti),
          uspech do 5 mm a 1 st (modulo 180 st) od (b), vedle toho odchylka od (a). Tabulka serie.md/json
          a obrazky (obrys modelu z lokalizatoru pres IR obraz A a B) pro prvni par kazde polohy a pro kazdou
          falesnou polohu nebo nenalezeni (--bez-obrazku vypne).
  video   Prehrani videa z 2026-12-11 (ticket 03): 1030 snimku v poradi do jednoho lokalizatoru (nevidi budouci
          snimky, pamatuje si jen posledni polohu). Uspech a falesne polohy do 5 mm a 1 st (modulo 180 st) od (b)
          = fit bez desky ze startu v dosavadni poloze videa (otaceni_video.json); odchylka od dosavadniho fitu
          videa vedle, snimky, kde se (b) od nej lisi o vic nez toleranci, jsou vykyvy reference. Navic samostatna
          detekce na kazdem N-tem snimku (--detekce-krok). video.md/json/png a obrazky.
  bez_bloku  Blok tu neni (ticket 04): snimky bez bloku se stejnou kalibraci z 2026-12-11 nejsou, proto se body
          bloku (do D mm od modelu v poloze (b)) z 3D tecek umele odeberou: 130 paru serie a kazdy --video-krok
          snimek videa (blok v rukou). Uplne odebrani musi dat "blok tu neni"; castecne (nahodny podil, cast delky,
          jen nektere steny) ukaze, kdy se poloha vrati a jestli je spravna.
  obrazky  Obrazky z ulozeneho vysledku (--vysledek cesta k serie.json, video.json nebo bez_bloku.json) bez
          noveho vypoctu lokalizatoru: stejny vyber snimku jako v danem rezimu.

Data se ctou z --data (koren s captures/ a test_object/), jen z mezipameti 3D tecek results/tecky.npz;
surova data se nemeni. Kazdy beh pise do nove slozky <data>/vystupy/<YYYYMMDD_HHMMSS>_detekce_live_<rezim>/
(docs/DATA.md); starsi vystupy se neprepisuji.

Spusteni:
  python tools/experimental/detekce_live.py povodi --data F:/beton_snimani
  python tools/experimental/detekce_live.py povodi --data F:/beton_snimani --starty 5 --workers 16   (rychla zkouska)
  python tools/experimental/detekce_live.py serie --data F:/beton_snimani
  python tools/experimental/detekce_live.py serie --data F:/beton_snimani --pary 1 --bez-obrazku   (rychla zkouska)
  python tools/experimental/detekce_live.py video --data F:/beton_snimani
  python tools/experimental/detekce_live.py video --data F:/beton_snimani --snimku 50 --bez-obrazku   (rychla zkouska)
  python tools/experimental/detekce_live.py bez_bloku --data F:/beton_snimani --pary 1 --video-krok 200 --bez-obrazku
  python tools/experimental/detekce_live.py obrazky --data F:/beton_snimani --vysledek <vystup>/serie.json
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import otaceni_fit as O  # noqa: E402
from capture_meta import load_meta  # noqa: E402
from common import geometrie_kamer, kalibrace_ab  # noqa: E402
from fit_stl import ROOT  # noqa: E402
from lokalizator import (DET, SLED, ZTRATA_BODU, ZTRATA_PCT, Lokalizator, fit_ze_startu,  # noqa: E402
                         odchylka, rot, ztrata)

SERIE0 = "20261211_163245_otaceni_0"            # prvni slozka serie, v ni otaceni.json (kalibrace, reference)
MODEL = Path("test_object") / "mesh_v2026_osy.stl"
TOL_MM, TOL_ST = 5.0, 1.0                       # uspech: stred do 5 mm a natoceni do 1 st (modulo 180 st)


def uspech(g):
    return g[0] <= TOL_MM and g[1] <= TOL_ST


def vystup(data, rezim):
    """Nova slozka vystupu vystupy/<YYYYMMDD_HHMMSS>_detekce_live_<rezim>/ (docs/DATA.md)."""
    out = Path(data) / "vystupy" / f"{datetime.now():%Y%m%d_%H%M%S}_detekce_live_{rezim}"
    out.mkdir(parents=True)
    return out


def uhel(slozka):
    """Zadany uhel z nazvu slozky serie (..._otaceni_<uhel>)."""
    return slozka.split("_otaceni_")[1]


class Fit:
    """Fit bez desky ze startu v dane poloze, mimo hranici lokalizatoru: (b) a body bloku pro odebrani."""

    def __init__(self, model_path, calib_path):
        k = kalibrace_ab(calib_path)
        self.model = O.Model(model_path)
        self.Rc, self.tc = np.array(k["R_B_do_A"], float), np.array(k["t_B_do_A_mm"], float)

    def od(self, a, b, R0, t0):
        """(R, t, kvalita) fitu ze startu (R0, t0)."""
        return fit_ze_startu(self.model, self.Rc, self.tc, a, b, R0, t0)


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
    G["fit"] = Fit(model_path, calib_path)
    _, poses = serie(data)
    G["poses"] = poses
    G["tecky"] = [tecky(data, s, PARY) for s, _, _ in poses]


def run_job(job):
    """job: (poloha, par, R0, t0) -> (R, t, kvalita, cas s)"""
    k, i, R0, t0 = job
    a, b = G["tecky"][k][i]
    t1 = time.perf_counter()
    R, t, q = G["fit"].od(a, b, R0, t0)
    return R, t, q, time.perf_counter() - t1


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
    out = vystup(data, "povodi")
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
        lines.append(f"| {uhel(name)} | {g[:, 0].max():.2f} | {g[:, 1].max():.2f} | "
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
        lines.append(f"| {uhel(name)} | {pct(sel, 'ok_b'):.1f} | {pct(sel, 'ok_a'):.1f} |")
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
    ref_b = Fit(model_path, calib_path).od(a, b, R_ref, t_ref)[:2]
    row = {"poloha": name, "uhel": uhel(name), "par": i, "nalezen": v.nalezen, "druh": v.druh,
           "kvalita": v.kvalita, "cas_s": round(dt, 2)}
    if v.nalezen:
        gb, ga = odchylka((v.R, v.t), ref_b), odchylka((v.R, v.t), (R_ref, t_ref))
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
    out = vystup(data, "serie")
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
        lines.append(f"| {uhel(name)} | {sum(r.get('ok_b', False) for r in rr)}/{len(rr)} | "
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
        "parametry": {"rezim": "serie", "data": str(data), "kalibrace": str(calib_path), "model": str(model_path),
                      "pary": pary,
                      "detekce": DET, "tolerance_mm_st": [TOL_MM, TOL_ST]},
        "detekce": rows}, indent=1), encoding="utf-8")
    print(text)
    if not args.bez_obrazku:
        kresli_serii(data, rows, pary[0], out / "obrazky", args.workers)
    print(f"vystup: {out}")


def kontext_kresleni(data, calib_path, meta, polohy):
    """Spolecne pro obrazky: kalibrace A-B, role a geometrie kamer, vyrez obrazu kolem poloh [{"R", "t"}].
    Vraci (zaklad jobu pro obrazek, {"A": serial, "B": serial})."""
    import otaceni_grafika as GR
    calib = kalibrace_ab(calib_path)
    serials, geo = geometrie_kamer(meta)
    org = GR.origins(polohy, calib, geo, np.zeros(3))
    return {"model": str(Path(data) / MODEL), "calib": calib, "geo": geo, "origin": org}, serials


def kresli(jobs, out, workers):
    """Vykresli joby (obrazek) paralelne do slozky out."""
    if not jobs:
        return
    out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
        for path in pool.map(obrazek, jobs):
            print(f"obrazek {path}", flush=True)


def kresli_serii(data, rows, par, out, workers):
    """Obrazky pro prvni par kazde polohy a pro kazdou falesnou polohu / nenalezeni."""
    calib_path, poses = serie(data)
    zaklad, serials = kontext_kresleni(data, calib_path, load_meta(data / "captures" / poses[0][0]),
                                       [{"R": R, "t": t} for _, R, t in poses])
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
        jobs.append(dict(zaklad, img={w: folder / f"{s}_ir1_000.png" for w, s in serials.items()},
                         xyz={"A": a, "B": b}, R=r.get("R"), t=r.get("t"), text=[t1, t2],
                         out=out / f"{r['uhel']}_par{r['par']:02d}.png"))
    kresli(jobs, out, workers)


# ---------- video: detekce + sledovani ----------

VIDEO = "20261211_170505_video_otaceni"


def video_snimky(data):
    """Snimky videa v poradi: [(index A, index B, posun B ms)], snimek A sparovany se snimkem B nejblizsim casem."""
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


def video_reference(data):
    """Dosavadni fit videa (otaceni_video.json, s deskou): [{"R", "t", "index", "index_B", ...}] po snimcich."""
    path = data / "captures" / VIDEO / "results" / "otaceni_video.json"
    return json.loads(path.read_text(encoding="utf-8"))["snimky"]


def init_lok(model_path, calib_path):
    cv2.setNumThreads(1)
    G["lok"] = Lokalizator.ze_souboru(model_path, calib_path)
    G["fit"] = Fit(model_path, calib_path)


def video_ref_b(job):
    """(b) pro jeden snimek: fit bez desky ze startu v dosavadni poloze videa."""
    k, a, b, R, t = job
    R, t, _ = G["fit"].od(a, b, R, t)
    return k, R, t


def video_detekce(job):
    """Samostatna detekce jednoho snimku videa (bez pameti): zachranila by detekce sledovani na tomto snimku?"""
    k, a, b = job
    G["lok"].zapomen()
    t1 = time.perf_counter()
    v = G["lok"].lokalizuj(a, b)
    return k, v, time.perf_counter() - t1


def video_skupiny(rows):
    """Rozdeleni snimku pro souhrn a obrazky; uspech a falesne polohy proti (b)."""
    found = [r for r in rows if r["nalezen"]]
    return {"found": found,
            "ok": [r for r in found if r["ok_b"]],
            "falesne": [r for r in found if not r["ok_b"]],
            "nenalez": [r for r in rows if not r["nalezen"]],
            "det": [r for r in rows if r["druh"] == "detekce"],
            "sled": [r for r in rows if r["druh"] == "sledovani"],
            "worst": sorted(found, key=lambda r: -max(r["od_b"][0] / TOL_MM, r["od_b"][1] / TOL_ST))[:5]}


def video_vyber(rows):
    """Snimky na obrazky: zacatek, stred, konec, nejhorsi, detekce, falesne polohy, vykyvy reference, prvnich 20
    nenalezeni."""
    s, n = video_skupiny(rows), len(rows)
    vykyvy = [r["snimek"] for r in rows if "ref_b_od_ref" in r and not uspech(r["ref_b_od_ref"])]
    return sorted({0, n // 2, n - 1, *(r["snimek"] for r in s["worst"]), *(r["snimek"] for r in s["det"]),
                   *(r["snimek"] for r in s["falesne"]), *vykyvy, *(r["snimek"] for r in s["nenalez"][:20])})


def video_rezim(args):
    """Prehrani videa snimek po snimku do jednoho lokalizatoru (nevidi budouci snimky, pamatuje si jen posledni
    polohu). Uspech proti (b) = fit bez desky ze startu v dosavadni poloze videa; odchylka od dosavadniho fitu
    videa (otaceni_video.json, s deskou) vedle."""
    data = args.data
    calib_path, _ = serie(data)
    model_path = data / MODEL
    folder = data / "captures" / VIDEO
    out = vystup(data, "video")
    if args.sled_rozpor is not None:
        SLED["rozpor_max"] = None if args.sled_rozpor < 0 else args.sled_rozpor
    ref = video_reference(data)
    meta, snimky = video_snimky(data)
    n = min(len(snimky), args.snimku or len(snimky))
    with np.load(folder / "results" / "tecky.npz") as z:
        dots = [(z[f"A{ia}"], z[f"B{ib}"]) for ia, ib, _ in snimky[:n]]
    for k in range(n):
        assert (ref[k]["index"], ref[k]["index_B"]) == snimky[k][:2], f"parovani snimku {k} nesouhlasi s referenci"
    ref_v = [(np.array(ref[k]["R"]), np.array(ref[k]["t"])) for k in range(n)]
    print("Parametry detekce (pevne):", json.dumps(DET), flush=True)
    print("Parametry sledovani (pevne):", json.dumps(SLED), flush=True)

    with ProcessPoolExecutor(args.workers, initializer=init_lok, initargs=(str(model_path), str(calib_path))) as pool:
        # (b) a samostatna detekce na kazdem N-tem snimku (bez pameti; funguje i s rukama na bloku?): nezavisle
        # snimky paralelne, dokoncene pred prehravanim, aby nezkreslovaly cas prehravani
        ref_b = {k: (R, t) for k, R, t in pool.map(video_ref_b, [(k, *dots[k], *ref_v[k]) for k in range(n)],
                                                    chunksize=8)}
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
               "kvalita": v.kvalita, "cas_s": round(dt, 3),
               "ref_b_od_ref": [round(x, 2) for x in odchylka(ref_b[k], ref_v[k])]}
        if v.nalezen:
            gb, gr = odchylka((v.R, v.t), ref_b[k]), odchylka((v.R, v.t), ref_v[k])
            row.update(R=v.R.round(6).tolist(), t=v.t.round(3).tolist(), od_b=[round(x, 2) for x in gb],
                       ok_b=uspech(gb), od_ref=[round(x, 2) for x in gr], ok_ref=uspech(gr))
        rows.append(row)
        if k % 100 == 0 or v.druh == "detekce" or not row.get("ok_b", False):
            print(f"snimek {k:4d}  {v.druh:9s} {'nalezen' if v.nalezen else 'NENALEZEN'}  {dt:5.2f} s  "
                  f"od (b) {row.get('od_b')}  od ref {row.get('od_ref')}  bodu {v.kvalita.get('bodu')} "
                  f"do5 {v.kvalita.get('do5mm_pct')}  okoli {v.kvalita.get('okoli')} "
                  f"pred {v.kvalita.get('pred_modelem')} za {v.kvalita.get('za_modelem')}", flush=True)
    print(f"prehrano {n} snimku za {time.time() - t0:.0f} s", flush=True)
    samost = []
    for k, v, dt in fut_det:
        s = {"snimek": k, "nalezen": v.nalezen, "kvalita": v.kvalita, "cas_s": round(dt, 2)}
        if v.nalezen:
            gb, gr = odchylka((v.R, v.t), ref_b[k]), odchylka((v.R, v.t), ref_v[k])
            s.update(od_b=[round(x, 2) for x in gb], ok_b=uspech(gb), od_ref=[round(x, 2) for x in gr],
                     ok_ref=uspech(gr))
        samost.append(s)

    sk = video_skupiny(rows)
    found, ok, falesne, nenalez, det, sled, worst = (sk[x] for x in
                                                     ("found", "ok", "falesne", "nenalez", "det", "sled", "worst"))
    vykyvy = [r["snimek"] for r in rows if not uspech(r["ref_b_od_ref"])]

    def cas(rr, f):
        return f"{f([r['cas_s'] for r in rr]):.3f}" if rr else "-"

    def mx(rr, key):
        return max((r["kvalita"].get(key) or 0 for r in rr), default="-")
    lines = [f"# Video: detekce + sledovani ({time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Data: `captures/{VIDEO}`, {n} snimku v poradi, 3D tecky z `results/tecky.npz` (snimek A + snimek B "
             f"nejblizsim casem), model `{MODEL.as_posix()}`. Jeden lokalizator pro cele video, dostava jen tecky "
             "okamziku, pamatuje si jen posledni polohu.",
             f"Uspech: do {TOL_MM:g} mm a {TOL_ST:g} st (modulo 180 st) od (b) = fit bez desky ze startu v dosavadni "
             "poloze videa na stejnem snimku (rozhodnuti 2026-12-14, jako serie). Vedle toho odchylka od dosavadniho "
             "fitu videa `results/otaceni_video.json` (s deskou).",
             "", "Parametry detekce (pevne):", "", "```", *(f"{k}: {v}" for k, v in DET.items()), "```", "",
             "Parametry sledovani (pevne):", "", "```", *(f"{k}: {v}" for k, v in SLED.items()), "```", "",
             "## Souhrn", "",
             f"- Uspech proti (b): {len(ok)} z {n} ({100 * len(ok) / n:.1f} %); proti dosavadnimu fitu videa: "
             f"{sum(r.get('ok_ref', False) for r in found)} z {n}.",
             f"- Falesne polohy (nalezeno, mimo {TOL_MM:g} mm / {TOL_ST:g} st od (b)): {len(falesne)}.",
             f"- Nenalezeno (blok tu neni): {len(nenalez)}.",
             f"- Detekci: {len(det)} (snimky {[r['snimek'] for r in det]}), z toho uspesnych "
             f"{sum(r['nalezen'] for r in det)}; sledovani: {len(sled)}.",
             f"- Cas na snimek (1 jadro): detekce median {cas(det, np.median)} s, max {cas(det, np.max)} s; "
             f"sledovani median {cas(sled, np.median)} s, 95. percentil {cas(sled, lambda x: np.percentile(x, 95))} s, "
             f"max {cas(sled, np.max)} s.",
             f"- Odchylka od (b): median {np.median([r['od_b'][0] for r in found]):.2f} mm / "
             f"{np.median([r['od_b'][1] for r in found]):.2f} st, max {max(r['od_b'][0] for r in found):.2f} mm / "
             f"{max(r['od_b'][1] for r in found):.2f} st.",
             f"- Odchylka od dosavadniho fitu videa: median {np.median([r['od_ref'][0] for r in found]):.2f} mm / "
             f"{np.median([r['od_ref'][1] for r in found]):.2f} st, max {max(r['od_ref'][0] for r in found):.2f} mm / "
             f"{max(r['od_ref'][1] for r in found):.2f} st.",
             f"- (b) od dosavadniho fitu videa: max {max(r['ref_b_od_ref'][0] for r in rows):.2f} mm / "
             f"{max(r['ref_b_od_ref'][1] for r in rows):.2f} st; vykyvy reference (mimo toleranci): snimky {vykyvy}.",
             f"- Kvalita sledovani: bodu min {min((r['kvalita']['bodu'] for r in sled), default='-')}, do5mm % min "
             f"{min((r['kvalita'].get('do5mm_pct') or 0 for r in sled), default='-')}; okoli max {mx(sled, 'okoli')}, "
             f"za modelem max {mx(sled, 'za_modelem')}, okoli + za max {mx(sled, 'rozpor_sled')}, pred modelem max "
             f"{mx(sled, 'pred_modelem')}.", ""]
    lines += ["## Falesne polohy (proti (b))", ""]
    lines += [f"- snimek {r['snimek']} ({r['druh']}): od (b) {r['od_b'][0]} mm / {r['od_b'][1]} st, od ref "
              f"{r['od_ref']}, kvalita {r['kvalita']}" for r in falesne] or ["- zadne"]
    lines += ["", "## Vykyvy reference: (b) od dosavadniho fitu videa mimo toleranci", ""]
    lines += [f"- snimek {r['snimek']}: (b) od ref {r['ref_b_od_ref']}, lokalizator od (b) {r.get('od_b')}, "
              f"od ref {r.get('od_ref')}" for r in rows if r["snimek"] in vykyvy] or ["- zadne"]
    lines += ["", "## Nenalezeno", ""]
    lines += [f"- snimek {r['snimek']} ({r['druh']}): kvalita {r['kvalita']}" for r in nenalez] or ["- zadne"]
    lines += ["", "## Detekce", ""]
    lines += [f"- snimek {r['snimek']}: {'nalezen' if r['nalezen'] else 'nenalezen'}, {r['cas_s']} s, od (b) "
              f"{r.get('od_b')}, od ref {r.get('od_ref')}, kvalita {r['kvalita']}" for r in det] or ["- zadne"]
    if samost:
        sn = [s for s in samost if s["nalezen"]]
        sc = np.array([s["cas_s"] for s in samost])
        lines += ["", f"## Samostatna detekce na kazdem {args.detekce_krok}. snimku (bez pameti, soubezne procesy)", "",
                  f"- Uspech proti (b) {sum(s['ok_b'] for s in sn)} z {len(samost)} (proti dosavadnimu fitu "
                  f"{sum(s['ok_ref'] for s in sn)}), falesne polohy {sum(not s['ok_b'] for s in sn)}, nenalezeno "
                  f"{len(samost) - len(sn)}; cas median {np.median(sc):.1f} s, max {sc.max():.1f} s "
                  "(pri soubeznych procesech).",
                  f"- Max od (b) {max((s['od_b'][0] for s in sn), default=0):.2f} mm / "
                  f"{max((s['od_b'][1] for s in sn), default=0):.2f} st; rozpor max "
                  f"{max((s['kvalita'].get('rozpor') or 0 for s in sn), default=0)}, pred modelem max "
                  f"{max((s['kvalita'].get('pred_modelem') or 0 for s in sn), default=0)}."]
        lines += [f"- snimek {s['snimek']}: {'FALESNA POLOHA' if s['nalezen'] else 'nenalezen'}, od (b) "
                  f"{s.get('od_b')}, od ref {s.get('od_ref')}, kvalita {s['kvalita']}"
                  for s in samost if not s.get("ok_b", False)]
    lines += ["", "## Nejhorsi snimky (podle odchylky od (b) vztazene k toleranci)", ""]
    lines += [f"- snimek {r['snimek']} ({r['druh']}): od (b) {r['od_b'][0]} mm / {r['od_b'][1]} st, od ref "
              f"{r['od_ref']}, (b) od ref {r['ref_b_od_ref']}" for r in worst]
    text = "\n".join(lines) + "\n"
    (out / "video.md").write_text(text, encoding="utf-8")
    (out / "video.json").write_text(json.dumps({
        "parametry": {"rezim": "video", "data": str(data), "video": VIDEO, "kalibrace": str(calib_path),
                      "model": str(model_path), "snimku": n, "detekce": DET, "sledovani": SLED,
                      "uspech_proti": "(b) fit bez desky ze startu v otaceni_video.json",
                      "tolerance_mm_st": [TOL_MM, TOL_ST]},
        "snimky": rows, "samostatna_detekce": samost}, indent=0), encoding="utf-8")
    graf_video(rows, out / "video.png")
    print(text)
    if not args.bez_obrazku:
        kresli_video(data, rows, video_vyber(rows), out / "obrazky", args.workers)
    print(f"vystup: {out}")


def graf_video(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(3, 1, figsize=(14, 9), sharex=True)
    k = np.array([r["snimek"] for r in rows])
    for j, (a, tol, unit) in enumerate(((ax[0], TOL_MM, "stred [mm]"), (ax[1], TOL_ST, "natoceni [st]"))):
        a.plot(k, [r["od_b"][j] if r["nalezen"] else np.nan for r in rows], label="lokalizator od (b)")
        a.plot(k, [r["od_ref"][j] if r["nalezen"] else np.nan for r in rows], lw=0.8,
               label="lokalizator od dosavadniho fitu")
        a.plot(k, [r["ref_b_od_ref"][j] for r in rows], ":", label="(b) od dosavadniho fitu")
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
    fig.suptitle("Video 2026-12-11: lokalizator proti (b) a dosavadnimu fitu (oranzove detekce, sede nenalezeno)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)


def kresli_video(data, rows, vyber, out, workers):
    """Obrys modelu z lokalizatoru pres IR obraz A a B vybranych snimku videa (snimky s emitory, gain 3)."""
    calib_path, _ = serie(data)
    folder = data / "captures" / VIDEO
    zaklad, serials = kontext_kresleni(data, calib_path, load_meta(folder), video_reference(data))
    jobs = []
    with np.load(folder / "results" / "tecky.npz") as z:
        for k in vyber:
            r = rows[k]
            q = r["kvalita"]
            if r["nalezen"]:
                stav = "OK" if r["ok_b"] else "FALESNA POLOHA"
                t1 = (f"snimek {k} ({r['druh']}): {stav}, od (b) {r['od_b'][0]:.2f} mm / {r['od_b'][1]:.2f} st, "
                      f"od dosavadniho fitu {r['od_ref'][0]:.2f} mm / {r['od_ref'][1]:.2f} st")
            else:
                t1 = f"snimek {k} ({r['druh']}): BLOK TU NENI (nenalezeno)"
            t2 = (f"cas {r['cas_s']:.2f} s, bodu {q.get('bodu')}, do 5 mm {q.get('do5mm_pct')} % ({q.get('bodu5')}), "
                  f"RMS {q.get('rms_mm')} mm, okoli {q.get('okoli')}, pred {q.get('pred_modelem')}, "
                  f"za {q.get('za_modelem')}")
            jobs.append(dict(zaklad, img={"A": folder / f"{serials['A']}_ir1_{r['index']:03d}.png",
                                          "B": folder / f"{serials['B']}_ir1_{r['index_B']:03d}.png"},
                             xyz={"A": z[f"A{r['index']}"], "B": z[f"B{r['index_B']}"]}, R=r.get("R"),
                             t=r.get("t"), text=[t1, t2], gain=3.0, out=out / f"snimek_{k:04d}.png"))
    kresli(jobs, out, workers)


# ---------- bez bloku: body bloku umele odebrane (ticket 04) ----------

ODEBRANI_MM = (10, 20)                               # uplne odebrani: body do D mm od povrchu modelu nebo uvnitr
PONECHAT = (0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75)    # castecne: nahodny podil ponechanych bodu bloku
DELKA = (0.25, 0.5, 0.75)                            # castecne: ponechana cast delky bloku (od konce -y)
STENY = ("jen_horni", "bez_horni", "jen_boky")       # castecne: podle steny (normala nejblizsiho bodu modelu)


# {nazev: (druh, parametr)}; uplne odebrani D=20 mm je zaklad pro castecne varianty. Poradi urcuje seminko.
VARIANTY = {**{f"bez_bloku_{d}mm": ("uplne", d) for d in ODEBRANI_MM},
            **{f"ponechano_{int(round(100 * f))}pct": ("podil", f) for f in PONECHAT},
            **{f"delka_{int(round(100 * f))}pct": ("delka", f) for f in DELKA},
            **{s: ("stena", s) for s in STENY}}
PORADI = {nazev: k for k, nazev in enumerate(VARIANTY)}


def seminko(index_a, nazev):
    """Seminko nahodneho odebrani pro par a variantu (stejne v detekci i na obrazcich)."""
    return index_a * 100 + PORADI[nazev]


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
    for k, s in enumerate(video_reference(data)):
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
    fit = Fit(model_path, calib_path)
    lok = Lokalizator.ze_souboru(model_path, calib_path)
    ref_R, ref_t, _ = fit.od(a, b, R_ref, t_ref)              # (b): spravna poloha na tomto paru
    rows = []
    for nazev, (druh, par) in VARIANTY.items():
        a2, b2, n_blok, n_ponech = odeber(fit.model, a, b, fit.Rc, fit.tc, ref_R, ref_t, druh, par,
                                          seminko(ia, nazev))
        lok.zapomen()                                         # kazda varianta jako novy lokalizator
        t1 = time.perf_counter()
        v = lok.lokalizuj(a2, b2)
        row = {"zdroj": zdroj, "slozka": slozka, "index_A": ia, "index_B": ib, "varianta": nazev, "druh": druh,
               "bodu_bloku": n_blok, "ponechano_bloku": n_ponech, "bodu_celkem": len(a2) + len(b2),
               "nalezen": v.nalezen, "kvalita": v.kvalita, "cas_s": round(time.perf_counter() - t1, 2),
               "ref_R": ref_R.round(6).tolist(), "ref_t": ref_t.round(3).tolist()}
        if v.nalezen:
            g = odchylka((v.R, v.t), (ref_R, ref_t))
            row.update(R=v.R.round(6).tolist(), t=v.t.round(3).tolist(), od_ref=[round(x, 2) for x in g],
                       spravne=uspech(g))
        rows.append(row)
    return rows


def bez_bloku_rezim(args):
    data = args.data
    calib_path, poses = serie(data)
    model_path = data / MODEL
    out = vystup(data, "bez_bloku")
    vstupy = bez_bloku_vstupy(data, args.video_krok)
    if args.pary:
        pary = {int(x) for x in args.pary.split(",")}
        vstupy = [v for v in vstupy if v[0] == "video" or v[2] in pary]
    print("Parametry detekce (pevne):", json.dumps(DET), flush=True)
    print(f"{len(vstupy)} vstupu x {len(VARIANTY)} variant", flush=True)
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
    for nazev, (druh, _) in VARIANTY.items():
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
    falesne = bez_bloku_falesne(rows)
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
        "parametry": {"rezim": "bez_bloku", "data": str(data), "kalibrace": str(calib_path),
                      "model": str(model_path), "video_krok": args.video_krok,
                      "varianty": [(n, d, p) for n, (d, p) in VARIANTY.items()], "detekce": DET,
                      "tolerance_mm_st": [TOL_MM, TOL_ST]},
        "detekce": rows}, indent=1, default=str), encoding="utf-8")
    print(text)
    if not args.bez_obrazku:
        kresli_bez_bloku(data, rows, out / "obrazky", args.workers)
    print(f"vystup: {out}")


def bez_bloku_falesne(rows):
    """Falesne polohy: nalezeno pri uplnem odebrani, nebo nalezeno mimo toleranci od (b)."""
    return [r for r in rows if r["nalezen"] and (r["druh"] == "uplne" or not r["spravne"])]


def kresli_bez_bloku(data, rows, out, workers):
    """Obrazky: kazda falesna poloha (obrys z lokalizatoru) a ukazky odebrani (obrys = poloha (b), tecky po odebrani
    do 10 mm od ni: pri uplnem odebrani zadne)."""
    calib_path, poses = serie(data)
    zaklad, serials = kontext_kresleni(data, calib_path, load_meta(data / "captures" / poses[0][0]),
                                       [{"R": R, "t": t} for _, R, t in poses])
    fit = Fit(data / MODEL, calib_path)
    ukazky = [r for r in rows if r["varianta"] in ("bez_bloku_20mm", "ponechano_10pct", "delka_50pct", "jen_horni")
              and ((r["zdroj"] == "serie" and r["index_A"] == 1 and r["slozka"].endswith(("_0", "_60", "_-60")))
                   or (r["zdroj"] == "video" and r["index_A"] in (1, 501, 1001)))]
    jobs = []
    for r, druh in [(r, "falesna") for r in bez_bloku_falesne(rows)] + [(r, "ukazka") for r in ukazky]:
        folder = data / "captures" / r["slozka"]
        with np.load(folder / "results" / "tecky.npz") as z:
            a, b = z[f"A{r['index_A']}"], z[f"B{r['index_B']}"]
        d, par = VARIANTY[r["varianta"]]
        a, b, _, _ = odeber(fit.model, a, b, fit.Rc, fit.tc, np.array(r["ref_R"]), np.array(r["ref_t"]), d, par,
                            seminko(r["index_A"], r["varianta"]))
        R, t = (r["R"], r["t"]) if druh == "falesna" else (r["ref_R"], r["ref_t"])
        stav = (f"FALESNA POLOHA od (b) {r['od_ref'][0]:.1f} mm / {r['od_ref'][1]:.1f} st" if druh == "falesna"
                else "ukazka: obrys = poloha (b), " + (f"nalezeno {r['od_ref']}" if r["nalezen"] else "BLOK TU NENI"))
        q = r["kvalita"]
        idx = r["index_A"] if r["zdroj"] == "video" else 0          # serie: jasny snimek bez emitoru
        jobs.append(dict(zaklad,
                         img={w: folder / f"{s}_ir1_{idx if w == 'A' else (r['index_B'] if idx else 0):03d}.png"
                              for w, s in serials.items()},
                         xyz={"A": a, "B": b}, R=R, t=t,
                         text=[f"{r['varianta']}, {popis_kratky(r)}: {stav}",
                               f"ponechano bloku {r['ponechano_bloku']} z {r['bodu_bloku']}, bodu {q.get('bodu')}, "
                               f"do 5 mm {q.get('do5mm_pct')} % ({q.get('bodu5')}), rozpor {q.get('rozpor')}"],
                         out=out / f"{druh}_{r['varianta']}_{popis_kratky(r).replace(' ', '_').replace('/', '-')}.png"))
    kresli(jobs, out, workers)


def popis_kratky(r):
    return f"{r['zdroj']} {r['slozka'].split('_')[-1]} A{r['index_A']}"


# ---------- obrazky z ulozeneho vysledku ----------

def obrazky_rezim(args):
    """Obrazky z ulozeneho json vysledku rezimu serie, video nebo bez_bloku (bez noveho vypoctu lokalizatoru)."""
    if not args.vysledek:
        raise SystemExit("rezim obrazky potrebuje --vysledek <cesta k serie.json, video.json nebo bez_bloku.json>")
    res = json.loads(Path(args.vysledek).read_text(encoding="utf-8"))
    druh = res["parametry"].get("rezim", Path(args.vysledek).stem)
    out = vystup(args.data, "obrazky") / "obrazky"
    print(f"obrazky z {args.vysledek} (rezim {druh})", flush=True)
    if druh == "serie":
        kresli_serii(args.data, res["detekce"], res["parametry"]["pary"][0], out, args.workers)
    elif druh == "video":
        kresli_video(args.data, res["snimky"], video_vyber(res["snimky"]), out, args.workers)
    elif druh == "bez_bloku":
        kresli_bez_bloku(args.data, res["detekce"], out, args.workers)
    else:
        raise SystemExit(f"neznamy vysledek: {druh}")
    (out.parent / "zdroj.txt").write_text(f"{Path(args.vysledek).resolve()}\n", encoding="utf-8")
    print(f"vystup: {out.parent}")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rezim", choices=("povodi", "serie", "video", "bez_bloku", "obrazky"))
    p.add_argument("--data", type=Path, default=ROOT if (ROOT / "captures").exists() else Path("F:/beton_snimani"),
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
    p.add_argument("--vysledek", type=Path, default=None,
                   help="obrazky: cesta k ulozenemu serie.json, video.json nebo bez_bloku.json")
    p.add_argument("--workers", type=int, default=60, help="vychozi: %(default)s")
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    {"povodi": povodi, "serie": serie_rezim, "video": video_rezim, "bez_bloku": bez_bloku_rezim,
     "obrazky": obrazky_rezim}[a.rezim](a)
