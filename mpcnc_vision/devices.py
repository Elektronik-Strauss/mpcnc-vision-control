"""Find connected cameras by name, so the selection survives reboots and replugging."""
import logging
from pathlib import Path
import sys

import cv2 as cv

from .i18n import tr

LOG = logging.getLogger(__name__)
LINUX_DEVICES = Path("/sys/class/video4linux")
BACKENDS = {"win32": {"DSHOW": "DirectShow", "MSMF": "Media Foundation"}}


def capture_api(backend):
    """OpenCV backend. ANY means the usual one of the system, so that it matches the list below."""
    if backend == "ANY":
        backend = {"linux": "V4L2", "darwin": "AVFOUNDATION"}.get(sys.platform, "ANY")
    return getattr(cv, f"CAP_{backend}", cv.CAP_ANY)


def list_cameras(backend="ANY", probe_limit=6):
    """[(index, name)] with the indexes OpenCV uses. Numbered entries when the system gives no names."""
    try:
        if sys.platform == "win32" and backend in ("DSHOW", "ANY"):
            from pygrabber.dshow_graph import FilterGraph    # same order as the DSHOW backend
            return [(index, str(name)) for index, name in enumerate(FilterGraph().get_input_devices())]
        if sys.platform == "linux":
            return linux_cameras()
        if sys.platform == "darwin":
            from cv2_enumerate_cameras import enumerate_cameras
            return [(camera.index, camera.name) for camera in enumerate_cameras(cv.CAP_AVFOUNDATION)]
    except Exception:  # pragma: no cover - depends on the drivers
        LOG.exception("Kameranamen nicht verfügbar, prüfe Indizes einzeln")
    return probe_cameras(backend, probe_limit)


def linux_cameras(folder=LINUX_DEVICES):
    """Names from sysfs. A webcam has a second node for metadata (index 1), which gives no pictures."""
    found = []
    for node in folder.glob("video*"):
        try:
            if int((node / "index").read_text()) == 0:
                found.append((int(node.name[5:]), (node / "name").read_text().strip()))
        except (OSError, ValueError):
            continue
    return sorted(found)


def probe_cameras(backend="ANY", limit=6):
    found = []
    for index in range(limit):
        capture = cv.VideoCapture(index, capture_api(backend))
        try:
            if capture.isOpened():
                found.append((index, f"Kamera {index}"))
        finally:
            capture.release()
    return found


def resolve_index(config, devices):
    """Index for the configured camera. A missing named camera is an error, never a silent fallback."""
    name = config.get("device_name")
    if not name:
        return config["index"]
    matches = [index for index, label in devices if label == name]
    if not matches:
        raise RuntimeError(tr("Kamera „{}“ nicht gefunden. USB-Kabel prüfen oder oben eine andere Kamera wählen.").format(
                              name))
    # Several identical models: keep the stored position among equally named devices.
    position = config.get("device_position", 0)
    return matches[position] if position < len(matches) else matches[0]


def position_among(devices, index):
    name = dict(devices)[index]
    return [i for i, label in devices if label == name].index(index)


def list_ports():
    """Serial ports as [(device, description)], USB devices first."""
    try:
        from serial.tools import list_ports as tools
        ports = [port for port in tools.comports() if not port.device.startswith("/dev/ttyS")]
    except Exception:
        LOG.exception("Anschlüsse nicht lesbar")
        return []
    ports.sort(key=lambda port: (port.vid is None, port.device))
    return [(port.device, port.description if port.description != "n/a" else "") for port in ports]
