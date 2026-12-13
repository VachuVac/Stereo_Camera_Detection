"""EXPERIMENTALNI: rucni anotace polohy bloku v obraze a porovnani s fitem (otaceni_fit.py).

Poloha z anotace je nezavisla na hloubce z tecek: uzivatel klikne rohy bloku v levem IR obou kamer, poloha
nezmeneneho modelu se spocita jen z 2D bodu (minimum reprojekcni chyby, tovarni intrinsiky a kalibrace A-B z desky).
Rohy modelu jsou pruseciky prolozenych hran obrysu (sken ma zaoblene hrany): 12 na horni plose (H1-H12), 12 na dolni
(D1-D12), cislovane kolem obrysu.

priprav: vystupy/anotace/index.html + img/ (jasne pary serie bez emitoru a vybrane snimky videa). Otevrit v prohlizeci:
  levy klik = umistit vybrany roh, prave tlacitko / prostredni tazeni = posun, kolecko = zoom, Del = smazat bod
  vybraneho rohu v kamere pod mysi, N / P = dalsi / predchozi snimek, M = zobrazit/skryt fit, L = popisky rohu.
  Anotace se prubezne uklada v prohlizeci; tlacitko "Ulozit JSON" ji stahne (anotace.json).
porovnej: poloha z kliku pro kazdy snimek (s nejistotou), rozdil proti fitu AB, A, B v osach bloku (napric, podel,
  vyska, natoceni kolem svisle osy bloku), prumer a rozptyl pres snimky. Vystup vystupy/anotace/porovnani.json.

Spusteni:
  python tools/experimental/anotace.py priprav captures/20261211_163245_otaceni_0 captures/20261211_170505_video_otaceni
  python tools/experimental/anotace.py priprav ... --video-snimky 0,300,515,800,1029
  python tools/experimental/anotace.py porovnej vystupy/anotace/anotace.json
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit_stl as F  # noqa: E402
from calib2cam import camera_geometry  # noqa: E402
from capture_meta import load_meta  # noqa: E402

OUT = F.ROOT / "vystupy" / "anotace"
HTML = Path(__file__).with_name("anotace.html")
GRID = 0.5   # mm, rastr pudorysu


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("priprav", help="HTML nastroj a obrazky")
    a.add_argument("serie", type=Path, help="prvni slozka serie (results/otaceni.json)")
    a.add_argument("video", type=Path, nargs="?", help="slozka videa (results/otaceni_video.json)")
    a.add_argument("--video-snimky", default="0,200,400,515,600,800,1029", help="indexy snimku videa (radky json)")
    a.add_argument("--model", type=Path, default=F.ROOT / "test_object" / "mesh_v2026_osy.stl")
    b = sub.add_parser("porovnej", help="poloha z anotace proti fitu")
    b.add_argument("anotace", type=Path, help="anotace.json z prohlizece")
    return p.parse_args()


# ---------- model ----------

def outline(tri):
    """Obrys pudorysu (N x 2 mm, uzavreny, krok ~GRID) a vyska horni a dolni plochy."""
    pts, nrm = F.sample_surface(tri, 600000, seed=2)
    off = -pts[:, :2].min(0) + 10
    size = np.ceil((pts[:, :2].max(0) + off + 10) / GRID).astype(int)
    mask = np.zeros((size[1], size[0]), np.uint8)
    g = np.round((pts[:, :2] + off) / GRID).astype(int)
    mask[g[:, 1], g[:, 0]] = 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    c = max(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    poly = c.reshape(-1, 2) * GRID - off
    # obrys mapy je o pul obrysove cary vne, presnejsi jsou body boku: posunout na nejblizsi bod boku
    side = pts[(np.abs(nrm[:, 2]) < 0.3) & (np.abs(pts[:, 2]) < 38), :2]
    z_top = float(np.median(pts[nrm[:, 2] > 0.97, 2]))
    z_bot = float(np.median(pts[nrm[:, 2] < -0.97, 2]))
    return poly, side, z_top, z_bot


def line_fit(p):
    c = p.mean(0)
    return c, np.linalg.svd(p - c)[2][0]


def corners(poly, side, near=3.0, far=15.0, min_turn=25):
    """Rohy obrysu: lokalni maxima zmeny smeru (primky z useku near-far mm pred a za bodem), presne jako prusecik
    primek prolozenych body boku."""
    n = len(poly)
    step = np.median(np.linalg.norm(np.diff(poly, axis=0), axis=1))
    k1, k2 = int(near / step), int(far / step)
    idx = np.arange(n)
    turn = np.zeros(n)
    for i in range(n):
        a = line_fit(poly[(i - np.arange(k1, k2)) % n])[1]
        b = line_fit(poly[(i + np.arange(k1, k2)) % n])[1]
        turn[i] = np.degrees(np.arccos(min(1, abs(a @ b))))
    peaks = []
    for i in idx[np.argsort(-turn)]:  # od nejvetsi zmeny smeru, sousedy do 20 mm vynechat
        if turn[i] < min_turn:
            break
        if all(min(abs(i - j), n - abs(i - j)) * step > 20 for j in peaks):
            peaks.append(i)
    out = []
    for i in peaks:
        lines = []
        for seg in (poly[(i - np.arange(k1, k2)) % n], poly[(i + np.arange(k1, k2)) % n]):
            c, d = line_fit(seg)
            # body boku u tohoto useku (do 1,5 mm od primky, v rozsahu useku)
            rel = side - c
            along, across = rel @ d, rel @ np.array([-d[1], d[0]])
            span = np.abs((seg - c) @ d).max()
            sel = side[(np.abs(across) < 1.5) & (np.abs(along) < span)]
            lines.append(line_fit(sel) if len(sel) > 20 else (c, d))
        (c1, d1), (c2, d2) = lines
        s = np.linalg.solve(np.column_stack([d1, -d2]), c2 - c1)
        out.append(c1 + d1 * s[0])
    return np.array(out)


def model_geometry(path):
    tri = F.load_stl(path)
    poly, side, z_top, z_bot = outline(tri)
    cor = corners(poly, side)
    # cislovani od rohu s nejmensim y a x (cela -y, strana -x), kolem obrysu
    ang = np.arctan2(cor[:, 1], cor[:, 0])
    cor = cor[np.argsort((ang - np.arctan2(-1, -0.2)) % (2 * np.pi))]
    simple = cv2.approxPolyDP(np.round(poly / 0.1).astype(np.int32).reshape(-1, 1, 2), 5, True).reshape(-1, 2) * 0.1
    marks = {f"{p}{i + 1}": [round(float(x), 2), round(float(y), 2), round(z, 2)]
             for p, z in (("H", z_top), ("D", z_bot)) for i, (x, y) in enumerate(cor)}
    return {"rohy": marks, "obrys": np.round(simple, 2).tolist(), "z_horni": round(z_top, 2), "z_dolni": round(z_bot, 2),
            "rozmer_mm": np.round(np.ptp(tri.reshape(-1, 3), axis=0), 1).tolist()}


# ---------- priprava ----------

def save_image(src, dst):
    img = cv2.imread(str(src), cv2.IMREAD_GRAYSCALE)
    cv2.imwrite(str(dst), img)
    return dst.relative_to(OUT).as_posix()


def prepare(args):
    (OUT / "img").mkdir(parents=True, exist_ok=True)
    geo = model_geometry(args.model)
    print(f"Model {args.model.name}: {len(geo['rohy']) // 2} rohu na plose, horni z {geo['z_horni']} mm, dolni "
          f"{geo['z_dolni']} mm")
    for k, v in geo["rohy"].items():
        if k.startswith("H"):
            print(f"  {k}: x {v[0]:+7.2f}  y {v[1]:+8.2f}")
    ser = json.loads((args.serie / "results" / "otaceni.json").read_text(encoding="utf-8"))
    meta = load_meta(args.serie)
    serials = dict(zip("AB", meta["cameras"]))
    cams = {}
    for r, s in serials.items():
        K, _ = camera_geometry(meta["cameras"][s])
        cams[r] = {"fx": K[0, 0], "cx": K[0, 2], "cy": K[1, 2]}
    frames = []
    for row in sorted(ser["uhly"], key=lambda r: r["uhel_deska"]):
        f = args.serie.parent / row["slozka"]
        i = next(x["index"] for x in load_meta(f)["frames"] if x["step"] == "deska")
        name = f"serie_{row['uhel_deska']:+06.1f}"
        frames.append({"id": name, "zdroj": row["slozka"], "index": {"A": i, "B": i},
                       "popis": f"serie, deska {row['uhel_deska']:+.1f} st, jasny par bez emitoru",
                       "img": {r: save_image(f / f"{s}_ir1_{i:03d}.png", OUT / "img" / f"{name}_{r}.png")
                               for r, s in serials.items()},
                       "fit": {w: v for w, v in row.get("poloha", {"AB": {"R": row["R"], "t": row["t"]}}).items()},
                       "jas": 1.0})
    if args.video:
        vid = json.loads((args.video / "results" / "otaceni_video.json").read_text(encoding="utf-8"))
        for k in (int(v) for v in args.video_snimky.split(",")):
            row = vid["snimky"][k]
            ia, ib = row["index"], row["index_B"]
            name = f"video_{k:04d}"
            frames.append({"id": name, "zdroj": args.video.name, "index": {"A": ia, "B": ib},
                           "popis": f"video snimek {k}, cas {row['cas_s']:.2f} s, B o {row['posun_B_ms']:+.0f} ms",
                           "img": {r: save_image(args.video / f"{s}_ir1_{i:03d}.png", OUT / "img" / f"{name}_{r}.png")
                                   for (r, s), i in zip(serials.items(), (ia, ib))},
                           "fit": {"AB": {"R": row["R"], "t": row["t"]}}, "jas": 2.5})
    data = {"model": args.model.name, "geometrie": geo, "kamery": cams,
            "kalibrace": {"R": ser["kalibrace"]["R_B_do_A"], "t": ser["kalibrace"]["t_B_do_A_mm"]}, "snimky": frames}
    html = HTML.read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(data))
    (OUT / "index.html").write_text(html, encoding="utf-8")
    print(f"{len(frames)} snimku, otevrit {OUT / 'index.html'}")


# ---------- reseni polohy z kliku ----------

def rodrigues(w):
    return cv2.Rodrigues(np.asarray(w, float).reshape(3, 1))[0]


def solve(clicks, marks, cams, calib, R0, t0):
    """LM nad posunem a natocenim; vraci R, t, rezidua px, kovariance 6x6 (rotvec rad, t mm) pro sigma kliku."""
    Rc, tc = calib
    P = np.array([marks[c["roh"]] for c in clicks])
    uv = np.array([c["uv"] for c in clicks], float)
    which = np.array([c["kamera"] == "B" for c in clicks])
    K = {r: (cams[r]["fx"], cams[r]["cx"], cams[r]["cy"]) for r in "AB"}

    def res(x):
        R = rodrigues(x[:3]) @ R0
        X = P @ R.T + t0 + x[3:]
        X[which] = (X[which] - tc) @ Rc
        out = np.empty_like(uv)
        for r, m in (("A", ~which), ("B", which)):
            f, cx, cy = K[r]
            out[m] = X[m, :2] / X[m, 2:] * f + [cx, cy]
        return (out - uv).ravel()

    x = np.zeros(6)
    lam = 1e-3
    for _ in range(100):
        r = res(x)
        J = np.column_stack([(res(x + e) - r) / 1e-6 for e in np.eye(6) * 1e-6])
        A = J.T @ J
        dx = -np.linalg.solve(A + lam * np.diag(np.diag(A)), J.T @ r)
        if (res(x + dx) ** 2).sum() < (r ** 2).sum():
            x, lam = x + dx, lam / 3
            if np.abs(dx).max() < 1e-9:
                break
        else:
            lam *= 5
    r = res(x)
    J = np.column_stack([(res(x + e) - r) / 1e-6 for e in np.eye(6) * 1e-6])
    cov = np.linalg.pinv(J.T @ J)
    return rodrigues(x[:3]) @ R0, t0 + x[3:], r.reshape(-1, 2), cov


def block_diff(Ra, ta, Rf, tf):
    """Fit proti anotaci v osach bloku z anotace: posun stredu (napric x, podel y, vyska z) mm a natoceni st."""
    d = Ra.T @ (tf - ta)
    rel = Ra.T @ Rf
    w = np.degrees(cv2.Rodrigues(rel)[0].ravel())
    return {"napric_mm": d[0], "podel_mm": d[1], "vyska_mm": d[2], "stoceni_st": w[2], "rot_kolem_delky_st": w[1],
            "rot_kolem_napric_st": w[0], "celkem_mm": float(np.linalg.norm(d)),
            "celkem_st": float(np.degrees(np.arccos(np.clip((np.trace(rel) - 1) / 2, -1, 1))))}


def compare(args):
    ann = json.loads(args.anotace.read_text(encoding="utf-8"))
    marks = {k: np.array(v) for k, v in ann["geometrie"]["rohy"].items()}
    calib = (np.array(ann["kalibrace"]["R"]), np.array(ann["kalibrace"]["t"]))
    rows = []
    keys = ("napric_mm", "podel_mm", "vyska_mm", "stoceni_st", "rot_kolem_delky_st", "rot_kolem_napric_st")
    print(f"{'snimek':16s} kliku  A/B  rep.px | nejistota anotace 1s: napric podel vyska mm, stoceni st | "
          f"fit {'AB'}: napric podel vyska mm  stoceni kolem_delky kolem_napric st")
    for fr in ann["snimky"]:
        clicks = fr.get("kliky", [])
        na, nb = sum(c["kamera"] == "A" for c in clicks), sum(c["kamera"] == "B" for c in clicks)
        if len(clicks) < 4:
            continue
        fit = fr["fit"]["AB"]
        R0, t0 = np.array(fit["R"]), np.array(fit["t"])
        R, t, r, cov = solve(clicks, marks, ann["kamery"], calib, R0, t0)
        dof = max(1, 2 * len(clicks) - 6)
        sigma = float(np.sqrt((r ** 2).sum() / dof))
        # nejistota v osach bloku: posun (t) a stoceni (rotvec v kamere -> osa z bloku)
        s = max(sigma, 0.5)  # klik neni presnejsi nez ~0,5 px
        ct = cov[3:, 3:] * s ** 2
        un = np.sqrt(np.diag(R.T @ ct @ R))
        uz = float(np.degrees(np.sqrt(R[:, 2] @ cov[:3, :3] @ R[:, 2]) * s))
        row = {"snimek": fr["id"], "kliku": len(clicks), "kliku_A": na, "kliku_B": nb,
               "reprojekce_px": round(sigma, 2), "max_px": round(float(np.abs(r).max()), 2),
               "nejistota_1s": {"napric_mm": round(un[0], 2), "podel_mm": round(un[1], 2), "vyska_mm": round(un[2], 2),
                                "stoceni_st": round(uz, 3)},
               "anotace": {"R": R.tolist(), "t": t.tolist()}, "fit_minus_anotace": {}}
        for w, p in fr["fit"].items():
            d = block_diff(R, t, np.array(p["R"]), np.array(p["t"]))
            row["fit_minus_anotace"][w] = {k: round(float(v), 3) for k, v in d.items()}
        rows.append(row)
        d = row["fit_minus_anotace"]["AB"]
        u = row["nejistota_1s"]
        print(f"{fr['id']:16s} {len(clicks):5d} {na:2d}/{nb:<2d} {sigma:6.2f} | {u['napric_mm']:5.2f} {u['podel_mm']:5.2f} "
              f"{u['vyska_mm']:5.2f} {u['stoceni_st']:6.3f} | " + " ".join(f"{d[k]:+7.2f}" for k in keys))
    if not rows:
        print("Zadny snimek nema aspon 4 kliky.")
        return 1
    summary = {}
    for w in ("AB", "A", "B"):
        v = np.array([[r["fit_minus_anotace"][w][k] for k in keys] for r in rows if w in r["fit_minus_anotace"]])
        if len(v):
            summary[w] = {"snimku": len(v), **{k: {"prumer": round(float(m), 3), "sd": round(float(s), 3),
                                                   "max_abs": round(float(a), 3)}
                                               for k, m, s, a in zip(keys, v.mean(0), v.std(0), np.abs(v).max(0))}}
            print(f"fit {w} - anotace ({len(v)} snimku): " + ", ".join(
                f"{k} {summary[w][k]['prumer']:+.2f} +- {summary[w][k]['sd']:.2f}" for k in keys))
    dst = args.anotace.with_name("porovnani.json")
    dst.write_text(json.dumps({"zdroj": args.anotace.name, "souhrn": summary, "snimky": rows}, indent=1,
                              ensure_ascii=False), encoding="utf-8")
    print(f"Ulozeno: {dst}")
    return 0


def main():
    args = parse_args()
    if args.cmd == "priprav":
        prepare(args)
        return 0
    return compare(args)


if __name__ == "__main__":
    sys.exit(main())
