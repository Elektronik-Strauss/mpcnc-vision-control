"""Pages scroll instead of squeezing, and the mouse wheel does not change unfocused fields."""
import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402


@pytest.fixture
def app():
    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from mpcnc_vision.ui import apply_light_theme
    apply_light_theme(application)
    return application


def page_with_fields(count=30):
    page = QtWidgets.QWidget()
    layout = QtWidgets.QFormLayout(page)
    spins = [QtWidgets.QDoubleSpinBox() for _ in range(count)]
    for index, box in enumerate(spins):
        box.setValue(1.0)
        layout.addRow(f"Feld {index}", box)
    return page, spins


def test_page_keeps_field_height_and_scrolls(app):
    from mpcnc_vision.ui import scrolling
    page, spins = page_with_fields()
    area = scrolling(page)
    area.resize(500, 300)
    area.show()
    app.processEvents()
    assert area.verticalScrollBar().maximum() > 0
    assert all(box.height() >= box.minimumSizeHint().height() for box in spins)
    tops = [box.geometry().top() for box in spins]
    assert all(b - a >= spins[0].minimumSizeHint().height() for a, b in zip(tops, tops[1:]))  # no overlap


def test_wheel_scrolls_page_not_value(app):
    from mpcnc_vision.ui import scrolling
    page, spins = page_with_fields()
    area = scrolling(page)
    area.resize(500, 300)
    area.show()
    app.processEvents()
    box = spins[2]
    event = QWheelEvent(QPointF(5, 5), QPointF(box.mapToGlobal(QPoint(5, 5))), QPoint(), QPoint(0, -120),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase,
                        False)
    app.sendEvent(box, event)
    assert box.value() == 1.0
    assert area.verticalScrollBar().value() > 0
