"""Zdroj okamziku z prehrani (tools/okamziky.py): zaznam videa z 2026-12-11 a ulozeny zivy beh.

Spusteni: BETON_DATA=F:/beton_snimani python -m pytest tests -q (bez dat se testy na zaznamu preskoci)
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import okamziky  # noqa: E402

from conftest import DATA  # noqa: E402
VIDEO = DATA / "captures" / "20261211_170505_video_otaceni"


@pytest.mark.skipif(not VIDEO.exists(), reason="data videa z 2026-12-11 nejsou na tomto pocitaci")
def test_video_20261211_dava_1030_okamziku_parovanych_jako_dosavadni_vyhodnoceni():
    zdroj = okamziky.prehrani(VIDEO)
    ok = list(zdroj.okamziky())
    assert len(ok) == 1030
    # parovani A + B nejblizsim casem: prvni okamzik je A1 + B2, posledni A1030 + B1030 (otaceni_video.json)
    assert (ok[0].snimky["A"], ok[0].snimky["B"]) == (1, 2)
    assert (ok[-1].snimky["A"], ok[-1].snimky["B"]) == (1030, 1030)
    with np.load(VIDEO / "results" / "tecky.npz") as z:
        assert np.array_equal(ok[0].a, z["A1"]) and np.array_equal(ok[0].b, z["B2"])
    assert ok[0].ir_cesta("A").name == "341522302751_ir1_001.png"
    assert ok[0].ir_cesta("B").name == "342622302764_ir1_002.png"
    assert set(ok[0].cas_ms) == {"A", "B"} and abs(ok[0].posun_ms) < 16.7
    assert ok[0].vysledek is None                      # zaznam nema ulozeny vysledek lokalizatoru
    # kalibrace A-B ze serie 2026-12-11 (jako dosavadni vyhodnoceni)
    serie = json.loads((DATA / "captures" / "20261211_163245_otaceni_0" / "results" / "otaceni.json")
                       .read_text(encoding="utf-8"))["kalibrace"]
    assert zdroj.kalibrace["R_B_do_A"] == serie["R_B_do_A"]
    assert zdroj.serials == {"A": "341522302751", "B": "342622302764"}


def meta_behu():
    """Minimalni meta.json ziveho behu (docs/DATA.md): kamery v poradi A, B, kalibrace A-B."""
    kam = {"role": "A", "fps": 30, "width": 8, "height": 6}
    return {"test": "live_zkouska", "datetime": "2026-12-14T18:00:00",
            "cameras": {"111": dict(kam), "222": dict(kam, role="B")},
            "kalibrace": {"zdroj": "captures/x_p2/results/kalibrace.json",
                          "R_B_do_A": np.eye(3).tolist(), "t_B_do_A_mm": [100.0, 0.0, 0.0]}}


def test_zivy_beh_ulozeny_zapisem_se_prehraje_se_stejnymi_teckami_casy_a_vysledkem(tmp_path):
    slozka = tmp_path / "20261214_180000_live_zkouska"
    zapis = okamziky.ZapisBehu(slozka, meta_behu())
    ir = {r: (np.full((6, 8), 10 * k, np.uint8), np.full((6, 8), 10 * k + 1, np.uint8)) for k, r in enumerate("AB")}
    a0 = np.array([[1.5, 2.25, 700.0], [3.0, 4.0, 710.0]], np.float32)
    b0 = np.array([[-1.0, 0.5, 800.0]], np.float32)
    R = [[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]
    nalezen = {"nalezen": True, "druh": "detekce", "R": R, "t": [10.0, 20.0, 900.0], "kvalita": {"bodu": 300}}
    zapis.uloz(ir, a0, b0, {"A": 1000.0, "B": 1001.25}, nalezen, cas_lokalizace_s=3.2)
    zapis.uloz(ir, a0[:1], b0, {"A": 1100.0, "B": 1133.0},
               {"nalezen": False, "druh": "detekce", "R": None, "t": None, "kvalita": {"bodu": 0}})
    # bez zapis.konec(): beh preruseny, data musi jit prehrat

    zdroj = okamziky.prehrani(slozka)
    ok = list(zdroj.okamziky())
    assert [o.index for o in ok] == [0, 1]
    assert np.array_equal(ok[0].a, a0) and np.array_equal(ok[0].b, b0) and ok[0].a.dtype == np.float32
    assert ok[0].cas_ms == {"A": 1000.0, "B": 1001.25}
    assert ok[0].posun_ms == 1.25
    assert ok[1].posun_ms == -0.333                     # 33 ms zabaleno na periodu 33,333 ms
    assert ok[0].vysledek["R"] == R and ok[0].vysledek["druh"] == "detekce"
    assert ok[0].zaznam["cas_lokalizace_s"] == 3.2
    assert ok[1].vysledek["nalezen"] is False
    assert np.array_equal(ok[1].ir("B", 2), ir["B"][1])
    assert zdroj.kalibrace["t_B_do_A_mm"] == [100.0, 0.0, 0.0]
    assert zdroj.serials == {"A": "111", "B": "222"}


def test_prehrani_snese_neuplny_posledni_radek_po_preruseni(tmp_path):
    slozka = tmp_path / "beh"
    zapis = okamziky.ZapisBehu(slozka, meta_behu())
    ir = {r: (np.zeros((6, 8), np.uint8),) * 2 for r in "AB"}
    zapis.uloz(ir, np.zeros((1, 3), np.float32), np.zeros((1, 3), np.float32), {"A": 0.0, "B": 1.0},
               {"nalezen": False, "druh": "detekce", "R": None, "t": None, "kvalita": {}})
    with open(slozka / okamziky.OKAMZIKY, "a", encoding="utf-8") as f:
        f.write('{"index": 1, "cas_ms"')                  # zapis prerusen uprostred radku
    assert len(list(okamziky.prehrani(slozka).okamziky())) == 1


def test_zapis_neprepise_existujici_beh(tmp_path):
    okamziky.ZapisBehu(tmp_path / "beh", meta_behu())
    with pytest.raises(FileExistsError):
        okamziky.ZapisBehu(tmp_path / "beh", meta_behu())
