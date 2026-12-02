"""Cteni meta.json slozky mereni (1 i 2 kamery, docs/DATA.md). Bez pyrealsense2, pro zpracovani na serveru."""
import json
from pathlib import Path


def load_meta(folder):
    return json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8"))


def camera(meta, serial=None):
    """(seriove cislo, zaznam kamery); bez serial prvni kamera (u 2 kamer role A)."""
    if serial is None:
        serial = next(iter(meta["cameras"]))
    if serial not in meta["cameras"]:
        raise SystemExit(f"Kamera {serial} v meta.json neni, jsou: {', '.join(meta['cameras'])}")
    return serial, meta["cameras"][serial]


def frame_settings(frame, serial):
    """Nastaveni kamery u snimku: capture_ir.py ma frame["settings"], capture_2cam.py frame["cameras"][serial]."""
    return frame["cameras"][serial]["settings"] if "cameras" in frame else frame["settings"]
