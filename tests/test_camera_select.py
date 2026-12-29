import pytest

from mpcnc_vision.devices import position_among, resolve_index
from mpcnc_vision.store import DEFAULT_CAMERA, camera_settings, validate_camera

DEVICES = [(0, "Integrated Webcam"), (1, "USB Camera"), (2, "USB Camera")]


def test_named_camera_found_by_name_not_index():
    cfg = DEFAULT_CAMERA | {"device_name": "USB Camera", "index": 0}
    assert resolve_index(cfg, DEVICES) == 1
    assert resolve_index(cfg | {"device_position": 1}, DEVICES) == 2
    assert position_among(DEVICES, 2) == 1


def test_missing_camera_never_falls_back_to_laptop():
    cfg = DEFAULT_CAMERA | {"device_name": "USB Camera"}
    with pytest.raises(RuntimeError, match="nicht gefunden"):
        resolve_index(cfg, [(0, "Integrated Webcam")])


def test_old_simulation_settings_are_dropped():
    cfg = camera_settings({"index": 1, "simulation_shift": [1, 2], "simulation_angle": 3.0,
                           "simulation_damage": False})
    assert cfg["index"] == 1 and "simulation_shift" not in cfg
    with pytest.raises(ValueError, match="Unbekannte"):
        validate_camera(cfg | {"foo": 1})
