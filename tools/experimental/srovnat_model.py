"""Srovna sken objektu do os, se kterymi pocitaji skripty fitu: y = delka, z = vyska, pocatek ve stredu objektu.

Sken muze byt ulozeny s delkou v jine ose a o zlomek stupne pootoceny; fit_2cam.py a fit_compare.py ale otaceji model
o 180 st kolem jeho os, takze pootoceni by se tam projevilo dvojnasobne. Puvodni soubor se nemeni.
Vystup: <nazev>_osy.stl a <nazev>_osy.json (prevod: x_srovnany = R @ (x_puvodni - stred_mm)).

Spusteni:
  python tools/experimental/srovnat_model.py test_object/mesh_v2026.stl
"""
import argparse
import json
from pathlib import Path

import numpy as np

from fit_stl import load_stl, sample_surface


def axes(tri):
    """Rotace R (radky = osy x, y, z srovnaneho modelu). y = nejdelsi smer, z = normala nejvetsich ploch kolmo na y."""
    pts, normals = sample_surface(tri, 200000)
    y = np.linalg.svd(pts - pts.mean(0), full_matrices=False)[2][0]
    y *= np.sign(y[np.abs(y).argmax()])
    size = np.ptp(tri.reshape(-1, 3), axis=0)
    z = np.eye(3)[size.argmin()]
    for _ in range(3):  # normaly horni a dolni plochy, do 10 st od z
        s = normals @ z
        z = (normals[np.abs(s) > 0.985] * np.sign(s[np.abs(s) > 0.985])[:, None]).mean(0)
        z /= np.linalg.norm(z)
    y -= z * (y @ z)
    y /= np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("model", type=Path)
    path = p.parse_args().model
    tri = load_stl(path)
    R = axes(tri)
    turned = tri @ R.T
    flat = turned.reshape(-1, 3)
    mid = (flat.min(0) + flat.max(0)) / 2
    out = turned - mid
    assert abs(np.linalg.det(R) - 1) < 1e-9 and np.abs(axes(out) - np.eye(3)).max() < 2e-3, "srovnani se nepovedlo"

    dst = path.with_name(path.stem + "_osy.stl")
    data = np.zeros(len(out), np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    data["v"] = out
    cross = np.cross(out[:, 1] - out[:, 0], out[:, 2] - out[:, 0])
    data["n"] = cross / (np.linalg.norm(cross, axis=1, keepdims=True) + 1e-12)
    dst.write_bytes(b"srovnano do os: y delka, z vyska".ljust(80) + np.uint32(len(out)).tobytes() + data.tobytes())
    size = np.ptp(out.reshape(-1, 3), axis=0).round(1).tolist()
    dst.with_suffix(".json").write_text(json.dumps({"zdroj": path.name, "R": R.round(8).tolist(),
                                                    "stred_mm": (R.T @ mid).round(4).tolist(), "rozmer_mm": size},
                                                   indent=2), encoding="utf-8")
    print(f"{dst}: {len(out)} trojuhelniku, rozmer x {size[0]}, y {size[1]}, z {size[2]} mm")


if __name__ == "__main__":
    main()
