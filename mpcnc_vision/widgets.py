"""Reusable Qt widgets and a serial background-job runner."""
import html
import logging
import math
import traceback
import weakref

import cv2 as cv
import numpy as np
from PySide6.QtCore import QEvent, QLineF, QObject, QPoint, QPointF, QRectF, QRunnable, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QSpinBox, QToolButton, QToolTip, QVBoxLayout, QWidget)

from .i18n import tr

LOG = logging.getLogger(__name__)


def button(text, callback):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    return widget


def note(text):
    label = QLabel(text)
    label.setWordWrap(True)
    return label


TIP_WIDTH = 320          # px, widest tooltip


def tooltip(text):
    """The one look of all tooltips: short ones in one line, longer ones wrapped at the same width."""
    if not text or text.startswith("<"):
        return text
    lines = text.split("\n")
    body = "<br>".join(html.escape(line) for line in lines)
    if max(QFontMetrics(QToolTip.font()).horizontalAdvance(line) for line in lines) <= TIP_WIDTH:
        return f"<p style='white-space:pre; margin:0'>{body}</p>"
    return f"<table width='{TIP_WIDTH}' cellspacing='0' cellpadding='0'><tr><td>{body}</td></tr></table>"


def show_tip(widget, text=None):
    """Below the widget, so the mouse never covers it."""
    text = tooltip(text or widget.toolTip())
    if text:
        QToolTip.showText(widget.mapToGlobal(QPoint(0, widget.height() + 4)), text, widget)


class TipFilter(QObject):
    """Shows every tooltip of the app through ``show_tip``, so that all look the same."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ToolTip and isinstance(obj, QWidget) and obj.toolTip():
            show_tip(obj)
            return True
        return False


class info(QToolButton):
    """Small round "?": the same explanation when the mouse is over it and when it is pressed."""

    def __init__(self, text):
        super().__init__()
        self.setText("?")
        self.setObjectName("info")
        self.setFixedSize(18, 18)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(text)
        self.clicked.connect(lambda: show_tip(self))

    def enterEvent(self, event):
        show_tip(self)
        super().enterEvent(event)


class Signals(QObject):
    finished = Signal(object)
    failed = Signal(str)


class Job(QRunnable):
    def __init__(self, function):
        super().__init__()
        self.function = function
        self.signals = Signals()

    def run(self):
        try:
            self.signals.finished.emit(self.function())
        except Exception as error:
            LOG.error("%s", traceback.format_exc())
            self.signals.failed.emit(str(error))


ROTATIONS = (0, 90, 180, 270)


def display_size(width, height, rotation):
    """Size of the shown image after turning the original width × height clockwise by rotation degrees."""
    return (height, width) if rotation in (90, 270) else (width, height)


def to_display(x, y, width, height, rotation=0, mirror=False):
    """Original image point (continuous pixels, 0..width × 0..height) -> point in the shown image.

    The shown image is the original turned clockwise by rotation, then mirrored left-right if mirror.
    Only the view changes. Every calculation keeps using the original coordinates."""
    if rotation == 0:
        u, v = x, y
    elif rotation == 90:
        u, v = height - y, x
    elif rotation == 180:
        u, v = width - x, height - y
    elif rotation == 270:
        u, v = y, width - x
    else:
        raise ValueError(tr("Ungültige Bilddrehung {}").format(rotation))
    if mirror:
        u = display_size(width, height, rotation)[0] - u
    return u, v


def from_display(u, v, width, height, rotation=0, mirror=False):
    """Point in the shown image -> original image point. Exact inverse of to_display."""
    if mirror:
        u = display_size(width, height, rotation)[0] - u
    if rotation == 0:
        return u, v
    if rotation == 90:
        return v, height - u
    if rotation == 180:
        return width - u, height - v
    if rotation == 270:
        return width - v, u
    raise ValueError(tr("Ungültige Bilddrehung {}").format(rotation))


def display_frame(bgr, rotation=0, mirror=False):
    """Turned and mirrored copy of a frame, only for showing it. The input stays untouched."""
    turn = {0: None, 90: cv.ROTATE_90_CLOCKWISE, 180: cv.ROTATE_180, 270: cv.ROTATE_90_COUNTERCLOCKWISE}
    if rotation not in turn:
        raise ValueError(tr("Ungültige Bilddrehung {}").format(rotation))
    shown = bgr if turn[rotation] is None else cv.rotate(bgr, turn[rotation])
    return cv.flip(shown, 1) if mirror else shown


class LiveImage(QWidget):
    """Live camera view. Marks and clicks are always in original image pixels.

    The view can be turned and mirrored (camera setting display_rotation/display_mirror). That is applied
    only when drawing: marks are mapped into the shown image, clicks are mapped back to the original."""
    clicked = Signal(float, float)
    rotation = 0        # shared by all live views, set by LiveImage.set_view
    mirror = False
    views = None        # weak set of all live images, filled on first use

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 240)
        self.image = QImage()  # shown (turned) image
        self.source = None     # (width, height) of the original frame
        self.frame = None      # last original frame, to redraw after the view setting changed
        self.target = QRectF()
        self.marks = []        # (x, y, colour) in original image pixels, e.g. a found cross
        self.overlay = None    # program: array (n, 2, 2) of line pieces in original image pixels
        self.ring = None       # (x, y, radius) in original image pixels, drawn to size
        self.caption = ""      # short text in the top left corner
        self.follow = None     # called with every new frame, so that marks move with the picture
        self.big_crosshair = False
        if LiveImage.views is None:
            LiveImage.views = weakref.WeakSet()
        LiveImage.views.add(self)

    @classmethod
    def set_view(cls, rotation, mirror):
        if rotation not in ROTATIONS:
            raise ValueError(tr("Ungültige Bilddrehung {}").format(rotation))
        cls.rotation, cls.mirror = int(rotation), bool(mirror)
        for view in list(cls.views or ()):
            if view.frame is not None:
                view.show_frame(view.frame)
            else:
                view.update()

    def show_frame(self, bgr):
        self.frame = bgr
        h, w = bgr.shape[:2]
        self.source = (w, h)
        rgb = cv.cvtColor(display_frame(bgr, self.rotation, self.mirror), cv.COLOR_BGR2RGB)
        rgb = np.ascontiguousarray(rgb)
        dh, dw, _ = rgb.shape
        self.image = QImage(rgb.data, dw, dh, rgb.strides[0], QImage.Format.Format_RGB888).copy()
        if self.follow is not None:
            self.follow(bgr)
        self.update()

    def clear(self):
        self.image = QImage()
        self.frame = self.source = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#10191f"))
        if self.image.isNull():
            painter.setPen(QColor("#c1d3d8"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("Kein aktuelles Kamerabild"))
            self.target = QRectF()
            return
        scale = min(self.width()/self.image.width(), self.height()/self.image.height())
        w = self.image.width()*scale
        h = self.image.height()*scale
        self.target = QRectF((self.width()-w)/2, (self.height()-h)/2, w, h)
        painter.drawImage(self.target, self.image)
        self.draw_overlay(painter, scale)
        painter.setPen(QPen(QColor("#62e4cc"), 2 if self.big_crosshair else 1))
        x, y = self.target.center().toTuple()
        arm = 0.12 * min(w, h) if self.big_crosshair else 18
        painter.drawLine(QPointF(x-arm, y), QPointF(x+arm, y))
        painter.drawLine(QPointF(x, y-arm), QPointF(x, y+arm))
        if self.big_crosshair:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(x - 0.25*w, y - 0.25*h, 0.5*w, 0.5*h))
        for u, v, colour in self.marks:
            if self.source is not None:
                u, v = to_display(u, v, *self.source, self.rotation, self.mirror)
            point = QPointF(self.target.left() + u*scale, self.target.top() + v*scale)
            painter.setPen(QPen(QColor(colour), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(point, 16, 16)
        if self.ring and self.source is not None:
            u, v = to_display(*self.ring[:2], *self.source, self.rotation, self.mirror)
            painter.setPen(QPen(QColor("#ffb000"), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(self.target.left() + u*scale, self.target.top() + v*scale),
                                self.ring[2]*scale, self.ring[2]*scale)
        if self.caption:
            painter.setPen(QColor("#ffffff"))
            painter.fillRect(QRectF(self.target.left(), self.target.top(), self.target.width(), 26), QColor(0, 0, 0, 150))
            painter.drawText(QRectF(self.target.left() + 8, self.target.top(), self.target.width() - 16, 26),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.caption)

    def draw_overlay(self, painter, scale):
        if self.overlay is None or not len(self.overlay) or self.source is None:
            return
        u, v = to_display(self.overlay[..., 0], self.overlay[..., 1], *self.source, self.rotation, self.mirror)
        u, v = self.target.left() + u * scale, self.target.top() + v * scale
        painter.save()
        painter.setClipRect(self.target)
        painter.setPen(QPen(QColor("#ff4fd8"), 1.6))
        painter.drawLines([QLineF(a, b, c, d) for a, b, c, d in np.stack((u[:, 0], v[:, 0], u[:, 1], v[:, 1]), 1).tolist()])
        painter.restore()

    def mousePressEvent(self, event):
        point = event.position()
        if self.target.contains(point) and self.source is not None:
            u = (point.x()-self.target.left()) * self.image.width()/self.target.width()
            v = (point.y()-self.target.top()) * self.image.height()/self.target.height()
            x, y = from_display(u, v, *self.source, self.rotation, self.mirror)
            self.clicked.emit(x, y)


class Toast(QLabel):
    """Short confirmation at the lower edge of a window. Vanishes by itself and lets clicks through."""
    TIME = 2500

    def __init__(self, parent, text):
        super().__init__("✓ " + text, parent)
        for old in parent.findChildren(Toast, options=Qt.FindChildOption.FindDirectChildrenOnly):
            if old is not self:
                old.hide()
                old.deleteLater()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: #1d6b4f; color: white; border-radius: 8px; padding: 10px 18px; "
                           "font-size: 15px; font-weight: 600;")
        self.ensurePolished()
        widest = max(200, parent.rect().width() - 40)
        self.setWordWrap(self.sizeHint().width() > widest)
        self.setMaximumWidth(widest)
        self.adjustSize()
        area = parent.rect()
        self.move((area.width() - self.width()) // 2, max(0, area.height() - self.height() - 48))
        self.show()
        self.raise_()
        QTimer.singleShot(self.TIME, self, self.deleteLater)


class HeightMap(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(230)
        self.surface = None

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#10191f"))
        painter.setPen(QColor("#dce8ed"))
        if self.surface is None:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("Höhenkarte · noch keine Messwerte"))
            return
        points = self.surface.points
        low, high = points.min(axis=0), points.max(axis=0)
        box = self.rect().adjusted(48, 36, -44, -44)
        painter.drawRect(box)
        painter.drawText(48, 23, tr("Z [mm] · {:.3f} bis {:.3f}").format(low[2], high[2]))
        painter.drawText(48, self.height()-17, "X → [mm]     Y ↑ [mm]")
        for x, y, z in points:
            uv = np.divide((x, y)-low[:2], high[:2]-low[:2],
                           out=np.array([.5, .5]), where=high[:2] != low[:2])
            px = box.left() + uv[0] * box.width()
            py = box.bottom() - uv[1] * box.height()
            ratio = (z-low[2])/(high[2]-low[2]) if high[2] != low[2] else .5
            painter.setBrush(QColor.fromHsvF((1-ratio)*.65, .70, .93))
            painter.setPen(QColor("#121d24"))
            painter.drawEllipse(QPointF(px, py), 7, 7)
            painter.setPen(QColor("#eaf5fa"))
            painter.drawText(QPointF(px-18, py-11), f"{z:.3f}")



class PhotoDialog(QDialog):
    """Before the plate is photographed: the head crosses the whole plate, so it has to be high enough."""
    SAFE = 10.0        # mm above Z0 that clear usual clamps and screws

    def __init__(self, parent, area, tip):
        """``area``: size in mm. ``tip``: height of the cutter above Z0, None if Z is not zeroed."""
        super().__init__(parent)
        self.setWindowTitle(tr("Platte fotografieren"))
        layout = QVBoxLayout(self)
        layout.addWidget(note(tr("Die Maschine fährt gleich selbst über {:.0f} × {:.0f} mm und auch ein Stück neben die "
                                 "Platte. Kamerahalter und Fräser müssen überall über Klemmen, Schrauben und Werkstück "
                                 "hinwegkommen.").format(*area)))
        height = QLabel(tr("Die App weiß nicht, wie hoch der Fräser steht, weil Z nicht genullt ist. Bitte nachsehen.")
                        if tip is None else tr("Der Fräser steht jetzt {:.1f} mm über Z0.").format(tip))
        height.setWordWrap(True)
        low = tip is None or tip < self.SAFE
        height.setStyleSheet("padding: 8px; border-radius: 5px; background: " + ("#f6dcdc;" if low else "#dcefdc;"))
        self.height_note = height
        layout.addWidget(height)
        form = QFormLayout()
        layout.addLayout(form)
        self.rise = QDoubleSpinBox()
        self.rise.setRange(0.0, 60.0)
        self.rise.setDecimals(1)
        self.rise.setSuffix(" mm")
        self.rise.setValue(0.0 if tip is None or not low else math.ceil(min(self.SAFE - tip, 60.0)))
        self.rise.setToolTip(tr("Nur so weit, wie Z oben noch Platz hat und das Bild scharf bleibt."))
        form.addRow(tr("Z vorher hochfahren um"), self.rise)
        layout.addWidget(note(tr("Spindel aus, Weg frei? Sofort anhalten: roter Knopf im Steuerkreuz oder Esc.")))
        line = QHBoxLayout()
        layout.addLayout(line)
        line.addStretch()
        start, cancel = QPushButton(tr("Fotografieren")), QPushButton(tr("Abbrechen"))
        start.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        start.setAutoDefault(False)
        cancel.setDefault(True)
        line.addWidget(start)
        line.addWidget(cancel)
        self.setMinimumWidth(460)


class JogPanel(QWidget):
    """Steering cross. Click = one step, hold = continuous travel until released."""
    DIRECTIONS = (("↖", {"X": -1, "Y": 1}), ("↑", {"Y": 1}), ("↗", {"X": 1, "Y": 1}),
                  ("←", {"X": -1}), (None, None), ("→", {"X": 1}),
                  ("↙", {"X": -1, "Y": -1}), ("↓", {"Y": -1}), ("↘", {"X": 1, "Y": -1}))
    HOLD_MS = 350
    RETRY_MS = 30

    def __init__(self, window, compact=False):
        super().__init__()
        self.window = window
        self.pressed = None
        self.holding = False
        self.keys, self.keys_on = [], True
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.start_hold)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 4, 0, 4)
        grid.setSpacing(4)
        self.setToolTip(tr("Klicken = ein Schritt, halten = fahren. Auch mit den Pfeiltasten, Z mit Bild auf/ab."))
        for index, (label, direction) in enumerate(self.DIRECTIONS):
            if direction is None:
                self.halt = QPushButton(tr("Anhalten"))
                self.halt.setObjectName("halt")
                self.halt.setMinimumSize(68, 58)
                self.halt.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                self.halt.setToolTip(tr("Beendet nur den laufenden Vorgang (auch mit Esc). Verbindung und Nullpunkt "
                                        "bleiben. Ein Programm macht Pause."))
                self.halt.pressed.connect(window.halt)       # already when pressed, not when released
                grid.addWidget(self.halt, 1 + index // 3, index % 3)
                continue
            grid.addWidget(self.key(label, direction), 1 + index // 3, index % 3)
        grid.addWidget(self.key("Z↑", {"Z": 1}), 1, 4)
        grid.addWidget(self.key("Z↓", {"Z": -1}), 3, 4)
        self.step = QComboBox()
        for value in (0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0):
            self.step.addItem(tr("Schritt {:g} mm").format(value), value)
        self.step.setCurrentIndex(4)
        self.feed = QSpinBox()
        self.feed.setRange(20, 3000)
        self.feed.setSingleStep(50)
        self.feed.setSuffix(" mm/min")
        self.feed.setValue(int(window.link_cfg.get("jog_feed", 600)))
        grid.addWidget(self.step, 4, 0, 1, 3 if compact else 5)
        grid.addWidget(self.feed, 5 if not compact else 4, 0 if not compact else 3, 1, 5 if not compact else 2)

    def key(self, label, direction):
        widget = QPushButton(label)
        widget.setMinimumSize(44, 38)
        widget.setStyleSheet("font-size: 17px; font-weight: bold;")
        widget.pressed.connect(lambda d=direction: self.press(d))
        widget.released.connect(self.release)
        self.keys.append(widget)
        return widget

    def set_keys(self, on):
        """Allow or lock the directions. "Anhalten" always works."""
        self.keys_on = bool(on)
        for widget in (*self.keys, self.step, self.feed):
            widget.setEnabled(self.keys_on)

    def press(self, direction):
        self.pressed, self.holding = direction, False
        self.timer.start(self.HOLD_MS)

    def redirect(self, direction):
        """New direction while pressed (second arrow key, or one of two released). Before the hold has
        started only the direction changes. While travelling: stop, wait for standstill, then go on in
        the new direction, unless released meanwhile."""
        if self.pressed is None:
            return self.press(direction)
        self.pressed = direction
        if not self.holding:
            return

        def go_on():
            if self.pressed is direction and self.holding:
                self.holding = False
                self.start_hold()

        self.window.jog_hold_stop(then=go_on)

    def start_hold(self):
        if self.pressed is None:
            return
        started = self.window.jog_hold_start(self.pressed, self.feed.value())
        if started is None:              # the step before is still running: go on as soon as it is done
            self.timer.start(self.RETRY_MS)
            return
        self.holding = started
        if not started:
            self.pressed = None          # refused (edge of the area, ...): no step on release either

    def release(self):
        self.timer.stop()
        direction, self.pressed = self.pressed, None
        if self.holding:
            self.holding = False
            self.window.jog_hold_stop()
        elif direction is not None:
            step = self.step.currentData()
            self.window.jog_tap({axis: sign * step for axis, sign in direction.items()}, self.feed.value())
