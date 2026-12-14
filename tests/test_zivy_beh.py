"""Zivy beh lokalizatoru (tools/zivy_beh.py) bez kamer: kalibrace z p2, napodobene kamery (casy, posun,
zahazovani starsich snimku), ukladani a prehrani ulozeneho behu.

Spusteni: BETON_DATA=F:/beton_snimani python -m pytest tests -q (bez dat se testy na zaznamu preskoci)
"""
import json
from types import SimpleNamespace

import numpy as np
import pytest

import okamziky
import zivy_beh as Z


def p2_vysledek(captures, slozka, v_poradku=True, vysledek=True):
    """Vysledek p2 (calib2cam.calibrate_folder): captures/<slozka>/results/calib_pair.json."""
    d = captures / slozka / "results"
    d.mkdir(parents=True)
    out = {"slozka": slozka, "kamery": {"A": "111", "B": "222"}, "kontroly": {"reprojekce_px": 0.2},
           "v_poradku": v_poradku}
    if vysledek:
        out["vysledek"] = {"R_B_do_A": np.eye(3).tolist(), "t_B_do_A_mm": [640.0, 0.0, 0.0]}
    else:
        out["chyba"] = "jen 2 polohy desky"
    (d / "calib_pair.json").write_text(json.dumps(out), encoding="utf-8")
    return d / "calib_pair.json"


def test_kalibrace_z_nejnovejsiho_vysledku_p2(tmp_path):
    p2_vysledek(tmp_path, "20261210_100000_kalibrace")
    nova = p2_vysledek(tmp_path, "20261214_100000_kalibrace")
    k = Z.kalibrace_p2(tmp_path)
    assert k["zdroj"] == str(nova)
    assert k["t_B_do_A_mm"] == [640.0, 0.0, 0.0] and k["kamery"] == {"A": "111", "B": "222"}


def test_kalibrace_chybi(tmp_path):
    with pytest.raises(Z.KalibraceChyba, match="p2_kalibrace"):
        Z.kalibrace_p2(tmp_path)


def test_nejnovejsi_kalibrace_neprosla_kontrolou_starsi_se_nepouzije(tmp_path):
    p2_vysledek(tmp_path, "20261210_100000_kalibrace")
    p2_vysledek(tmp_path, "20261214_100000_kalibrace", v_poradku=False)
    with pytest.raises(Z.KalibraceChyba, match="neprosla kontrolou"):
        Z.kalibrace_p2(tmp_path)


def test_kalibrace_se_nepovedla(tmp_path):
    p2_vysledek(tmp_path, "20261214_100000_kalibrace", v_poradku=False, vysledek=False)
    with pytest.raises(Z.KalibraceChyba, match="nepovedla"):
        Z.kalibrace_p2(tmp_path)


def test_spolecne_hledani_kalibrace_p2_neprosla_kontrolou_jen_kdyz_se_vyzaduje(tmp_path):
    """common.kalibrace_p2 (zivy beh a p3): nejnovejsi vysledek p2 cely; kontrola v_poradku jen na zadost."""
    import common
    p2_vysledek(tmp_path, "20261210_100000_kalibrace")
    nova = p2_vysledek(tmp_path, "20261214_100000_kalibrace", v_poradku=False)
    out, cesta = common.kalibrace_p2(tmp_path, jen_v_poradku=False)
    assert cesta == nova and out["v_poradku"] is False and "vysledek" in out
    with pytest.raises(common.KalibraceChyba, match="neprosla kontrolou"):
        common.kalibrace_p2(tmp_path)
    assert common.nejnovejsi_vysledek("calib_pair.json", "*_kalibrace", tmp_path) == nova
    assert common.nejnovejsi_vysledek("setup.json", "*_viditelnost", tmp_path) is None


class Hodiny:
    """Napodobeny cas (s): cekani ho jen posune."""

    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def cekej(self, s):
        self.t += max(s, 0)


def sim_par(hodiny, posun_b_ms, fps=30):
    obr = [(np.zeros((4, 4), np.uint8), np.ones((4, 4), np.uint8))]
    return [Z.SimKamera(obr, fps, 0.0, hodiny=hodiny, cekej=hodiny.cekej),
            Z.SimKamera(obr, fps, posun_b_ms, hodiny=hodiny, cekej=hodiny.cekej)]


def test_soucasny_par_je_posledni_a_starsi_snimky_se_zahodi():
    hodiny = Hodiny(1.0)                               # A ma posledni snimek 30 (1000 ms), B 29 (967,7 ms)
    kamery = sim_par(hodiny, 1.0)
    a, b = Z.soucasny_par(kamery, 30)
    assert (a.frame_number, b.frame_number) == (30, 30)     # pocka na B 30 (1001 ms), ne starsi B 29
    assert b.cas_ms - a.cas_ms == pytest.approx(1.0)
    hodiny.cekej(0.51)                                 # pomaly vypocet: 0,51 s
    a, b = Z.soucasny_par(kamery, 30)
    assert (a.frame_number, b.frame_number) == (45, 45)     # snimky 31-44 zahozeny
    assert b.cas_ms - a.cas_ms == pytest.approx(1.0)


def test_soucasny_par_pri_zapornem_posunu():
    hodiny = Hodiny(1.0005)                            # A 30 (1000 ms), B 30 (998 ms)
    a, b = Z.soucasny_par(sim_par(hodiny, -2.0), 30)
    assert (a.frame_number, b.frame_number) == (30, 30)
    assert b.cas_ms - a.cas_ms == pytest.approx(-2.0)


class PomaleObrazy:
    """Obrazy, jejichz nacteni trva 50 ms napodobeneho casu (dele nez perioda 33 ms)."""

    def __init__(self, hodiny):
        self.hodiny = hodiny

    def __len__(self):
        return 1

    def __getitem__(self, k):
        self.hodiny.cekej(0.05)
        return np.zeros((4, 4), np.uint8), np.zeros((4, 4), np.uint8)


def test_soucasny_par_i_kdyz_cteni_obrazu_trva_dele_nez_perioda():
    hodiny = Hodiny(1.0005)
    kamery = [Z.SimKamera(PomaleObrazy(hodiny), 30, p, hodiny=hodiny, cekej=hodiny.cekej) for p in (0.0, 1.0)]
    for _ in range(3):
        a, b = Z.soucasny_par(kamery, 30)
        assert a.frame_number == b.frame_number and b.cas_ms - a.cas_ms == pytest.approx(1.0)
        a.ir1, b.ir1                                    # obrazy se nactou az po sparovani
        hodiny.cekej(0.3)


def meta_behu():
    kam = {"role": "A", "fps": 30, "width": 4, "height": 4}
    return {"test": "live_zkouska", "cameras": {"111": dict(kam), "222": dict(kam, role="B")},
            "kalibrace": {"zdroj": "x", "R_B_do_A": np.eye(3).tolist(), "t_B_do_A_mm": [640.0, 0.0, 0.0]}}


class PomalyLokalizator:
    """Napodobeny lokalizator: kazde volani trva 0,2 s napodobeneho casu, vraci pevnou polohu."""

    def __init__(self, hodiny):
        self.hodiny = hodiny

    def lokalizuj(self, a, b):
        self.hodiny.cekej(0.2)
        return SimpleNamespace(nalezen=True, druh="sledovani", R=np.eye(3), t=np.array([0.0, 0.0, 900.0]),
                               kvalita={"bodu": 300})


GEO = {r: (np.array([[100.0, 0, 2], [0, 100.0, 2], [0, 0, 1]]), 95.0) for r in "AB"}


def test_beh_uklada_kazdy_okamzik_posun_mimo_pasmo_jen_varuje(tmp_path):
    hodiny = Hodiny(1.0)
    zapis = okamziky.ZapisBehu(tmp_path / "beh", meta_behu())
    vypis = []
    souhrn = Z.beh(sim_par(hodiny, 5.0), PomalyLokalizator(hodiny), zapis, GEO, 30, (0.0, 2.0), max_okamziku=4,
                   tisk=vypis.append, hodiny=hodiny)

    assert souhrn["okamziku"] == 4 and souhrn["duvod"] == "pocet okamziku"
    assert souhrn["posun_mimo_pasmo"] == 4
    assert any("POZOR" in r and "posun" in r for r in vypis)
    zdroj = okamziky.prehrani(tmp_path / "beh")
    ok = list(zdroj.okamziky())
    assert len(ok) == 4 and zdroj.konec["duvod"] == "pocet okamziku"
    assert all(o.posun_ms == pytest.approx(5.0) and o.zaznam["posun_mimo_pasmo"] for o in ok)
    fn = [o.zaznam["frame_number"]["A"] for o in ok]
    assert all(d >= 6 for d in np.diff(fn))             # 0,2 s na okamzik: aspon 6 snimku zahozeno
    assert ok[1].zaznam["zahozeno"]["A"] == fn[1] - fn[0] - 1
    assert ok[0].vysledek["t"] == [0.0, 0.0, 900.0] and ok[0].zaznam["cas_lokalizace_s"] == pytest.approx(0.2)


def test_beh_v_pasmu_bez_varovani(tmp_path):
    hodiny = Hodiny(1.0)
    zapis = okamziky.ZapisBehu(tmp_path / "beh", meta_behu())
    vypis = []
    s = Z.beh(sim_par(hodiny, 1.0), PomalyLokalizator(hodiny), zapis, GEO, 30, (0.0, 2.0), max_okamziku=2,
              tisk=vypis.append, hodiny=hodiny)
    assert s["posun_mimo_pasmo"] == 0 and not any("POZOR" in r for r in vypis)
    assert "posun_mimo_pasmo" not in next(okamziky.prehrani(tmp_path / "beh").okamziky()).zaznam


def test_beh_bez_pasma_neoznacuje_posun_mimo_pasmo(tmp_path):
    """--sync-pasmo vyp: posun se nenastavoval, pasmo neplati; okamziky se neoznacuji a nevaruje se."""
    hodiny = Hodiny(1.0)
    zapis = okamziky.ZapisBehu(tmp_path / "beh", meta_behu())
    vypis = []
    s = Z.beh(sim_par(hodiny, 15.0), PomalyLokalizator(hodiny), zapis, GEO, 30, None, max_okamziku=2,
              tisk=vypis.append, hodiny=hodiny)
    assert s["posun_mimo_pasmo"] is None and not any("POZOR" in r for r in vypis)
    ok = list(okamziky.prehrani(tmp_path / "beh").okamziky())
    assert all("posun_mimo_pasmo" not in o.zaznam and o.posun_ms == pytest.approx(15.0) for o in ok)


def test_preruseny_beh_necha_ulozene_okamziky(tmp_path):
    hodiny = Hodiny(1.0)
    kamery = sim_par(hodiny, 1.0)
    puvodni = kamery[1].posledni
    volani = []

    def vypadek():
        volani.append(1)
        if len(volani) == 3:
            raise RuntimeError("Frame did not arrive within 5000")
        return puvodni()
    kamery[1].posledni = vypadek
    zapis = okamziky.ZapisBehu(tmp_path / "beh", meta_behu())
    s = Z.beh(kamery, PomalyLokalizator(hodiny), zapis, GEO, 30, (0.0, 2.0), tisk=lambda x: None, hodiny=hodiny)
    assert s["okamziku"] == 2 and "stream" in s["duvod"]
    assert len(list(okamziky.prehrani(tmp_path / "beh").okamziky())) == 2


from conftest import DATA  # noqa: E402
VIDEO = DATA / "captures" / "20261211_170505_video_otaceni"


@pytest.mark.skipif(not VIDEO.exists(), reason="data videa z 2026-12-11 nejsou na tomto pocitaci")
def test_napodobeny_zivy_beh_z_videa_se_prehraje_se_stejnymi_polohami(tmp_path):
    """Napodobene kamery prehravaji IR snimky videa v realnem case (30 FPS, posun B-A +1 ms), zivy beh s
    lokalizatorem a kalibraci ze serie 2026-12-11; ulozeny beh prehrani.py zopakuje se stejnymi polohami."""
    import argparse
    import shutil
    import sys
    sys.path.insert(0, str(Z.ROOT / "tools" / "experimental"))
    import prehrani as P
    (tmp_path / "test_object").mkdir()
    shutil.copy(DATA / P.MODEL, tmp_path / P.MODEL)
    kamery, meta = Z.sim_kamery(VIDEO, posun_ms=1.0)
    kal = dict(okamziky.prehrani(VIDEO).kalibrace, zdroj="serie 2026-12-11")
    slozka = tmp_path / "captures" / "20261214_200000_live_napodobeny"
    s = Z.spust(kamery, meta, kal, tmp_path / P.MODEL, slozka, fps=30, pasmo=(0.0, 2.0), max_okamziku=4,
                parametry={"simulace": str(VIDEO)})
    assert s["okamziku"] == 4 and s["posun_mimo_pasmo"] == 0

    zdroj = okamziky.prehrani(slozka)
    ok = list(zdroj.okamziky())
    assert all(o.posun_ms == pytest.approx(1.0, abs=1e-3) for o in ok)
    assert sum(o.zaznam["zahozeno"]["A"] for o in ok[1:]) > 0       # vypocet pomalejsi nez 30 FPS
    # soucasny par: stejny snimek napodobenych kamer (i kdyz nacteni obrazu trva dele nez perioda)
    assert all(o.zaznam["frame_number"]["A"] == o.zaznam["frame_number"]["B"] for o in ok)
    assert all(abs(o.cas_ms["B"] - o.cas_ms["A"] - 1.0) < 1e-6 for o in ok)
    assert zdroj.meta["kalibrace"]["zdroj"] == "serie 2026-12-11"
    assert zdroj.meta["lokalizator"]["model"] == P.MODEL.as_posix()
    assert zdroj.meta["zivy_beh"]["simulace"] == str(VIDEO)
    assert ok[0].vysledek["nalezen"] and ok[0].vysledek["druh"] == "detekce"

    args = argparse.Namespace(slozka=slozka, data=None, snimku=0, detekce_krok=0, stani="", porovnej=None,
                              bez_obrazku=True, workers=2)
    p = P.prehraj(args)
    assert p["shoda_s_ulozenym"]["shodnych"] == 4 and p["shoda_s_ulozenym"]["max_mm"] == 0.0


def test_ukazka_bez_zapisu_nic_neulozi(tmp_path, monkeypatch):
    """--demo: beh probehne se stejnymi radky okamziku, ale na disk nejde nic."""
    monkeypatch.chdir(tmp_path)
    hodiny = Hodiny(1.0)
    zapis = okamziky.BezZapisu(meta_behu())
    vypis = []
    souhrn = Z.beh(sim_par(hodiny, 1.0), PomalyLokalizator(hodiny), zapis, GEO, 30, (0.0, 2.0), max_okamziku=3,
                   tisk=vypis.append, hodiny=hodiny)
    assert souhrn["okamziku"] == 3 and souhrn["posun_mimo_pasmo"] == 0
    assert len(vypis) == 3 and all("okamzik" in r for r in vypis)
    assert list(tmp_path.iterdir()) == []
