"""Turning the live image is only a view. Measurements, signatures and clicks keep the original."""
import numpy as np
import pytest

from mpcnc_vision.store import DEFAULT_CAMERA, camera_settings, measurement_camera, validate_camera
from mpcnc_vision.workflow import signature

cv = pytest.importorskip("cv2")
widgets = pytest.importorskip("mpcnc_vision.widgets")
CASES = [(r, m) for r in (0, 90, 180, 270) for m in (False, True)]


@pytest.mark.parametrize("rotation,mirror", CASES)
def test_click_maps_back_exactly(rotation, mirror):
    w, h = 1920, 1080
    for x, y in ((0, 0), (w, h), (12.25, 1000.5), (960, 540), (1919.9, 3.1)):
        u, v = widgets.to_display(x, y, w, h, rotation, mirror)
        dw, dh = widgets.display_size(w, h, rotation)
        assert 0 <= u <= dw and 0 <= v <= dh
        assert widgets.from_display(u, v, w, h, rotation, mirror) == pytest.approx((x, y), abs=1e-9)


@pytest.mark.parametrize("rotation,mirror", CASES)
def test_shown_pixels_match_the_mapping(rotation, mirror):
    w, h = 64, 40
    frame = np.zeros((h, w, 3), np.uint8)
    frame[7, 50] = (255, 255, 255)  # one bright pixel at column 50, row 7
    shown = widgets.display_frame(frame, rotation, mirror)
    assert shown.shape[1::-1] == widgets.display_size(w, h, rotation)
    row, col = np.argwhere(shown[:, :, 0] == 255)[0]
    u, v = widgets.to_display(50.5, 7.5, w, h, rotation, mirror)  # pixel centre
    assert (col + .5, row + .5) == pytest.approx((u, v))
    assert frame[7, 50, 0] == 255 and frame.sum() == 3 * 255  # original untouched


def test_view_setting_does_not_change_measurement_signature():
    old = {key: value for key, value in DEFAULT_CAMERA.items()
           if key not in ("display_rotation", "display_mirror", "eco", "overlay")} | {"device_name": "USB Camera"}
    for rotation, mirror in CASES:
        new = camera_settings(old | {"display_rotation": rotation, "display_mirror": mirror})
        assert measurement_camera(new) == old
        assert signature({"camera": measurement_camera(new)}) == signature({"camera": old})


def test_old_settings_without_view_keys_load():
    cfg = camera_settings({"device_name": "USB Camera"})
    assert cfg["display_rotation"] == 0 and cfg["display_mirror"] is False


@pytest.mark.parametrize("bad", [{"display_rotation": 45}, {"display_rotation": "90"}, {"display_mirror": 1}])
def test_invalid_view_rejected(bad):
    with pytest.raises(ValueError):
        validate_camera(DEFAULT_CAMERA | bad)


def test_live_image_click_and_marks(qt_app):
    view = widgets.LiveImage()
    view.resize(800, 800)
    clicks = []
    view.clicked.connect(lambda x, y: clicks.append((x, y)))
    frame = np.zeros((100, 200, 3), np.uint8)
    try:
        widgets.LiveImage.set_view(90, False)
        view.show_frame(frame)
        assert (view.image.width(), view.image.height()) == (100, 200)
        view.grab()  # paints and sets the target rectangle
        from PySide6.QtCore import QPointF
        # top right corner of the shown image = original top left corner after turning clockwise
        target = view.target
        point = QPointF(target.right() - 0.001, target.top() + 0.001)
        u = (point.x() - target.left()) * view.image.width() / target.width()
        v = (point.y() - target.top()) * view.image.height() / target.height()
        assert widgets.from_display(u, v, 200, 100, 90, False) == pytest.approx((0, 0), abs=.01)
        view.marks = [(10, 20, "#ff0000")]
        view.grab()
    finally:
        widgets.LiveImage.set_view(0, False)
    assert view.rotation == 0


@pytest.fixture
def qt_app():
    widgets_mod = pytest.importorskip("PySide6.QtWidgets")
    app = widgets_mod.QApplication.instance() or widgets_mod.QApplication([])
    return app


def test_light_theme_on_dark_windows(qt_app):
    from PySide6.QtGui import QPalette
    from mpcnc_vision.ui import apply_light_theme
    apply_light_theme(qt_app)
    palette = qt_app.palette()
    assert palette.color(QPalette.ColorRole.Window).lightness() > 200
    assert palette.color(QPalette.ColorRole.WindowText).lightness() < 80
    assert palette.color(QPalette.ColorRole.Base).lightness() > 200
    assert palette.color(QPalette.ColorRole.Text).lightness() < 80
    assert "QMenu {" in qt_app.styleSheet() and "QComboBox QAbstractItemView" in qt_app.styleSheet()
