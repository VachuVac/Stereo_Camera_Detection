"""Tiskovy soubor ChArUco desky pro kalibraci kamer vuci sobe.

Deska podle common.CHARUCO (vychozi 11 x 8 poli po 32 mm, znacky 24 mm, DICT_5X5_100 = 352 x 256 mm, A3).
Vystup: PDF a PNG v presnem meritku a JSON s parametry desky. Tisknout na 100 % (bez "prizpusobit strance"),
pak zmerit kontrolni usecku 100 mm a sirku desky; skutecny rozmer pole zapsat do JSON (square_mm_measured).
Desku nalepit na tuhou rovnou desku (sklo, hlinikova deska, dibond), ne na karton.

Spusteni:
  python tools/make_charuco.py                 A3, 11 x 8 poli po 32 mm
  python tools/make_charuco.py --paper A4      A4, 9 x 6 poli po 29 mm (common.CHARUCO_A4)
  python tools/make_charuco.py --paper A2 --square-mm 45 --marker-mm 34
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from common import BOARDS, CHARUCO, ROOT, charuco_board  # noqa: E402

PAPERS = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420)}  # na sirku, mm
PX_PER_MM = 12  # ~305 dpi


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--paper", choices=PAPERS, default="A3", help="vychozi: %(default)s")
    p.add_argument("--squares", help="napr. 11x8, vychozi podle --paper")
    p.add_argument("--square-mm", type=float, help="vychozi podle --paper")
    p.add_argument("--marker-mm", type=float, help="vychozi podle --paper")
    p.add_argument("--dictionary", default=CHARUCO["dictionary"], help="vychozi: %(default)s")
    p.add_argument("--out", type=Path, default=ROOT / "vystupy" / "kalibrace")
    args = p.parse_args()
    board = BOARDS.get(args.paper, CHARUCO)
    args.squares = args.squares or "{}x{}".format(*board["squares"])
    args.square_mm = args.square_mm or board["square_mm"]
    args.marker_mm = args.marker_mm or board["marker_mm"]
    return args


def main():
    args = parse_args()
    spec = {"squares": [int(v) for v in args.squares.split("x")], "square_mm": args.square_mm,
            "marker_mm": args.marker_mm, "dictionary": args.dictionary}
    pw, ph = PAPERS[args.paper]
    bw, bh = spec["squares"][0] * spec["square_mm"], spec["squares"][1] * spec["square_mm"]
    margin = 10
    if bw > pw - 2 * margin or bh > ph - 2 * margin - 12:
        print(f"Deska {bw:.0f} x {bh:.0f} mm se nevejde na {args.paper} ({pw} x {ph} mm).", file=sys.stderr)
        return 1
    image = charuco_board(spec).generateImage((round(bw * PX_PER_MM), round(bh * PX_PER_MM)), marginSize=0)

    fig = plt.figure(figsize=(pw / 25.4, ph / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, pw)
    ax.set_ylim(ph, 0)
    ax.axis("off")
    x0, y0 = (pw - bw) / 2, margin
    ax.imshow(image, cmap="gray", vmin=0, vmax=255, extent=(x0, x0 + bw, y0 + bh, y0), interpolation="nearest")
    yl = y0 + bh + 6
    ax.plot([x0, x0 + 100], [yl, yl], "k-", lw=0.8)
    for x in (x0, x0 + 100):
        ax.plot([x, x], [yl - 2, yl + 2], "k-", lw=0.8)
    text = (f"kontrola 100 mm | ChArUco {spec['squares'][0]}x{spec['squares'][1]}, pole {spec['square_mm']:g} mm, "
            f"znacka {spec['marker_mm']:g} mm, {spec['dictionary']}, deska {bw:g} x {bh:g} mm | tisk 100 %")
    ax.text(x0 + 105, yl + 1.2, text, fontsize=7, va="center")
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / f"charuco_{spec['squares'][0]}x{spec['squares'][1]}_{spec['square_mm']:g}mm_{args.paper}"
    fig.savefig(f"{stem}.pdf")
    fig.savefig(f"{stem}.png", dpi=PX_PER_MM * 25.4)
    plt.close(fig)
    (Path(f"{stem}.json")).write_text(json.dumps({**spec, "paper": args.paper, "square_mm_measured": None},
                                                 indent=2), encoding="utf-8")
    print(f"Ulozeno: {stem}.pdf, .png, .json (deska {bw:g} x {bh:g} mm na {args.paper})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
