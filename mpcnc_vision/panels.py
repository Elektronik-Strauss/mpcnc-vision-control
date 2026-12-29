"""Sections that can be pulled out of the main window, e.g. onto a second screen.

Drag a section by its title or press ⧉. Closing the small window puts the section back. Which sections are out,
and where, is remembered."""
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout, QWidget

from .i18n import tr
from .store import read, save


class Floating(QWidget):
    def __init__(self, panel):
        super().__init__(panel.window, Qt.WindowType.Window)
        self.panel = panel
        self.setObjectName("floating")
        self.setWindowTitle(f"{panel.title} · MPCNC Vision Control")
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(6, 6, 6, 6)

    def closeEvent(self, event):
        self.panel.attach()
        event.accept()


class Panel(QObject):
    """One section. ``handle``: the title that can be dragged."""

    def __init__(self, panels, key, title, frame, handle, line):
        super().__init__(frame)
        self.panels, self.key, self.title, self.frame, self.handle = panels, key, title, frame, handle
        self.window = panels.window
        self.floating = self.place = self.pressed = None
        self.button = QToolButton()
        self.button.setText("⧉")
        self.button.setObjectName("detach")
        self.button.setToolTip(tr("In eigenes Fenster herausziehen, zum Beispiel auf einen zweiten Bildschirm"))
        self.button.clicked.connect(lambda: self.attach() if self.floating else self.detach())
        line.addWidget(self.button)
        handle.setCursor(Qt.CursorShape.OpenHandCursor)
        handle.installEventFilter(self)

    def eventFilter(self, _obj, event):
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self.pressed = event.globalPosition().toPoint()
            return True
        if kind == QEvent.Type.MouseMove and self.pressed is not None and self.floating is None:
            here = event.globalPosition().toPoint()
            if (here - self.pressed).manhattanLength() > 3 * QApplication.startDragDistance():
                self.pressed = None
                self.detach(here)
                handle = self.floating.windowHandle()
                if handle is not None:
                    handle.startSystemMove()       # the window now follows the mouse, where the system can do that
            return True
        if kind == QEvent.Type.MouseButtonRelease:
            self.pressed = None
        return False

    def detach(self, at=None, geometry=None):
        if self.floating is not None:
            return
        parent = self.frame.parentWidget()
        size = self.frame.size()
        self.limits = self.frame.minimumWidth(), self.frame.maximumWidth()
        self.place = QWidget(parent)
        line = QHBoxLayout(self.place)
        text = QLabel(tr("{}: eigenes Fenster").format(self.title))
        text.setObjectName("hint")
        text.setWordWrap(True)
        line.addWidget(text, 1)
        back = QPushButton(tr("Zurückholen"))
        back.clicked.connect(self.attach)
        line.addWidget(back)
        self.swap(parent, self.frame, self.place)
        self.floating = Floating(self)
        self.floating.layout_.addWidget(self.frame)
        self.frame.setMinimumWidth(0)
        self.frame.setMaximumWidth(16777215)
        self.frame.show()
        if geometry is not None:
            self.floating.setGeometry(geometry)
        else:
            self.floating.resize(size.width() + 12, size.height() + 12)
            corner = at - QPoint(40, 20) if at else self.window.mapToGlobal(QPoint(60, 60))
            self.floating.move(corner)
        self.floating.show()
        self.panels.changed()

    @staticmethod
    def swap(parent, old, new):
        """Exchange a widget in whatever (nested) layout holds it, with its stretch."""
        def search(layout):
            for index in range(layout.count()):
                item = layout.itemAt(index)
                if item.widget() is old:
                    return layout
                if item.layout() is not None and (found := search(item.layout())):
                    return found
            return None
        search(parent.layout()).replaceWidget(old, new)

    def attach(self):
        if self.floating is None:
            return
        floating, self.floating = self.floating, None
        self.geometry = floating.geometry()
        low, high = self.limits
        self.frame.setMinimumWidth(low)
        self.frame.setMaximumWidth(high)
        parent = self.place.parentWidget()
        self.frame.setParent(parent)
        self.swap(parent, self.place, self.frame)
        self.frame.show()
        self.place.deleteLater()
        self.place = None
        floating.hide()
        floating.deleteLater()
        self.panels.changed()


class Panels:
    def __init__(self, window):
        self.window = window
        self.file = window.directory / "fenster.json"
        self.items = {}
        self.quiet = False

    def add(self, key, title, frame, handle, line):
        self.items[key] = Panel(self, key, title, frame, handle, line)

    def out(self, *keys):
        """Is one of these sections in its own window?"""
        return any(self.items[key].floating is not None for key in keys if key in self.items)

    def places(self):
        return {key: list(item.floating.geometry().getRect()) for key, item in self.items.items() if item.floating}

    def changed(self):
        if not self.quiet:
            save(self.file, self.places())

    def restore(self):
        """Open again what was out at the last end, if that screen is still there."""
        for key, values in read(self.file, {}).items():
            if key in self.items and len(values) == 4:
                area = QRect(*map(int, values))
                if any(screen.availableGeometry().intersects(area) for screen in QGuiApplication.screens()):
                    self.items[key].detach(geometry=area)

    def close(self):
        """End of the app: remember the places, then close the small windows."""
        self.changed()
        self.quiet = True
        for item in self.items.values():
            item.attach()
