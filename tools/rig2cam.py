"""Spolecne funkce tri pipeline pro dve pevne kamery (p1_viditelnost, p2_kalibrace, p3_mereni)."""
import json
from pathlib import Path

import cv2
import numpy as np

import dots3d as D
from common import CAPTURES

WHITE, BLACK, GREEN, RED = (255, 255, 255), (0, 0, 0), (0, 220, 0), (0, 0, 255)
MOVE_LIMIT_PX = 0.5
ZMIN_MM, ZMAX_MM = 300, 4000


def add_stream_args(p):
    p.add_argument("--serials", help="seriova cisla kamer A,B; vychozi: z p1, jinak serazene podle cisla")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--gain", type=int, help="vychozi: z p1, jinak 16")
    p.add_argument("--laser-power", type=int, help="mW, vychozi: z p1, jinak 360")
    p.add_argument("--settle", type=float, default=0.8,
                   help="nejkratsi cekani v s po prepnuti emitoru, vychozi: %(default)s")
    p.add_argument("--note", default="", help="poznamka do meta.json (sestava, vzdalenosti)")
    from capture_2cam import add_sync_args
    add_sync_args(p)


def latest(name, pattern):
    """Nejnovejsi captures/<pattern>/results/<name> nebo None (nazvy slozek zacinaji casem)."""
    found = sorted(CAPTURES.glob(f"{pattern}/results/{name}"), key=lambda f: f.parts[-3])
    return found[-1] if found else None


def load_setup(args, path=None):
    """Nastaveni z p1 (results/setup.json) doplni chybejici argumenty. Vraci (setup, cesta) nebo ({}, None)."""
    path = Path(path) if path else latest("setup.json", "*_viditelnost")
    setup = json.loads(path.read_text(encoding="utf-8")) if path else {}
    if args.serials is None and setup:
        args.serials = ",".join(setup["kamery"][r] for r in "AB")
    args.gain = args.gain or setup.get("gain", 16)
    args.laser_power = args.laser_power or setup.get("laser_power", 360)
    args.format, args.width, args.height = "y8", 1280, 800
    return setup, path


def check_usb(cams_info):
    """Varuje, kdyz kamera nejede na USB 3 (na USB 2 by nestihala plne rozliseni)."""
    for role, c in zip("AB", cams_info):
        print(f"Kamera {role}: {c['serial']}, FW {c['firmware']}, USB {c['usb']}")
        if not str(c["usb"]).startswith("3"):
            print(f"  POZOR: kamera {role} neni na USB 3, zkontroluj kabel a port.")


def label(view, text, org=(10, 30), color=WHITE, scale=0.8):
    for c, w in ((BLACK, 4), (color, 1)):
        cv2.putText(view, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, c, w, cv2.LINE_AA)


def images(pairs):
    """Kopie obrazu [(L, P) A, (L, P) B] z dvojic snimku."""
    return [tuple(np.asanyarray(f.get_data()).copy() for f in pair) for pair in pairs]


def in_roi(pts, roi):
    if roi is None:
        return np.ones(len(pts), bool)
    x0, y0, x1, y1 = roi
    return (pts[:, 0] >= x0) & (pts[:, 0] < x1) & (pts[:, 1] >= y0) & (pts[:, 1] < y1)


def dots_in_roi(left, right, geo, roi=None):
    """Tecky vzoru v oblasti objektu (roi v levem IR) a jejich 3D body.
    geo = (K, zakladna mm). Vraci {"detekovano", "px", "xyz", "vyska", "sat_pct"}; sparovane tecky = px/xyz."""
    K, base = geo
    pl, height = D.detect_dots(left, 8)
    keep = in_roi(pl, roi)
    pl, height = pl[keep], height[keep]
    pr, _ = D.detect_dots(right, 8)
    if roi is not None and len(pr):
        rows = (pr[:, 1] >= roi[1] - 2) & (pr[:, 1] < roi[3] + 2)
        pr = pr[rows]
    empty = {"detekovano": len(pl), "px": np.zeros((0, 2)), "xyz": np.zeros((0, 3)), "vyska": 0.0, "sat_pct": 0.0}
    if not len(pl) or not len(pr):
        return empty
    fb = K[0, 0] * base
    il, ir, _ = D.match(pl, pr, D.patches(left, pl), D.patches(right, pr), fb / ZMAX_MM, fb / ZMIN_MM, 1.0, 0.6)
    xy = np.round(pl).astype(int)
    saturated = left[np.clip(xy[:, 1], 0, left.shape[0] - 1), np.clip(xy[:, 0], 0, left.shape[1] - 1)] >= 255
    xyz, _ = D.triangulate(pl[il], pr[ir], K[0, 0], K[0, 2], K[1, 2], base)
    return {"detekovano": len(pl), "px": pl[il], "xyz": xyz, "vyska": float(np.median(height)),
            "sat_pct": 100 * float(saturated.mean())}


def camera_shift(ref, now, roi=None):
    """Posun obrazu mezi dvema snimky se zhasnutym emitorem: (px, pocet bodu) nebo (None, pocet), kdyz to nejde
    poznat. Sleduje vyrazne body pozadi (optical flow), oblast objektu (roi) se vynecha, median posunu."""
    ref, now = cv2.GaussianBlur(ref, (0, 0), 1.2), cv2.GaussianBlur(now, (0, 0), 1.2)
    mask = np.full(ref.shape, 255, np.uint8)
    if roi is not None:
        x0, y0, x1, y1 = (int(v) for v in roi)
        mask[max(0, y0 - 20):y1 + 20, max(0, x0 - 20):x1 + 20] = 0
    p0 = cv2.goodFeaturesToTrack(ref, 400, 0.02, 12, mask=mask)
    if p0 is None:
        return None, 0
    lk = {"winSize": (31, 31), "maxLevel": 4}
    p1, ok1, _ = cv2.calcOpticalFlowPyrLK(ref, now, p0, None, **lk)
    back, ok2, _ = cv2.calcOpticalFlowPyrLK(now, ref, p1, None, **lk)
    good = (ok1.ravel() == 1) & (ok2.ravel() == 1) & (np.linalg.norm((back - p0).reshape(-1, 2), axis=1) < 0.5)
    if good.sum() < 20:
        return None, int(good.sum())
    d = (p1 - p0).reshape(-1, 2)[good]
    return float(np.linalg.norm(np.median(d, axis=0))), int(good.sum())


def warn_unsettled(frames):
    """Upozorni na pary, u kterych se po prepnuti emitoru nepovedlo overit zmenu v obraze."""
    bad = [f["index"] for f in frames if f.get("ustaleno") is False]
    if bad:
        print(f"POZOR: u paru {bad} neni overene prepnuti emitoru, zkontroluj je nebo zopakuj s --settle 1.5")


def read_left(folder, serial, index):
    return cv2.imread(str(Path(folder) / f"{serial}_ir1_{index:03d}.png"), cv2.IMREAD_GRAYSCALE)


def report_shift(text, shifts):
    """Vypise posun kamer; vrati True, kdyz se nektera pohnula."""
    moved = False
    for role, (px, n) in shifts.items():
        if px is None:
            print(f"{text}, kamera {role}: nelze overit (jen {n} bodu pozadi)")
        else:
            bad = px > MOVE_LIMIT_PX
            moved |= bad
            print(f"{text}, kamera {role}: posun {px:.2f} px" + ("  <-- KAMERA SE POHNULA" if bad else " (v poradku)"))
    return moved
