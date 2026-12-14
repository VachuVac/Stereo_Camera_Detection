"""Spolecne funkce pro skripty s kamerami RealSense: vyhledani kamery, kalibrace, nastaveni, slozky dat."""
import json
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pyrealsense2 as rs

ROOT = Path(__file__).resolve().parent.parent
CAPTURES = ROOT / "captures"
IR_FORMATS = {"y8": rs.format.y8, "y16": rs.format.y16}
TEMPERATURES = ("asic_temperature", "projector_temperature")
IR_OPTIONS = ("enable_auto_exposure", "exposure", "gain", "emitter_enabled", "laser_power")
SETTLE_FRAMES = 10  # po zmene expozice nebo emitoru se nastaveni projevi az po nekolika snimcich

# ChArUco deska pro kalibraci kamer vuci sobe (tools/make_charuco.py ji tiskne, kalibrace ji cte)
CHARUCO = {"squares": (11, 8), "square_mm": 32.0, "marker_mm": 24.0, "dictionary": "DICT_5X5_100"}
# Mensi deska na A4 (261 x 174 mm), drzi se bliz ke kameram. Pocet poli musi byt lichy x sudy: cerne pole je
# pak jen v hornich rozich a poradi rohu je jednoznacne (calib_pair.board_pose).
CHARUCO_A4 = {"squares": (9, 6), "square_mm": 29.0, "marker_mm": 21.0, "dictionary": "DICT_5X5_100"}
BOARDS = {"A3": CHARUCO, "A4": CHARUCO_A4}

# Model bloku pro lokalizator (zivy beh, prehrani, vyhodnoceni videa), relativne ke koreni dat
MODEL = Path("test_object") / "mesh_v2026_osy.stl"


def charuco_board(spec=CHARUCO):
    """cv2.aruco.CharucoBoard podle spec, delky v mm."""
    d = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, spec["dictionary"]))
    return cv2.aruco.CharucoBoard(tuple(spec["squares"]), spec["square_mm"], spec["marker_mm"], d)


def enum_name(value):
    return str(value).split(".")[-1]


def info(dev, key):
    return dev.get_info(key) if dev.supports(key) else None


def find_device(serial=None):
    """Kamera podle serioveho cisla, bez nej prvni nalezena. Vyhodi RuntimeError, kdyz neni."""
    devices = list(rs.context().query_devices())
    if not devices:
        raise RuntimeError("Zadna RealSense kamera nenalezena.")
    if serial is None:
        return devices[0]
    for dev in devices:
        if info(dev, rs.camera_info.serial_number) == serial:
            return dev
    found = ", ".join(info(d, rs.camera_info.serial_number) for d in devices)
    raise RuntimeError(f"Kamera {serial} nenalezena, pripojene jsou: {found}")


def camera_info(dev):
    return {
        "serial": info(dev, rs.camera_info.serial_number),
        "name": info(dev, rs.camera_info.name),
        "firmware": info(dev, rs.camera_info.firmware_version),
        "recommended_firmware": info(dev, rs.camera_info.recommended_firmware_version),
        "usb": info(dev, rs.camera_info.usb_type_descriptor),
        "physical_port": info(dev, rs.camera_info.physical_port),
    }


def read_options(sensor, names):
    values = {}
    for name in names:
        option = getattr(rs.option, name, None)
        if option is not None and sensor.supports(option):
            try:
                values[name] = sensor.get_option(option)
            except RuntimeError:
                pass  # nektere volby nejdou za behu cist
    return values


def set_option(sensor, name, value):
    """Nastavi volbu, pokud ji senzor ma. Vrati skutecne nastavenou hodnotu nebo None."""
    option = getattr(rs.option, name)
    if not sensor.supports(option):
        return None
    sensor.set_option(option, value)
    return sensor.get_option(option)


def intrinsics(profile):
    i = profile.as_video_stream_profile().get_intrinsics()
    return {"width": i.width, "height": i.height, "fx": i.fx, "fy": i.fy, "ppx": i.ppx, "ppy": i.ppy,
            "model": enum_name(i.model), "coeffs": list(i.coeffs)}


def ir_calibration(started):
    """Tovarni kalibrace leveho a praveho IR z bezici pipeline (pipeline_profile)."""
    left = started.get_stream(rs.stream.infrared, 1)
    right = started.get_stream(rs.stream.infrared, 2)
    e = left.get_extrinsics_to(right)
    return {
        "intrinsics": {"ir1": intrinsics(left), "ir2": intrinsics(right)},
        "extrinsics_ir1_to_ir2": {"rotation": list(e.rotation), "translation_m": list(e.translation)},
    }


def frame_metadata(frame):
    meta = {}
    for name, key in rs.frame_metadata_value.__members__.items():
        if frame.supports_frame_metadata(key):
            meta[name] = frame.get_frame_metadata(key)
    return meta


def image_stats(image):
    top = 65535 if image.dtype == np.uint16 else 255
    return {"mean": round(float(image.mean()), 1), "saturated_pct": round(100 * float((image >= top).mean()), 3)}


def wait_pair(pipe, skip=0):
    """Levy IR, pravy IR a hloubka (None, kdyz neni zapnuta) ze stejne sady snimku."""
    for _ in range(skip):
        pipe.wait_for_frames(5000)
    while True:
        frames = pipe.wait_for_frames(5000)
        left, right = frames.get_infrared_frame(1), frames.get_infrared_frame(2)
        if left and right:
            return left, right, frames.get_depth_frame() or None


def apply_ir(sensor, exposure, gain, emitter, laser_power):
    """Rucni expozice a gain, emitor "on" / "off"."""
    set_option(sensor, "enable_auto_exposure", 0)
    set_option(sensor, "exposure", exposure)
    set_option(sensor, "gain", gain)
    set_option(sensor, "emitter_enabled", 1 if emitter == "on" else 0)
    if emitter == "on":
        set_option(sensor, "laser_power", laser_power)


def new_capture_folder(test):
    """captures/<YYYYMMDD_HHMMSS>_<test>/, viz docs/DATA.md."""
    folder = CAPTURES / f"{datetime.now():%Y%m%d_%H%M%S}_{test}"
    folder.mkdir(parents=True)
    return folder


def nejnovejsi_vysledek(nazev, vzor, captures=CAPTURES):
    """Nejnovejsi captures/<vzor>/results/<nazev> nebo None (nazvy slozek zacinaji casem)."""
    found = sorted(Path(captures).glob(f"{vzor}/results/{nazev}"), key=lambda f: f.parts[-3])
    return found[-1] if found else None


class KalibraceChyba(Exception):
    """Kalibrace A-B z p2 chybi, nepovedla se nebo neprosla kontrolou."""


def kalibrace_p2(captures=CAPTURES, cesta=None, jen_v_poradku=True):
    """Vysledek p2 (calib_pair.json) ze zadane cesty, jinak nejnovejsi v captures/<cas>_kalibrace/results/.
    Vraci (cely obsah calib_pair.json, cesta). KalibraceChyba, kdyz chybi nebo nema vysledek; s jen_v_poradku
    i kdyz neprosel kontrolou (v_poradku). Starsi vysledek se misto nejnovejsiho nepouzije."""
    cesta = Path(cesta) if cesta else nejnovejsi_vysledek("calib_pair.json", "*_kalibrace", captures)
    if cesta is None:
        raise KalibraceChyba(f"Chybi kalibrace A-B v {captures}, nejdriv spust python tools/p2_kalibrace.py")
    out = json.loads(cesta.read_text(encoding="utf-8"))
    if "vysledek" not in out:
        raise KalibraceChyba(f"Kalibrace {cesta} se nepovedla ({out.get('chyba', '?')}), zopakuj p2_kalibrace.py")
    if jen_v_poradku and not out.get("v_poradku"):
        raise KalibraceChyba(f"Kalibrace {cesta} neprosla kontrolou ({out.get('kontroly')}), zopakuj "
                             "p2_kalibrace.py")
    return out, cesta


def kalibrace_ab(otaceni_json):
    """Kalibrace A-B z vysledku otaceni (results/otaceni.json): {"R_B_do_A", "t_B_do_A_mm", ...}, x_A = R @ x_B + t."""
    return json.loads(Path(otaceni_json).read_text(encoding="utf-8"))["kalibrace"]


def geometrie_kamer(meta):
    """Role kamer a jejich geometrie z meta.json mereni se 2 kamerami: ({"A": serial, "B": serial},
    {"A": (K, zakladna mm), "B": ...}). Poradi v meta["cameras"] = A, B."""
    from calib2cam import camera_geometry          # zde: calib2cam pres calib_pair importuje common
    serials = dict(zip("AB", meta["cameras"]))
    return serials, {r: camera_geometry(meta["cameras"][s]) for r, s in serials.items()}


# --- casovy posun kamer A a B (bez hardwarove synchronizace, LOG 2026-12-14) ------------------------------------
SYNC_PASMO_MS = (0.0, 2.0)  # vychozi povoleny |posun|: snimky soucasne, oba vzory projektoru videt


def zabal(d, T):
    """Rozdil casu do <-T/2, T/2)."""
    return (np.asarray(d) + T / 2) % T - T / 2


def posun_snimku(tA, tB, fps):
    """Posun B - A v ms (zabaleny na periodu) z casovych znacek dvou snimku."""
    return round(float(zabal(tB - tA, 1000.0 / fps)), 3)


def zmer_posun(pipes, fps, n=60):
    """Posun B proti A z n snimku kazde ze dvou pipeline. Prumer pres kruh (posun je periodicky), rozptyl kolem
    nej, periody a domena casu obou kamer (posun ma smysl jen pri global_time u obou)."""
    T = 1000.0 / fps
    casy = [[], []]
    domena = [None, None]
    for _ in range(n):
        for k, pipe in enumerate(pipes):
            fs = pipe.wait_for_frames(5000)
            casy[k].append(fs.get_timestamp())
            domena[k] = enum_name(fs.get_frame_timestamp_domain())
    tA, tB = np.array(casy[0]), np.array(casy[1])
    d = zabal(tB[:, None] - tA[None, :], T).ravel()
    posun = T * np.angle(np.mean(np.exp(2j * np.pi * d / T))) / (2 * np.pi)
    odchylky = zabal(zabal(tB - tA, T) - posun, T)
    return {"posun_ms": round(float(posun), 3), "rozptyl_ms": round(float(np.std(odchylky)), 3),
            "perioda_A_ms": round(float(np.median(np.diff(tA))), 4),
            "perioda_B_ms": round(float(np.median(np.diff(tB))), 4),
            "domena_casu": "/".join(domena), "cas_s": round(time.time(), 3)}
