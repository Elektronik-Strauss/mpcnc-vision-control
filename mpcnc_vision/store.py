"""Validated persistent carrier and configuration data."""
from dataclasses import dataclass, field
import json
import sys
from math import isfinite
from pathlib import Path
import tempfile

import numpy as np

from .features import feature_settings
from .geometry import coordinates, signed_area
from .i18n import tr
from .safety import Limits


@dataclass
class Carrier:
    id: str
    name: str
    dimensions: list
    marker_ids: list
    references: list
    origin: list
    program: str
    limits: dict
    height_positions: list
    nests: dict = field(default_factory=dict)
    precision: bool = True
    distance_tol: float = 0.12
    residual_tol: float = 0.1
    max_angle: float = 8.0
    max_shift: float = 12.0
    max_height_span: float = 0.5
    max_height_residual: float = 0.15
    max_tilt: float = 2.0
    nominal_z: float = 0.0
    max_z_error: float = 0.5
    calibration_tag: str = ""
    sheet: dict = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip() or not self.name.strip():
            raise ValueError(tr("Nummer und Name eintragen"))
        if (len(self.dimensions) != 2 or not all(isfinite(x) and x > 0 for x in self.dimensions)
                or len(self.marker_ids) != 3 or len(set(self.marker_ids)) != 3
                or not all(type(v) is int and 0 <= v < 1000 for v in self.marker_ids)):
            raise ValueError(tr("Gültige Abmessungen sowie drei unterschiedliche ArUco-IDs erforderlich"))
        refs = coordinates(self.references, 2)
        if refs.shape not in ((3, 2), (4, 2)) or abs(signed_area(refs)) < 1:
            raise ValueError(tr("Referenzen A, B, C (optional D) müssen ein gültiges Dreieck bilden"))
        if len(refs) == 4 and min(np.linalg.norm(refs[3] - refs[i]) for i in range(3)) < 10:
            raise ValueError(tr("Kreuz D liegt zu nah an A, B oder C"))
        coordinates([self.origin, *self.nests.values(), *self.height_positions], 2)
        for value in (self.distance_tol, self.residual_tol, self.max_angle, self.max_shift,
                      self.max_height_span, self.max_height_residual, self.max_tilt, self.max_z_error):
            if not isfinite(value) or value <= 0:
                raise ValueError(tr("Toleranzen müssen positiv und endlich sein"))
        if not isfinite(self.nominal_z):
            raise ValueError(tr("Nennhöhe muss endlich sein"))
        if self.limits:
            Limits(**self.limits)


def read(path, default):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(data, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        except Exception:
            handle.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


DEFAULT_CAMERA = {
    "device_name": None, "device_position": 0, "index": 0, "backend": "DSHOW" if sys.platform == "win32" else "ANY", "width": 1920, "height": 1080, "fps": 15,
    "auto_exposure": None, "exposure": None, "focus": None, "autofocus": None,
    "min_focus": 12.0, "min_marker_edge": 45, "min_marker_contrast": 70,
    "min_marker_quality": 0.76, "max_jitter": 0.55, "frames": 5, "burst_timeout": 4.0,
    "height_tolerance": 0.08, "settle_time": 0.6, "hidden": [],
    "display_rotation": 0, "display_mirror": False, "eco": False, "overlay": True,
}
# Only how the live image is shown. Not part of any measurement, so changing them keeps calibrations and plates.
DISPLAY_KEYS = ("display_rotation", "display_mirror", "eco", "overlay")


def measurement_camera(config):
    """Camera settings that belong to a measurement: everything except the view settings.

    Gives the same dictionary as before the view settings existed, so signatures of taught plates stay valid."""
    return {key: value for key, value in config.items() if key not in DISPLAY_KEYS}
# Settings from v0.9 that only steered the synthetic camera.
OBSOLETE_CAMERA_KEYS = ("simulation_shift", "simulation_angle", "simulation_damage")


def camera_settings(stored):
    config = DEFAULT_CAMERA | {key: value for key, value in stored.items() if key not in OBSOLETE_CAMERA_KEYS}
    validate_camera(config)
    return config
CONFIG = "config.json"
CONTROLLERS = ("grbl", "marlin")
DEFAULT_LINK = {"controller": "grbl", "port": "", "baud": 115200, "jog_feed": 600.0,
                "timeout": 2.0, "move_timeout": 60.0,
                "measurement_max_age": 900.0, "allow_real_writes": False,
                "probe_travel": 30.0, "probe_feed": 100.0, "probe_slow_feed": 20.0, "probe_thickness": None,
                "camera_feed": 400.0, "check_height": 5.0, "enter_hold": 0.5, "manual_spindle": True,
                "beside_source": True, "surface_step": 20.0, "surface_height": 3.0, "surface_reach": 2.0, "max_stretch": 0.3, "rapid_xy": 2400.0, "rapid_z": 480.0,
                "switch_tolerance": 0.3, "switch_side_x": -1, "switch_side_y": -1}
# key: (lowest, highest, name for messages)
LINK_RANGES = {"jog_feed": (10, 3000, tr("Tempo Steuerkreuz")), "timeout": (.1, 10, tr("Antwortzeit")),
               "move_timeout": (1, 120, tr("Max. Fahrzeit")), "measurement_max_age": (60, 3600, tr("Einmessung gültig")),
               "probe_travel": (1, 60, tr("Antastweg")), "probe_feed": (5, 300, tr("Antasttempo")),
               "probe_slow_feed": (2, 60, tr("Antasttempo langsam")), "camera_feed": (20, 1500, tr("Kameratempo")),
               "check_height": (.5, 100, tr("Höhe beim Prüfen")), "enter_hold": (.1, 3, tr("Enter halten")),
               "surface_step": (5, 200, tr("Rasterabstand")), "surface_height": (.5, 30, tr("Fahrhöhe beim Abtasten")),
               "max_stretch": (.1, 2, tr("Max. Abweichung beim Nullen")),
               "surface_reach": (.2, 20, tr("Größte Höhenabweichung")),
               "rapid_xy": (10, 20000, tr("Eilgang X/Y")), "rapid_z": (10, 5000, tr("Eilgang Z")),
               "switch_tolerance": (.05, 5, tr("Toleranz Endschalter"))}


def validate_link(cfg):
    unknown = set(cfg) - set(DEFAULT_LINK)
    if unknown:
        raise ValueError(tr("Unbekannte Einstellung: {}").format(', '.join(sorted(unknown))))
    if cfg["controller"] not in CONTROLLERS or type(cfg["port"]) is not str:
        raise ValueError(tr("Unbekannte Steuerung"))
    if type(cfg["baud"]) is not int or not 1200 <= cfg["baud"] <= 4_000_000:
        raise ValueError(tr("Ungültige Baudrate"))
    for key in ("allow_real_writes", "manual_spindle", "beside_source"):
        if type(cfg[key]) is not bool:
            raise ValueError(tr("{} muss true oder false sein").format(key))
    for key, (low, high, name) in LINK_RANGES.items():
        if type(cfg[key]) not in (int, float) or not low <= cfg[key] <= high:
            raise ValueError(tr("{}: {:g} bis {:g} erlaubt").format(name, low, high))
    if cfg["probe_slow_feed"] > cfg["probe_feed"]:
        raise ValueError(tr("Langsames Antasten darf nicht schneller sein als das erste"))
    if cfg["switch_side_x"] not in (-1, 1) or cfg["switch_side_y"] not in (-1, 1):
        raise ValueError(tr("Seite der Endschalter muss -1 oder 1 sein"))
    thickness = cfg["probe_thickness"]
    if thickness is not None and not (type(thickness) in (int, float) and 0 <= thickness <= 50):
        raise ValueError(tr("Tastplattendicke: 0 bis 50 mm erlaubt"))


def load_settings(folder):
    """(camera, link, features, first start) from config.json. Without it the settings.json of versions up to
    0.18 is taken over; that file stays as it is, so the old version keeps working."""
    folder = Path(folder)
    stored = read(folder / CONFIG, None)
    if stored is not None and set(stored) <= {"language"}:
        stored = None
    old = read(folder / "settings.json", None) if stored is None else None
    if old is not None:
        stored = {"camera": old.get("camera", {}), "link": old.get("estlcam", {})}
    first = stored is None
    stored = stored or {}
    link = DEFAULT_LINK | {key: value for key, value in stored.get("link", {}).items() if key in DEFAULT_LINK}
    if link["controller"] not in CONTROLLERS:         # older versions could also read the Estlcam window
        link["controller"] = DEFAULT_LINK["controller"]
    validate_link(link)
    return (camera_settings(stored.get("camera", {})), link,
            feature_settings(stored.get("features"), existing=not first), first)


def save_settings(folder, camera, link, features):
    path = Path(folder) / CONFIG
    language = {key: value for key, value in (read(path, None) or {}).items() if key == "language"}
    save(path, {"camera": camera, "link": link, "features": features} | language)


def save_language(folder, language):
    """Counts from the next start."""
    path = Path(folder) / CONFIG
    save(path, (read(path, None) or {}) | {"language": language})


def validate_camera(config):
    unknown = set(config) - set(DEFAULT_CAMERA)
    if unknown:
        raise ValueError(tr("Unbekannte Kameraeinstellung: {}").format(', '.join(sorted(unknown))))
    if config["device_name"] is not None and (type(config["device_name"]) is not str or not config["device_name"]):
        raise ValueError(tr("Kameraname muss Text oder null sein"))
    if type(config["device_position"]) is not int or config["device_position"] < 0:
        raise ValueError(tr("device_position benötigt eine Ganzzahl ≥ 0"))
    for key in ("index", "width", "height", "frames"):
        if type(config[key]) is not int:
            raise ValueError(tr("Kameraeinstellung {} benötigt eine Ganzzahl").format(key))
    if not (0 <= config["index"] <= 63 and 320 <= config["width"] <= 4096
            and 240 <= config["height"] <= 2160 and 3 <= config["frames"] <= 25):
        raise ValueError(tr("Ungültiger Kameraindex, Auflösung oder Serienlänge"))
    if config["backend"] not in ("DSHOW", "MSMF", "ANY"):
        raise ValueError(tr("Unbekanntes Kamerabackend"))
    for key, lower, upper in (("fps", 1, 120), ("min_focus", 0, 1e5), ("min_marker_edge", 25, 1000),
                              ("min_marker_contrast", 30, 255), ("min_marker_quality", .65, 1),
                              ("max_jitter", .05, 2), ("height_tolerance", .005, 1),
                              ("burst_timeout", .5, 20), ("settle_time", 0, 5)):
        if not lower <= config[key] <= upper:
            raise ValueError(tr("Ungültige Kameraeinstellung {}").format(key))
    if type(config["hidden"]) is not list or not all(type(name) is str for name in config["hidden"]):
        raise ValueError(tr("hidden benötigt eine Liste von Kameranamen"))
    if type(config["display_rotation"]) is not int or config["display_rotation"] not in (0, 90, 180, 270):
        raise ValueError(tr("display_rotation muss 0, 90, 180 oder 270 sein"))
    for key in ("display_mirror", "eco", "overlay"):
        if type(config[key]) is not bool:
            raise ValueError(tr("{} muss true oder false sein").format(key))
    for key in ("auto_exposure", "exposure", "focus", "autofocus"):
        if config[key] is not None and not isfinite(config[key]):
            raise ValueError(tr("Ungültige Kameraeinstellung {}").format(key))

