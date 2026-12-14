"""EXPERIMENTALNI: prehrani ulozeneho behu lokalizatorem a vyhodnoceni (spec .scratch/zivy-beh, ukol 02).

Zdroj okamziku z prehrani (tools/okamziky.py) dodava okamzik po okamziku 3D tecky A a B; lokalizator
(lokalizator.py, beze zmeny, model test_object/mesh_v2026_osy.stl) dostane jen je. Zdrojem je ulozeny zivy beh
(captures/<cas>_live_<nazev>/, docs/DATA.md) nebo video z 2026-12-11 (captures/20261211_170505_video_otaceni,
tecky z mezipameti results/tecky.npz).

Vyhodnoceni:
  - shoda poloh s ulozenymi vysledky ziveho behu (u videa z 2026-12-11 neni co porovnat; --porovnej video.json
    z detekce_live.py porovna s drivejsim prehranim);
  - nezavisla reference pro odhaleni falesne polohy: samostatna detekce (novy lokalizator bez pameti) na kazdem
    --detekce-krok okamziku, u videa z 2026-12-11 navic (b) = fit bez desky ze startu v dosavadni poloze videa
    (otaceni_video.json), jako detekce_live.py video; uspech do 5 mm a 1 st (modulo 180 st);
    u ziveho behu (b) neni: fit bez desky (lokalizator.fit_ze_startu) bezi i bez desky, ale potrebuje start
    nezavisly na lokalizatoru. U videa ho dava fit s deskou ChArUco na otocne stolicce (otaceni_video.json, pres
    serii 2026-12-11 svazany s polohou bloku); zivy beh desku ve scene nema a kamery se od 2026-12-11 pohnuly.
    Jiny automaticky start nezavisly neni: start z vysledku lokalizatoru nebo retezeni fitu od predchoziho
    okamziku je totez co sledovani. Nezavisla poloha u ziveho behu by byla jen rucni anotace rohu bloku
    (anotace.py, zatim jen pro serii a video) jako start (b) na vybranych okamzicich (docs/TASKS.md). Samostatna
    detekce je jedina automaticka reference: pozna falesnou polohu ze sledovani, ne chybu samotne detekce;
  - rozptyl polohy ve stani (cely beh nebo --stani od:do), pocty detekci, sledovani, "blok tu neni", ztrat;
  - casy (prehrani na serveru, u ziveho behu i ulozene), posun kamer v case a pocty tecek (vzory projektoru);
  - graf a obrazky vybranych okamziku (zacatek, stred, konec, nejhorsi, neshody) s obrysem modelu pres IR A a B.

Vystup do <data>/vystupy/<YYYYMMDD_HHMMSS>_prehrani_<slozka behu>/: prehrani.md, prehrani.json, prehrani.png,
obrazky/okamzik_<k>.png. Surova data se nemeni.

Spusteni:
  python tools/experimental/prehrani.py F:/beton_snimani/captures/20261211_170505_video_otaceni
  python tools/experimental/prehrani.py F:/beton_snimani/captures/20261211_170505_video_otaceni --snimku 30 --bez-obrazku
  python tools/experimental/prehrani.py F:/beton_snimani/captures/<cas>_live_stoji --stani 0:
  python tools/experimental/prehrani.py F:/beton_snimani/captures/<cas>_live_ruka --video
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
from calib_pair import mean_rotation, rot_angle  # noqa: E402
from lokalizator import DET, SLED, SYM, Lokalizator, fit_ze_startu, odchylka  # noqa: E402

import okamziky  # noqa: E402
from common import MODEL  # noqa: E402

TOL_MM, TOL_ST = 5.0, 1.0                    # uspech / falesna poloha: do 5 mm a 1 st (modulo 180 st)
SHODA_MM, SHODA_ST = 0.1, 0.05               # prehrana poloha = ulozena (jiny pocitac, zaokrouhleni)


def uspech(g):
    return g[0] <= TOL_MM and g[1] <= TOL_ST


def poloha(v):
    """(R, t) z ulozeneho / prehraneho vysledku (dict) nebo None."""
    return (np.asarray(v["R"], float), np.asarray(v["t"], float)) if v and v.get("nalezen") else None


# ---------- vypocty nad polohami ----------

def rozptyl_polohy(polohy):
    """Rozptyl poloh [(R, t)] kolem prumerne polohy (stani): stred (t) v mm, natoceni ve st, modulo soumerna
    poloha (kazda poloha se nejdriv otoci k prvni)."""
    R0 = polohy[0][0]
    Rs = [R if rot_angle(R0.T @ R) <= rot_angle(R0.T @ (R @ SYM)) else R @ SYM for R, _ in polohy]
    ts = np.array([np.asarray(t, float) for _, t in polohy])
    Rm, tm = mean_rotation(Rs), ts.mean(0)
    d = np.linalg.norm(ts - tm, axis=1)
    u = np.array([rot_angle(Rm.T @ R) for R in Rs])
    return {"okamziku": len(polohy), "stred_rms_mm": float(np.sqrt((d ** 2).mean())), "stred_max_mm": float(d.max()),
            "natoceni_rms_st": float(np.sqrt((u ** 2).mean())), "natoceni_max_st": float(u.max()),
            "rozsah_xyz_mm": (ts.max(0) - ts.min(0)).round(2).tolist()}


def rozdil_presne(p, q):
    """(stred mm, natoceni st) jako odchylka(), ale uhel pres Rodrigues: arccos stopy u malych uhlu a R
    zaokrouhlene na 6 mist (drivejsi video.json) dava az ~0,05 st sumu."""
    return min(((float(np.linalg.norm(p[1] - q[1])),
                 float(np.degrees(np.linalg.norm(cv2.Rodrigues(R.T @ q[0])[0])))) for R in (p[0], p[0] @ SYM)),
               key=lambda g: g[1])


def shoda_s_ulozenym(prehrany, ulozeny):
    """Porovnani prehranych vysledku s ulozenymi po okamzicich: shoda = stejne nalezen a druh a poloha do
    SHODA_MM / SHODA_ST. Vraci pocty, indexy neshod a nejvetsi rozdil poloh."""
    neshody, mm, st = [], [0.0], [0.0]
    for k, (p, u) in enumerate(zip(prehrany, ulozeny)):
        ok = p["nalezen"] == u["nalezen"] and p["druh"] == u["druh"]
        if ok and p["nalezen"]:
            g = rozdil_presne(poloha(p), poloha(u))
            mm.append(g[0])
            st.append(g[1])
            ok = g[0] <= SHODA_MM and g[1] <= SHODA_ST
        if not ok:
            neshody.append(k)
    return {"okamziku": len(prehrany), "shodnych": len(prehrany) - len(neshody), "neshody": neshody,
            "max_mm": max(mm), "max_st": max(st)}


# ---------- vypocty v pracovnich procesech ----------

G = {}


def init_lok(model_path, kalibrace):
    cv2.setNumThreads(1)
    G["lok"] = Lokalizator(model_path, kalibrace["R_B_do_A"], kalibrace["t_B_do_A_mm"])


def samostatna_detekce(job):
    """Detekce bez pameti (novy lokalizator): nezavisla reference pro odhaleni falesne polohy."""
    k, a, b = job
    G["lok"].zapomen()
    t1 = time.perf_counter()
    v = G["lok"].lokalizuj(a, b)
    return k, okamziky.vysledek_json(v), time.perf_counter() - t1


def fit_b(job):
    """(b) pro video z 2026-12-11: fit bez desky ze startu v dosavadni poloze videa."""
    k, a, b, R0, t0 = job
    lok = G["lok"]
    R, t, _ = fit_ze_startu(lok.model, lok.Rc, lok.tc, a, b, R0, t0)
    return k, R, t


# ---------- prehrani ----------

def reference_videa(zdroj, ok):
    """Dosavadni fit videa z 2026-12-11 (otaceni_video.json, s deskou) po okamzicich; parovani se musi shodovat."""
    ref = json.loads((zdroj.slozka / "results" / "otaceni_video.json").read_text(encoding="utf-8"))["snimky"]
    for o in ok:
        assert (ref[o.index]["index"], ref[o.index]["index_B"]) == (o.snimky["A"], o.snimky["B"]), \
            f"parovani okamziku {o.index} nesouhlasi s otaceni_video.json"
    return [(np.array(ref[o.index]["R"]), np.array(ref[o.index]["t"])) for o in ok]


def prehraj(args):
    slozka = Path(args.slozka).resolve()
    data = args.data or slozka.parent.parent
    zdroj = okamziky.prehrani(slozka)
    model_path = data / MODEL
    ulozeny_model = (zdroj.meta.get("lokalizator") or {}).get("model")
    if ulozeny_model and Path(ulozeny_model).name != model_path.name:
        print(f"POZOR: zivy beh pouzil model {ulozeny_model}, prehrava se s {model_path}")
    out = data / "vystupy" / f"{datetime.now():%Y%m%d_%H%M%S}_prehrani_{slozka.name}"
    out.mkdir(parents=True)
    t0 = time.time()
    ok = list(zdroj.okamziky(args.snimku or None))
    n = len(ok)
    print(f"{slozka.name}: {zdroj.druh}, {n} okamziku nacteno za {time.time() - t0:.0f} s, kalibrace "
          f"{zdroj.kalibrace_zdroj}", flush=True)
    ref_v = reference_videa(zdroj, ok) if zdroj.druh == "video_20261211" else None

    with ProcessPoolExecutor(args.workers, initializer=init_lok, initargs=(str(model_path), zdroj.kalibrace)) as pool:
        # nezavisle reference paralelne, dokoncene pred prehravanim, aby nezkreslovaly cas prehravani
        ref_b = ({k: (R, t) for k, R, t in pool.map(fit_b, [(k, o.a, o.b, *ref_v[k]) for k, o in enumerate(ok)],
                                                     chunksize=8)} if ref_v else {})
        det = ({k: (v, dt) for k, v, dt in pool.map(samostatna_detekce, [(k, ok[k].a, ok[k].b) for k in
                                                                        range(0, n, args.detekce_krok)])}
               if args.detekce_krok > 0 else {})
    print(f"reference hotove: (b) {len(ref_b)}, samostatnych detekci {len(det)} ({time.time() - t0:.0f} s)", flush=True)

    cv2.setNumThreads(1)
    lok = Lokalizator(model_path, zdroj.kalibrace["R_B_do_A"], zdroj.kalibrace["t_B_do_A_mm"])
    rows = []
    t1 = time.time()
    for k, o in enumerate(ok):                          # prehravani: lokalizator dostane jen tecky okamziku
        t2 = time.perf_counter()
        v = lok.lokalizuj(o.a, o.b)
        dt = time.perf_counter() - t2
        vj = okamziky.vysledek_json(v)
        row = {"okamzik": k, "index": o.index, "snimky": o.snimky, "cas_ms": o.cas_ms, "posun_ms": o.posun_ms,
               "tecek": {"A": len(o.a), "B": len(o.b)}, **vj, "cas_s": round(dt, 3)}
        if o.vysledek is not None:
            row["ulozeny"] = o.vysledek
            row["cas_zivy_s"] = o.zaznam.get("cas_lokalizace_s")
        if k in ref_b:
            row["ref_b_od_ref"] = [round(x, 2) for x in odchylka(ref_b[k], ref_v[k])]
            if v.nalezen:
                g = odchylka((v.R, v.t), ref_b[k])
                row.update(od_b=[round(x, 2) for x in g], ok_b=uspech(g))
        if k in det:
            d, ddt = det[k]
            row["detekce_samostatna"] = {"nalezen": d["nalezen"], "cas_s": round(ddt, 2), "R": d["R"], "t": d["t"],
                                         "kvalita": d["kvalita"]}
            if v.nalezen and d["nalezen"]:
                g = odchylka((v.R, v.t), poloha(d))
                row.update(od_det=[round(x, 2) for x in g], ok_det=uspech(g))
            if k in ref_b and d["nalezen"]:
                row["det_od_b"] = [round(x, 2) for x in odchylka(poloha(d), ref_b[k])]
        rows.append(row)
        if k % 100 == 0 or v.druh == "detekce" or not row.get("ok_b", True) or not row.get("ok_det", True):
            print(f"okamzik {k:4d}  {v.druh:9s} {'nalezen' if v.nalezen else 'NENALEZEN'}  {dt:5.2f} s  "
                  f"od (b) {row.get('od_b')}  od det {row.get('od_det')}  bodu {v.kvalita.get('bodu')}", flush=True)
    cas_prehrani = time.time() - t1
    print(f"prehrano {n} okamziku za {cas_prehrani:.0f} s", flush=True)

    souhrn = souhrn_behu(zdroj, rows, args)
    souhrn["cas_prehrani_s"] = round(cas_prehrani, 1)
    if args.porovnej:
        driv = json.loads(Path(args.porovnej).read_text(encoding="utf-8"))["snimky"]
        souhrn["porovnani_s_drivejsim"] = dict(shoda_s_ulozenym(rows, driv[:n]), soubor=str(args.porovnej))
    text = zprava(slozka, zdroj, rows, souhrn, args)
    (out / "prehrani.md").write_text(text, encoding="utf-8")
    (out / "prehrani.json").write_text(json.dumps({
        "parametry": {"slozka": str(slozka), "zdroj": zdroj.druh, "kalibrace": zdroj.kalibrace_zdroj,
                      "model": str(model_path), "okamziku": n, "detekce_krok": args.detekce_krok,
                      "stani": args.stani, "detekce": DET, "sledovani": SLED, "tolerance_mm_st": [TOL_MM, TOL_ST],
                      "shoda_mm_st": [SHODA_MM, SHODA_ST]},
        "souhrn": souhrn, "okamziky": rows}, indent=0, default=okamziky._json), encoding="utf-8")
    graf(rows, slozka.name, out / "prehrani.png", souhrn["posun_ms"]["pasmo"])
    print(text)
    if not args.bez_obrazku or args.video:
        kresli(data, zdroj, ok, rows, range(n) if args.video else vyber(rows), out / "obrazky", args.workers)
    if args.video:
        video(out / "obrazky", ok, out / f"{slozka.name}.mp4")
    print(f"vystup: {out}")
    return souhrn


def podezrele(r):
    """Okamzik, kde lokalizator nesouhlasi s nezavislou referenci: falesna poloha proti (b), nebo neshoda se
    samostatnou detekci (obe nalezly jinde, nebo jen jedna z nich nalezla)."""
    if r.get("ok_b") is False:
        return "falesna poloha proti (b)"
    d = r.get("detekce_samostatna")
    if d is None:
        return None
    if r["nalezen"] and d["nalezen"] and not r["ok_det"]:
        return "jinde nez samostatna detekce"
    if r["nalezen"] and not d["nalezen"]:
        return "samostatna detekce nenasla"
    if not r["nalezen"] and d["nalezen"]:
        return "jen samostatna detekce nasla"
    return None


def useky(rows, druh):
    """Souvisle useky okamziku, kde plati podminka druh(r): [(od, do)]."""
    out, start = [], None
    for r in rows + [None]:
        if r is not None and druh(r):
            start = r["okamzik"] if start is None else start
        elif start is not None:
            out.append((start, (r["okamzik"] if r else rows[-1]["okamzik"] + 1) - 1))
            start = None
    return out


def pasmo_behu(meta):
    """Pasmo |posunu| kamer (min, max) ms, se kterym zivy beh pracoval (meta.zivy_beh.pasmo_ms); None, kdyz se
    posun pri behu nenastavoval (--sync-pasmo vyp). Bez zaznamu (video z 2026-12-11) vychozi SYNC_PASMO_MS."""
    from common import SYNC_PASMO_MS
    zb = meta.get("zivy_beh")
    if zb is not None and "pasmo_ms" in zb:
        return None if zb["pasmo_ms"] is None else [float(x) for x in zb["pasmo_ms"]]
    return list(SYNC_PASMO_MS)


def souhrn_behu(zdroj, rows, args):
    from sync_kamer import hardwarove_casy, trida_vzoru
    n = len(rows)
    found = [r for r in rows if r["nalezen"]]
    det = [r for r in rows if r["druh"] == "detekce"]
    sled = [r for r in rows if r["druh"] == "sledovani"]
    s = {"okamziku": n, "nalezeno": len(found), "nenalezeno": n - len(found),
         "detekci": len(det), "detekci_uspesnych": sum(r["nalezen"] for r in det), "sledovani": len(sled),
         "ztrat_sledovani": sum("sledovani_ztraceno" in r["kvalita"] for r in rows),
         "okamziky_detekci": [r["okamzik"] for r in det][:50],
         "useky_nenalezeno": useky(rows, lambda r: not r["nalezen"])[:50]}
    if any("ref_b_od_ref" in r for r in rows):
        s["b"] = {"uspech": sum(r.get("ok_b", False) for r in rows),
                  "falesne": [r["okamzik"] for r in found if r.get("ok_b") is False],
                  "od_b_max": [max((r["od_b"][j] for r in found), default=0) for j in (0, 1)],
                  "od_b_median": [float(np.median([r["od_b"][j] for r in found])) if found else 0 for j in (0, 1)],
                  "vykyvy_reference": [r["okamzik"] for r in rows if not uspech(r["ref_b_od_ref"])]}
    sd = [r for r in rows if "detekce_samostatna" in r]
    if sd:
        sdn = [r for r in sd if r["detekce_samostatna"]["nalezen"]]
        s["samostatna_detekce"] = {
            "okamziku": len(sd), "nalezeno": len(sdn),
            "shoda_s_lokalizatorem": sum(r.get("ok_det", False) for r in sd),
            "podezrele": {r["okamzik"]: podezrele(r) for r in sd if podezrele(r)},
            "cas_median_s": float(np.median([r["detekce_samostatna"]["cas_s"] for r in sd]))}
        if any("det_od_b" in r for r in sd):
            s["samostatna_detekce"]["proti_b_uspech"] = sum(uspech(r["det_od_b"]) for r in sd if "det_od_b" in r)
    uloz = [r for r in rows if "ulozeny" in r]
    if uloz:
        s["shoda_s_ulozenym"] = shoda_s_ulozenym(uloz, [r["ulozeny"] for r in uloz])
    od, do = (args.stani.split(":") + [""])[:2] if args.stani else ("", "")
    stani = [r for r in rows[int(od or 0):int(do) if do else n] if r["nalezen"]]
    if len(stani) >= 2:
        s["rozptyl_stani"] = dict(rozptyl_polohy([poloha(r) for r in stani]), useky=args.stani or "cely beh")

    def cas(rr, f, key="cas_s"):
        x = [r[key] for r in rr if r.get(key) is not None]
        return round(float(f(x)), 3) if x else None
    s["cas_s"] = {"detekce_median": cas(det, np.median), "detekce_max": cas(det, np.max),
                  "sledovani_median": cas(sled, np.median),
                  "sledovani_p95": cas(sled, lambda x: np.percentile(x, 95)), "sledovani_max": cas(sled, np.max)}
    if uloz:
        s["cas_zivy_s"] = {"median": cas(uloz, np.median, "cas_zivy_s"), "max": cas(uloz, np.max, "cas_zivy_s")}
    ta = np.array([r["cas_ms"]["A"] for r in rows])
    if n >= 2:
        s["delka_behu_s"] = round(float((ta[-1] - ta[0]) / 1000), 1)
        s["okamziku_za_s"] = round(float((n - 1) / max(s["delka_behu_s"], 1e-3)), 2)
    p = np.array([r["posun_ms"] for r in rows])
    hw = hardwarove_casy(zdroj.meta, zdroj.serials)
    pasmo = pasmo_behu(zdroj.meta)
    s["posun_ms"] = {"min": float(p.min()), "max": float(p.max()), "median": float(np.median(p)),
                     "mimo_pasmo": None if pasmo is None else
                     int(((np.abs(p) < pasmo[0]) | (np.abs(p) > pasmo[1])).sum()),
                     "pasmo": pasmo, "hardwarove_casy": hw}
    tridy = [trida_vzoru(x) if hw else "nezname" for x in p]
    s["vzory"] = {t: tridy.count(t) for t in ("oba", "castecne", "jen_vlastni", "nezname")}
    s["tecek"] = {role: {"min": int(min(r["tecek"][role] for r in rows)),
                         "median": float(np.median([r["tecek"][role] for r in rows]))} for role in "AB"}
    return s


def zprava(slozka, zdroj, rows, s, args):
    n = s["okamziku"]
    L = [f"# Prehrani behu {slozka.name} ({time.strftime('%Y-%m-%d %H:%M')})", "",
         f"Zdroj okamziku: {zdroj.druh}, {n} okamziku, kalibrace A-B `{zdroj.kalibrace_zdroj}`, model "
         f"`{MODEL.as_posix()}`. Jeden lokalizator pro cely beh, dostava jen tecky A a B okamziku (parametry beze "
         "zmeny, viz prehrani.json).", "", "## Souhrn", "",
         f"- Nalezeno {s['nalezeno']} z {n}, blok tu neni {s['nenalezeno']}; detekci {s['detekci']} (uspesnych "
         f"{s['detekci_uspesnych']}, okamziky {s['okamziky_detekci']}), sledovani {s['sledovani']}, ztrat sledovani "
         f"{s['ztrat_sledovani']}.",
         f"- Useky \"blok tu neni\" (od, do): {s['useky_nenalezeno'] or 'zadne'}."]
    if "shoda_s_ulozenym" in s:
        q = s["shoda_s_ulozenym"]
        L.append(f"- Shoda s ulozenymi vysledky ziveho behu: {q['shodnych']} z {q['okamziku']} (do {SHODA_MM} mm / "
                 f"{SHODA_ST} st, stejny druh), max rozdil {q['max_mm']:.3f} mm / {q['max_st']:.3f} st, neshody "
                 f"{q['neshody'][:30]}.")
    if "porovnani_s_drivejsim" in s:
        q = s["porovnani_s_drivejsim"]
        L.append(f"- Shoda s drivejsim prehranim `{q['soubor']}`: {q['shodnych']} z {q['okamziku']}, max rozdil "
                 f"{q['max_mm']:.3f} mm / {q['max_st']:.3f} st, neshody {q['neshody'][:30]}.")
    if "b" in s:
        b = s["b"]
        L.append(f"- Proti (b) (fit bez desky ze startu v dosavadni poloze videa): uspech {b['uspech']} z {n}, "
                 f"falesne polohy {len(b['falesne'])} {b['falesne'][:30]}; od (b) median {b['od_b_median'][0]:.2f} mm "
                 f"/ {b['od_b_median'][1]:.2f} st, max {b['od_b_max'][0]:.2f} mm / {b['od_b_max'][1]:.2f} st; vykyvy "
                 f"reference {b['vykyvy_reference']}.")
    if "samostatna_detekce" in s:
        d = s["samostatna_detekce"]
        L.append(f"- Samostatna detekce (bez pameti) na kazdem {args.detekce_krok}. okamziku: {d['okamziku']}, "
                 f"nalezla {d['nalezeno']}, shoda s lokalizatorem do {TOL_MM:g} mm / {TOL_ST:g} st "
                 f"{d['shoda_s_lokalizatorem']}" + (f", proti (b) uspech {d['proti_b_uspech']}"
                                                    if "proti_b_uspech" in d else "") +
                 f"; cas median {d['cas_median_s']:.1f} s (soubezne procesy). Podezrele okamziky "
                 f"{len(d['podezrele'])}: {dict(list(d['podezrele'].items())[:30])}.")
    if "rozptyl_stani" in s:
        r = s["rozptyl_stani"]
        L.append(f"- Rozptyl polohy ve stani ({r['useky']}, {r['okamziku']} nalezenych okamziku): stred RMS "
                 f"{r['stred_rms_mm']:.2f} mm, max {r['stred_max_mm']:.2f} mm, rozsah xyz {r['rozsah_xyz_mm']} mm; "
                 f"natoceni RMS {r['natoceni_rms_st']:.3f} st, max {r['natoceni_max_st']:.3f} st.")
    c = s["cas_s"]
    L.append(f"- Cas na okamzik pri prehrani (1 jadro): detekce median {c['detekce_median']} s, max "
             f"{c['detekce_max']} s; sledovani median {c['sledovani_median']} s, 95. percentil {c['sledovani_p95']} s, "
             f"max {c['sledovani_max']} s; prehrani celkem {s['cas_prehrani_s']} s.")
    if "cas_zivy_s" in s:
        L.append(f"- Cas lokalizace v zivem behu: median {s['cas_zivy_s']['median']} s, max {s['cas_zivy_s']['max']} s.")
    if "okamziku_za_s" in s:
        L.append(f"- Delka behu {s['delka_behu_s']} s, {s['okamziku_za_s']} okamziku za sekundu.")
    p = s["posun_ms"]
    mimo = (f"mimo pasmo {p['pasmo']} ms: {p['mimo_pasmo']}" if p["pasmo"] is not None else
            "posun se pri behu nenastavoval (--sync-pasmo vyp), pasmo neplati")
    L.append(f"- Posun kamer B - A: {p['min']:+.2f} .. {p['max']:+.2f} ms (median {p['median']:+.2f}), {mimo}; "
             f"hardwarove casy: {p['hardwarove_casy']}. Vzory projektoru podle posunu: {s['vzory']} (pocty tecek "
             f"v levem IR podle tridy: python tools/sync_kamer.py vzory {slozka.name}). 3D tecek A min "
             f"{s['tecek']['A']['min']} median {s['tecek']['A']['median']:.0f}, B min {s['tecek']['B']['min']} median "
             f"{s['tecek']['B']['median']:.0f}.")
    return "\n".join(L) + "\n"


def graf(rows, nazev, path, pasmo=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    k = np.array([r["okamzik"] for r in rows])
    fig, ax = plt.subplots(5, 1, figsize=(14, 13), sharex=True)
    for j, (a, tol, unit) in enumerate(((ax[0], TOL_MM, "stred [mm]"), (ax[1], TOL_ST, "natoceni [st]"))):
        for key, lab in (("od_b", "od (b)"), ("od_det", "od samostatne detekce")):
            y = [r[key][j] if key in r else np.nan for r in rows]
            if not np.all(np.isnan(y)):
                a.plot(k, y, ".-", ms=2, lw=0.6, label=lab)
        a.axhline(tol, color="r", lw=0.8)
        a.set(ylabel=unit)
        a.legend(fontsize=8)
        a.grid(alpha=0.3)
    stav = [2 if r["druh"] == "detekce" and r["nalezen"] else 1 if r["nalezen"] else 0 for r in rows]
    ax[2].plot(k, stav, drawstyle="steps-mid")
    ax[2].set(yticks=[0, 1, 2], yticklabels=["blok tu neni", "sledovani", "detekce"])
    ax[2].grid(alpha=0.3)
    ax[3].plot(k, [r["posun_ms"] for r in rows], ".", ms=2)
    if pasmo is not None:                               # povolene |posun|: dva pruhy (min..max)
        for z in (-1, 1):
            ax[3].axhspan(z * pasmo[0], z * pasmo[1], color="green", alpha=0.08)
    ax[3].set(ylabel="posun B - A [ms]")
    ax[3].grid(alpha=0.3)
    ax3 = ax[3].twinx()
    ax3.plot(k, [r["tecek"]["A"] for r in rows], lw=0.6, color="C1", label="3D tecek A")
    ax3.plot(k, [r["tecek"]["B"] for r in rows], lw=0.6, color="C2", label="3D tecek B")
    ax3.set(ylabel="3D tecek")
    ax3.legend(fontsize=8, loc="lower right")
    ax[4].plot(k, [r["cas_s"] for r in rows], ".", ms=2, label="prehrani")
    if any(r.get("cas_zivy_s") for r in rows):
        ax[4].plot(k, [r.get("cas_zivy_s") or np.nan for r in rows], ".", ms=2, label="zivy beh")
    ax[4].set(ylabel="cas lokalizace [s]", xlabel="okamzik", yscale="log")
    ax[4].legend(fontsize=8)
    ax[4].grid(alpha=0.3)
    fig.suptitle(f"Prehrani {nazev}: odchylka od nezavisle reference, druh vysledku, posun kamer a tecky, cas")
    fig.tight_layout()
    fig.savefig(path, dpi=100)


def vyber(rows):
    """Okamziky na obrazky: zacatek, stred, konec, 3 nejhorsi (odchylka od reference vztazena k toleranci),
    prvnich 20 podezrelych, prvnich 10 detekci a 10 zacatku useku "blok tu neni"."""
    n = len(rows)

    def horsi(r):
        g = r.get("od_b") or r.get("od_det")
        return max(g[0] / TOL_MM, g[1] / TOL_ST) if g else -1
    worst = sorted((r for r in rows if r["nalezen"]), key=lambda r: -horsi(r))[:3]
    return sorted({0, n // 2, n - 1, *(r["okamzik"] for r in worst),
                   *[r["okamzik"] for r in rows if podezrele(r)][:20],
                   *[r["okamzik"] for r in rows if r["druh"] == "detekce"][:10],
                   *[a for a, _ in useky(rows, lambda r: not r["nalezen"])][:10]})


def kresli(data, zdroj, ok, rows, okamziky_k, out, workers):
    """Obrys modelu z lokalizatoru pres IR obraz A a B vybranych okamziku (obrazek() z detekce_live.py)."""
    import otaceni_grafika as GR
    from common import geometrie_kamer
    from detekce_live import obrazek
    _, geo = geometrie_kamer(zdroj.meta)
    polohy = [{"R": r["R"], "t": r["t"]} for r in rows if r["nalezen"]]
    origin = (GR.origins(polohy, zdroj.kalibrace, geo, np.zeros(3)) if polohy else
              {role: ((1280 - GR.CROP[0]) // 2, (800 - GR.CROP[1]) // 2) for role in "AB"})
    zaklad = {"model": str(data / MODEL), "calib": zdroj.kalibrace, "geo": geo, "origin": origin}
    jobs = []
    for k in okamziky_k:
        r, o, q = rows[k], ok[k], rows[k]["kvalita"]
        stav = podezrele(r) or ("OK" if r["nalezen"] else "BLOK TU NENI")
        ref = (f", od (b) {r['od_b']}" if "od_b" in r else "") + (f", od sam. detekce {r['od_det']}"
                                                                  if "od_det" in r else "")
        t1 = f"okamzik {k} ({r['druh']}): {stav}{ref}"
        t2 = (f"cas {r['cas_s']:.2f} s, bodu {q.get('bodu')}, do 5 mm {q.get('do5mm_pct')} % ({q.get('bodu5')}), "
              f"RMS {q.get('rms_mm')} mm, posun {r['posun_ms']:+.2f} ms, tecek {r['tecek']['A']}/{r['tecek']['B']}")
        jobs.append(dict(zaklad, img={role: o.ir_cesta(role) for role in "AB"}, xyz={"A": o.a, "B": o.b},
                         R=r["R"], t=r["t"], text=[t1, t2], gain=3.0, out=out / f"okamzik_{k:04d}.png"))
    out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max(1, min(workers, len(jobs)))) as pool:
        for path in pool.map(obrazek, jobs):
            print(f"obrazek {path}", flush=True)


def video(slozka_obrazku, ok, cesta, fps=10):
    """Video z obrazku vsech okamziku v realnem case: kazdy okamzik je videt az do casu dalsiho (cas kamery A),
    posledni 2 s. Snimkovani videa fps."""
    import cv2
    casy = [o.cas_ms["A"] / 1000.0 for o in ok]
    trvani = [max(b - a, 1.0 / fps) for a, b in zip(casy, casy[1:])] + [2.0]
    zapis, opakovani = None, 0.0
    for k, dt in enumerate(trvani):
        img = cv2.imread(str(slozka_obrazku / f"okamzik_{k:04d}.png"))
        if zapis is None:
            zapis = cv2.VideoWriter(str(cesta), cv2.VideoWriter_fourcc(*"mp4v"), fps, (img.shape[1], img.shape[0]))
        opakovani += dt * fps
        for _ in range(int(opakovani)):
            zapis.write(img)
        opakovani -= int(opakovani)
    zapis.release()
    print(f"video {cesta} ({sum(trvani):.1f} s)", flush=True)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("slozka", type=Path, help="slozka behu v captures/ (zivy beh nebo video z 2026-12-11)")
    p.add_argument("--data", type=Path, default=None,
                   help="koren s test_object/ a vystupy/, vychozi: dve urovne nad slozkou behu")
    p.add_argument("--snimku", type=int, default=0, help="jen prvnich N okamziku (rychla zkouska), vychozi vsechny")
    p.add_argument("--detekce-krok", type=int, default=1,
                   help="samostatna detekce na kazdem N-tem okamziku (0 = ne), vychozi: %(default)s")
    p.add_argument("--stani", default="", help="okamziky ve stani pro rozptyl polohy 'od:do' (jako python rez), "
                                               "vychozi cely beh")
    p.add_argument("--porovnej", type=Path, default=None,
                   help="video.json z detekce_live.py video: porovnat polohy po okamzicich s drivejsim prehranim")
    p.add_argument("--bez-obrazku", action="store_true", help="jen cisla, bez obrazku")
    p.add_argument("--video", action="store_true",
                   help="obrazky vsech okamziku a video <slozka behu>.mp4 v realnem case (okamzik drzi do dalsiho)")
    p.add_argument("--workers", type=int, default=60, help="vychozi: %(default)s")
    return p.parse_args()


if __name__ == "__main__":
    prehraj(parse_args())
