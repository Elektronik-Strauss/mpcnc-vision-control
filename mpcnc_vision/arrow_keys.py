"""Arrow keys as steering cross."""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit

from .widgets import JogPanel


class ArrowKeys(QObject):
    """Arrow keys jog like the steering cross: tap = one step, hold = travel until released.

    Left/Right = X, Up/Down = Y, Page Up/Page Down = Z. Two arrow keys together go diagonal (like the
    ↖ ↗ ↙ ↘ buttons); Z keys are never combined with X/Y and an opposite key on the same axis is
    ignored. Only while a window of this app is active. A text field with the focus keeps its keys; the
    step and speed fields of a steering cross do not (there the arrow keys jog). Losing the focus
    stops at once."""
    KEYS = {Qt.Key.Key_Left: ("X", -1), Qt.Key.Key_Right: ("X", 1), Qt.Key.Key_Up: ("Y", 1),
            Qt.Key.Key_Down: ("Y", -1), Qt.Key.Key_PageUp: ("Z", 1), Qt.Key.Key_PageDown: ("Z", -1)}
    TYPING = (QAbstractSpinBox, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.panel = None
        self.held = {}          # key -> (axis, sign), in the order pressed
        self.tap = {}           # direction for a tap: everything pressed before the hold started
        app = QApplication.instance()
        app.applicationStateChanged.connect(lambda state: state != Qt.ApplicationState.ApplicationActive
                                            and self.release())
        app.focusChanged.connect(lambda old, new: self.release() if new is None else None)

    @property
    def key(self):
        """First held key or None (kept for callers that only ask whether a key is held)."""
        return next(iter(self.held), None)

    def target_panel(self):
        active = QApplication.activeWindow()
        if active is None or QApplication.activeModalWidget() is not None:
            return None
        if active is self.window:
            return self.window.side_jog
        jog = getattr(active, "jog", None)
        return jog if isinstance(jog, JogPanel) and getattr(active, "window", None) is self.window else None

    @staticmethod
    def typing(widget):
        """True if the focus is in an input field that needs the arrow keys itself."""
        if not isinstance(widget, ArrowKeys.TYPING):
            return False
        parent = widget
        while parent is not None:
            if isinstance(parent, JogPanel):
                return False        # step / speed of the steering cross: arrows jog
            parent = parent.parentWidget()
        return True

    def direction(self):
        return {axis: sign for axis, sign in self.held.values()}

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            if kind == QEvent.Type.WindowDeactivate and self.held:
                self.release()
            return False
        entry = self.KEYS.get(event.key())
        if entry is None or event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            return False
        code = event.key()
        if kind == QEvent.Type.KeyPress:
            if event.isAutoRepeat():
                return bool(self.held)
            if not self.held and self.typing(QApplication.focusWidget()):
                return False
            if code in self.held:
                return True
            if self.held:
                axes = {axis for axis, _ in self.held.values()}
                if entry[0] in axes or (entry[0] == "Z") != ("Z" in axes):
                    return True   # opposite key, or Z together with X/Y: ignored
                self.held[code] = entry
                self.tap = self.direction() if not self.panel.holding else self.tap
                self.panel.redirect(self.direction())
                return True
            panel = self.target_panel()
            if panel is None or not panel.isEnabled():
                return False
            self.panel, self.held = panel, {code: entry}
            self.tap = self.direction()
            panel.press(self.direction())
            return True
        if event.isAutoRepeat() or code not in self.held:
            return bool(self.held)
        del self.held[code]
        if not self.held:
            panel, self.panel = self.panel, None
            if not panel.holding:
                panel.pressed = dict(self.tap)   # a quick tap with two keys steps diagonally
            panel.release()
        elif self.panel.holding:
            self.panel.redirect(self.direction())
        return True

    def release(self):
        if not self.held:
            return
        panel, self.panel, self.held = self.panel, None, {}
        panel.release()
