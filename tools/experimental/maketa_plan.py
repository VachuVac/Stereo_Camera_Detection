"""EXPERIMENTALNI: planek zmensene makety ramu se 2 kamerami proti sobe (docs/MAKETA.md).

Kresli pudorys (shora) a bokorys (z boku): testovaci objekt z STL, kamery A a B, zorna pole na vysce
horni plochy, ChArUco deska uprostred, mista der (odpovidajici W49), koty.
Rozmery = rám x meritko (vychozi 775/2600). Kamery jsou proti sobe "do kriz": A za levym celem posunuta
na jednu stranu, B za pravym celem na druhou (--y-ram), kazda vidi sve celo, jeden bok a horni plochu.
--y-ram 0 = kamery presne v ose objektu. Vodorovne polohy kamer na ramu nejsou zmerene (predpoklad).

Vystup: vystupy/maketa/plan_makety.png a .pdf (s --suffix i varianty)

Spusteni:
  python tools/experimental/maketa_plan.py
  python tools/experimental/maketa_plan.py --x-ram 1500 --y-ram 0 --suffix _v_ose
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.patches import Polygon, Rectangle  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit_stl import load_stl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
D457 = (124.0, 29.0)  # sirka x hloubka tela kamery, mm
VFOV, HFOV = 58.0, 87.0  # stupne, IR 1280 x 800
COLS = {"A": "#d62728", "B": "#1f77b4"}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scale", type=float, default=775 / 2600, help="meritko maketa / rám, vychozi 775/2600")
    p.add_argument("--h-ram", type=float, default=1460, help="vyska kamer nad prazcem na ramu, mm, vychozi: %(default)s")
    p.add_argument("--x-ram", type=float, default=1500,
                   help="kamera od stredu prazce podel jeho delky, rám, mm (PREDPOKLAD), vychozi: %(default)s")
    p.add_argument("--y-ram", type=float, default=670,
                   help="bocni posun kamery (A na jednu, B na druhou stranu), rám, mm, vychozi: %(default)s")
    p.add_argument("--aim", type=float, default=0.62,
                   help="kam miri osa: podil poloviny delky od stredu (0 = stred, 1 = celo), vychozi: %(default)s")
    p.add_argument("--suffix", default="", help="pripona vystupu")
    p.add_argument("--model", type=Path, default=ROOT / "test_object" / "test_object_model.stl")
    return p.parse_args()


def arrow_dim(ax, a, b, text, off, fs=9):
    """Vodorovna kota mezi body a, b (x), posunuta o off ve svislem smeru."""
    y = a[1] + off
    ax.annotate("", (a[0], y), (b[0], y), arrowprops=dict(arrowstyle="<->", lw=0.8, color="0.25"))
    for x, y0 in ((a[0], a[1]), (b[0], b[1])):
        ax.plot([x, x], [y0, y], color="0.6", lw=0.5)
    ax.text((a[0] + b[0]) / 2, y + 6 * np.sign(off), text, fontsize=fs, ha="center",
            va="bottom" if off > 0 else "top", bbox=dict(fc="white", ec="none", pad=0.5))


def camera(pos, aim):
    """Osa, smer napric (zakladna) a nahoru obrazu; sklon od svisle a azimut v pudorysu."""
    fwd = (aim - pos) / np.linalg.norm(aim - pos)
    side = np.cross(fwd, [0, 0, 1.0])
    side /= np.linalg.norm(side)
    up = np.cross(side, fwd)
    tilt = np.degrees(np.arccos(-fwd[2]))
    return fwd, side, up, tilt


def footprint(pos, fwd, side, up, z):
    """Rohy zorneho pole na rovine z (pyramida VFOV x HFOV)."""
    out = []
    for sv, sh in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        d = fwd + up * sv * np.tan(np.radians(VFOV / 2)) + side * sh * np.tan(np.radians(HFOV / 2))
        t = (z - pos[2]) / d[2] if d[2] < -1e-6 else 3000
        out.append(pos + d * t)
    return np.array(out)


def main():
    args = parse_args()
    s = args.scale
    tri = load_stl(args.model)
    v = tri.reshape(-1, 3)
    cx, cy = (v[:, 0].min() + v[:, 0].max()) / 2, (v[:, 1].min() + v[:, 1].max()) / 2
    tri = tri - [cx, cy, 0]
    L = v[:, 1].max() - v[:, 1].min()
    W = v[:, 0].max() - v[:, 0].min()
    T = v[:, 2].max()
    h, xc, yc = args.h_ram * s, args.x_ram * s, args.y_ram * s
    holes = [671 * s, 840 * s]
    aim_x = args.aim * L / 2
    cam_z = T + h
    cams = {}
    for name, sgn in (("A", -1), ("B", 1)):
        pos = np.array([sgn * xc, -sgn * yc, cam_z])
        aim = np.array([sgn * aim_x, 0, T])
        fwd, side, up, tilt = camera(pos, aim)
        cams[name] = dict(sgn=sgn, pos=pos, aim=aim, fwd=fwd, side=side, up=up, tilt=tilt,
                          az=np.degrees(np.arctan2(abs(fwd[1]), abs(fwd[0]))), fp=footprint(pos, fwd, side, up, T),
                          dist=np.linalg.norm(aim - pos))

    fig = plt.figure(figsize=(16.5, 11.7))  # A3 na sirku
    gs = fig.add_gridspec(2, 2, width_ratios=[3, 1.15], height_ratios=[1.15, 1], hspace=0.2, wspace=0.08)
    ax_top, ax_side = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    ax_txt = fig.add_subplot(gs[:, 1])
    ax_txt.axis("off")
    xlim = (-xc - 200, xc + 230)

    # ---------- pudorys: x = delka objektu, y = napric ----------
    ax = ax_top
    ax.add_collection(PolyCollection(tri[:, :, [1, 0]], fc="#bdbdbd", ec="none", zorder=2))
    ax.add_patch(Rectangle((-176, -128), 352, 256, fc="none", ec="k", lw=0.8, ls=":", zorder=3))
    ax.text(0, 128 + 6, "ChArUco 352 × 256 mm (při kalibraci, naplocho)", ha="center", va="bottom", fontsize=8)
    for x in holes:
        for sg in (-1, 1):
            ax.plot(sg * x, 0, "o", ms=9, mfc="none", mec="green", mew=2, zorder=4)
    ax.text(holes[1], -32, f"díry ±{holes[0]:.0f} a ±{holes[1]:.0f}", color="green", fontsize=8, ha="center")
    for name, c in cams.items():
        p, f2 = c["pos"][:2], c["fwd"][:2] / np.linalg.norm(c["fwd"][:2])
        n2 = np.array([-f2[1], f2[0]])
        body = [p + n2 * D457[0] / 2, p - n2 * D457[0] / 2, p - n2 * D457[0] / 2 - f2 * D457[1],
                p + n2 * D457[0] / 2 - f2 * D457[1]]
        ax.add_patch(Polygon(body, closed=True, fc=COLS[name], ec="k", lw=0.8, zorder=6))
        ax.annotate("", c["aim"][:2], p, arrowprops=dict(arrowstyle="-|>", lw=1.4, color=COLS[name]), zorder=5)
        ax.add_patch(Polygon(c["fp"][:, :2], closed=True, fc=COLS[name], alpha=0.07, ec=COLS[name], ls="--", lw=0.7,
                             zorder=1))
        ax.text(p[0], p[1] + np.sign(p[1] or 1) * 85, f"kamera {name}", color=COLS[name], ha="center", va="center",
                fontsize=12, fontweight="bold", zorder=7)
        if yc:
            ax.annotate("", (p[0], 0), (p[0], p[1]), arrowprops=dict(arrowstyle="<->", lw=0.7, color="0.3"))
            ax.text(p[0] + 8 * -c["sgn"], p[1] / 2, f"{abs(p[1]):.0f}", fontsize=8, ha="left" if c["sgn"] < 0 else "right",
                    va="center", bbox=dict(fc="white", ec="none", pad=0.3))
    arrow_dim(ax, (-xc, 0), (xc, 0), f"kamery od sebe podél délky {2 * xc:.0f} mm (±{xc:.0f})", -330)
    arrow_dim(ax, (-L / 2, -W / 2), (L / 2, -W / 2), f"{L:.0f} mm", -95)
    ax.annotate("", (-L / 2 + 40, -W / 2), (-L / 2 + 40, W / 2), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(-L / 2 + 47, W / 2 - 15, f"{W:.0f}", ha="left", va="center", fontsize=8)
    ax.axhline(0, color="0.7", lw=0.5, ls="-.", zorder=0)
    ax.set_aspect("equal")
    ax.set_xlim(*xlim)
    ax.set_ylim(-420, 420)
    ax.set_title("PŮDORYS (shora); čárkovaně = zorné pole na výšce horní plochy, šipka = osa kamery",
                 fontsize=12, loc="left")
    ax.set_xlabel("mm")
    ax.grid(alpha=0.2)

    # ---------- bokorys: x = delka, z = vyska (pohled kolmo na delku) ----------
    ax = ax_side
    ax.axhline(0, color="0.3", lw=1.2)
    ax.add_patch(Rectangle((-xc - 120, -25), 2 * xc + 240, 25, fc="0.88", ec="none", zorder=0))
    ax.text(0, -14, "stůl / podložka", ha="center", fontsize=8, color="0.35")
    ax.add_patch(Rectangle((-L / 2, 0), L, T, fc="#bdbdbd", ec="k", lw=1.0, zorder=3))
    ax.text(0, T / 2, "testovací objekt (leží na velké ploše)", ha="center", va="center", fontsize=9, zorder=4)
    for x in holes:
        for sg in (-1, 1):
            ax.plot([sg * x] * 2, [T - 35, T], color="green", lw=2.5, zorder=4)
    ax.plot([-xc - 60, -xc - 60, xc + 60, xc + 60], [0, cam_z + 45, cam_z + 45, 0], color="0.55", lw=3, zorder=1)
    ax.text(0, cam_z + 52, "tuhý profil / rám (jen schéma)", ha="center", fontsize=8, color="0.4")
    for name, c in cams.items():
        p = c["pos"][[0, 2]]
        ax.plot(*p, "s", ms=11, mfc=COLS[name], mec="k", zorder=6)
        ax.plot(*np.c_[p, c["aim"][[0, 2]]], color=COLS[name], lw=1.3, zorder=2)
        for q in c["fp"]:
            ax.plot(*np.c_[p, q[[0, 2]]], color=COLS[name], lw=0.6, ls="--", alpha=0.6, zorder=2)
        ax.text(p[0], cam_z + 75, f"kamera {name}", color=COLS[name], ha="center", fontsize=12, fontweight="bold")
        ax.text(p[0] - c["sgn"] * 100, p[1] - 40, f"sklon {c['tilt']:.0f}°\nod svislé", color=COLS[name], fontsize=9,
                ha="center", bbox=dict(fc="white", ec="none", pad=0.5))
    ax.annotate("", (xc + 95, T), (xc + 95, cam_z), arrowprops=dict(arrowstyle="<->", lw=0.8, color="0.25"))
    ax.text(xc + 105, (T + cam_z) / 2, f"{h:.0f} mm\nnad horní\nplochou", fontsize=9, va="center")
    ax.annotate("", (xc + 95, 0), (xc + 95, T), arrowprops=dict(arrowstyle="<->", lw=0.8, color="0.25"))
    ax.text(xc + 105, T / 2, f"{T:.0f}", fontsize=8, va="center")
    ax.set_aspect("equal")
    ax.set_xlim(*xlim)
    ax.set_ylim(-60, cam_z + 120)
    ax.set_title("BOKORYS (z boku, kolmo na délku objektu)", fontsize=12, loc="left")
    ax.set_xlabel("mm")
    ax.grid(alpha=0.2)

    # ---------- tabulka a poznamky ----------
    a = cams["A"]
    rows = [
        ("", "rám (W49)", "maketa"),
        ("délka objektu", "2600", f"{L:.0f}"),
        ("výška kamer nad objektem", f"{args.h_ram:.0f}", f"{h:.0f}"),
        ("kamera od středu podél délky", f"{args.x_ram:.0f} *", f"{xc:.0f}"),
        ("boční posun kamery", f"{args.y_ram:.0f} *", f"{yc:.0f}"),
        ("díry od středu", "671 / 840", f"{holes[0]:.0f} / {holes[1]:.0f}"),
        ("sklon kamery od svislé", f"{a['tilt']:.0f}°", f"{a['tilt']:.0f}°"),
        ("natočení k ose objektu (shora)", f"{a['az']:.0f}°", f"{a['az']:.0f}°"),
        ("vzdálenost ke středu záběru", f"{a['dist'] / s:.0f}", f"{a['dist']:.0f}"),
    ]
    y = 0.97
    ax_txt.text(0, y, f"Plánek makety, měřítko {s:.2f}", fontsize=14, fontweight="bold", transform=ax_txt.transAxes)
    y -= 0.05
    for i, r in enumerate(rows):
        for x, t in zip((0.0, 0.66, 0.87), r):
            ax_txt.text(x, y, t, fontsize=10, transform=ax_txt.transAxes, fontweight="bold" if i == 0 else None)
        y -= 0.031
    ax_txt.text(0, y, "mm; * předpoklad, odměřit na rámu", fontsize=8, color="0.3", transform=ax_txt.transAxes)
    if yc:
        notes = ["Kamery proti sobě „do kříže“: A za levým",
                 "čelem posunutá k jednomu boku, B za pravým",
                 "čelem k druhému boku. Každá vidí roh:",
                 "své čelo, jeden bok a horní plochu.",
                 "Obě dohromady pokryjí obě čela, oba boky",
                 "a horní plochu; nemíří si přímo do objektivu."]
    else:
        notes = ["Kamery v ose objektu, každá za svým čelem.",
                 "Vidí čelo a horní plochu, boky jen šikmo."]
    notes += ["",
              "Všechny vzdálenosti = rám × 0,30, úhly stejné.",
              "D457 základnou (delší stranou) vodorovně.",
              "Uprostřed se pohledy překrývají: tam leží",
              "ChArUco při kalibraci. Kamery na tuhém",
              "profilu, po kalibraci se jich nedotýkat.",
              "",
              "Kamery ~3× blíž než na lince: maketa ověřuje",
              "postup, čísla přesnosti se přepočtou.",
              "Zpracování pro maketu: --zmin 250.",
              "Podrobně: docs/MAKETA.md"]
    y -= 0.05
    for t in notes:
        ax_txt.text(0, y, t, fontsize=10, transform=ax_txt.transAxes)
        y -= 0.028

    out = ROOT / "vystupy" / "maketa"
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"plan_makety{args.suffix}"
    fig.savefig(f"{stem}.png", dpi=110, bbox_inches="tight")
    fig.savefig(f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)
    for name, c in cams.items():
        print(f"kamera {name}: poloha x {c['pos'][0]:.0f}, y {c['pos'][1]:.0f}, {h:.0f} mm nad objektem; "
              f"sklon {c['tilt']:.0f} st, natoceni {c['az']:.0f} st k ose, vzdalenost {c['dist']:.0f} mm")
    print(f"Ulozeno: {stem}.png, .pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
