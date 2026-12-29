"""Functions that can be switched off, the first start, and taking over the settings of older versions."""
import json

import pytest

from mpcnc_vision.devices import linux_cameras
from mpcnc_vision.features import FEATURES
from mpcnc_vision.store import DEFAULT_LINK, load_settings, save_settings, validate_link

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from mpcnc_vision import ui  # noqa: E402
from mpcnc_vision.setup_ui import SetupDialog  # noqa: E402


def test_new_installation_starts_simple(tmp_path):
    camera, link, features, first = load_settings(tmp_path)
    assert first and link == DEFAULT_LINK
    assert features["sender"] and not features["start_button"] and not features["end_switches"]
    save_settings(tmp_path, camera, link, features)
    assert not load_settings(tmp_path)[3]


def test_older_settings_are_taken_over_and_left_alone(tmp_path):
    old = {"camera": {"device_name": "USB Camera", "simulation_shift": [1, 2]},
           "estlcam": {"controller": "grbl", "port": "COM9", "jog_feed": 900.0, "probe_thickness": 1.5}}
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(old))
    before = path.read_bytes()
    camera, link, features, first = load_settings(tmp_path)
    assert not first and all(features.values())             # nothing disappears for an existing user
    assert link["port"] == "COM9" and link["jog_feed"] == 900.0 and link["probe_thickness"] == 1.5
    assert camera["device_name"] == "USB Camera"
    save_settings(tmp_path, camera, link, features | {"labels": False})
    assert path.read_bytes() == before and not load_settings(tmp_path)[2]["labels"]


def test_controller_that_no_longer_exists_becomes_grbl(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"estlcam": {"controller": "estlcam", "title_pattern": "x"}}))
    assert load_settings(tmp_path)[1]["controller"] == "grbl"


@pytest.mark.parametrize("change", [{"controller": "x"}, {"camera_feed": 9000}, {"switch_side_x": 0}, {"baud": "1"},
                                    {"unknown": 1}, {"probe_feed": 10.0, "probe_slow_feed": 50.0}])
def test_wrong_settings_are_refused(change):
    with pytest.raises(ValueError):
        validate_link(DEFAULT_LINK | change)


def test_linux_camera_names(tmp_path):
    for node, index, name in (("video0", 0, "Cam A"), ("video1", 1, "Cam A"), ("video2", 0, "Cam B")):
        (tmp_path / node).mkdir()
        (tmp_path / node / "index").write_text(f"{index}\n")
        (tmp_path / node / "name").write_text(f"{name}\n")
    assert linux_cameras(tmp_path) == [(0, "Cam A"), (2, "Cam B")]


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setattr(ui.MainWindow, "first_steps", lambda self: None)
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *a, **k: pytest.fail(str(a[-1])))
    window = ui.MainWindow(tmp_path)
    yield window
    window.close()


def pages(window):
    return [window.nav.item(i).text() for i in range(window.nav.count()) if not window.nav.item(i).isHidden()]


def test_first_start_dialog_sets_controller_and_functions(window, tmp_path):
    dialog = SetupDialog(window, first=True)
    assert dialog.link.allow.isChecked()
    dialog.link.controller.setCurrentIndex(dialog.link.controller.findData("marlin"))
    dialog.link.port.setEditText("192.168.0.20:23")
    dialog.features.boxes["labels"].setChecked(True)
    dialog.finish()
    _, link, features, first = load_settings(tmp_path)
    assert not first and link["controller"] == "marlin" and link["port"] == "192.168.0.20:23"
    assert features["labels"] and not features["height_map"]


def test_pages_follow_the_functions(window):
    assert pages(window) == ["Fräsen", "Sender", "Platten", "Kalibrieren", "Einstellungen", "Diagnose"]
    everything = {key: True for key in FEATURES}
    window.set_features(everything)
    assert "Höhe messen" in pages(window) and window.has("end_switches")
    window.nav.setCurrentRow(1)
    window.set_features(everything | {"sender": False})
    assert "Sender" not in pages(window) and window.nav.currentRow() == 0
    assert not window.has("start_button")                   # needs the sender page
    assert [label.text()[0] for frame, _, label in window.steps if not frame.isHidden()] == ["1", "2", "3", "4"]
    window.set_features(everything | {"touch_plate": False})
    assert [label.text() for frame, _, label in window.steps if not frame.isHidden()][-1] == "3  Programm ausrichten"


@pytest.mark.parametrize("controller, switches", [("grbl", True), ("marlin", False)])
def test_functions_a_controller_cannot_do_are_hidden(window, controller, switches):
    window.set_features({key: True for key in FEATURES})
    window.apply_settings(False, window.link_cfg | {"controller": controller})
    assert window.has("sender") and window.has("touch_plate")
    assert window.has("end_switches") == window.has("start_button") == switches
    assert window.settings_page.features.boxes["end_switches"].isEnabled() == switches


def test_settings_page_saves_every_field(window, tmp_path):
    page = window.settings_page
    page.numbers["check_height"].setValue(8)
    page.sides["x"].setCurrentIndex(1)
    page.manual_spindle.setChecked(False)
    page.save_link()
    link = load_settings(tmp_path)[1]
    assert (link["check_height"], link["switch_side_x"], link["manual_spindle"]) == (8, 1, False)
    page.features.boxes["labels"].click()
    assert load_settings(tmp_path)[2]["labels"]
