"""Vzory projektoru (tools/sync_kamer.py vzory) pro ulozeny zivy beh: tridy podle posunu a pocty tecek.

Spusteni: BETON_DATA=F:/beton_snimani python -m pytest tests -q
"""
import json

import cv2
import numpy as np

import okamziky
import sync_kamer as S


def obraz_s_teckami(n):
    """IR snimek s n jasnymi teckami v rade (detekce tecek je najde)."""
    img = np.full((200, 400), 20, np.uint8)
    for k in range(n):
        cv2.circle(img, (20 + 30 * k, 100), 3, 230, -1)
    return cv2.GaussianBlur(img, (5, 5), 1.0)


def test_vzory_ziveho_behu_tridy_podle_posunu_a_pocty_tecek(tmp_path):
    kam = {"role": "A", "fps": 30}
    meta = {"test": "live_zkouska", "cameras": {"111": dict(kam), "222": dict(kam, role="B")},
            "kalibrace": {"zdroj": "x", "R_B_do_A": np.eye(3).tolist(), "t_B_do_A_mm": [640.0, 0.0, 0.0]},
            "sync": {"nastaveno": True, "domena_casu": "global_time/global_time"}, "zivy_beh": {"pasmo_ms": [0, 2]}}
    zapis = okamziky.ZapisBehu(tmp_path / "beh", meta)
    nic = {"nalezen": False, "druh": "detekce", "R": None, "t": None, "kvalita": {}}
    for k, (posun, na, nb) in enumerate([(1.0, 5, 6), (5.0, 4, 4), (15.0, 2, 3)]):
        zapis.uloz({"A": (obraz_s_teckami(na), obraz_s_teckami(na)), "B": (obraz_s_teckami(nb), obraz_s_teckami(nb))},
                   np.zeros((1, 3)), np.zeros((1, 3)), {"A": 1000.0 * k, "B": 1000.0 * k + posun}, nic)

    S.rezim_vzory(tmp_path / "beh", 1, 1, vystupy=tmp_path / "vystupy")

    v = json.loads((tmp_path / "beh" / "results" / "vzory.json").read_text(encoding="utf-8"))
    assert v["hardwarove_casy"] is True
    assert v["souhrn"] == {"oba": 1, "castecne": 1, "jen_vlastni": 1, "nezname": 0}
    assert [(r["index"], r["trida"], r["tecek_A"], r["tecek_B"]) for r in v["pary"]] == [
        (0, "oba", 5, 6), (1, "castecne", 4, 4), (2, "jen_vlastni", 2, 3)]
    assert (tmp_path / "vystupy" / "beh" / "vzory.png").exists()
