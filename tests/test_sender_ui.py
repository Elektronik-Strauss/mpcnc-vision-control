"""The sender page in the real window with simulated GRBL: keys, quick restart, warnings."""
import time

import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402

from mpcnc_vision import ui  # noqa: E402

BODY = "".join(f"G1 X{i % 7} Y{i % 5} F1500\n" for i in range(1, 80))


@pytest.fixture
def window(tmp_path, monkeypatch):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "la"))
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *a, **k: pytest.fail(str(a[-1])))
    w = ui.MainWindow(tmp_path, demo=True)
    folder = tmp_path / "programme"
    folder.mkdir(exist_ok=True)
    (folder / "teil-ausgerichtet-20261227-111434.nc").write_text(
        "G21 G90\nG0 Z5\nG0 X0 Y0\nG1 Z-1 F600\n" + BODY + "G0 Z5\nG0 X0 Y0\nM30\n")
    w.show()
    spin(lambda: w.job is None and w.link.checked)
    w.release_motion()
    spin(lambda: w.job is None and w.link.armed)
    w.nav.setCurrentRow(1)
    w.sender_page.reload()
    w.link.transport.speedup = 300
    page = w.sender_page
    w.link.transport.machine.update(X=100.0, Y=100.0, Z=35.0)
    spin(lambda: page.sender.report is not None)
    yield w
    w.link.stop()
    spin(lambda: not page.sender.running and w.job is None)
    w.close()


def spin(condition, timeout=6):
    deadline = time.monotonic() + timeout
    while not condition():
        QtWidgets.QApplication.processEvents()
        assert time.monotonic() < deadline, "Zeit abgelaufen"
        time.sleep(0.003)


def key(window, code, kind=QEvent.Type.KeyPress):
    event = QKeyEvent(kind, code, Qt.KeyboardModifier.NoModifier)
    return window.sender_page.keys.eventFilter(window, event)


def zero(window):
    window.sender_page.zero("XYZ")
    spin(lambda: window.job is None)


def confirm_and_start(page):
    page.start_or_resume()              # aligned for another nulling: first press only confirms
    assert not page.sender.running
    page.start_or_resume()
    spin(lambda: page.sender.running)


def test_file_is_listed_and_quick_restart_without_clicks(window):
    page = window.sender_page
    assert page.files.count() == 1 and page.job is not None
    zero(window)
    confirm_and_start(page)
    spin(lambda: not page.sender.running and page.sender.events.empty())
    page.refresh()
    assert page.state.text().startswith("BEREIT") and not page.alert
    key(window, Qt.Key.Key_Return)          # again: only hold Enter
    spin(lambda: page.sender.running)
    key(window, Qt.Key.Key_Return, QEvent.Type.KeyRelease)
    spin(lambda: not page.sender.running)


def test_short_enter_does_not_start(window):
    page = window.sender_page
    zero(window)
    page.start_or_resume()
    key(window, Qt.Key.Key_Return)
    key(window, Qt.Key.Key_Return, QEvent.Type.KeyRelease)
    end = time.monotonic() + 0.8
    spin(lambda: time.monotonic() > end)
    assert not page.sender.running


def test_space_and_escape_work_on_other_pages_and_block_everything_else(window):
    page = window.sender_page
    zero(window)
    window.link.transport.speedup = 3
    confirm_and_start(page)
    window.nav.setCurrentRow(0)
    with pytest.raises(ValueError, match="Programm läuft"):
        window.link_required()
    with pytest.raises(ValueError, match="Programm läuft"):
        window.disconnect_link()
    window.refresh()
    assert not window.side_jog.keys_on and window.side_jog.halt.isEnabled() and not window.connect_button.isEnabled()
    assert key(window, Qt.Key.Key_Space)
    spin(lambda: page.sender.paused)
    assert key(window, Qt.Key.Key_Escape)
    spin(lambda: not page.sender.running)
    spin(lambda: page.sender.events.empty())
    assert not window.link.abort.is_set() and window.link.zeroed == set("XYZ")
    assert not key(window, Qt.Key.Key_Space)     # nothing running: space is an ordinary key again


def test_header_stop_ends_program_but_keeps_zero(window):
    page = window.sender_page
    zero(window)
    window.link.transport.speedup = 3
    confirm_and_start(page)
    window.abort()
    spin(lambda: not page.sender.running)
    assert not window.link.abort.is_set() and window.link.zeroed == set("XYZ")


def test_alarm_shows_banner_and_blocks(window):
    page = window.sender_page
    zero(window)
    window.link.transport.fail_at = (20, "alarm")
    confirm_and_start(page)
    spin(lambda: bool(page.alert))
    page.refresh()
    assert page.banner_box.isVisible() and "ALARM:1" in page.banner.text()
    page.start_or_resume()
    assert not page.sender.running


def test_failed_visual_check_requires_new_zero(window):
    page = window.sender_page
    zero(window)
    page.check_zero()
    spin(lambda: window.job is None)
    assert page.checking and page.problems()[0]
    page.judge(False)
    assert "neu nullen" in page.alert and window.link.zeroed == set()
    page.clear_alert()
    assert any("nicht genullt" in text for text in page.problems()[0])


def pause(seconds):
    end = time.monotonic() + seconds
    spin(lambda: time.monotonic() > end)


def press(window, seconds=0.4):
    window.link.transport.start_button = True
    pause(seconds)
    window.link.transport.start_button = False


def test_start_button_on_z_limit_input(window):
    page = window.sender_page
    zero(window)
    page.use_button.setChecked(True)
    pause(0.8)
    press(window)
    pause(0.4)
    assert not page.sender.running               # unconfirmed hint: not by the button
    page.start_or_resume()                       # confirmed at the PC
    window.link.transport.speedup = 3
    press(window)
    spin(lambda: page.sender.running)
    page.pause()
    spin(lambda: page.sender.paused)
    pause(0.8)
    press(window)
    spin(lambda: not page.sender.paused)
    assert page.sender.running
    page.stop()
    spin(lambda: not page.sender.running)


def test_start_button_off_or_hard_limits(window):
    page = window.sender_page
    zero(window)
    page.start_or_resume()
    pause(0.8)
    press(window)
    pause(0.4)
    assert not page.sender.running               # box not ticked
    page.use_button.setChecked(True)
    window.link.settings[21] = 1.0
    press(window)
    pause(0.4)
    assert not page.sender.running and "$21" in page.button_state.text()


def test_button_on_x_is_blocked_once_the_end_switch_is_there(window):
    page = window.sender_page
    zero(window)
    page.start_or_resume()
    page.use_button.setChecked(True)
    window.link.transport.button_pin = "X"
    page.button_pin.setCurrentIndex(1)
    assert page.sender.button.pin == "X" and page.config["button_pin"] == "X"
    window.link.switches = {"X": -1.0, "Y": -1.0}
    page.switch_config["offset"] = dict(window.link.switches)
    page.switch_client = window.link
    pause(0.8)
    press(window)
    pause(0.4)
    assert not page.sender.running and "Endschalter" in page.button_state.text()


def test_enter_in_input_field_does_not_start(window):
    page = window.sender_page
    zero(window)
    page.start_or_resume()
    field = QtWidgets.QLineEdit(page)
    field.show()
    window.activateWindow()
    field.setFocus()
    spin(lambda: QtWidgets.QApplication.focusWidget() is field)
    assert not key(window, Qt.Key.Key_Return)
    pause(0.8)
    assert not page.sender.running


def test_probe_sets_z_zero_on_the_surface(window):
    page = window.sender_page
    page.probe()
    spin(lambda: "Z" in window.link.zeroed and window.job is None)
    machine_z = window.link.transport.machine["Z"]
    assert machine_z - window.link.wco[2] == pytest.approx(machine_z - (ui.DEMO_SENSOR_Z - 2.0), abs=0.01)


def test_next_plate_without_reconnecting(window):
    window.link.prepare_relative()
    window.mode = "REL"
    window.machine_coordinates()
    assert window.mode == "ABS" and not window.link.relative
