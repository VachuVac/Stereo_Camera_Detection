"""3D tecky z IR paru v pameti davaji stejne body jako mezipamet results/tecky.npz ze serie a videa 2026-12-11.

Data nejsou v gitu: koren s captures/ v promenne BETON_DATA (napr. F:/beton_snimani), jinak se test preskoci.
Spusteni:
  BETON_DATA=F:/beton_snimani python -m pytest tests
"""
import cv2
import numpy as np
import pytest

from calib2cam import camera_geometry
from capture_meta import load_meta
from conftest import DATA
from dots3d import tecky_z_paru

SERIE = "20261211_163245_otaceni_0"
VIDEO = "20261211_170505_video_otaceni"
VZORKY = [(SERIE, "A", 1), (SERIE, "B", 17), (VIDEO, "A", 5), (VIDEO, "B", 512), (VIDEO, "A", 1030)]


def nacti(slozka, role, index):
    folder = DATA / "captures" / slozka
    if not (folder / "results" / "tecky.npz").exists():
        pytest.skip(f"chybi data {folder} (nastavit BETON_DATA)")
    meta = load_meta(folder)
    serial = list(meta["cameras"])[0 if role == "A" else 1]
    levy = cv2.imread(str(folder / f"{serial}_ir1_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    pravy = cv2.imread(str(folder / f"{serial}_ir2_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)
    with np.load(folder / "results" / "tecky.npz") as z:
        ocekavane = z[f"{role}{index}"]
    return levy, pravy, camera_geometry(meta["cameras"][serial]), ocekavane


@pytest.mark.parametrize("slozka,role,index", VZORKY)
def test_tecky_z_paru_v_pameti_jako_mezipamet(slozka, role, index):
    levy, pravy, geo, ocekavane = nacti(slozka, role, index)

    xyz = tecky_z_paru(levy, pravy, geo).xyz

    assert xyz.shape == ocekavane.shape
    np.testing.assert_allclose(xyz.astype(np.float32), ocekavane, rtol=0, atol=1e-3)
