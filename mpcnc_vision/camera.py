"""Camera acquisition off the UI thread, with timestamped fresh frame bursts."""
from collections import deque
from functools import lru_cache
import sys
import threading
import time

import cv2 as cv
import numpy as np

from .devices import capture_api
from .i18n import tr
from .vision import marker_tile, SIZE, CROSS_CENTER


DEMO_IDS = [71, 72, 73]
DEMO_REFERENCE = np.float64([[61, 110], [131, 109], [85, 68]])
# Synthetic scene used only in demo mode (--demo) and automated tests.
DEMO_SCENE = {"shift": (2.6, -1.7), "angle": 3.0, "damaged": False}


def demo_scene(width, height, *, shift=(2.6, -1.7), angle=3.0, precision=True, damaged=False,
               spindle_xy=(100, 100)):
    image = np.full((height, width), 226, np.uint8)
    scale = min(width/155, height/88)
    matrix = [[1/scale, 0, -width/(2*scale)],
              [0, -1/scale, height/(2*scale)], [0, 0, 1]]
    center = DEMO_REFERENCE.mean(axis=0)
    angle = np.deg2rad(angle)
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    targets = (DEMO_REFERENCE - center) @ rotation.T + center + shift
    for marker_id, target in zip(DEMO_IDS, targets):
        tile = marker_tile(marker_id, precision)
        if damaged and marker_id == DEMO_IDS[2]:
            tile[190:235, 65:110] = 170
        h, w = tile.shape
        center_tile = np.array(CROSS_CENTER if precision else ((SIZE-1)/2, (SIZE-1)/2)) + 20
        corners = np.float32([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]])
        offsets = (corners - center_tile) * (10/SIZE) * [1, -1]
        world = target + offsets @ rotation.T
        pixels = np.float32((world - spindle_xy) * [scale, -scale] + [width/2, height/2])
        warp = cv.getPerspectiveTransform(corners, pixels)
        cv.warpPerspective(tile, warp, (width, height), image, flags=cv.INTER_LINEAR,
                           borderMode=cv.BORDER_TRANSPARENT)
    plane = {"z": 0.0, "matrix": matrix,
             "domain": [[1, 1], [width-2, 1], [width-2, height-2], [1, height-2]]}
    return cv.cvtColor(image, cv.COLOR_GRAY2BGR), plane, targets


class Camera:
    def __init__(self, config, simulation, *, index=None, label=None, error=None):
        self.config = config
        self.simulation = simulation
        self.index = config["index"] if index is None else index
        self.label = label
        self.stop_event = threading.Event()
        self.condition = threading.Condition()
        self.frames = deque(maxlen=config["frames"])
        self.error = error
        self.actual = {}
        self.plane = None
        self.sim_position = lambda: (100, 100)
        self.busy = False           # power saving: a program runs, the picture is hardly needed
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def start(self):
        if self.error is None:
            self.thread.start()

    def close(self):
        self.stop_event.set()
        with self.condition:
            self.condition.notify_all()

    def _serve(self):
        cfg = self.config
        capture = None
        try:
            if self.simulation:
                last_xy = None
                self.actual = {"Backend": "Simulation", "width": cfg["width"], "height": cfg["height"]}
            else:
                capture = cv.VideoCapture(self.index, capture_api(cfg["backend"]))
                if not capture.isOpened():
                    raise RuntimeError(tr("Kamera „{}“ konnte nicht geöffnet werden. Ist sie in einem anderen "
                                          "Programm geöffnet?").format(self.label or self.index))
                if sys.platform == "linux":      # uncompressed full HD gives only a few pictures per second
                    capture.set(cv.CAP_PROP_FOURCC, cv.VideoWriter.fourcc(*"MJPG"))
                self.actual["Camera"] = self.label or f"Index {self.index}"
                self.actual["Index"] = self.index
                properties = {"width": cv.CAP_PROP_FRAME_WIDTH, "height": cv.CAP_PROP_FRAME_HEIGHT,
                              "fps": cv.CAP_PROP_FPS, "auto_exposure": cv.CAP_PROP_AUTO_EXPOSURE,
                              "exposure": cv.CAP_PROP_EXPOSURE, "autofocus": cv.CAP_PROP_AUTOFOCUS,
                              "focus": cv.CAP_PROP_FOCUS}
                for key, prop in properties.items():
                    value = cfg[key]
                    if value is not None:
                        applied = capture.set(prop, value)
                        self.actual[f"{key} applied"] = bool(applied)
                    self.actual[key] = capture.get(prop)
                self.actual["Backend"] = capture.getBackendName()
            while not self.stop_event.is_set():
                if self.simulation:
                    xy = self.sim_position()
                    if xy != last_xy:
                        scene, self.plane, _ = demo_scene(cfg["width"], cfg["height"], spindle_xy=xy,
                                                          shift=DEMO_SCENE["shift"],
                                                          angle=DEMO_SCENE["angle"],
                                                          damaged=DEMO_SCENE["damaged"])
                        focus = focus_score(scene)
                        last_xy = xy
                    image = scene
                else:
                    ok, image = capture.read()
                    if not ok or image is None:
                        raise RuntimeError(tr("Kein Kamerabild erhalten. USB-Kabel prüfen und Kamera neu starten."))
                    focus = focus_score(image)
                with self.condition:
                    self.frames.append((time.monotonic(), image, focus))
                    self.condition.notify_all()
                if self.simulation:
                    self.stop_event.wait(1/cfg["fps"])
                elif cfg.get("eco"):
                    pause = time.monotonic() + (0.9 if self.busy else 0.2)
                    while time.monotonic() < pause and not self.stop_event.is_set():
                        capture.grab()      # keeps the picture fresh without decoding it
        except Exception as error:
            with self.condition:
                self.error = str(error)
                self.condition.notify_all()
        finally:
            if capture is not None:
                capture.release()

    def latest(self):
        with self.condition:
            item = self.frames[-1] if self.frames else None
            if self.error or (item and time.monotonic() - item[0] > 1):
                return None
            return item

    def burst(self, abort=None):
        start = time.monotonic()
        deadline = start + self.config["burst_timeout"]
        count = self.config["frames"]
        with self.condition:
            while not self.error and not self.stop_event.is_set():
                if abort is not None and abort.is_set():
                    raise RuntimeError(tr("Kameramessung abgebrochen"))
                frames = [(image, focus) for timestamp, image, focus in self.frames if timestamp > start]
                if len(frames) >= count:
                    return frames
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self.condition.wait(min(remaining, 0.1))
        raise RuntimeError(self.error or tr("Zeitüberschreitung bei frischer Bildserie"))


def undistort(image, intrinsics):
    if intrinsics is None:
        return image
    if tuple(intrinsics["size"]) != image.shape[1::-1]:
        raise ValueError(tr("Die Auflösung passt nicht zur Kalibrierung. Linse neu kalibrieren."))
    maps = _maps(np.asarray(intrinsics["matrix"], float).tobytes(), np.asarray(intrinsics["distortion"], float).tobytes(),
                 image.shape[1::-1])
    return cv.remap(image, *maps, cv.INTER_LINEAR)


@lru_cache(maxsize=2)
def _maps(matrix, distortion, size):
    """Computed once per lens: cv.undistort does it again for every picture."""
    matrix = np.frombuffer(matrix).reshape(3, 3)
    return cv.initUndistortRectifyMap(matrix, np.frombuffer(distortion), None, matrix, size, cv.CV_16SC2)


def focus_score(image):
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY) if image.ndim == 3 else image
    return float(cv.Laplacian(gray, cv.CV_32F).var())


def read_image(path):
    image = cv.imdecode(np.fromfile(path, dtype=np.uint8), cv.IMREAD_COLOR)
    if image is None:
        raise ValueError(tr("Bilddatei kann nicht gelesen werden: {}").format(path))
    return image


def write_image(path, image):
    ok, data = cv.imencode(".png", image)
    if not ok:
        raise ValueError(tr("PNG-Bild konnte nicht kodiert werden"))
    data.tofile(path)

