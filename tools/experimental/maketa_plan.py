"""EXPERIMENTALNI: planek zmensene makety ramu se 2 kamerami proti sobe (docs/MAKETA.md).

Kreslí pudorys (shora) a bokorys (z boku, podel delky objektu): testovaci objekt z STL, kamery A a B
nad cely objektu, zorne pole, ChArUco deska uprostred, mista der (odpovidajici W49), koty.
Rozmery = linka x meritko (vychozi 775/2600). Vodorovna poloha kamer na ramu neni zmerena:
--x-ram je predpoklad, uprav podle modelu ramu.

Vystup: vystupy/maketa/plan_makety.png a .pdf

Spusteni:
  python tools/experimental/maketa_plan.py
  python tools/experimental/maketa_plan.py --x-ram 1500 --h-ram 1460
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


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scale", type=float, default=775 / 2600, help="meritko maketa / linka, vychozi 775/2600")
    p.add_argument("--h-ram", type=float, default=1460, help="vyska kamer nad prazcem na ramu, mm, vychozi: %(default)s")
    p.add_argument("--x-ram", type=float, default=1500,
                   help="vodorovna vzdalenost kamery od stredu prazce na ramu, mm (PREDPOKLAD), vychozi: %(default)s")
    p.add_argument("--aim", type=float, default=0.62,
                   help="kam miri osa kamery: podil poloviny delky objektu od stredu (0 = stred, 1 = celo), "
                        "vychozi: %(default)s = mezi dirami")
    p.add_argument("--model", type=Path, default=ROOT / "test_object" / "test_object_model.stl")
    return p.parse_args()


def dim(ax, a, b, text, off, horizontal=True, fs=9):
    """Kota mezi body a a b, posunuta o off kolmo."""
    a, b = np.array(a, float), np.array(b, float)
    n = np.array([0, off]) if horizontal else np.array([off, 0])
    pa, pb = a + n, b + n
    ax.annotate("", pa, pb, arrowprops=dict(arrowstyle="<->", lw=0.8, color="0.25"))
    for p0, p1 in ((a, pa), (b, pb)):
        ax.plot(*np.c_[p0, p1 + np.sign(off) * 0.15 * np.abs(n) / max(np.abs(off), 1) * 20], color="0.6", lw=0.5)
    mid = (pa + pb) / 2
    ax.text(*(mid + (np.array([0, 8]) if horizontal else np.array([8, 0])) * np.sign(off or 1)), text, fontsize=fs,
            ha="center" if horizontal else "left", va="bottom" if horizontal else "center", color="0.15",
            rotation=0 if horizontal else 90 if False else 0, bbox=dict(fc="white", ec="none", pad=0.5))


def camera_body(ax, pos, tilt_deg, color):
    """Telo kamery v bokorysu: obdelnik D457 natoceny o tilt (0 = dolu)."""
    w, d = D457[0] * 0.25, D457[1]  # v bokorysu je videt hloubka a kousek sirky (kamera natocena kolmo)
    a = np.radians(tilt_deg)
    u = np.array([np.sin(a), -np.cos(a)])  # smer pohledu
    v = np.array([u[1], -u[0]])
    pts = [pos + v * w / 2, pos - v * w / 2, pos - v * w / 2 - u * d, pos + v * w / 2 - u * d]
    ax.add_patch(Polygon(pts, closed=True, fc=color, ec="k", lw=0.8, zorder=5))
    return u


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
    h = args.h_ram * s  # vyska kamer nad horni plochou objektu
    xc = args.x_ram * s  # vodorovne od stredu objektu
    holes = [671 * s, 840 * s]
    aim_x = args.aim * L / 2
    tilt = np.degrees(np.arctan2(xc - aim_x, h))  # od svisle, k objektu
    cam_z = T + h

    fig = plt.figure(figsize=(16.5, 11.7))  # A3 na sirku
    gs = fig.add_gridspec(2, 2, width_ratios=[3, 1.15], height_ratios=[1, 1.15], hspace=0.22, wspace=0.08)
    ax_top = fig.add_subplot(gs[0, 0])
    ax_side = fig.add_subplot(gs[1, 0])
    ax_txt = fig.add_subplot(gs[:, 1])
    ax_txt.axis("off")
    cols = {"A": "#d62728", "B": "#1f77b4"}

    # ---------- bokorys: osa x = delka objektu (model y), osa z = vyska ----------
    ax = ax_side
    ax.axhline(0, color="0.3", lw=1.2)
    ax.add_patch(Rectangle((-xc - 120, -25), 2 * xc + 240, 25, fc="0.88", ec="none", zorder=0))
    ax.text(0, -14, "stůl / podložka", ha="center", fontsize=8, color="0.35")
    ax.add_patch(Rectangle((-L / 2, 0), L, T, fc="#bdbdbd", ec="k", lw=1.0, zorder=3))
    ax.text(0, T / 2, "testovací objekt (leží na velké ploše)", ha="center", va="center", fontsize=9, zorder=4)
    ax.add_patch(Rectangle((-176, T + 1), 352, 4, fc="w", ec="k", lw=0.6, hatch="////", zorder=4))
    ax.text(0, T + 12, "ChArUco 352 mm (při kalibraci místo objektu)", ha="center", fontsize=8, zorder=4)
    for x in holes:
        for sgn in (-1, 1):
            ax.plot([sgn * x] * 2, [T - 35, T], color="green", lw=2.5, zorder=4)
    ax.text(-holes[1], T - 45, "díry", color="green", fontsize=8, ha="center", va="top", zorder=4)
    # profil ramu (tuhy profil, na nem kamery)
    ax.plot([-xc - 60, -xc - 60, xc + 60, xc + 60], [0, cam_z + 45, cam_z + 45, 0], color="0.55", lw=3, zorder=1)
    ax.text(0, cam_z + 52, "tuhý profil / rám", ha="center", fontsize=8, color="0.4")
    for name, sgn in (("A", -1), ("B", 1)):
        pos = np.array([sgn * xc, cam_z])
        u = camera_body(ax, pos, -sgn * tilt, cols[name])
        # zorne pole (VFOV v rovine vykresu)
        for da in (-VFOV / 2, VFOV / 2):
            a = np.radians(-sgn * tilt + da)
            d = np.array([np.sin(a), -np.cos(a)])
            t_ = (0 - pos[1]) / d[1]
            ax.plot(*np.c_[pos, pos + d * t_], color=cols[name], lw=0.8, ls="--", alpha=0.8, zorder=2)
        t_ = (T - pos[1]) / u[1]
        ax.plot(*np.c_[pos, pos + u * t_], color=cols[name], lw=1.3, zorder=2)
        ax.text(pos[0], cam_z + 62, f"kamera {name}", color=cols[name], ha="center", fontsize=11,
                fontweight="bold")
        ax.text(pos[0] - sgn * 95, pos[1] - 45, f"sklon {tilt:.0f}°\nod svislé", color=cols[name], fontsize=9,
                ha="center", bbox=dict(fc="white", ec="none", pad=0.5))
    dim(ax, (-L / 2, 0), (L / 2, 0), f"{L:.0f} mm", -55)
    dim(ax, (-xc, cam_z), (xc, cam_z), f"kamery od sebe {2 * xc:.0f} mm  (±{xc:.0f} od středu)", 135)
    ax.annotate("", (xc + 95, T), (xc + 95, cam_z), arrowprops=dict(arrowstyle="<->", lw=0.8, color="0.25"))
    ax.text(xc + 105, (T + cam_z) / 2, f"{h:.0f} mm\nnad horní\nplochou", fontsize=9, va="center")
    ax.annotate("", (xc + 95, 0), (xc + 95, T), arrowprops=dict(arrowstyle="<->", lw=0.8, color="0.25"))
    ax.text(xc + 105, T / 2, f"{T:.0f}", fontsize=8, va="center")
    ax.set_aspect("equal")
    ax.set_xlim(-xc - 200, xc + 230)
    ax.set_ylim(-110, cam_z + 190)
    ax.set_title("BOKORYS (pohled z boku, kolmo na délku objektu)", fontsize=12, loc="left")
    ax.set_xlabel("mm")
    ax.grid(alpha=0.2)

    # ---------- pudorys: osa x = delka (model y), osa y = sirka (model x) ----------
    ax = ax_top
    outline = tri[:, :, [1, 0]]
    ax.add_collection(PolyCollection(outline, fc="#bdbdbd", ec="none", zorder=2))
    ax.add_patch(Rectangle((-176, -128), 352, 256, fc="none", ec="k", lw=0.8, ls=":", zorder=3))
    ax.text(0, -128 - 8, "ChArUco 352 × 256 mm (při kalibraci, naplocho)", ha="center", va="top", fontsize=8)
    for x in holes:
        for sgn in (-1, 1):
            ax.plot(sgn * x, 0, "o", ms=9, mfc="none", mec="green", mew=2, zorder=4)
    ax.text(holes[0], 22, f"díry ±{holes[0]:.0f}", color="green", fontsize=8, ha="center")
    ax.text(holes[1], -30, f"±{holes[1]:.0f}", color="green", fontsize=8, ha="center")
    for name, sgn in (("A", -1), ("B", 1)):
        x0 = sgn * xc
        ax.add_patch(Rectangle((x0 - D457[1] / 2, -D457[0] / 2), D457[1], D457[0], fc=cols[name], ec="k", lw=0.8,
                               zorder=5))
        ax.annotate("", (x0 - sgn * 140, 0), (x0, 0),
                    arrowprops=dict(arrowstyle="-|>", lw=1.5, color=cols[name]), zorder=5)
        ax.text(x0, D457[0] / 2 + 12, f"kamera {name}", color=cols[name], ha="center", fontsize=11, fontweight="bold")
        ax.text(x0, -D457[0] / 2 - 12, "základna (124 mm)\nnapříč objektem", color="0.3", ha="center", va="top",
                fontsize=7)
        # stopa zorneho pole na rovine horni plochy: rohy pyramidy (VFOV podel delky, HFOV napric)
        ang = np.radians(-sgn * tilt)
        fwd = np.array([np.sin(ang), 0, -np.cos(ang)])  # osa kamery (x delka, y napric, z nahoru)
        upv = np.array([np.cos(ang), 0, np.sin(ang)])
        side = np.array([0, 1.0, 0])
        cpos = np.array([x0, 0, h])
        corners = []
        for sv, sh in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            dvec = fwd + upv * sv * np.tan(np.radians(VFOV / 2)) + side * sh * np.tan(np.radians(HFOV / 2))
            corners.append((cpos + dvec * (-cpos[2] / dvec[2]))[:2])
        ax.add_patch(Polygon(corners, closed=True, fc=cols[name], alpha=0.07, ec=cols[name], ls="--", lw=0.7,
                             zorder=1))
    dim(ax, (-L / 2, -W / 2), (L / 2, -W / 2), f"{L:.0f} mm", -175)
    ax.annotate("", (-L / 2 + 40, -W / 2), (-L / 2 + 40, W / 2), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(-L / 2 + 47, W / 2 - 15, f"{W:.0f}", ha="left", va="center", fontsize=8)
    ax.set_aspect("equal")
    ax.set_xlim(-xc - 200, xc + 230)
    ax.set_ylim(-420, 420)
    ax.set_title("PŮDORYS (shora); čárkovaně = zorné pole kamery na výšce horní plochy", fontsize=12, loc="left")
    ax.set_xlabel("mm")
    ax.grid(alpha=0.2)

    # ---------- tabulka a poznamky ----------
    rows = [
        ("", "rám (W49)", "maketa"),
        ("délka objektu", "2600", f"{L:.0f}"),
        ("výška kamer nad objektem", f"{args.h_ram:.0f}", f"{h:.0f}"),
        ("kamera od středu (vodor.)", f"{args.x_ram:.0f} *", f"{xc:.0f}"),
        ("díry od středu", "671 / 840", f"{holes[0]:.0f} / {holes[1]:.0f}"),
        ("sklon kamer od svislé", f"{tilt:.0f}°", f"{tilt:.0f}°"),
        ("vzdálenost ke středu záběru", f"{np.hypot(args.h_ram, args.x_ram - aim_x / s):.0f}",
         f"{np.hypot(h, xc - aim_x):.0f}"),
    ]
    y = 0.97
    ax_txt.text(0, y, f"Plánek makety, měřítko {s:.2f}", fontsize=14, fontweight="bold", transform=ax_txt.transAxes)
    y -= 0.05
    for i, r in enumerate(rows):
        for j, (x, t) in enumerate(zip((0.0, 0.58, 0.82), r)):
            ax_txt.text(x, y, t, fontsize=10, transform=ax_txt.transAxes, fontweight="bold" if i == 0 else None)
        y -= 0.033
    ax_txt.text(0, y, "mm; * předpoklad, odměřit v modelu rámu", fontsize=8, color="0.3", transform=ax_txt.transAxes)
    notes = [
        "Všechny vzdálenosti = rám × 0,30, úhly stejné.",
        "Kamery proti sobě, každá za svým čelem,",
        "skloněné k objektu; osa míří mezi díry.",
        "Každá vidí své čelo, horní plochu a boky",
        "u svého konce; uprostřed se pohledy",
        "překrývají (tam leží ChArUco při kalibraci).",
        "",
        "D457 základnou (delší stranou) napříč",
        "objektem, kamery na tuhém profilu.",
        "Po kalibraci se kamer nedotýkat.",
        "",
        "Zpracování pro maketu: --zmin 250",
        "(nejbližší body ~0,3 m).",
        "",
        "Kamery jsou ~3× blíž než na lince:",
        "maketa ověřuje postup (viditelnost,",
        "rušení projektorů, spojení 2 kamer, fit,",
        "střed díry), čísla přesnosti se na linku",
        "přepočtou.",
        "",
        "Podrobně: docs/MAKETA.md",
    ]
    y -= 0.06
    for t in notes:
        ax_txt.text(0, y, t, fontsize=10, transform=ax_txt.transAxes)
        y -= 0.028

    out = ROOT / "vystupy" / "maketa"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "plan_makety.png", dpi=110, bbox_inches="tight")
    fig.savefig(out / "plan_makety.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"sklon kamer {tilt:.1f} st od svisle, kamery +-{xc:.0f} mm, vyska {h:.0f} mm nad objektem")
    print(f"Ulozeno: {out / 'plan_makety.png'}, .pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
