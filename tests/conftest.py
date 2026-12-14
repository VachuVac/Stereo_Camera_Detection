"""Spolecne pro testy: tools/ na sys.path, koren dat (captures/) z promenne BETON_DATA, jinak koren repozitare."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

DATA = Path(os.environ.get("BETON_DATA", REPO))
