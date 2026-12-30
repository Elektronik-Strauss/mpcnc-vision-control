"""Nulling with an optional QR code on the plate, and going on after the camera was lost."""
from dataclasses import replace
import time

import cv2 as cv
import numpy as np
import pytest
from PySide6 import QtWidgets

from mpcnc_vision import i18n
from mpcnc_vision.camera_assist import PlateWindow
from mpcnc_vision.plate_codes import PlateCodes
from mpcnc_vision.printout import write_code_sheet
from mpcnc_vision.store import Carrier
from mpcnc_vision.vision import marker_tile
from test_plate_teach import Camera, over, render
from test_find_cross import MATRIX, PLANE, TAUGHT
from test_sender_ui import spin, window  # noqa: F401

CODE = np.array(TAUGHT[0]) + (45.0, 30.0)            # place of the code on every plate, plate coordinates


def plate(key, number, references=TAUGHT):
    return Carrier(key, f"Platte {key}", [100, 100], [number, number + 1, number + 2], [list(p) for p in references],
                   [25, 35], "", {}, [], calibration_tag="kamera")


class PlateCamera(Camera):
    """Crosses and QR codes seen from the simulated machine. Can lose its picture like a pulled cable."""
    error = None
    plane = PLANE
    size = 16.0

    def __init__(self, simulator, crosses, codes=()):
        super().__init__(simulator, crosses)
        self.codes = codes
        self.config |= {"min_marker_edge": 30, "min_marker_contrast": 70, "min_marker_quality": .7}
        self.bursts = 0
        self.dies_at = None

    def burst(self, abort=None):
        self.bursts += 1
        if self.dies_at is not None and self.bursts >= self.dies_at:
            self.error = "Kein Kamerabild erhalten."
        if self.error:
            raise RuntimeError(self.error)
        return [(self.picture(), 100.0)] * 5

    def picture(self):
        spindle = np.array([self.simulator.machine["X"], self.simulator.machine["Y"]])
        image = render(self.crosses, spindle, self.matrix)
        inverse = np.linalg.inv(self.matrix)
        for number, place in self.codes:
            tile = marker_tile(number, precision=False)
            half = self.size * tile.shape[0] / 140 / 2
            corners = np.asarray(place) - spindle + [[-half, half], [half, half], [half, -half], [-half, -half]]
            pixel = np.column_stack((corners, np.ones(4))) @ inverse.T
            warp = cv.getPerspectiveTransform(np.float32([[0, 0], [180, 0], [180, 180], [0, 180]]),
                                              np.float32(pixel[:, :2] / pixel[:, 2:]))
            cv.warpPerspective(cv.cvtColor(tile, cv.COLOR_GRAY2BGR), warp, image.shape[1::-1], image,
                               borderMode=cv.BORDER_TRANSPARENT)
        return image

    def latest(self):
        return None if self.error else (time.monotonic(), self.picture(), 100.0)

    def close(self):
        pass


@pytest.fixture
def bench(window, monkeypatch):  # noqa: F811
    plates = {key: plate(key, number) for key, number in (("P1", 0), ("P2", 3))}
    chosen = ["P1"]
    window.camera.close()
    window.camera_timer.stop()
    window.carriers = plates
    monkeypatch.setattr(window, "carrier", lambda: plates[chosen[0]])
    monkeypatch.setattr(window, "usable_carriers", lambda: list(plates.values()))
    monkeypatch.setattr(window, "select_carrier", lambda key: chosen.__setitem__(0, key))
    window.link.transport.speedup = 3000

    def start(codes, mode="null"):
        window.camera = PlateCamera(window.link.transport, TAUGHT, codes)
        x, y = over(TAUGHT[0], 3, -2)
        window.link.transport.machine.update(X=x, Y=y, Z=35.0)
        dialog = PlateWindow(window, window.carrier(), mode)
        return dialog

    yield window, plates, start
    window.camera = type("Gone", (), {"error": "", "busy": False, "close": lambda s: None, "latest": lambda s: None})()


def press(window, dialog, text):  # noqa: F811
    for index in range(dialog.buttons.count()):
        if dialog.buttons.itemAt(index).widget().text() == text:
            dialog.buttons.itemAt(index).widget().click()
            spin(lambda: window.job is None, 60)
            return
    raise AssertionError((text, texts(dialog)))


def texts(dialog):
    return [dialog.buttons.itemAt(i).widget().text() for i in range(dialog.buttons.count())]


def test_plate_without_code_needs_none(bench):
    window, plates, start = bench
    dialog = start([])
    press(window, dialog, "Los")
    assert dialog.result is not None and not dialog.code_row.isVisibleTo(dialog)


def test_nulling_starts_again_after_the_picture_was_lost(bench):
    window, plates, start = bench
    dialog = start([])
    old = window.camera
    old.dies_at = 5
    press(window, dialog, "Los")
    assert dialog.result is None and "Kein Kamerabild" in dialog.message.text()
    assert "von selbst" in dialog.message.text() and "Los" in texts(dialog)
    window.camera = PlateCamera(window.link.transport, TAUGHT)     # the app has started the camera anew
    x, y = over(TAUGHT[0], 3, -2)
    window.link.transport.machine.update(X=x, Y=y, Z=33.0)          # another height is fine for a new start
    press(window, dialog, "Los")
    assert dialog.result is not None, dialog.message.text()


def test_teaching_keeps_its_crosses_when_the_picture_was_lost(bench):
    window, plates, start = bench
    dialog = start([], "teach")
    press(window, dialog, "A hier suchen")
    window.camera.error = "weg"
    press(window, dialog, "B hier suchen")
    assert "A" in dialog.plate.readings and dialog.waiting == "B"
    window.camera = PlateCamera(window.link.transport, TAUGHT)
    x, y = over(TAUGHT[1], 2, 2)
    window.link.transport.machine.update(X=x, Y=y)
    press(window, dialog, "B hier suchen")
    assert "B" in dialog.plate.readings, dialog.message.text()


def test_code_is_taught_after_nulling_and_checked_next_time(bench):
    window, plates, start = bench
    dialog = start([(120, CODE)])
    press(window, dialog, "Los")
    press(window, dialog, "QR-Code dazunehmen")
    x, y = over(CODE, 4, 3)
    window.link.transport.machine.update(X=x, Y=y)
    press(window, dialog, "QR-Code hier")
    code = window.plate_code(plates["P1"])
    assert code.number == 120 and np.allclose(code.point, CODE, atol=.3)
    assert dialog.result is not None and "QR-Code dazunehmen" not in texts(dialog)
    assert PlateCodes(window.directory).of(plates["P1"]) == code      # still there after a restart

    dialog = start([(120, CODE)])
    press(window, dialog, "Los")
    assert dialog.result is not None and dialog.code_seen and dialog.carrier.id == "P1"


def test_other_plate_is_noticed_by_its_code(bench):
    window, plates, start = bench
    window.codes.put(plates["P1"], 120, CODE)
    window.codes.put(plates["P2"], 121, CODE)
    dialog = start([(121, CODE)])
    press(window, dialog, "Los")
    assert dialog.result is not None and dialog.carrier.id == "P2" and window.carrier().id == "P2"
    assert "nicht „Platte P1“" in dialog.message.text()


def test_missing_code_stops_and_can_be_skipped(bench):
    window, plates, start = bench
    window.codes.put(plates["P1"], 120, CODE)
    dialog = start([(300, CODE)])
    press(window, dialog, "Los")
    assert dialog.result is None and "sondern Nr. 300" in dialog.message.text()
    assert window.measurement is None
    press(window, dialog, "Noch einmal prüfen")
    assert dialog.result is None and dialog.waiting == "QR"
    press(window, dialog, "Ohne QR-Code weiter")
    assert dialog.result is not None


def test_check_can_be_switched_off(bench):
    window, plates, start = bench
    window.codes.put(plates["P1"], 120, CODE)
    window.auto_id.setChecked(False)
    dialog = start([])
    press(window, dialog, "Los")
    assert dialog.result is not None
    window.features = window.features | {"labels": False}
    window.auto_id.setChecked(True)
    dialog = start([])
    press(window, dialog, "Los")
    assert dialog.result is not None and "QR-Code dazunehmen" not in texts(dialog)


def test_a_number_belongs_to_one_plate(bench):
    window, plates, start = bench
    window.codes.put(plates["P2"], 120, CODE)
    with pytest.raises(ValueError, match="klebt schon auf „Platte P2“"):
        window.set_code(plates["P1"], 120, CODE)
    assert 120 not in window.free_numbers(101) and window.free_numbers(101)[0] == 101


def test_code_follows_new_name_and_new_teaching(tmp_path):
    codes, before = PlateCodes(tmp_path), plate("P1", 0)
    codes.put(before, 120, CODE)
    renamed = replace(before, id="P9")
    codes.carrier_changed(before, renamed)
    assert codes.of(renamed).number == 120 and codes.owner(120) == "P9"
    moved = plate("P9", 0, np.asarray(TAUGHT) + (12, -7))
    codes.carrier_changed(renamed, moved)
    assert np.allclose(codes.of(moved).point, CODE + (12, -7), atol=.01)
    codes.remove("P9")
    assert PlateCodes(tmp_path).codes == {}
    (tmp_path / "qr-codes.json").write_text("kaputt")
    assert PlateCodes(tmp_path).codes == {}


def test_code_sheet(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    write_code_sheet(tmp_path / "codes.pdf", list(range(101, 200)))
    assert (tmp_path / "codes.pdf").read_bytes().startswith(b"%PDF")


def test_questions_have_german_buttons():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    assert i18n.translate_qt(app)
    buttons = QtWidgets.QMessageBox.StandardButton
    box = QtWidgets.QMessageBox()
    box.setStandardButtons(buttons.Yes | buttons.No | buttons.Cancel | buttons.Ok)
    names = [box.button(b).text().replace("&", "") for b in (buttons.Yes, buttons.No, buttons.Cancel, buttons.Ok)]
    assert names == ["Ja", "Nein", "Abbrechen", "OK"]
