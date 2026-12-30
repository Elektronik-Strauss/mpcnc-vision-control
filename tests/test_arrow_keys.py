"""Arrow keys jog like the steering cross (tap = step, hold = travel), never while typing.
two arrow keys go diagonal; in the steering cross's own step/speed fields the arrows jog."""
import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402


class Panel:
    def __init__(self):
        self.calls = []
        self.holding = False
        self.pressed = None

    keys_on = True

    def press(self, direction):
        self.pressed = direction
        self.calls.append(("press", direction))

    def redirect(self, direction):
        self.pressed = direction
        self.calls.append(("redirect", direction))

    def release(self):
        self.calls.append(("release", self.pressed if not self.holding else "stop"))
        self.pressed = None


@pytest.fixture
def keys():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from mpcnc_vision.ui import ArrowKeys
    window = QtWidgets.QWidget()
    handler = ArrowKeys(window)
    panel = Panel()
    handler.target_panel = lambda: panel
    return app, handler, panel


def key(kind, code, repeat=False):
    return QKeyEvent(kind, code, Qt.KeyboardModifier.NoModifier, "", repeat)


def test_hold_and_release(keys):
    _, handler, panel = keys
    target = QtWidgets.QPushButton()
    assert handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_Left))
    assert handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_Left, repeat=True))
    assert handler.eventFilter(target, key(QEvent.Type.KeyRelease, Qt.Key.Key_Left, repeat=True))
    assert handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_Right))  # opposite: ignored
    assert handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_PageUp))  # Z with X: ignored
    assert handler.eventFilter(target, key(QEvent.Type.KeyRelease, Qt.Key.Key_Left))
    assert panel.calls == [("press", {"X": -1}), ("release", {"X": -1})]


def test_page_keys_move_z_and_focus_loss_stops(keys):
    _, handler, panel = keys
    handler.eventFilter(QtWidgets.QPushButton(), key(QEvent.Type.KeyPress, Qt.Key.Key_PageDown))
    handler.release()   # what focus loss and window deactivation call
    handler.release()
    assert panel.calls == [("press", {"Z": -1}), ("release", {"Z": -1})]


def test_typing_keeps_arrow_keys(keys, monkeypatch):
    _, handler, panel = keys
    field = QtWidgets.QDoubleSpinBox()
    monkeypatch.setattr(QtWidgets.QApplication, "focusWidget", staticmethod(lambda: field))
    assert not handler.eventFilter(field, key(QEvent.Type.KeyPress, Qt.Key.Key_Up))
    assert panel.calls == []


def test_two_keys_go_diagonal_and_back(keys):
    _, handler, panel = keys
    target = QtWidgets.QPushButton()
    handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_Up))
    panel.holding = True                      # held long enough: travelling up
    handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_Left))
    handler.eventFilter(target, key(QEvent.Type.KeyRelease, Qt.Key.Key_Up))
    handler.eventFilter(target, key(QEvent.Type.KeyRelease, Qt.Key.Key_Left))
    assert panel.calls == [("press", {"Y": 1}), ("redirect", {"Y": 1, "X": -1}), ("redirect", {"X": -1}),
                           ("release", "stop")]


def test_quick_tap_with_two_keys_steps_diagonally(keys):
    _, handler, panel = keys
    target = QtWidgets.QPushButton()
    handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_Down))
    handler.eventFilter(target, key(QEvent.Type.KeyPress, Qt.Key.Key_Right))
    handler.eventFilter(target, key(QEvent.Type.KeyRelease, Qt.Key.Key_Down))
    handler.eventFilter(target, key(QEvent.Type.KeyRelease, Qt.Key.Key_Right))
    assert panel.calls[-1] == ("release", {"Y": -1, "X": 1})


def test_speed_field_of_the_steering_cross_does_not_eat_the_arrows(keys, monkeypatch):
    _, handler, panel = keys
    from mpcnc_vision.widgets import JogPanel
    jog = JogPanel(type("W", (), {"link_cfg": {"jog_feed": 600}, "halt": staticmethod(lambda: None)})())
    monkeypatch.setattr(QtWidgets.QApplication, "focusWidget", staticmethod(lambda: jog.feed))
    assert handler.eventFilter(jog.feed, key(QEvent.Type.KeyPress, Qt.Key.Key_Up))
    assert jog.feed.value() == 600 and panel.calls == [("press", {"Y": 1})]


def test_panel_stops_then_goes_on_in_the_new_direction():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from mpcnc_vision.widgets import JogPanel

    class Window:
        link_cfg = {"jog_feed": 600}
        halt = staticmethod(lambda: None)

        def __init__(self):
            self.calls = []

        def jog_hold_start(self, direction, feed):
            self.calls.append(("start", direction))
            return True

        def jog_hold_stop(self, then=None):
            self.calls.append(("stop",))
            if then:
                then()

    window = Window()
    jog = JogPanel(window)
    jog.press({"Y": 1})
    jog.start_hold()
    jog.redirect({"Y": 1, "X": -1})
    jog.release()
    assert window.calls == [("start", {"Y": 1}), ("stop",), ("start", {"Y": 1, "X": -1}), ("stop",)]
