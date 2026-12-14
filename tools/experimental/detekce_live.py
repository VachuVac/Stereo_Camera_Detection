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

Data se ctou z --data (koren s captures/ a test_object/), jen z mezipameti 3D tecek results/tecky.npz;
surova data se nemeni. Vystup: <data>/vystupy/detekce_live/<rezim>/.

Spusteni:
  python tools/experimental/detekce_live.py povodi --data F:/beton_snimani
  python tools/experimental/detekce_live.py povodi --data F:/beton_snimani --starty 5 --workers 16   (rychla zkouska)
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
    druh: str                   # "start" (fit z dane polohy); pozdeji "detekce" / "sledovani"
    kvalita: dict               # bodu, do5mm_pct, rms_mm

    @property
    def nalezen(self):
        return self.R is not None


class Lokalizator:
    """Poloha bloku jen z 3D tecek obou kamer. Mezi volanimi si pamatuje jen posledni polohu (self.posledni)."""

    def __init__(self, model_path, R_BA, t_BA):
        self.model = O.Model(model_path)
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


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rezim", choices=("povodi",))
    p.add_argument("--data", type=Path, default=O.F.ROOT if (O.F.ROOT / "captures").exists() else Path("F:/beton_snimani"),
                   help="koren s captures/, test_object/ a vystupy/, vychozi: %(default)s")
    p.add_argument("--starty", type=int, default=100, help="startu na polohu a uroven poruchy, vychozi: %(default)s")
    p.add_argument("--seed", type=int, default=0, help="seminko nahodnych startu, vychozi: %(default)s")
    p.add_argument("--workers", type=int, default=60, help="vychozi: %(default)s")
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    {"povodi": povodi}[a.rezim](a)
