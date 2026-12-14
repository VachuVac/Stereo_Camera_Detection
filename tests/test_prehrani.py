"""Vyhodnoceni prehraneho behu (tools/experimental/prehrani.py): pomocne vypocty nad polohami.

Spusteni: BETON_DATA=F:/beton_snimani python -m pytest tests -q (bez dat se testy na zaznamu preskoci)
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "experimental"))
import prehrani as P  # noqa: E402


def rz(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def test_rozptyl_ve_stani_v_mm_a_stupnich_kolem_prumerne_polohy():
    t0 = np.array([0.0, 0.0, 900.0])
    polohy = [(rz(0.2), t0 + [1, 0, 0]), (rz(-0.2), t0 - [1, 0, 0])]
    r = P.rozptyl_polohy(polohy)
    assert r["okamziku"] == 2
    assert r["stred_max_mm"] == pytest.approx(1.0, abs=1e-6)
    assert r["stred_rms_mm"] == pytest.approx(1.0, abs=1e-6)
    assert r["natoceni_max_st"] == pytest.approx(0.2, abs=1e-6)


def test_rozptyl_nezalezi_na_soumerne_poloze():
    t0 = np.array([0.0, 0.0, 900.0])
    sym = np.diag([-1.0, -1.0, 1.0])                  # 180 st kolem svisle osy modelu
    polohy = [(rz(0.1), t0), (rz(-0.1) @ sym, t0)]
    assert P.rozptyl_polohy(polohy)["natoceni_max_st"] == pytest.approx(0.1, abs=1e-6)


def test_shoda_s_ulozenym_vysledkem_hlasi_rozdily():
    R, t = np.eye(3), [0.0, 0.0, 900.0]
    ulozeny = [{"nalezen": True, "druh": "detekce", "R": R.tolist(), "t": t},
               {"nalezen": True, "druh": "sledovani", "R": R.tolist(), "t": t},
               {"nalezen": False, "druh": "detekce", "R": None, "t": None}]
    prehrany = [{"nalezen": True, "druh": "detekce", "R": R.tolist(), "t": t},
                {"nalezen": True, "druh": "sledovani", "R": rz(0.5).tolist(), "t": [0.0, 2.0, 900.0]},
                {"nalezen": False, "druh": "detekce", "R": None, "t": None}]
    s = P.shoda_s_ulozenym(prehrany, ulozeny)
    assert s["okamziku"] == 3
    assert s["shodnych"] == 2
    assert s["neshody"] == [1]
    assert s["max_mm"] == pytest.approx(2.0, abs=1e-6)
    assert s["max_st"] == pytest.approx(0.5, abs=1e-6)


from conftest import DATA  # noqa: E402
VIDEO = DATA / "captures" / "20261211_170505_video_otaceni"


@pytest.mark.skipif(not VIDEO.exists(), reason="data videa z 2026-12-11 nejsou na tomto pocitaci")
def test_napodobeny_zivy_beh_se_prehraje_se_stejnymi_polohami(tmp_path):
    """Zivy beh napodobeny z 6 okamziku videa: ulozi se ZapisBehu s vysledky lokalizatoru, prehrani je musi
    zopakovat a samostatna detekce nesmi najit podezrely okamzik."""
    import argparse
    import shutil

    import okamziky
    from lokalizator import Lokalizator
    (tmp_path / "test_object").mkdir()
    shutil.copy(DATA / P.MODEL, tmp_path / P.MODEL)
    video = okamziky.prehrani(VIDEO)
    meta = dict(video.meta, test="live_napodobeny", kalibrace=dict(video.kalibrace, zdroj="serie 2026-12-11"),
                lokalizator={"model": P.MODEL.as_posix()})
    del meta["frames"]
    slozka = tmp_path / "captures" / "20261214_190000_live_napodobeny"
    zapis = okamziky.ZapisBehu(slozka, meta)
    lok = Lokalizator(tmp_path / P.MODEL, video.kalibrace["R_B_do_A"], video.kalibrace["t_B_do_A_mm"])
    for o in video.okamziky(6):
        ir = {r: (o.ir(r, 1), o.ir(r, 2)) for r in "AB"}
        zapis.uloz(ir, o.a, o.b, o.cas_ms, okamziky.vysledek_json(lok.lokalizuj(o.a, o.b)), cas_lokalizace_s=0.2)
    zapis.konec({"duvod": "test"})

    args = argparse.Namespace(slozka=slozka, data=None, snimku=0, detekce_krok=2, stani="", porovnej=None,
                              bez_obrazku=False, workers=3)
    s = P.prehraj(args)
    assert s["shoda_s_ulozenym"]["shodnych"] == 6
    assert s["detekci"] == 1 and s["sledovani"] == 5 and s["nalezeno"] == 6
    assert s["samostatna_detekce"]["okamziku"] == 3 and s["samostatna_detekce"]["podezrele"] == {}
    vystupy = list((tmp_path / "vystupy").iterdir())
    assert len(vystupy) == 1 and (vystupy[0] / "prehrani.json").exists()
    assert len(list((vystupy[0] / "obrazky").glob("okamzik_*.png"))) >= 3


def zivy_beh_s_posuny(tmp_path, posuny, zivy_beh):
    """Ulozeny zivy beh (ZapisBehu) s danymi posuny kamer B - A (ms) a radky prehrani pro souhrn_behu."""
    import argparse

    import okamziky
    kam = {"role": "A", "fps": 30}
    meta = {"test": "live_zkouska", "cameras": {"111": dict(kam), "222": dict(kam, role="B")},
            "kalibrace": {"zdroj": "x", "R_B_do_A": np.eye(3).tolist(), "t_B_do_A_mm": [640.0, 0.0, 0.0]},
            "sync": {"domena_casu": "global_time/global_time"}, "zivy_beh": zivy_beh}
    zapis = okamziky.ZapisBehu(tmp_path / "beh", meta)
    nic = {"nalezen": False, "druh": "detekce", "R": None, "t": None, "kvalita": {}}
    img = np.zeros((4, 4), np.uint8)
    for k, p in enumerate(posuny):
        zapis.uloz({r: (img, img) for r in "AB"}, np.zeros((5, 3)), np.zeros((5, 3)),
                   {"A": 1000.0 * k, "B": 1000.0 * k + p}, nic)
    zdroj = okamziky.prehrani(tmp_path / "beh")
    rows = [dict(nic, okamzik=o.index, cas_s=0.1, cas_ms=o.cas_ms, posun_ms=o.posun_ms,
                 tecek={"A": len(o.a), "B": len(o.b)}) for o in zdroj.okamziky()]
    return zdroj, rows, argparse.Namespace(stani="")


def test_posun_mimo_pasmo_podle_pasma_ziveho_behu(tmp_path):
    zdroj, rows, args = zivy_beh_s_posuny(tmp_path, [9.0, 10.0, 1.0], {"pasmo_ms": [8.0, 12.0]})
    p = P.souhrn_behu(zdroj, rows, args)["posun_ms"]
    assert p["pasmo"] == [8.0, 12.0] and p["mimo_pasmo"] == 1


def test_posun_bez_pasma_kdyz_se_posun_nenastavoval(tmp_path):
    zdroj, rows, args = zivy_beh_s_posuny(tmp_path, [9.0, 10.0], {"pasmo_ms": None})
    p = P.souhrn_behu(zdroj, rows, args)["posun_ms"]
    assert p["pasmo"] is None and p["mimo_pasmo"] is None
