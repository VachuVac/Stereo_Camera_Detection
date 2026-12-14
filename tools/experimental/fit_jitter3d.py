"""EXPERIMENTALNI: kolisani bodu mezi snimky stejne sceny, zobrazene na STL modelu.

Kazda tecka objektu z referencniho fitu (--ref, jeho poloha modelu a body objektu) se najde v dalsich
snimcich (--index, nejblizsi detekce do 1,5 px v levem IR). Pro kazdou tecku:
  - sigma vzdalenosti od kamery pres snimky [mm] (chyba hloubky je hlavne podel paprsku),
  - rozpeti max - min [mm], "skokan" = rozpeti nad --jump mm,
  - ekvivalentni sum disparity sigma * f * B / Z^2 [px].
Nic se nefituje znovu: obrazek ukazuje jen to, jak moc kamera meri stejne misto pokazde jinak.

Vystup: vystupy/<mereni>/jitter_<ref>.png a .html (model + tecky podle sigma), jitter_<ref>_grafy.png
(sigma vs. Z, rozpeti), cisla <mereni>/results/jitter_<ref>.json.

Spusteni:
  python tools/experimental/fit_jitter3d.py captures/20261202_142250_prazec_sikmo --index 5,6,7,8,9 --ref 005_w700
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit_stl import camera_params, frame_points, load_stl, track_dots, vystupy_dir  # noqa: E402
from capture_meta import frame_settings, load_meta  # noqa: E402
from fit_view3d import render, simplify  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--index", default="5,6,7,8,9", help="snimky stejne sceny, vychozi: %(default)s")
    p.add_argument("--ref", default="005_w700", help="referencni fit (pripona souboru fit_<ref>), vychozi: %(default)s")
    p.add_argument("--refine", type=int, default=0, help="zpresneni disparity jako ve fitu, vychozi: %(default)s")
    p.add_argument("--center", choices=("box5", "gauss"), default="gauss",
                   help="stred tecky jako ve fitu, vychozi: %(default)s")
    p.add_argument("--suffix", default="", help="pripona vystupu, napr. _gauss")
    p.add_argument("--serial", help="kamera ve slozce se 2 kamerami, vychozi: prvni (A)")
    p.add_argument("--zmin", type=float, default=400, help="nejblizsi bod v mm, vychozi: %(default)s")
    p.add_argument("--jump", type=float, default=5.0, help="skokan: rozpeti nad tolik mm, vychozi: %(default)s")
    p.add_argument("--vmax", type=float, default=3.0, help="horni mez barevne skaly sigma [mm], vychozi: %(default)s")
    p.add_argument("--model", type=Path, default=ROOT / "test_object" / "mesh_v2026_osy.stl")
    return p.parse_args()


def main():
    args = parse_args()
    res = args.folder / "results"
    vy = vystupy_dir(args.folder)
    serial, cam = camera_params(args.folder, args.serial)
    fx, base = cam[0][0, 0], cam[1]
    d = np.load(res / f"fit_{args.ref}_points.npz")
    used = (d["label"] == 4) & (np.abs(d["resid"]) < 900)
    px_ref, rot, t = d["px"][used], d["rot"], d["t"]

    indices = [int(v) for v in args.index.split(",")]
    frames = [frame_points(args.folder, serial, i, cam, args.refine, args.center, args.zmin) for i in indices]
    stack = track_dots(px_ref, frames)  # (snimky, tecky, 3)
    seen = np.isfinite(stack[:, :, 2]).sum(0)
    ok = seen >= max(3, (len(indices) + 1) // 2)
    rng = np.linalg.norm(stack, axis=2)  # vzdalenost od kamery
    sig = np.nanstd(rng, axis=0, ddof=1)
    span = np.nanmax(rng, axis=0) - np.nanmin(rng, axis=0)
    med = np.nanmedian(stack, axis=0)
    z = med[:, 2]
    sig_px = sig * fx * base / z ** 2
    jump = span > args.jump

    s, sp, zz, sj, jp = sig[ok], span[ok], z[ok], sig_px[ok], jump[ok]
    q = (med[ok] - t) @ rot
    report = {
        "source": {"folder": args.folder.name, "index": indices, "ref": args.ref, "center": args.center},
        "tecek": int(ok.sum()), "tecek_vyrazeno_malo_snimku": int((~ok).sum()),
        "sigma_mm_median": round(float(np.median(s)), 2), "sigma_mm_p90": round(float(np.percentile(s, 90)), 2),
        "sigma_px_median": round(float(np.median(sj)), 3), "sigma_px_p90": round(float(np.percentile(sj, 90)), 3),
        "skokanu": int(jp.sum()), "skokanu_pct": round(100 * float(jp.mean()), 1),
        "po_vzdalenosti": {},
    }
    for a in range(600, 1300, 100):
        m = (zz >= a) & (zz < a + 100)
        if m.any():
            report["po_vzdalenosti"][f"{a}-{a + 100} mm"] = {
                "tecek": int(m.sum()), "sigma_mm_median": round(float(np.median(s[m])), 2),
                "sigma_px_median": round(float(np.median(sj[m])), 3), "skokanu": int(jp[m].sum())}
    (res / f"jitter_{args.ref}{args.suffix}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    tri = load_stl(args.model)
    verts, faces = simplify(tri, 4.0)
    center = (verts.min(0) + verts.max(0)) / 2
    cam_m = -rot.T @ t
    cam_up = rot.T @ np.array([0.0, -1.0, 0.0])
    meta = load_meta(args.folder)
    exps = sorted({frame_settings(meta["frames"][i], serial)["exposure"] / 1000 for i in indices})
    title = (f"{args.folder.name}, snimky {args.index} ({', '.join(f'{e:g}' for e in exps)} ms): kolisani tecek mezi snimky, "
             f"{ok.sum()} tecek, sigma median {np.median(s):.2f} mm, skokanu (rozpeti > {args.jump:g} mm) {jp.sum()}")
    stem = vy / f"jitter_{args.ref}{args.suffix}"
    render(stem, title,
           "sede = STL model (poloha z referencniho fitu), tecka = misto na objektu, barva = jak moc se jeho zmerena "
           f"vzdalenost meni mezi snimky (sigma); velke = rozpeti nad {args.jump:g} mm",
           verts, faces, center, q, s, jp, cam_m, cam_up,
           {"cmap": "YlOrRd", "vmin": 0.0, "vmax": args.vmax, "lo": "0 mm (stálé)", "hi": f"{args.vmax:g} mm a víc",
            "label": "sigma vzdalenosti tecky mezi snimky [mm]"},
           "Šedé = STL model. Tečka = stejné místo na objektu ve všech snímcích. Barva = jak moc kamera měří "
           f"jeho vzdálenost pokaždé jinak (σ). Velká tečka = rozpětí nad {args.jump:g} mm („přeskakuje“).")

    fig, axs = plt.subplots(1, 2, figsize=(15, 5))
    axs[0].scatter(zz, s, s=14, c=np.where(jp, "red", "tab:blue"))
    zl = np.linspace(zz.min(), zz.max(), 50)
    for dd, ls in ((0.05, "--"), (0.1, ":")):
        axs[0].plot(zl, zl ** 2 / (fx * base) * dd, "k" + ls, lw=0.9, label=f"sum disparity {dd} px")
    axs[0].set_xlabel("vzdalenost tecky od kamery Z [mm]")
    axs[0].set_ylabel("sigma mezi snimky [mm]")
    axs[0].set_title("Kolisani tecky mezi snimky vs. vzdalenost (cervene = skokan)")
    axs[0].legend()
    axs[1].hist(np.clip(sp, 0, 15), bins=30, color="tab:blue")
    axs[1].axvline(args.jump, color="red", ls="--", label=f"skokan > {args.jump:g} mm")
    axs[1].set_xlabel("rozpeti max - min mezi snimky [mm] (oriznuto na 15)")
    axs[1].set_ylabel("tecek")
    axs[1].set_title("Rozpeti zmerene vzdalenosti tecky")
    axs[1].legend()
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(f"{stem}_grafy.png", dpi=110)
    plt.close(fig)

    print(title)
    print(json.dumps({k: v for k, v in report.items() if k != "source"}, ensure_ascii=False, indent=1))
    print(f"Ulozeno: {stem}.html, .png, _grafy.png; {res / f'jitter_{args.ref}{args.suffix}.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
