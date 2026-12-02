"""EXPERIMENTALNI: rozbor odchylek fitu STL modelu (vystup fit_stl.py) s grafy.

Nacte results/fit_<i>_points.npz a fit_<i>.json, kazdy bod objektu priradi k nejblizsi plose modelu
(velka plocha z = 0 / z = max, bok = obrysova stena, celo y = 0 / y = max) a spocita:
  - odchylku od modelu ve smeru normaly (+ = bod pred plochou, smerem ven z objektu),
  - vzdalenost od nejblizsi ostre hrany modelu,
  - uhel mezi paprskem kamery a normalou plochy (0 = plocha kolmo ke kamere).
Vystup: obrazky do vystupy/<mereni>/detail/, cisla do <mereni>/results/:
  resid_<i>_snimek.png   levy IR, body obarvene odchylkou, hrany modelu, vyrazene body sede
  resid_<i>_plochy.png   odchylky rozlozene na plochy modelu (pohled na kazdou plochu zvlast)
  resid_<i>_grafy.png    histogramy po plochach, odchylka vs. vzdalenost od hrany, vs. uhel pohledu
                         a vs. vzdalenost od kamery (s ocekavanym sumem 0,1 a 0,2 px disparity)
  resid_<i>.json         cisla po plochach a po pasmech od hrany

Spusteni:
  python tools/experimental/fit_residuals.py captures/20261202_142250_prazec_sikmo --index 0
  python tools/experimental/fit_residuals.py captures/20261202_142250_prazec_sikmo --index 0 --crop 450,180,1000,640
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit_stl import load_stl, sample_surface, sharp_edges, vystupy_dir  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LIMIT = 5.0  # mm, stejne jako inlier ve fit_stl.py
FACES = ("velka plocha", "bok", "celo")
FACE_COLORS = ("tab:blue", "tab:orange", "tab:green")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--index", default="0", help="index paru nebo vicesnimkoveho fitu, napr. 0 nebo 000-001-002")
    p.add_argument("--model", type=Path, default=ROOT / "test_object" / "test_object_model.stl")
    p.add_argument("--suffix", default="", help="pripona souboru varianty (jako u fit_stl.py)")
    p.add_argument("--crop", default="", help="x0,y0,x1,y1 vyrez snimku, vychozi: bbox z fitu + okraj")
    return p.parse_args()


def seg_dist(p, a, b):
    """Vzdalenost bodu p (N,3) k usečkam a-b (M,3); vrati minimum pro kazdy bod."""
    ab = b - a
    t = np.clip(((p[:, None] - a[None]) * ab[None]).sum(-1) / (ab ** 2).sum(-1)[None], 0, 1)
    d = np.linalg.norm(p[:, None] - (a[None] + t[..., None] * ab[None]), axis=2)
    return d.min(1)


def classify(q, n, lo, hi):
    """Trida plochy modelu podle normaly a polohy: 0 velka plocha (z), 1 bok (obrys), 2 celo (y)."""
    cls = np.ones(len(q), int)
    cls[np.abs(n[:, 2]) > 0.9] = 0
    ends = (np.abs(n[:, 1]) > 0.9) & ((q[:, 1] < lo[1] + 3) | (q[:, 1] > hi[1] - 3))
    cls[ends] = 2
    return cls


def main():
    args = parse_args()
    res = args.folder / "results"
    tag = (args.index if "-" in args.index else f"{int(args.index):03d}")
    first_idx = int(tag.split("-")[0])
    tag += args.suffix
    stem = f"fit_{tag}"
    d = np.load(res / f"{stem}_points.npz")
    xyz, px, label, resid = d["xyz"], d["px"], d["label"], d["resid"]
    rot, t = d["rot"], d["t"]
    meta = json.loads((args.folder / "meta.json").read_text(encoding="utf-8"))
    serial, cam = next(iter(meta["cameras"].items()))
    k = cam["intrinsics"]["ir1"]
    kmat = np.array([[k["fx"], 0, k["ppx"]], [0, k["fy"], k["ppy"]], [0, 0, 1]])

    tri = load_stl(args.model)
    lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    model, normals = sample_surface(tri, 60000, seed=3)
    edges = sharp_edges(tri)

    used = label == 4
    p_cam = xyz[used]
    q = (p_cam - t) @ rot  # body v souradnicich modelu
    j = np.concatenate([((q[s:s + 200, None] - model[None]) ** 2).sum(-1).argmin(1)
                        for s in range(0, len(q), 200)])
    n = normals[j]
    r = resid[used]
    # normaly STL ven z objektu, kdyz je objem kladny (orientace trojuhelniku); jinak otocit
    vol = (tri[:, 0] * np.cross(tri[:, 1], tri[:, 2])).sum() / 6
    if vol < 0:
        normals = -normals
        n = -n
    r_out = ((q - model[j]) * n).sum(1)  # + = pred plochou (ven), - = za plochou (uvnitr)
    r_out[np.abs(r) >= 1e3 - 1] = np.nan  # paroval s odvracenou plochou
    cls = classify(model[j], n, lo, hi)
    e_dist = seg_dist(q, edges[:, 0], edges[:, 1])
    ray = p_cam / np.linalg.norm(p_cam, axis=1, keepdims=True)
    incid = np.degrees(np.arccos(np.clip(-(ray * (n @ rot.T)).sum(1), -1, 1)))
    inl = np.abs(r_out) < LIMIT

    # --- cisla ---
    def stats(m):
        rr = r_out[m]
        ok = np.abs(rr) < LIMIT
        return {"bodu": int(m.sum()), "do_5mm_pct": round(100 * float(ok.mean()), 1) if m.any() else None,
                "rms_do_5mm": round(float(np.sqrt(np.nanmean(rr[ok] ** 2))), 2) if ok.any() else None,
                "median_mm": round(float(np.nanmedian(rr)), 2) if m.any() else None,
                "pred_plochou_nad_5mm": int((rr >= LIMIT).sum()), "za_plochou_nad_5mm": int((rr <= -LIMIT).sum()),
                "odvracena_plocha": int(np.isnan(rr).sum())}
    report = {"source": {"folder": args.folder.name, "index": args.index},
              "v_oblasti_u_podlahy": int((label == 2).sum()), "izolovane": int((label == 3).sum()),
              "vyrazene_znovu_segmentaci": int((label == 5).sum()),
              "bodu_ve_fitu": int(used.sum()), "vsechny": stats(np.ones(len(q), bool)),
              "plochy": {FACES[c]: stats(cls == c) for c in range(3)},
              "od_hrany": {}, "uhel_pohledu": {}}
    for a, b in ((0, 10), (10, 20), (20, 40), (40, 1e9)):
        report["od_hrany"][f"{a}-{b if b < 1e9 else 'vic'} mm"] = stats((e_dist >= a) & (e_dist < b))
    report["vzdalenost_z"] = {}
    for a in range(600, 1300, 100):
        report["vzdalenost_z"][f"{a}-{a + 100} mm"] = stats((p_cam[:, 2] >= a) & (p_cam[:, 2] < a + 100))
    for a, b in ((0, 30), (30, 50), (50, 65), (65, 75), (75, 90)):
        report["uhel_pohledu"][f"{a}-{b} st"] = stats((incid >= a) & (incid < b))
    (res / f"resid_{tag}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                                       encoding="utf-8")

    # --- 1. snimek ---
    img = cv2.imread(str(args.folder / f"{serial}_ir1_{first_idx:03d}.png"), cv2.IMREAD_GRAYSCALE)
    if args.crop:
        cx0, cy0, cx1, cy1 = (int(v) for v in args.crop.split(","))
    else:
        bx = d["bbox"]
        cx0, cy0 = max(0, int(bx[0]) - 60), max(0, int(bx[1]) - 60)
        cx1, cy1 = min(img.shape[1], int(bx[2]) + 60), min(img.shape[0], int(bx[3]) + 60)
    fig, ax = plt.subplots(figsize=(11, 8.5))
    ax.imshow(img, cmap="gray", vmin=0, vmax=255)
    ev = edges.reshape(-1, 3) @ rot.T + t
    uv = ev @ kmat.T
    uv = (uv[:, :2] / uv[:, 2:3]).reshape(-1, 2, 2)
    for seg in uv:
        ax.plot(seg[:, 0], seg[:, 1], color="lime", lw=0.7)
    m2, m3 = label == 2, label == 3
    ax.scatter(px[m2, 0], px[m2, 1], s=30, facecolors="none", edgecolors="yellow", linewidths=0.8,
               label=f"v oblasti, blize podlaze nez --min-offset ({m2.sum()})")
    ax.scatter(px[m3, 0], px[m3, 1], s=30, facecolors="none", edgecolors="orange", linewidths=1.2,
               label=f"vyrazen jako izolovany ({m3.sum()})")
    m5 = label == 5
    ax.scatter(px[m5, 0], px[m5, 1], s=50, marker="x", c="magenta",
               label=f"v 1. fitu, vyrazen znovu-segmentaci ({m5.sum()})")
    pu = px[used]
    sc = ax.scatter(pu[inl, 0], pu[inl, 1], s=22, c=r_out[inl], cmap="coolwarm", vmin=-LIMIT, vmax=LIMIT,
                    edgecolors="k", linewidths=0.3)
    far = ~inl & ~np.isnan(r_out)
    ax.scatter(pu[far & (r_out > 0), 0], pu[far & (r_out > 0), 1], s=50, marker="^", c="red",
               edgecolors="k", linewidths=0.5, label=f"pred modelem > {LIMIT:.0f} mm")
    ax.scatter(pu[far & (r_out < 0), 0], pu[far & (r_out < 0), 1], s=50, marker="v", c="blue",
               edgecolors="k", linewidths=0.5, label=f"za modelem > {LIMIT:.0f} mm")
    nanm = np.isnan(r_out)
    ax.scatter(pu[nanm, 0], pu[nanm, 1], s=50, marker="x", c="magenta", label=f"nejblize odvracene plose = mimo objekt ({int(np.isnan(r_out).sum())})")
    ax.set_xlim(cx0, cx1)
    ax.set_ylim(cy1, cy0)
    fig.colorbar(sc, ax=ax, fraction=0.03, label="odchylka od modelu [mm] (+ pred plochou, - za ni)")
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title(f"{args.folder.name}, par {tag}: body vzoru a odchylka od modelu (zelene hrany modelu)")
    fig.tight_layout()
    vy = vystupy_dir(args.folder, detail=True)
    fig.savefig(vy / f"resid_{tag}_snimek.png", dpi=110)
    plt.close(fig)

    # --- 2. rozlozene plochy ---
    fig = plt.figure(figsize=(16, 7.5))
    gs = fig.add_gridspec(2, 2, width_ratios=[5, 1.2])
    axs = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[:, 1])]
    views = (  # trida, osa vodorovne, osa svisle, popis
        (0, 1, 0, "velka plocha (z = 0 nebo max): delka y × sirka x"),
        (1, 1, 2, "bok (obrysova stena): delka y × tloustka z"),
        (2, 2, 0, "celo: tloustka z × sirka x"),
    )
    for ax, (c, a1, a2, title) in zip(axs, views):
        m = cls == c
        outline = model[classify(model, normals, lo, hi) == c]
        ax.scatter(outline[::4, a1], outline[::4, a2], s=1, c="0.85")
        ok = m & inl
        sc = ax.scatter(q[ok, a1], q[ok, a2], s=28, c=r_out[ok], cmap="coolwarm", vmin=-LIMIT, vmax=LIMIT,
                        edgecolors="k", linewidths=0.3)
        bad = m & ~inl & ~np.isnan(r_out)
        ax.scatter(q[bad & (r_out > 0), a1], q[bad & (r_out > 0), a2], s=50, marker="^", c="red", edgecolors="k", linewidths=0.5)
        ax.scatter(q[bad & (r_out < 0), a1], q[bad & (r_out < 0), a2], s=50, marker="v", c="blue", edgecolors="k", linewidths=0.5)
        ax.set_title(f"{title}\n{int(m.sum())} bodu, {100 * (ok.sum() / max(m.sum(), 1)):.0f} % do {LIMIT:.0f} mm", fontsize=9)
        ax.set_xlabel("xyz"[a1] + " modelu [mm]")
        ax.set_ylabel("xyz"[a2] + " modelu [mm]")
        ax.set_aspect("equal")
    fig.colorbar(sc, ax=axs, fraction=0.02, label="odchylka [mm]")
    fig.suptitle("Odchylky rozlozene na plochy modelu (sede = plocha modelu, trojuhelniky = mimo 5 mm)")
    fig.savefig(vy / f"resid_{tag}_plochy.png", dpi=110)
    plt.close(fig)

    # --- 3. grafy ---
    fig, axs = plt.subplots(1, 4, figsize=(21, 4.8))
    bins = np.linspace(-15, 15, 61)
    for c in range(3):
        rr = np.clip(r_out[(cls == c) & ~np.isnan(r_out)], -15, 15)
        axs[0].hist(rr, bins=bins, histtype="step", lw=1.5, color=FACE_COLORS[c], label=f"{FACES[c]} ({len(rr)})")
    axs[0].axvspan(-LIMIT, LIMIT, color="0.92", zorder=0)
    axs[0].set_xlabel("odchylka [mm] (oriznuto na ±15)")
    axs[0].set_ylabel("bodu")
    axs[0].set_title("Rozdeleni odchylek po plochach")
    axs[0].legend(fontsize=8)
    for c in range(3):
        m = cls == c
        axs[1].scatter(e_dist[m], np.clip(r_out[m], -15, 15), s=12, color=FACE_COLORS[c], label=FACES[c])
        axs[2].scatter(incid[m], np.clip(r_out[m], -15, 15), s=12, color=FACE_COLORS[c], label=FACES[c])
        axs[3].scatter(p_cam[m, 2], np.clip(r_out[m], -15, 15), s=12, color=FACE_COLORS[c], label=FACES[c])
    # ocekavany sum: 0,1 px disparity -> Z^2 / (f B) * 0,1
    zz = np.linspace(p_cam[:, 2].min(), p_cam[:, 2].max(), 50)
    base = abs(cam["extrinsics_ir1_to_ir2"]["translation_m"][0]) * 1000
    for dd, ls in ((0.1, "--"), (0.2, ":")):
        e = zz ** 2 / (k["fx"] * base) * dd
        axs[3].plot(zz, e, "k" + ls, lw=0.8, label=f"±{dd} px disparity")
        axs[3].plot(zz, -e, "k" + ls, lw=0.8)
    axs[3].set_xlabel("vzdalenost bodu od kamery Z [mm]")
    axs[3].set_title("Odchylka vs. vzdalenost od kamery")
    for ax in axs[1:]:
        ax.axhspan(-LIMIT, LIMIT, color="0.92", zorder=0)
        ax.axhline(0, color="k", lw=0.5)
        ax.set_ylabel("odchylka [mm]")
        ax.legend(fontsize=8)
    axs[1].set_xlabel("vzdalenost od nejblizsi hrany modelu [mm]")
    axs[1].set_title("Odchylka vs. vzdalenost od hrany")
    axs[2].set_xlabel("uhel pohledu na plochu [st] (0 = kolmo, 90 = tecne)")
    axs[2].set_title("Odchylka vs. sikmost plochy")
    fig.tight_layout()
    fig.savefig(vy / f"resid_{tag}_grafy.png", dpi=110)
    plt.close(fig)

    print(json.dumps({k_: report[k_] for k_ in ("vsechny", "plochy")}, ensure_ascii=False, indent=1))
    print("od hrany:", {k_: (v["bodu"], v["do_5mm_pct"], v["rms_do_5mm"]) for k_, v in report["od_hrany"].items()})
    print("uhel:", {k_: (v["bodu"], v["do_5mm_pct"], v["rms_do_5mm"]) for k_, v in report["uhel_pohledu"].items()})
    print(f"Ulozeno: {vy / f'resid_{tag}'}_*.png, {res / f'resid_{tag}'}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
