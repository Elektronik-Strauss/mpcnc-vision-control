"""Short confirmation after saving, small labels and the window that learns an own mark."""
import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision import marks
from mpcnc_vision.camera_assist import MarkWindow
from mpcnc_vision.vision import CROSS_ARM, CROSS_CENTER, CROSS_LINE_MM, SIZE, Detector, marker_tile
from mpcnc_vision.widgets import Toast
from test_cross_mark import picture
from test_marks import scene
from test_sender_ui import spin, window  # noqa: F401


def toasts(owner):
    return [toast.text() for toast in owner.findChildren(Toast) if toast.isVisible()]


def test_saving_is_confirmed_and_the_note_vanishes(window, monkeypatch):  # noqa: F811
    monkeypatch.setattr(Toast, "TIME", 300)
    window.settings_page.save_link()
    assert toasts(window) == ["✓ Änderung übernommen"]
    window.saved("Zweite")
    assert toasts(window) == ["✓ Zweite"]              # one at a time
    spin(lambda: not toasts(window))


def test_switching_a_function_is_confirmed(window):  # noqa: F811
    window.set_features(dict(window.features))
    assert toasts(window) == ["✓ Änderung übernommen"]


@pytest.mark.parametrize("code_mm, px_per_mm", [(16, 6), (16, 8), (16, 12), (10, 10)])
def test_label_as_small_as_the_cross_is_read(code_mm, px_per_mm):
    fine = 48                                         # drawn at 48 px/mm like the printer does, then seen by the camera
    scale = code_mm * fine / SIZE
    tile = cv.resize(marker_tile(7, cross=False), None, fx=scale, fy=scale, interpolation=cv.INTER_NEAREST)
    x, y = ((v + 20) * scale for v in CROSS_CENTER)
    arm, half = CROSS_ARM * scale, CROSS_LINE_MM * fine / 2
    tile[int(y - half):int(y + half), int(x - arm):int(x + arm)] = 0
    tile[int(y - arm):int(y + arm), int(x - half):int(x + half)] = 0
    room = int(8 * fine)
    paper = cv.copyMakeBorder(tile, room, room, room, room, cv.BORDER_CONSTANT, value=255)
    middle = (paper.shape[1] / 2, paper.shape[0] / 2)
    turn = cv.getRotationMatrix2D(middle, 11, 1)
    paper = cv.warpAffine(paper, turn, paper.shape[::-1], borderValue=255)
    seen = cv.resize(paper, None, fx=px_per_mm / fine, fy=px_per_mm / fine, interpolation=cv.INTER_AREA)
    seen = cv.GaussianBlur(seen, (0, 0), .7).astype(float) * .7 + 25
    seen = np.uint8(np.clip(seen + np.random.default_rng(1).normal(0, 3, seen.shape), 0, 255))
    hit = Detector().detect(seen, precision=True).get(7)
    wanted = turn @ (x + room, y + room, 1) * px_per_mm / fine - .5
    assert hit is not None and np.linalg.norm(np.subtract(hit.center, wanted)) < .05 * px_per_mm


@pytest.fixture
def learning(window):  # noqa: F811
    dialog = MarkWindow(window)
    dialog.timer.stop()

    def show(image):
        window.shown_frame = image
        dialog.live.show_frame(image)
    show(scene("target", (640, 480)))
    yield window, dialog, show
    dialog.close()
    marks.use(None)


def test_own_mark_is_learned_by_a_click(learning):
    window, dialog, show = learning  # noqa: F811
    dialog.take()
    assert "anklicken" in dialog.message.text() and marks.current is None
    dialog.size.setValue(21)
    dialog.live.clicked.emit(646, 473)
    assert dialog.live.ring[:2] == (646, 473)
    dialog.take()
    assert marks.current is not None and "genau bestimmt" in dialog.message.text()
    assert window.mark_state.text() == "eigene Markierung" and (window.directory / "markierung.png").exists()
    show(scene("target", (500, 420), 30))
    window.timer.stop()                       # would show the demo camera again
    show(scene("target", (500, 420), 30))
    spin(lambda: (dialog.detect(), dialog.live.marks)[1])
    assert np.allclose(dialog.live.marks[0][:2], (500, 420), atol=1.5) and "Markierung erkannt" in dialog.live.caption
    dialog.start()
    dialog.back()
    assert marks.current is None and window.mark_state.text() == "gedruckte Kreuze"


def test_nothing_is_learned_from_empty_paper(learning):
    window, dialog, show = learning  # noqa: F811
    show(picture(None))
    dialog.live.clicked.emit(900, 500)
    dialog.take()
    assert marks.current is None and "zu wenig" in dialog.message.text()
