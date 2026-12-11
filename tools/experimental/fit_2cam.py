"""EXPERIMENTALNI: dve kamery a jeden objekt. Z fitu modelu v kazde kamere zvlast (fit_stl.py) a kalibrace
z desky (calib_pair.py):

1. poloha kamery B v A z bloku pro kazdy par: T_AB = T_A_blok * T_B_blok^-1. Model je soumerny (otoceni
   o 180 st kolem os x, y, z stredem modelu), vybere se varianta nejblizsi kalibraci z desky. Porovnani
   s deskou: rozdil translace a natoceni a hlavne rozdil v miste bloku (kam se dostane bod bloku z B
   jednou a druhou kalibraci), to je chyba, ktera se projevi ve spojenem mracnu;
2. spojeny fit: body bloku z obou kamer (pouzite v jejich fitu, fit_<i>_points.npz) v souradnicich A,
   B prevedene kalibraci z desky (--calib) nebo z bloku (--calib blok = prumer pres pary), ICP bod-rovina
   od polohy z A, vahy (z0/Z)^2 podle vzdalenosti od vlastni kamery. Vystup: poloha, rezidua po kamerach
   (posun kamery B proti A po normale = chyba kalibrace nebo meritka), opakovatelnost pres pary.

Vstup: slozky A a B se stejnou scenou, v obou results/fit_<i>.json a fit_<i>_points.npz pro --index.
Vystup: <slozka A>/results/fit_2cam<suffix>.json, vypis. Jednotky mm a stupne.

Spusteni:
  python tools/experimental/fit_2cam.py captures/20261203_120011_rovina_blok2_A captures/20261203_120045_rovina_blok2_B
      --calib captures/20261203_115717_rovina_charuco_p2_A/results/calib_pair_rovina.json --index 0-9
  ... --calib-use blok   (spojeny fit s kalibraci z bloku)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit_stl as F  # noqa: E402

TRIMS = (10, 5)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder_a", type=Path)
    p.add_argument("folder_b", type=Path)
    p.add_argument("--calib", type=Path, required=True, help="json z calib_pair.py (pole vysledek)")
    p.add_argument("--calib-use", choices=("deska", "blok"), default="deska",
                   help="kalibrace pro spojeny fit, vychozi: %(default)s")
    p.add_argument("--index", default="0-9", help="pary, napr. 0-9 nebo 0,3,5, vychozi: %(default)s")
    p.add_argument("--fit-suffix", default="", help="pripona fit_<i><suffix> z fit_stl.py")
    p.add_argument("--fit-suffix-b", help="pripona fitu kamery B, kdyz jsou obe kamery v jedne slozce; vychozi: jako A")
    p.add_argument("--weight-z0", type=float, default=800, help="vychozi: %(default)s")
    p.add_argument("--model", type=Path, default=F.ROOT / "test_object" / "test_object_model.stl")
    p.add_argument("--samples", type=int, default=40000)
    p.add_argument("--suffix", default="", help="pripona vystupu")
    return p.parse_args()


def parse_index(s):
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


def rot_angle(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))))


def mean_rotation(Rs):
    U, _, Vt = np.linalg.svd(sum(Rs))
    R = U @ Vt
    if np.linalg.det(R) < 0:
        R = U @ np.diag([1, 1, -1]) @ Vt
    return R


def load_fit(folder, i, suffix):
    rep = json.loads((folder / "results" / f"fit_{i:03d}{suffix}.json").read_text(encoding="utf-8"))
    npz = np.load(folder / "results" / f"fit_{i:03d}{suffix}_points.npz")
    R = np.array(rep["fit"]["rotation_model_to_camera"])
    t = np.array(rep["fit"]["translation_mm"])
    return R, t, npz["xyz"][npz["label"] == 4]


def symmetries(c):
    """Soumernosti modelu: (S, posun) tak, ze X' = S X + s = S (X - c) + c."""
    out = []
    for name, S in (("id", np.eye(3)), ("x180", np.diag([1., -1, -1])), ("y180", np.diag([-1., 1, -1])),
                    ("z180", np.diag([-1., -1, 1]))):
        out.append((name, S, c - S @ c))
    return out


def compose_sym(R, t, S, s):
    """Poloha modelu po soumernosti: X_cam = R (S X + s) + t."""
    return R @ S, R @ s + t


def main():
    args = parse_args()
    idx = parse_index(args.index)
    calib = json.loads(args.calib.read_text(encoding="utf-8"))["vysledek"]
    R_d, t_d = np.array(calib["R_B_do_A"]), np.array(calib["t_B_do_A_mm"])
    tri = F.load_stl(args.model)
    v = tri.reshape(-1, 3)
    c = (v.min(0) + v.max(0)) / 2
    probe = np.array([c, [c[0], v[:, 1].min(), c[2]], [c[0], v[:, 1].max(), c[2]]])  # stred a konce modelu

    # 1) kalibrace z bloku
    per = []
    fits = {}
    for i in idx:
        Ra, ta, pa = load_fit(args.folder_a, i, args.fit_suffix)
        Rb, tb, pb = load_fit(args.folder_b, i, args.fit_suffix if args.fit_suffix_b is None else args.fit_suffix_b)
        # A: soumerna varianta nejblizsi prvnimu paru (fity jednotlivych paru muzou skoncit otocene o 180 st)
        if per:
            Ra, ta = min((compose_sym(Ra, ta, S, s) for _, S, s in symmetries(c)),
                         key=lambda p: rot_angle(fits[idx[0]][0].T @ p[0]))
        best = None
        for name, S, s in symmetries(c):
            Rb2, tb2 = compose_sym(Rb, tb, S, s)
            R_ab = Ra @ Rb2.T
            t_ab = ta - R_ab @ tb2
            ang = rot_angle(R_d.T @ R_ab)
            if best is None or ang < best[0]:
                best = (ang, name, R_ab, t_ab, Rb2, tb2)
        ang, name, R_ab, t_ab, Rb, tb = best
        fits[i] = (Ra, ta, pa, Rb, tb, pb)  # poloha B po soumernosti nejblizsi A
        # bod bloku v B (podle fitu B) prevedeny do A kalibraci z bloku a z desky
        Xb = probe @ Rb.T + tb
        d_place = np.linalg.norm((Xb @ R_ab.T + t_ab) - (Xb @ R_d.T + t_d), axis=1)
        per.append({"index": i, "soumernost": name, "R_B_do_A": R_ab, "t_B_do_A_mm": t_ab,
                    "rozdil_t_mm": float(np.linalg.norm(t_ab - t_d)), "rozdil_R_st": ang,
                    "rozdil_v_miste_bloku_mm": d_place})
        print(f"par {i}: soumernost {name}, rozdil od desky: t {np.linalg.norm(t_ab - t_d):.1f} mm, "
              f"R {ang:.3f} st, v miste bloku stred/konce {d_place.round(1)} mm")
    R_b = mean_rotation([p["R_B_do_A"] for p in per])
    t_b = np.mean([p["t_B_do_A_mm"] for p in per], axis=0)
    Xb_mean = probe @ np.mean([fits[i][3] for i in idx], axis=0).T + np.mean([fits[i][4] for i in idx], axis=0)
    blok = {
        "R_B_do_A": R_b.round(6).tolist(), "t_B_do_A_mm": t_b.round(2).tolist(),
        "rozptyl_paru_t_mm_1sigma": round(float(np.sqrt(np.mean([np.sum((p["t_B_do_A_mm"] - t_b) ** 2) for p in per]))), 2),
        "rozptyl_paru_R_st_1sigma": round(float(np.sqrt(np.mean([rot_angle(R_b.T @ p["R_B_do_A"]) ** 2 for p in per]))), 3),
        "rozdil_od_desky_t_mm": round(float(np.linalg.norm(t_b - t_d)), 2),
        "rozdil_od_desky_R_st": round(rot_angle(R_d.T @ R_b), 3),
        "rozdil_od_desky_v_miste_bloku_mm": np.linalg.norm((Xb_mean @ R_b.T + t_b) - (Xb_mean @ R_d.T + t_d), axis=1).round(2).tolist(),
    }
    print("kalibrace z bloku (prumer paru):", json.dumps(blok, ensure_ascii=False))

    # 2) spojeny fit
    R_use, t_use = (R_d, t_d) if args.calib_use == "deska" else (R_b, t_b)
    model, normals = F.sample_surface(tri, args.samples)
    merged = []
    for i in idx:
        Ra, ta, pa, Rb, tb, pb = fits[i]
        pb_a = pb @ R_use.T + t_use
        pts = np.r_[pa, pb_a]
        cam = np.r_[np.zeros(len(pa), int), np.ones(len(pb), int)]
        zown = np.r_[pa[:, 2], pb[:, 2]]  # vzdalenost od vlastni kamery
        pw = (args.weight_z0 / zown) ** 2 if args.weight_z0 > 0 else None
        R, t = Ra, ta
        for trim in TRIMS:
            R, t, r = F.icp(pts, model, normals, R, t, 30, trim, pw)
        inl = np.abs(r) < 5
        rec = {"index": i, "body_A": int(len(pa)), "body_B": int(len(pb)),
               "inlieru_pct": round(100 * float(inl.mean()), 1),
               "rms_mm": round(float(np.sqrt(np.mean(r[inl] ** 2))), 3), "R": R, "t": t}
        for k, nm in ((0, "A"), (1, "B")):
            m = inl & (cam == k)
            rec[f"median_rezidua_{nm}_mm"] = round(float(np.median(r[m])), 3)
            rec[f"rms_{nm}_mm"] = round(float(np.sqrt(np.mean(r[m] ** 2))), 3)
        merged.append(rec)
        print(f"spojeny fit par {i}: A {len(pa)} + B {len(pb)} bodu, do 5 mm {rec['inlieru_pct']} %, "
              f"RMS {rec['rms_mm']} mm (A {rec['rms_A_mm']}, B {rec['rms_B_mm']}), "
              f"median rezidua A {rec['median_rezidua_A_mm']:+.2f}, B {rec['median_rezidua_B_mm']:+.2f} mm")

    def repeat(poses):
        """Opakovatelnost polohy modelu: stred a konce (sigma 3D), natoceni (RMS od prumeru)."""
        Rm = mean_rotation([R for R, _ in poses])
        P = np.array([probe @ R.T + t for R, t in poses])  # pary x 3 body x 3
        sd = np.sqrt(np.mean(np.sum((P - P.mean(0)) ** 2, axis=2), axis=0))
        return {"stred_mm": round(float(sd[0]), 3), "konce_mm": [round(float(sd[1]), 3), round(float(sd[2]), 3)],
                "natoceni_st": round(float(np.sqrt(np.mean([rot_angle(Rm.T @ R) ** 2 for R, _ in poses]))), 3)}

    rep = {
        "A_samotna": repeat([(fits[i][0], fits[i][1]) for i in idx]),
        "B_samotna_v_A": repeat([(R_use @ fits[i][3], R_use @ fits[i][4] + t_use) for i in idx]),
        "spojeny": repeat([(m["R"], m["t"]) for m in merged]),
    }
    # rozdil polohy bloku: A samotna vs. B samotna (prevedena do A) vs. spojeny, v miste bloku
    Pa = np.mean([probe @ fits[i][0].T + fits[i][1] for i in idx], axis=0)
    Pb = np.mean([probe @ (R_use @ fits[i][3]).T + (R_use @ fits[i][4] + t_use) for i in idx], axis=0)
    Pm = np.mean([probe @ m["R"].T + m["t"] for m in merged], axis=0)
    shoda = {"A_vs_B_mm": np.linalg.norm(Pa - Pb, axis=1).round(2).tolist(),
             "A_vs_spojeny_mm": np.linalg.norm(Pa - Pm, axis=1).round(2).tolist(),
             "B_vs_spojeny_mm": np.linalg.norm(Pb - Pm, axis=1).round(2).tolist(),
             "pozn": "body: stred, konec y min, konec y max"}
    print("opakovatelnost (1 sigma):", json.dumps(rep, ensure_ascii=False))
    print("shoda polohy bloku (prumer paru), stred/konce:", json.dumps(shoda, ensure_ascii=False))

    def clean(d):
        return {k: (v.round(4).tolist() if isinstance(v, np.ndarray) else v) for k, v in d.items()}

    out = {"vstup": {"A": args.folder_a.name, "B": args.folder_b.name, "calib": str(args.calib),
                     "calib_pro_spojeny_fit": args.calib_use, "index": idx, "weight_z0": args.weight_z0},
           "kalibrace_deska": {"R_B_do_A": R_d.tolist(), "t_B_do_A_mm": t_d.tolist()},
           "kalibrace_blok": blok, "kalibrace_blok_pary": [clean(p) for p in per],
           "spojeny_fit": [clean(m) for m in merged], "opakovatelnost": rep, "shoda_poloh_bloku": shoda}
    dst = args.folder_a / "results" / f"fit_2cam{args.suffix}.json"
    dst.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Ulozeno: {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
