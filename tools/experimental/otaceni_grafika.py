"""EXPERIMENTALNI: obrazky, video a grafy k vysledkum otaceni_fit.py (otaceni.json, otaceni_video.json).

Kazdy obrazek: kamera A vedle B, zesvetleny IR, zelene obrys a hrany nafitovaneho modelu, body fitu barevne podle
odchylky od modelu (modra = za plochou, bila = 0, cervena = pred plochou, skala +-5 mm), nahore cas, uhel, pocet bodu
a RMS. V serii je na pozadi jasny par bez emitoru, na kterem je beton dobre videt.

Vystup do vystupy/<video>/: snimky/*.png, otaceni.mp4 (realna rychlost), otaceni_pomalu.mp4 (4x pomaleji), graf_cas.png
a do vystupy/<prvni slozka serie>/: uhel_*.png, graf_uhly.png.

Spusteni:
  python tools/experimental/otaceni_grafika.py captures/20261211_163245_otaceni_0 captures/20261211_170505_video_otaceni
  ... --every 100     jen kazdy 100. snimek videa na kontrolu, bez MP4
  ... --jen-grafy
"""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import matplotlib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit_stl as F  # noqa: E402
import otaceni_fit as O  # noqa: E402
from calib2cam import camera_geometry  # noqa: E402
from capture_meta import load_meta  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CROP = (760, 640)   # vyrez z obrazu kamery v px
SCALE = 1.25
G = {}              # stav pracovniho procesu


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("serie", type=Path, help="prvni slozka serie (ma results/otaceni.json)")
    p.add_argument("video", type=Path, help="slozka videa (ma results/otaceni_video.json)")
    p.add_argument("--model", type=Path, default=F.ROOT / "test_object" / "mesh_v2026_osy.stl")
    p.add_argument("--suffix", default="", help="pripona JSON z otaceni_fit.py, prejde i do nazvu vystupu")
    p.add_argument("--every", type=int, default=1, help="jen kazdy N. snimek videa, vychozi: %(default)s")
    p.add_argument("--jen-grafy", action="store_true")
    p.add_argument("--workers", type=int, default=24, help="vychozi: %(default)s")
    return p.parse_args()


def init(model_path, calib, geo):
    cv2.setNumThreads(1)
    tri = F.load_stl(model_path)
    pts, nrm = F.sample_surface(tri, 600000, seed=1)
    R, t = np.array(calib["R_B_do_A"]), np.array(calib["t_B_do_A_mm"])
    G.update(model=O.Model(model_path), pts=pts, nrm=nrm, Rc=R, tc=t, geo=geo)


def to_camera(R, t, role):
    """Poloha modelu z A do souradnic kamery role."""
    return (R, t) if role == "A" else (G["Rc"].T @ R, G["Rc"].T @ (t - G["tc"]))


def outline(R, t, K, size):
    """Maska obrysu a hran modelu: prumet hustych bodu povrchu s normalami, hrana = skok normaly nebo okraj."""
    w, h = size
    p = G["pts"] @ R.T + t
    n = G["nrm"] @ R.T
    vis = (n * p).sum(1) < 0
    p, n = p[vis], n[vis]
    uv = np.round(p[:, :2] * K[0, 0] / p[:, 2:] + K[:2, 2]).astype(int)
    ok = (uv >= 0).all(1) & (uv[:, 0] < w) & (uv[:, 1] < h)
    uv, n, z = uv[ok], n[ok], p[ok, 2]
    flat = uv[:, 1] * w + uv[:, 0]
    zmin = np.full(w * h, np.inf)
    np.minimum.at(zmin, flat, z)
    front = z < zmin[flat] + 6
    acc = np.zeros((w * h, 4))
    for c in range(3):
        acc[:, c] = np.bincount(flat[front], n[front, c], w * h)
    acc[:, 3] = np.bincount(flat[front], minlength=w * h)
    acc = cv2.GaussianBlur(acc.reshape(h, w, 4), (0, 0), 1.2)
    mask = cv2.morphologyEx((acc[..., 3] > 0.15).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    nm = acc[..., :3] / (np.linalg.norm(acc[..., :3], axis=2, keepdims=True) + 1e-9)
    gx = np.linalg.norm(np.roll(nm, -2, 1) - np.roll(nm, 2, 1), axis=2)
    gy = np.linalg.norm(np.roll(nm, -2, 0) - np.roll(nm, 2, 0), axis=2)
    inner = cv2.erode(mask, np.ones((7, 7), np.uint8)) > 0
    grad = np.maximum(gx, gy)
    ridge = (grad > 0.45) & (grad >= cv2.dilate(grad, np.ones((3, 3))) * 0.93) & inner
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
    return contours, ridge


def color(r):
    """BGR podle odchylky: modra - bila - cervena, +-5 mm."""
    v = float(np.clip(r / 5, -1, 1))
    return (255, int(255 * (1 + v)), int(255 * (1 + v))) if v < 0 else (int(255 * (1 - v)), int(255 * (1 - v)), 255)


def panel(image, role, R, t, xyz, origin, gain):
    """Vyrez kamery s modelem a body. xyz = body teto kamery v jejich souradnicich."""
    K = G["geo"][role][0]
    Rk, tk = to_camera(R, t, role)
    img = np.clip((image.astype(np.float32) - 14) * gain, 0, 255).astype(np.uint8)
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    contours, ridge = outline(Rk, tk, K, (image.shape[1], image.shape[0]))
    x0, y0 = origin
    cut = cv2.resize(img[y0:y0 + CROP[1], x0:x0 + CROP[0]], None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
    rs = cv2.resize(ridge[y0:y0 + CROP[1], x0:x0 + CROP[0]].astype(np.uint8), (cut.shape[1], cut.shape[0]),
                    interpolation=cv2.INTER_NEAREST) > 0
    cut[rs] = (60, 200, 60)
    for c in contours:
        cv2.polylines(cut, [np.round((c.reshape(-1, 2) - origin) * SCALE).astype(int)], True, (0, 255, 0), 1, cv2.LINE_AA)
    cl = object.__new__(O.Cloud)
    cl.xyz, cl.cam, cl.eye, cl.w = xyz.astype(float), np.zeros(len(xyz), int), np.zeros((len(xyz), 3)), np.ones(len(xyz))
    c = O.near_model(cl, G["model"], Rk, tk, 10, G.get("board_" + role))
    if len(c.xyz):
        r = O.residuals(c, G["model"], Rk, tk)[2]
        uv = (c.xyz[:, :2] * K[0, 0] / c.xyz[:, 2:] + K[:2, 2] - origin) * SCALE
        for (x, y), v in zip(uv, r):
            o = (int(round(x)), int(round(y)))
            cv2.circle(cut, o, 4, (0, 0, 0), -1, cv2.LINE_AA)
            cv2.circle(cut, o, 3, color(v), -1, cv2.LINE_AA)
    cv2.putText(cut, role, (12, cut.shape[0] - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    return cut


def render(job):
    """job: obrazky (A, B), body (A, B), poloha, poloha desky v bloku, texty, vystup."""
    R, t = np.array(job["R"]), np.array(job["t"])
    board = O.compose((R, t), job["inv"])
    parts = []
    for role in "AB":
        G["board_" + role] = to_camera(*board, role)
        img = cv2.imread(str(job["img"][role]), cv2.IMREAD_GRAYSCALE)
        parts.append(panel(img, role, R, t, job["xyz"][role], job["origin"][role], job["gain"]))
    view = np.hstack([parts[0], np.zeros((parts[0].shape[0], 4, 3), np.uint8), parts[1]])
    bar = np.full((56, view.shape[1], 3), 30, np.uint8)
    cv2.putText(bar, job["text"], (14, 37), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 1, cv2.LINE_AA)
    for i in range(201):  # legenda odchylky
        bar[14:30, view.shape[1] - 250 + i] = color(-5 + i / 20)
    cv2.putText(bar, "-5      odchylka mm     +5", (view.shape[1] - 256, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                (220, 220, 220), 1, cv2.LINE_AA)
    out = np.vstack([bar, view])
    out = out[:out.shape[0] // 2 * 2, :out.shape[1] // 2 * 2]
    cv2.imwrite(str(job["out"]), out)
    return job["out"]


def origins(poses, calib, geo, center):
    """Levy horni roh vyrezu pro kazdou kameru, stejny pro vsechny snimky: stred bloku uprostred."""
    Rc, tc = np.array(calib["R_B_do_A"]), np.array(calib["t_B_do_A_mm"])
    mid = np.array([np.array(p["R"]) @ center + np.array(p["t"]) for p in poses])
    out = {}
    for role in "AB":
        q = mid if role == "A" else (mid - tc) @ Rc
        K = geo[role][0]
        uv = (q[:, :2] * K[0, 0] / q[:, 2:] + K[:2, 2]).mean(0) - [0, 60]  # nad blokem je deska
        out[role] = tuple(int(v) for v in np.clip(uv - np.array(CROP) / 2, 0, [1280 - CROP[0], 800 - CROP[1]]))
    return out


def video_file(paths, path, fps):
    """MP4: H.264 pres Media Foundation, kdyz neni, tak mp4v."""
    first = cv2.imread(str(paths[0]))
    size = (first.shape[1], first.shape[0])
    for api, code in ((cv2.CAP_MSMF, "H264"), (cv2.CAP_ANY, "mp4v")):
        w = cv2.VideoWriter(str(path), api, cv2.VideoWriter_fourcc(*code), fps, size)
        if w.isOpened():
            break
    for p in paths:
        w.write(cv2.imread(str(p)))
    w.release()
    print(f"{path}: {len(paths)} snimku, {code}, {fps} FPS, {path.stat().st_size / 1e6:.0f} MB")


# ---------- grafy ----------

def graphs_series(ser, vid, dst):
    u = sorted(ser["uhly"], key=lambda r: r["uhel_deska"])
    x = [r["uhel_deska"] for r in u]
    fig, ax = plt.subplots(3, 2, figsize=(15, 13), sharex=True)
    for w, c in (("AB", "k"), ("A", "tab:blue"), ("B", "tab:orange")):
        lab = "obě kamery" if w == "AB" else f"jen kamera {w}"
        ax[0, 0].plot(x, [r[w]["uhel"] - r["uhel_deska"] for r in u], "o-", c=c, label=lab)
        ax[1, 0].plot(x, [r[w]["bodu"] for r in u], "o-", c=c, label=lab)
        ax[2, 0].plot(x, [r[w]["rms_mm"] for r in u], "o-", c=c, label=lab)
    ax[0, 0].set(ylabel="úhel fitu − úhel desky [°]", title="Chyba natočení proti desce")
    ax[1, 0].set(ylabel="bodů ve fitu", title="Počet bodů (emitory AB)")
    ax[2, 0].set(ylabel="RMS [mm]", title="RMS odchylek do 5 mm", xlabel="úhel desky [°]")
    for e, c in (("AB", "k"), ("emitor_A", "tab:blue"), ("emitor_B", "tab:orange")):
        get = (lambda r: r["AB"]) if e == "AB" else (lambda r, e=e: r[e]["AB"])
        lab = "oba emitory" if e == "AB" else f"svítí jen {e[-1]}"
        ax[0, 1].plot(x, [get(r)["uhel"] - r["uhel_deska"] for r in u], "o-", c=c, label=lab)
        ax[1, 1].plot(x, [get(r)["bodu"] for r in u], "o-", c=c, label=lab)
        ax[2, 1].plot(x, [get(r)["opak_mm"] for r in u], "o-", c=c, label=lab)
    ax[0, 1].set(ylabel="úhel fitu − úhel desky [°]", title="Vliv emitorů: chyba natočení (body z obou kamer)")
    ax[1, 1].set(ylabel="bodů ve fitu", title="Vliv emitorů: počet bodů")
    ax[2, 1].set(ylabel="opakovatelnost středu [mm]", title="Vliv emitorů: rozptyl středu z 10 párů (1σ)",
                 xlabel="úhel desky [°]")
    for a in ax.ravel():
        a.grid(alpha=0.3)
        a.legend()
    fig.tight_layout()
    fig.savefig(dst, dpi=120)
    plt.close(fig)


def graphs_video(ser, vid, dst):
    s = vid["snimky"]
    get = lambda k: np.array([np.nan if r.get(k) is None else r[k] for r in s], float)  # noqa: E731
    tm, ang = get("cas_s"), get("uhel")
    fig, ax = plt.subplots(5, 1, figsize=(15, 19))
    ax[0].plot(tm, ang, "k", label="fit, obě kamery")
    ax[0].plot(tm, get("deska_A"), ".", ms=3, c="tab:blue", label="rovina desky z A")
    ax[0].plot(tm, get("deska_B"), ".", ms=3, c="tab:orange", label="rovina desky z B")
    ax[0].set(ylabel="úhel [°]", title="Natočení bloku v čase")
    ax[1].plot(tm, ang - get("deska_A"), ".", ms=3, c="tab:blue", label="proti rovině desky z A")
    ax[1].plot(tm, ang - get("deska_B"), ".", ms=3, c="tab:orange", label="proti rovině desky z B")
    ax[1].set(ylabel="úhel fitu − deska [°]", title="Rozdíl fitu a desky v čase", ylim=(-2, 2))
    ax[2].plot(tm, get("bodu"), "k", lw=0.8, label="bodů")
    ax[2].set(ylabel="bodů ve fitu", title="Počet bodů a RMS")
    b = ax[2].twinx()
    b.plot(tm, get("rms_mm"), "tab:red", lw=0.8)
    b.set_ylabel("RMS [mm]", color="tab:red")
    for role, c in (("A", "tab:blue"), ("B", "tab:orange")):
        ax[3].plot(ang, ang - get("deska_" + role), ".", ms=3, c=c, alpha=0.5, label=f"video, deska z {role}")
        pts = [(r["AB"]["uhel"], r["AB"]["uhel"] - r["rovina_desky"][role][0]) for r in ser["uhly"]
               if r["rovina_desky"][role]]
        ax[3].plot(*zip(*pts), "D", ms=9, c=c, mec="k", label=f"série, deska z {role}")
    ax[3].set(ylabel="úhel fitu − deska [°]", title="Série a video při stejném úhlu (deska jako rovina teček)", ylim=(-2, 2))
    ax[4].plot(ang, get("bodu"), "k.", ms=3, label="video")
    for sees, c, lab in ((True, "tab:green", "série"), (False, "w", "série, kamera nevidí vzor druhého projektoru")):
        u = [r["AB"] for r in ser["uhly"] if r["vidi_cizi_projektor"] == sees]
        ax[4].plot([q["uhel"] for q in u], [q["bodu"] for q in u], "D", ms=9, c=c, mec="k", label=lab)
    ax[4].set(ylabel="bodů ve fitu", title="Počet bodů podle úhlu")
    for a, lab in zip(ax, ("čas [s]",) * 3 + ("úhel fitu [°]",) * 2):
        a.set_xlabel(lab)
        a.grid(alpha=0.3)
        a.legend()
    fig.tight_layout()
    fig.savefig(dst, dpi=120)
    plt.close(fig)


def main():
    args = parse_args()
    ser = json.loads((args.serie / "results" / f"otaceni{args.suffix}.json").read_text(encoding="utf-8"))
    vid = json.loads((args.video / "results" / f"otaceni_video{args.suffix}.json").read_text(encoding="utf-8"))
    out_s, out_v = F.vystupy_dir(args.serie), F.vystupy_dir(args.video)
    graphs_series(ser, vid, out_s / f"graf_uhly{args.suffix}.png")
    graphs_video(ser, vid, out_v / f"graf_cas{args.suffix}.png")
    if args.jen_grafy:
        return 0
    calib = ser["kalibrace"]
    meta = load_meta(args.video)
    serials = dict(zip("AB", meta["cameras"]))
    geo = {r: camera_geometry(meta["cameras"][s]) for r, s in serials.items()}
    v = F.load_stl(args.model).reshape(-1, 3)
    center = (v.min(0) + v.max(0)) / 2
    rel = tuple(np.array(ser["blok_v_desce"][k]) for k in "Rt")
    inv = (rel[0].T, -rel[0].T @ rel[1])

    jobs = []
    org = origins(ser["uhly"], calib, geo, center)
    for r in ser["uhly"]:
        f = args.serie.parent / r["slozka"]
        with np.load(f / "results" / "tecky.npz") as z:
            xyz = {w: z[w + "1"] for w in "AB"}
        q = r["AB"]
        jobs.append({"img": {w: f / f"{s}_ir1_000.png" for w, s in serials.items()}, "xyz": xyz, "R": r["R"], "t": r["t"],
                     "inv": inv, "origin": org, "gain": 1.6, "out": out_s / f"uhel_{r['zadany_uhel']:+03.0f}{args.suffix}.png",
                     "text": f"serie {r['zadany_uhel']:+.0f}   deska {r['uhel_deska']:+.2f} st   fit {q['uhel']:+.2f} st   "
                             f"bodu {q['bodu']}   RMS {q['rms_mm']:.2f} mm"})
    frames = out_v / f"snimky{args.suffix}"
    frames.mkdir(exist_ok=True)
    org = origins(vid["snimky"], calib, geo, center)
    with np.load(args.video / "results" / "tecky.npz") as z:
        for k, r in list(enumerate(vid["snimky"]))[::args.every]:
            index = {"A": r["index"], "B": r["index_B"]}
            jobs.append({"img": {w: args.video / f"{s}_ir1_{index[w]:03d}.png" for w, s in serials.items()},
                         "xyz": {w: z[f"{w}{index[w]}"] for w in "AB"}, "R": r["R"], "t": r["t"], "inv": inv,
                         "origin": org, "gain": 3.0, "out": frames / f"{k:04d}.png",
                         "text": f"cas {r['cas_s']:5.2f} s   uhel {r['uhel']:+6.2f} st   bodu {r['bodu']}   "
                                 f"RMS {r.get('rms_mm') or float('nan'):.2f} mm"})
    with ProcessPoolExecutor(args.workers, initializer=init, initargs=(args.model, calib, geo)) as pool:
        done = list(pool.map(render, jobs, chunksize=4))
    print(f"Obrazku {len(done)}: {out_s}, {frames}")
    if args.every == 1:
        paths = [p for p in done if p.parent == frames]
        fps = round((len(paths) - 1) / vid["snimky"][-1]["cas_s"], 2)
        video_file(paths, out_v / f"otaceni{args.suffix}.mp4", fps)
        video_file(paths, out_v / f"otaceni_pomalu{args.suffix}.mp4", round(fps / 4, 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
