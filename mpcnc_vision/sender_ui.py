"""Page "Sender": load, zero, start, override.

No message boxes while working: everything is shown in the page, the finished program is at once ready to
start again. Start: hold Enter, the button on the page, or a push button on a limit input."""
import logging
import math
from pathlib import Path
import queue
import threading
import time

import numpy as np

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
                               QListWidget, QListWidgetItem, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from . import endstops, surface
from .controllers.base import LinkError
from .i18n import tr
from .pages import big_button, card, more_menu
from .safety import Limits
from .sender import Sender, SenderJob, aligned_files, display_name, start_problems, start_warnings
from .store import read, save

LOG = logging.getLogger("sender")
GCODE_FILES = tr("G-Code (*.nc *.gcode *.gc *.g *.ngc *.tap *.cnc *.txt);;Alle Dateien (*)")


def clock(seconds):
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


class PathView(QWidget):
    """Top view of the program: rapid moves dashed, done part bold, current tool position as a dot."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(260, 220)
        self.job = None
        self.done = 0
        self.tool = None
        self.photo = None           # (QImage, 3×3 matrix work millimetres -> pixel of the photo)
        self.surface = None         # probed heights, drawn as coloured dots

    def show_job(self, job):
        self.job, self.done = job, 0
        self.update()

    def show_state(self, done, tool):
        if (done, tool) != (self.done, self.tool):
            self.done, self.tool = done, tool
            self.update()

    def show_background(self, photo, heights):
        same = photo is self.photo or (photo is not None and self.photo is not None and photo[0] is self.photo[0]
                                       and np.allclose(photo[1], self.photo[1]))
        if not same or heights is not self.surface:
            self.photo, self.surface = photo, heights
            self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#10191f"))
        if self.job is None or not self.job.path_points:
            painter.setPen(QColor("#c1d3d8"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("Kein Programm gewählt"))
            return
        points = self.job.path_points
        xs, ys = [p[2] for p in points] + [0.0], [p[3] for p in points] + [0.0]
        low, high = (min(xs), min(ys)), (max(xs), max(ys))
        box = QRectF(self.rect()).adjusted(20, 20, -20, -26)
        scale = min(box.width() / max(high[0] - low[0], 1), box.height() / max(high[1] - low[1], 1))
        left = box.center().x() - (low[0] + high[0]) / 2 * scale
        base = box.center().y() + (low[1] + high[1]) / 2 * scale

        def place(x, y):
            return QPointF(left + x * scale, base - y * scale)

        if self.photo is not None:
            image, matrix = self.photo
            m = np.array([[scale, 0, left], [0, -scale, base], [0, 0, 1]]) @ np.linalg.inv(matrix)
            painter.save()
            painter.setTransform(QTransform(m[0, 0], m[1, 0], m[0, 1], m[1, 1], m[0, 2], m[1, 2]))
            painter.setOpacity(0.55)
            painter.drawImage(0, 0, image)
            painter.restore()
        if self.surface is not None:
            low, high = self.surface.span()
            painter.setPen(Qt.PenStyle.NoPen)
            for x, y, z in self.surface.points():
                share = (z - low) / (high - low) if high - low > 1e-6 else 0.5
                painter.setBrush(QColor.fromHsvF((1 - share) * .65, .75, .95))
                painter.drawEllipse(place(x, y), 5, 5)
        paths = {key: QPainterPath() for key in ("rapid", "open", "done")}
        last = None
        for index, rapid, x, y, _z in points:
            point = place(x, y)
            if last is not None:
                path = paths["rapid" if rapid else ("done" if index < self.done else "open")]
                path.moveTo(last)
                path.lineTo(point)
            last = point
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#4b616b"), 1, Qt.PenStyle.DashLine))
        painter.drawPath(paths["rapid"])
        painter.setPen(QPen(QColor("#7fb7c9"), 1.2))
        painter.drawPath(paths["open"])
        painter.setPen(QPen(QColor("#62e4cc"), 2.2))
        painter.drawPath(paths["done"])
        zero = place(0, 0)
        painter.setPen(QPen(QColor("#ffcf5c"), 2))
        painter.drawLine(zero + QPointF(-8, 0), zero + QPointF(8, 0))
        painter.drawLine(zero + QPointF(0, -8), zero + QPointF(0, 8))
        if self.tool is not None:
            painter.setPen(QPen(QColor("white"), 1.5))
            painter.setBrush(QColor("#e2483d"))
            painter.drawEllipse(place(self.tool[0], self.tool[1]), 5, 5)
        painter.setPen(QColor("#c1d3d8"))
        s = self.job.summary
        painter.drawText(QPointF(12, self.height() - 9),
                         f"X {s['MIN X']:.1f} … {s['MAX X']:.1f}   Y {s['MIN Y']:.1f} … {s['MAX Y']:.1f}   "
                         f"Z {s['MIN Z']:.1f} … {s['MAX Z']:.1f} mm")


class SenderKeys(QObject):
    """Enter held = start or go on, space = pause, Esc = pause, Esc again = end the program, + and − = feed.
    While the machine drives by itself without a program, Esc = "Anhalten".

    Space and Esc work on every page of the app while a program runs. Starting works only on the sender
    page, so that Enter elsewhere never moves the machine."""
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.held)

    def held(self):
        self.page.start_or_resume()

    def eventFilter(self, _obj, event):
        kind = event.type()
        if kind == QEvent.Type.WindowDeactivate:
            self.timer.stop()
            return False
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.ShortcutOverride):
            return False
        page, code = self.page, event.key()
        running = page.sender.running
        here = page.shown() and QApplication.activeModalWidget() is None
        if code in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and here:
            if page.window.arrow_keys.typing(QApplication.focusWidget()):
                if kind == QEvent.Type.KeyPress:      # Enter belongs to the input field
                    page.window.footer.setText(tr("Übernommen. Zum Starten Enter noch einmal halten."))
                    QTimer.singleShot(0, page.files.setFocus)
                return False
            if not event.isAutoRepeat():
                if kind == QEvent.Type.KeyPress and not self.timer.isActive():
                    self.timer.start(int(page.window.link_cfg["enter_hold"] * 1000))
                    page.window.footer.setText(tr("Enter halten …"))
                elif kind == QEvent.Type.KeyRelease:
                    self.timer.stop()
            return True
        if code == Qt.Key.Key_Escape and page.window.routine_running():
            if kind == QEvent.Type.KeyPress and not event.isAutoRepeat():
                page.window.halt()
            return True
        if running and code in (Qt.Key.Key_Space, Qt.Key.Key_Escape):
            if kind == QEvent.Type.KeyPress and not event.isAutoRepeat():
                if code == Qt.Key.Key_Escape and page.sender.paused:
                    page.stop()
                else:
                    page.pause()
            return True
        if code in (Qt.Key.Key_Plus, Qt.Key.Key_Minus) and here and (running or not page.window.arrow_keys.typing(
                QApplication.focusWidget())):
            if kind == QEvent.Type.KeyPress:
                page.override("feed", 10 if code == Qt.Key.Key_Plus else -10)
            return True
        return False


class SenderPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.sender = Sender()
        self.store = window.directory / "sender.json"
        self.config = {"button": False, "button_pin": "Z", "surface_wait": True, "known": [], "seconds": {},
                       "park": None} | read(self.store, {})
        self.job = None
        self.pieces = None          # milling moves of the job for the live image, made when needed
        self.surface = None         # (Surface, link, work zero X/Y): probed heights the program follows
        self.surface_job = None     # background job that probes them
        self.surface_go = threading.Event()   # touch plate lies at the next point
        self.surface_waits = False
        self.aligned = None         # (link, path) of the program aligned with the zero that is set now
        self.confirmed = None       # warnings the operator has accepted, tied to program and zero
        self.alert = ""
        self.checking = False       # the head stands over X0/Y0, waiting for "Passt" / "Passt nicht"
        self.switch_store = window.directory / "endschalter.json"
        self.switch_config = {"auto": True, "offset": None, "g54": None, "note": ""} | read(self.switch_store, {})
        self.switch_client = None   # link the stored switches were handed to
        self.switch_job = None      # background job while the switches are touched
        self.switch_seen = set()    # inputs seen pressed since connecting: proves the wiring

        root = QVBoxLayout(self)
        self.banner = QLabel("")
        self.banner.setWordWrap(True)
        self.banner_ok = QPushButton(tr("Verstanden"))
        self.banner_ok.clicked.connect(self.clear_alert)
        self.banner_box = QWidget()
        self.banner_box.setObjectName("banner")
        self.banner_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.banner_box.setStyleSheet("QWidget#banner { background: #b3262e; border-radius: 6px; }"
                                      "QWidget#banner QLabel { color: white; font-size: 16px; font-weight: bold; }")
        line = QHBoxLayout(self.banner_box)
        line.addWidget(self.banner_ok)     # left, so it is visible in a narrow window too
        line.addWidget(self.banner, 1)
        self.banner_box.setVisible(False)
        root.addWidget(self.banner_box)

        body = QHBoxLayout()
        root.addLayout(body, 1)
        left, right = QVBoxLayout(), QVBoxLayout()
        body.addLayout(left, 2)
        body.addLayout(right, 3)

        frame, box = card(tr("Programm"))
        left.addWidget(frame, 1)
        window.panels.add("program", tr("Programm"), frame, frame.title, frame.head)
        self.files = QListWidget()
        self.files.setMinimumHeight(130)
        self.files.setWordWrap(True)
        self.files.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.files.currentItemChanged.connect(self.selected)
        box.addWidget(self.files, 1)
        box.addWidget(big_button(window, tr("Andere Datei …"), self.open_file))

        frame, box = card(tr("Nullpunkt"))
        left.addWidget(frame)
        window.panels.add("zero", tr("Nullpunkt"), frame, frame.title, frame.head)
        self.place = QLabel("–")
        self.place.setObjectName("xyz")
        box.addWidget(self.place)
        grid = QGridLayout()
        box.addLayout(grid)
        self.zero_buttons = []
        for column, (text, axes) in enumerate((("X = 0", "X"), ("Y = 0", "Y"), ("Z = 0", "Z"))):
            widget = big_button(window, text, lambda a=axes: self.zero(a))
            grid.addWidget(widget, 0, column)
            self.zero_buttons.append(widget)
        probe = big_button(window, tr("Z antasten"), self.probe)
        probe.setToolTip(tr("Setzt Z0 mit der Tastplatte auf die Werkstückoberfläche."))
        grid.addWidget(window.gate("touch_plate", probe), 1, 0)
        check = big_button(window, tr("Nullpunkt prüfen"), self.check_zero)
        check.setToolTip(tr("Fährt knapp über den Nullpunkt, damit du siehst, ob er noch stimmt."))
        grid.addWidget(check, 1, 1, 1, 2)
        self.zero_buttons += [probe, check]
        line = QHBoxLayout()
        box.addLayout(line)
        self.park_state = QLabel("")
        self.park_state.setWordWrap(True)
        line.addWidget(self.park_state, 1)
        self.park_go = big_button(window, tr("Parken"), self.go_park)
        self.park_go.setToolTip(tr("Hier wartet der Fräser nach dem Programm, bei Werkzeugwechsel und bei M0. Z fährt "
                                   "vorher auf die höchste Höhe des Programms. Die Stelle zählt ab X0/Y0."))
        line.addWidget(self.park_go)
        line.addWidget(more_menu(window, "…", [(tr("Hier parken"), self.park_here), (tr("Parkposition eingeben"), self.park_enter),
                                               (tr("Parken wie im Programm"), lambda: self.set_park(None))]))
        self.show_park()
        self.verdict = QWidget()
        line = QGridLayout(self.verdict)
        line.setContentsMargins(0, 0, 0, 0)
        question = QLabel(tr("Steht die Spitze genau über dem Nullpunkt?"))
        question.setWordWrap(True)
        line.addWidget(question, 0, 0, 1, 2)
        line.addWidget(big_button(window, tr("Passt"), lambda: self.judge(True)), 1, 0)
        line.addWidget(big_button(window, tr("Passt nicht"), lambda: self.judge(False)), 1, 1)
        self.verdict.setVisible(False)
        box.addWidget(self.verdict)

        frame, box = card(tr("Höhe ausgleichen"), tr("Tastet die Oberfläche in einem Raster ab. Beim Fräsen folgt Z "
                                                 "ihr. Vorher X, Y und Z nullen. Gilt bis zum nächsten Nullen."))
        left.addWidget(window.gate("surface", frame))
        self.surface_state = QLabel("")
        self.surface_state.setWordWrap(True)
        box.addWidget(self.surface_state)
        line = QHBoxLayout()
        box.addLayout(line)
        self.surface_button = big_button(window, tr("Raster abtasten"), self.probe_surface)
        line.addWidget(self.surface_button, 1)
        line.addWidget(more_menu(window, "…", [(tr("Raster vergessen"), self.forget_surface)]))
        self.surface_wait = QCheckBox(tr("An jedem Punkt warten"))
        self.surface_wait.setToolTip(tr("Für eine lose Tastplatte: Du legst sie an jedem Punkt unter den Fräser "
                                        "und drückst „Weiter“ oder den Starttaster. Ohne Haken muss die ganze "
                                        "Oberfläche leiten oder ein Taster am Fräser sitzen."))
        self.surface_wait.setChecked(bool(self.config["surface_wait"]))
        self.surface_wait.toggled.connect(self.surface_wait_changed)
        box.addWidget(self.surface_wait)
        self.surface_next = QPushButton(tr("Weiter, Tastplatte liegt"))
        self.surface_next.setObjectName("primary")
        self.surface_next.setMinimumHeight(44)
        self.surface_next.clicked.connect(self.surface_go.set)
        self.surface_next.setVisible(False)
        box.addWidget(self.surface_next)

        frame, box = card(tr("Endschalter"), tr("Fräser auf X0/Y0 stellen, Schalter mit 1–2 mm Luft neben den "
                                            "Schlitten schrauben, dann einlernen."))
        left.addWidget(window.gate("end_switches", frame))
        self.switch_state = QLabel("")
        self.switch_state.setWordWrap(True)
        box.addWidget(self.switch_state)
        self.switch_go = big_button(window, tr("Prüfen"), self.use_switches)
        box.addWidget(self.switch_go)
        line = QHBoxLayout()
        self.switch_teach = big_button(window, tr("Einlernen"), self.teach_switches)
        line.addWidget(self.switch_teach, 1)
        line.addWidget(more_menu(window, "…", [(tr("Vergessen"), self.forget_switches)]))
        box.addLayout(line)
        self.switch_auto = QCheckBox(tr("Nach jedem Programm prüfen"))
        self.switch_auto.setToolTip(tr("Fährt nach dem Programm zu den Endschaltern und warnt bei Schrittverlust."))
        self.switch_auto.setChecked(bool(self.switch_config["auto"]))
        self.switch_auto.toggled.connect(self.switch_auto_changed)
        box.addWidget(self.switch_auto)

        self.view = PathView()
        frame, box = card(tr("Vorschau"))
        right.addWidget(frame, 1)
        window.panels.add("preview", tr("Vorschau"), frame, frame.title, frame.head)
        box.addWidget(self.view, 1)
        self.state = QLabel("–")
        self.state.setWordWrap(True)
        self.state.setObjectName("result")
        right.addWidget(self.state)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        right.addWidget(self.bar)
        line = QHBoxLayout()
        right.addLayout(line)
        self.start_button = QPushButton(tr("START  (Enter halten)"))
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(lambda: self.start_or_resume())
        self.pause_button = QPushButton(tr("PAUSE  (Leertaste)"))
        self.pause_button.clicked.connect(self.pause)
        self.stop_button = QPushButton(tr("ABBRECHEN  (2× Esc)"))
        self.stop_button.setObjectName("abort")
        self.stop_button.clicked.connect(self.stop)
        for widget, share in ((self.start_button, 3), (self.pause_button, 2), (self.stop_button, 2)):
            widget.setMinimumHeight(54)
            widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)     # space and enter never press them by accident
            line.addWidget(widget, share)
        self.stop_button.setStyleSheet("QPushButton { padding: 8px 4px; font-size: 13px; }"
                                       "QPushButton:disabled { background: #e0e7eb; color: #8a989f; }")

        frame, box = card(tr("Übersteuern"))
        right.addWidget(frame)
        window.panels.add("override", tr("Übersteuern"), frame, frame.title, frame.head)
        grid = QGridLayout()
        box.addLayout(grid)
        self.values = {}
        rows = (("feed", tr("Vorschub  (+ / −)"), ((-10, "−10"), (-1, "−1"), (0, "100 %"), (1, "+1"), (10, "+10"))),
                ("rapid", tr("Eilgang"), ((25, "25 %"), (50, "50 %"), (100, "100 %"))),
                ("spindle", tr("Spindel"), ((-10, "−10"), (-1, "−1"), (0, "100 %"), (1, "+1"), (10, "+10"))))
        self.rows = {}
        for row, (kind, text, steps) in enumerate(rows):
            title = QLabel(text)
            grid.addWidget(title, row, 0)
            value = QLabel("100 %")
            value.setStyleSheet("font-weight: bold; font-size: 15px;")
            value.setMinimumWidth(52)
            grid.addWidget(value, row, 1)
            self.values[kind] = value
            self.rows[kind] = [title, value]
            for column, (step, label) in enumerate(steps):
                widget = QPushButton(label)
                widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                widget.setMinimumWidth(40)
                widget.setStyleSheet("padding: 6px 2px;")
                widget.clicked.connect(lambda _=False, k=kind, s=step: self.override(k, s))
                grid.addWidget(widget, row, 2 + column)
                self.rows[kind].append(widget)
                if kind == "spindle":
                    widget.setToolTip(tr("Wirkt nur, wenn die Steuerung die Drehzahl regelt."))
        self.button_card, box = card(tr("Starttaster"), tr("Startet das gewählte Programm und setzt es nach einer "
                                                       "Pause fort. Kurz drücken, beim Loslassen geht es los. Nur "
                                                       "solange diese Seite offen ist."))
        right.addWidget(window.gate("start_button", self.button_card))
        self.use_button = QCheckBox(tr("Aktiv am Endschalter-Eingang"))
        self.use_button.setChecked(bool(self.config["button"]))
        self.use_button.toggled.connect(self.button_changed)
        self.button_pin = QComboBox()
        self.button_pin.addItem("Z", "Z")
        self.button_pin.addItem("X", "X")
        self.button_pin.setToolTip(tr("X nur, wenn dort kein Endschalter angeschlossen ist."))
        self.button_pin.setCurrentIndex(max(0, self.button_pin.findData(self.config["button_pin"])))
        self.sender.button.pin = self.button_pin.currentData()
        self.button_pin.currentIndexChanged.connect(self.button_pin_changed)
        line = QHBoxLayout()
        line.addWidget(self.use_button)
        line.addWidget(self.button_pin)
        line.addStretch()
        box.addLayout(line)
        self.button_state = QLabel("")
        self.button_state.setWordWrap(True)
        box.addWidget(self.button_state)

        self.keys = SenderKeys(self)
        QApplication.instance().installEventFilter(self.keys)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(100)
        self.reload()

    def features_changed(self):
        self.show_overrides()

    def show_overrides(self):
        """Only what the controller can change while it runs."""
        client = self.window.link
        kind = self.window.link_cfg["controller"]
        for name, widgets in self.rows.items():
            can = client.can(name) if client is not None else name == "feed" or kind == "grbl"
            for widget in widgets:
                widget.setVisible(can)

    # -- files -------------------------------------------------------------------------------------
    def shown(self):
        return self.isVisible() and not self.window.isMinimized()

    def folders(self):
        folders = {self.window.directory / "programme"}
        for carrier in self.window.carriers.values():
            if carrier.program:
                folders.add(Path(carrier.program).parent)
        folders |= {Path(path).parent for path in self.config["known"] if "-ausgerichtet-" in Path(path).stem}
        return folders

    def reload(self, select=None):
        """Fill the list. Keeps the selection, or selects ``select`` / the newest file."""
        wanted = select or (self.job.path if self.job else None)
        files = aligned_files(self.folders(), self.config["known"])
        self.files.blockSignals(True)
        self.files.clear()
        for path in files:
            item = QListWidgetItem(display_name(path), self.files)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
        row = next((i for i, path in enumerate(files) if wanted and Path(wanted) == path), 0 if files else -1)
        self.files.setCurrentRow(row)
        self.files.blockSignals(False)
        if files and (self.job is None or self.job.path != files[row]):
            self.load(files[row])

    def selected(self, item, _previous=None):
        if item is not None:
            self.load(Path(item.data(Qt.ItemDataRole.UserRole)))

    def load(self, path):
        if self.sender.running:
            return
        self.confirmed = None
        self.sender.give_up()
        self.pieces = None
        try:
            park = self.config["park"]
            self.job = SenderJob(path, park=park)
            if self.surface is not None and self.surface[0].covers(surface.cut_bounds(self.job)):
                self.job = SenderJob(path, surface=self.surface[0], park=park)
                self.job.leveled = True
        except (OSError, ValueError) as error:
            self.job = None
            self.problem = f"{Path(path).name}: {error}"
        else:
            self.problem = ""
        self.view.show_job(self.job)
        self.sender.fraction = 0.0

    def remember(self, path):
        known = [str(path)] + [item for item in self.config["known"] if item != str(path)]
        self.config["known"] = known[:20]
        save(self.store, self.config)

    def open_file(self):
        self.idle()
        start = str(self.job.path.parent) if self.job else ""
        path, _ = QFileDialog.getOpenFileName(self, tr("Programm laden"), start,
                                              GCODE_FILES)
        if path:
            self.remember(Path(path))
            self.reload(Path(path))

    def program_aligned(self, client, path):
        """Called after "Programm ausrichten": the new file is loaded and belongs to the zero just set."""
        self.aligned = (client, Path(path))
        self.checking = False
        self.remember(Path(path))
        self.reload(Path(path))

    # -- machine -----------------------------------------------------------------------------------
    def idle(self):
        if self.sender.running:
            raise ValueError(tr("Ein Programm läuft. Erst abbrechen oder das Ende abwarten."))

    def machine(self):
        self.idle()
        client = self.window.link_required(armed=True)
        if not client.can("stream"):
            raise ValueError(tr("Mit dieser Steuerung nicht möglich"))
        return client

    def surface_here(self, client):
        """Height of the probed surface under the tool: after a tool change Z is zeroed against it."""
        if self.surface is None or not self.sender.waiting():
            return 0.0
        machine = client.status()[1]
        return self.surface[0](machine[0] - client.wco[0], machine[1] - client.wco[1])

    def z_zeroed(self):
        """A new Z zero outside a tool change belongs to another surface."""
        if self.surface is not None and not self.sender.waiting():
            self.forget_surface()

    def zero(self, axes, values=None):
        client = self.machine()
        if set(axes) & {"X", "Y"} and self.sender.waiting():
            raise ValueError(tr("Beim Werkzeugwechsel nur Z nullen. Das Programm geht mit demselben X/Y weiter."))
        values = values or {axis: 0.0 for axis in axes}

        def work():
            return client.zero_axes(values | ({"Z": self.surface_here(client)} if values.get("Z") == 0 else {}))

        def done(position):
            if "Z" in values:
                self.z_zeroed()
            if set(values) & {"X", "Y"}:
                self.aligned = None                       # the aligned file belonged to the old zero
                self.window.forget_reuse(quiet=True)
            self.confirmed = None
            self.checking = False
            self.window.on_position(position, tr("{} genullt").format(', '.join(values)))

        self.window.submit(work, done, visible=False)

    def probe(self):
        """Touch plate: probe, then Z0 = plate contact minus plate thickness. Same checks as page Fräsen."""
        client = self.machine()
        self.window.machine_coordinates()

        def probed(contact, thickness):
            def work():
                machine = client.stable_position()        # machine display, see machine_coordinates
                return client.zero_axes({"Z": machine[2] - contact + thickness + self.surface_here(client)})

            def done(position):
                self.z_zeroed()
                self.confirmed = None
                self.window.on_position(position, tr("Z0 = Werkstückoberfläche. Tastplatte und Klemme wegnehmen."))

            self.window.submit(work, done, visible=False)

        self.window.probe_sensor(then=probed)

    def check_zero(self):
        client = self.machine()
        feed, height = float(self.window.side_jog.feed.value()), self.window.link_cfg["check_height"]

        def done(position):
            self.checking = True
            self.window.on_position(position, tr("Steht über X0/Y0. Spitze anschauen."))

        self.window.submit(lambda: client.check_zero(height, min(feed, 1200.0), min(feed, 400.0)), done,
                           visible=False)

    # -- parking place -------------------------------------------------------------------------------
    def show_park(self):
        park = self.config["park"]
        self.park_state.setText(tr("Parkt bei X {:g} / Y {:g}").format(*park) if park else tr("Parkt wie im Programm"))
        self.park_go.setVisible(bool(park))

    def set_park(self, place):
        self.idle()
        if self.sender.waiting():
            raise ValueError(tr("Erst den Werkzeugwechsel oder die Pause beenden."))
        if place is not None:
            place = [round(float(value), 2) for value in place]
            if math.hypot(*place) > 1500:
                raise ValueError(tr("Die Parkposition ist zu weit vom Nullpunkt weg."))
        self.config["park"] = place
        save(self.store, self.config)
        self.show_park()
        if self.job is not None:
            self.load(self.job.path)
        self.window.saved(tr("Parkposition gespeichert.") if place else tr("Parkt wieder wie im Programm."))

    def park_here(self):
        client = self.machine()
        if not {"X", "Y"} <= client.zeroed:
            raise ValueError(tr("Erst X und Y nullen"))
        self.window.submit(client.status, lambda state: self.set_park([m - o for m, o in zip(state[1][:2], client.wco)]),
                           visible=False)

    def park_enter(self):
        place = []
        for axis, old in zip("XY", self.config["park"] or (0.0, 0.0)):
            value, ok = QInputDialog.getDouble(self, tr("Parkposition"), tr("{} in mm, gezählt ab dem Nullpunkt").format(axis),
                                               old, -1500, 1500, 1)
            if not ok:
                return
            place.append(value)
        self.set_park(place)

    def drive_to_park(self, client):
        feed = float(self.window.side_jog.feed.value())
        return client.go_over(self.config["park"], self.travel_height(), min(feed, 1200.0), min(feed, 400.0))

    def go_park(self):
        client = self.machine()
        self.window.submit(lambda: self.drive_to_park(client),
                           lambda position: self.window.on_position(position, tr("Fräser steht auf der Parkposition.")),
                           visible=False)

    def judge(self, fits):
        self.checking = False
        if fits:
            self.window.status(tr("Nullpunkt passt."))
            return
        client = self.window.link
        if client is not None:
            client.zeroed.clear()
        self.aligned = None
        self.window.forget_reuse(quiet=True)
        self.warn(tr("Der Nullpunkt stimmt nicht mehr. X, Y und Z neu nullen."))

    # -- height of the surface -----------------------------------------------------------------------
    def surface_wait_changed(self, on):
        self.config["surface_wait"] = bool(on)
        save(self.store, self.config)

    @property
    def probing(self):
        return self.surface_job is not None and self.window.job is self.surface_job

    def forget_surface(self):
        self.idle()
        if self.probing:
            raise ValueError(tr("Die Oberfläche wird gerade abgetastet"))
        had, self.surface = self.surface is not None, None
        if had and self.job is not None:
            self.load(self.job.path)

    def check_surface(self):
        """The heights end with the X/Y zero they were measured from."""
        if self.surface is None or self.sender.running:
            return
        _, client, zero = self.surface
        if (client is not self.window.link or client.abort.is_set() or not {"X", "Y"} <= client.zeroed
                or math.dist(zero, client.wco[:2]) > 0.002):
            self.forget_surface()

    def probe_surface(self):
        client = self.machine()
        window, cfg = self.window, self.window.link_cfg
        if self.sender.waiting():
            raise ValueError(tr("Erst das Programm zu Ende fräsen oder abbrechen"))
        if self.job is None:
            raise ValueError(tr("Programm wählen"))
        if client.zeroed != set("XYZ"):
            raise ValueError(tr("Erst X, Y und Z nullen"))
        window.probe_client()
        if window.sensor_tested is not client:
            window.test_sensor(False)
            if not window.simulation:
                return
        thickness = cfg["probe_thickness"]
        if thickness is None:
            thickness = 2.0 if window.simulation else window.set_probe_thickness(required=True)
            if thickness is None:
                return
        xs, ys = surface.grid(surface.cut_bounds(self.job), cfg["surface_step"])
        waits = self.surface_wait.isChecked()
        thickness = float(thickness) if waits else 0.0      # without the plate the tool touches the workpiece itself
        if not self.ask_travel(
                tr("Raster abtasten"),
                tr("{} Punkte ({} × {}) über dem Programm. Die Maschine fährt {:g} mm über Z0 von Punkt zu Punkt "
                   "und tastet jeden an.\n\n").format(
                   len(xs) * len(ys), len(xs), len(ys), thickness + cfg['surface_height'])
                + (tr("Du legst die Tastplatte an jedem Punkt unter den Fräser. ") if waits else
                   tr("Die Oberfläche leitet und ist angeklemmt, oder ein Taster sitzt am Fräser. "))
                + tr("Klemme am Fräser, Spannmittel aus dem Weg, Spindel aus?")):
            return

        def wait(number, total):
            self.surface_waits = True
            try:
                surface.wait_for(self.surface_go, client)
            finally:
                self.surface_waits = False

        def say(text):
            window.worker_text = tr("Oberfläche abtasten: {}").format(text)

        def work():
            return surface.probe(
                client, xs, ys, thickness=thickness, height=cfg["surface_height"], reach=cfg["surface_reach"],
                travel_feed=min(cfg["camera_feed"] * 2, 1500.0), feed=cfg["probe_feed"],
                slow_feed=cfg["probe_slow_feed"], wait=wait if waits else None, say=say)

        def done(result):
            self.surface = (result, client, tuple(client.wco[:2]))
            self.surface_job = None
            self.load(self.job.path)
            low, high = result.span()
            window.on_position(client.position(), tr("Oberfläche abgetastet: {:+.2f} bis {:+.2f} mm. Das Programm "
                                                     "folgt ihr jetzt.").format(low, high))

        self.checking = False
        window.submit(work, done, visible=False)
        self.surface_job = window.job

    def show_surface(self, ready):
        self.surface_next.setVisible(self.surface_waits)
        self.surface_button.setEnabled(bool(ready) and not self.sender.running and not self.probing)
        if self.probing:
            text = self.window.worker_text or tr("Wird abgetastet …")
            if self.surface_waits:
                text += tr("\nTastplatte unter den Fräser legen, dann „Weiter“.")
        elif self.surface is not None:
            low, high = self.surface[0].span()
            text = tr("✓ {} Punkte, {:+.2f} bis {:+.2f} mm").format(self.surface[0].heights.size, low, high)
        else:
            text = tr("Noch nicht abgetastet")
        self.surface_state.setText(text)

    # -- end switches ------------------------------------------------------------------------------
    def save_switches(self, **changes):
        self.switch_config |= changes
        save(self.switch_store, self.switch_config)

    def switch_auto_changed(self, on):
        self.save_switches(auto=bool(on))

    def switches_saved(self, client):
        """True if the stored switches still belong to the work zero (G54) in the controller."""
        offset, g54 = self.switch_config["offset"], self.switch_config["g54"]
        return bool(offset and g54) and math.dist(g54, client.wco[:2]) < 0.002

    def sync_switches(self):
        """Hand the stored switches to a new link, and notice when a new zero has made them invalid."""
        client = self.window.link
        if (client is None or not self.window.has("end_switches") or not client.can("switches") or not client.checked or client.abort.is_set()
                or self.touching):
            return
        if client is not self.switch_client:
            self.switch_client = client
            self.switch_seen = set()
            if self.switches_saved(client):
                client.switches = dict(self.switch_config["offset"])
            elif self.switch_config["offset"]:
                self.save_switches(offset=None, g54=None, note=tr("Nullpunkt wurde außerhalb der App geändert."))
        elif self.switch_config["offset"] and not client.switches:
            self.save_switches(offset=None, g54=None, note=tr("X/Y wurde neu genullt."))

    @property
    def touching(self):
        return self.switch_job is not None and self.window.job is self.switch_job

    def travel_height(self):
        """Work Z for the trip to the switches: at least as high as the program itself travels."""
        return max(self.window.link_cfg["check_height"], self.job.summary["MAX Z"] if self.job else 0.0)

    def run_switches(self, operation, done):
        client = self.window.link

        def work():
            try:
                return operation(client), ""
            except LinkError as error:
                self.sender.events.put(("failed", str(error), True))
                raise
            except ValueError as error:
                return None, str(error)

        self.checking = False
        self.window.submit(work, lambda result: done(client, *result), visible=False)
        self.switch_job = self.window.job

    def towards(self, axis):
        minus = self.window.link_cfg[f"switch_side_{axis.lower()}"] < 0
        return {"X": (tr("nach rechts"), tr("nach links")), "Y": (tr("nach hinten"), tr("nach vorn"))}[axis][minus]

    def ask_travel(self, title, text):
        return self.window.simulation or self.window.ask(title, text)

    def teach_switches(self):
        client = self.machine()
        endstops.ready(client)
        if not {"X", "Y"} <= client.zeroed:
            raise ValueError(tr("Erst X und Y nullen"))
        if not self.ask_travel(
                tr("Endschalter einlernen"),
                tr("Steht der Fräser über X0/Y0, und sind beide Schalter neben dem Schlitten festgeschraubt?\n\n"
                   "Die Maschine fährt langsam bis zu {:g} mm {} und {}. Weg frei und Spindel aus?").format(
                   endstops.TEACH_REACH, self.towards('X'), self.towards('Y'))):
            return
        height = self.travel_height()

        def done(client, offset, problem):
            if problem:
                self.warn(problem)
                return
            self.save_switches(offset=offset, g54=list(client.wco[:2]), note="")
            text = tr("Endschalter eingelernt: X {:+.2f} / Y {:+.2f} mm.").format(offset['X'], offset['Y'])
            pressed = [axis for axis in endstops.AXES if offset[axis] * client.switch_side[axis] < 0.3]
            if pressed:
                text += tr(" {} sitzt zu nah. Besser 1–2 mm wegschieben und neu einlernen.").format(
                           tr(" und ").join(pressed))
            self.window.on_position(client.position(), text)

        self.run_switches(lambda c: endstops.teach(c, height), done)

    def use_switches(self):
        """One button: compare while the zero is known, bring the zero back when it is not."""
        client = self.machine()
        endstops.ready(client, taught=True)
        if {"X", "Y"} <= client.zeroed:
            self.check_switches()
            return
        missing = [axis for axis in endstops.AXES if axis not in self.switch_seen]
        if missing:
            raise ValueError(tr("Zur Probe erst Endschalter {} einmal von Hand drücken").format(
                                tr(" und ").join(missing)))
        if not self.ask_travel(
                tr("X0/Y0 zurückholen"),
                tr("Die Maschine fährt auf der jetzigen Höhe {} und {}, bis die Schalter klicken (je höchstens "
                   "{:g} mm).\n\nFräser oben, Weg frei, Spindel aus? Schalter und Platte seit dem Einlernen nicht "
                   "bewegt?").format(self.towards('X'), self.towards('Y'), endstops.RESTORE_REACH)):
            return

        def done(client, position, problem):
            if problem:
                self.warn(problem)
                return
            self.save_switches(g54=list(client.wco[:2]), note="")
            self.confirmed = None
            self.window.on_position(position, tr("X0/Y0 zurückgeholt.")
                                    + ("" if "Z" in client.zeroed else tr(" Jetzt Z nullen.")))

        self.run_switches(endstops.restore, done)

    def check_switches(self, before=""):
        """Touch the switches and compare. ``before`` is shown in front of the result (after a program)."""
        height = self.travel_height()

        def done(client, deviation, problem):
            if problem:
                self.zero_lost(tr("Endschalter-Prüfung fehlgeschlagen: {} Danach „X0/Y0 zurückholen“.").format(
                                  problem))
                return
            text = " / ".join(f"{axis} {deviation[axis]:+.2f}" for axis in endstops.AXES) + " mm"
            if endstops.lost(deviation, client.switch_tolerance):
                self.zero_lost(tr("Schrittverlust: {}. Letztes Teil prüfen, dann „X0/Y0 zurückholen“ und Z neu "
                                  "nullen.").format(text))
                return
            stamp = time.strftime("%H:%M")
            self.save_switches(note=tr("Geprüft {}: passt ({})").format(stamp, text))
            self.window.on_position(client.position(), tr("{}Endschalter geprüft, kein Schrittverlust ({}).").format(
                                                          before, text))

        def operation(client):
            deviation = endstops.check(client, height)
            if before and self.config["park"] and not endstops.lost(deviation, client.switch_tolerance):
                self.drive_to_park(client)
            return deviation

        self.run_switches(operation, done)

    def check_after_program(self, before, tries=30):
        if self.window.job is None and not self.sender.running:
            self.check_switches(before)
            self.window.status(before + tr("Fährt zu den Endschaltern und prüft …"))
        elif tries and not self.sender.running:       # a short position reading is still under way
            QTimer.singleShot(60, lambda: self.check_after_program(before, tries - 1))
        else:
            self.window.status(before + tr("Endschalter wurden nicht geprüft."))

    def zero_lost(self, text):
        """The commanded position no longer fits the machine. The plate itself has not moved."""
        if self.window.link is not None:
            self.window.link.zeroed.clear()
        self.save_switches(note="")
        self.window.reset_measurement()
        self.warn(text)

    def forget_switches(self):
        self.idle()
        if self.window.link is not None:
            self.window.link.switches = {}
        self.save_switches(offset=None, g54=None, note="")
        self.window.status(tr("Endschalter vergessen."))

    def show_switches(self, client, ready, report):
        offset = self.switch_config["offset"]
        known = ready and {"X", "Y"} <= client.zeroed
        if report:
            self.switch_seen |= report["pins"] & {"X", "Y"}
            live = " · ".join(f"{axis} {tr('gedrückt') if axis in report['pins'] else tr('frei')}" for axis in endstops.AXES)
        else:
            live = tr("nicht verbunden")
        lines = [tr("Eingänge: {}").format(live)]
        if self.touching:
            lines = [tr("Endschalter werden angefahren …")]
        elif offset:
            lines.append(tr("Eingelernt: X {:+.2f} / Y {:+.2f} mm neben X0/Y0").format(offset['X'], offset['Y']))
        else:
            lines.append(tr("Noch nicht eingelernt"))
        if self.switch_config["note"]:
            lines.append(self.switch_config["note"])
        self.switch_state.setText("\n".join(lines))
        free = ready and not self.sender.running and not self.touching and client.can("switches")
        self.switch_go.setText(tr("Prüfen") if known or not offset else tr("X0/Y0 zurückholen"))
        self.switch_go.setEnabled(bool(free and offset))
        self.switch_teach.setEnabled(bool(free and known))

    def warn(self, text):
        self.alert = text
        LOG.warning("Warnung: %s", text)
        QApplication.beep()

    def clear_alert(self):
        self.alert = ""

    # -- running -----------------------------------------------------------------------------------
    def limits(self):
        window = self.window
        if window.tray.currentData() is not None and window.carrier().limits:
            return Limits(**window.carrier().limits)
        return None

    def problems(self):
        """(reasons that block, warnings to confirm) for the program that is selected now."""
        client = self.window.link
        if client is not None and not client.can("stream"):
            return [tr("Mit dieser Steuerung nicht möglich")], []
        waiting = self.sender.waiting()
        if self.job is not None and self.job.changed() and not waiting:
            self.load(self.job.path)
        problems = start_problems(client, self.job, self.limits())
        if self.job is None and getattr(self, "problem", ""):
            problems = [text for text in problems if tr("Programm wählen") not in text] + [self.problem]
        if self.alert:
            problems.append(tr("Oben „Verstanden“ drücken"))
        if self.touching:
            problems.append(tr("Endschalter werden angefahren"))
        if self.probing:
            problems.append(tr("Oberfläche wird abgetastet"))
        if self.surface is not None and self.job is not None and not getattr(self.job, "leveled", False):
            problems.append(tr("Das Höhenraster ist kleiner als das Programm. Neu abtasten oder Raster vergessen."))
        if self.checking:
            problems.append(tr("Links antworten: Passt der Nullpunkt?"))
        if problems:
            return problems, []
        report = self.sender.report
        if report is None:
            return [tr("Position wird gelesen …")], []
        if report["state"] != "Idle":
            return [tr("Maschine ist nicht bereit ({})").format(report['state'])], []
        if waiting:
            return [], []
        warnings = self.warnings(client, report)
        return [], [] if self.confirmed == self.confirm_key(client, warnings) else warnings

    def warnings(self, client, report):
        aligned = self.aligned is not None and self.aligned[0] is client and self.aligned[1] == self.job.path
        warnings = start_warnings(client, self.job, report, aligned)
        for axis, depth in endstops.crossing(client, self.job.summary).items():
            warnings.append(tr("Das Programm fährt in {} {:.1f} mm über den Endschalter hinaus.").format(axis, depth))
        return warnings

    def confirm_key(self, client, warnings):
        return id(client), str(self.job.path), self.job.stamp, client.wco, tuple(warnings)

    def start_or_resume(self, source="Taste", tries=15):
        if self.sender.running:
            if self.sender.paused:
                self.act(self.sender.resume)
            return
        window = self.window
        if window.job is not None:
            if window.job_visible or tries <= 0:
                window.status(tr("Eine Anfrage ist noch aktiv."))
            else:        # only a short position reading: go on right after it
                QTimer.singleShot(60, lambda: self.start_or_resume(source, tries - 1))
            return
        problems, warnings = self.problems()
        if problems:
            window.status(tr("Start nicht möglich: ") + " · ".join(problems))
            QApplication.beep()
            return
        if warnings:
            if source == "Taster":
                window.status(tr("Bitte zuerst am PC bestätigen: ") + " ".join(warnings))
                QApplication.beep()
                return
            self.confirmed = self.confirm_key(window.link, self.warnings(window.link, self.sender.report))
            window.status(tr("Hinweis bestätigt. Noch einmal START drücken, um loszufahren."))
            return
        LOG.info("Start durch %s", source)
        resume = self.sender.waiting() is not None
        self.act(lambda: self.sender.start(window.link, self.job, resume=resume))
        window.status(tr("Programm läuft: {}").format(display_name(self.job.path)))

    def act(self, callback):
        try:
            callback()
        except Exception as error:
            LOG.exception("Senderbefehl fehlgeschlagen")
            self.warn(str(error))

    def pause(self):
        self.act(self.sender.pause)

    def stop(self):
        if self.sender.waiting():
            self.sender.give_up()
            self.window.status(tr("Programm nicht fortgesetzt."))
            return
        self.act(self.sender.stop)

    def override(self, kind, step):
        if self.window.link is not None and self.window.link.can(kind):
            self.act(lambda: self.sender.override(kind, step))

    def hard_limits(self):
        """True if GRBL treats the limit inputs as an emergency stop ($21=1): then it is no start button."""
        return bool(getattr(self.window.link, "settings", {}).get(21))

    def button_text(self):
        if self.window.link is None or self.sender.report is None:
            return ""
        if self.hard_limits():
            return tr("⚠ Gesperrt: Der Endschalter-Alarm der Steuerung ist an ($21=1).")
        if self.button_taken():
            return tr("⚠ Gesperrt: Am X-Eingang sitzt der Endschalter. Taster an Z anschließen.")
        button = self.sender.button
        pressed = button.rest is not None and button.level != button.rest
        return tr("Eingang {}: {}").format(button.pin, tr("gedrückt") if pressed else tr("in Ruhe"))

    def button_taken(self):
        """The X input belongs to the end switch as soon as the switches are taught."""
        return (self.sender.button.pin == "X" and self.window.has("end_switches")
                and bool(self.switch_config["offset"]))

    def button_pin_changed(self, _index):
        self.sender.button.pin = self.button_pin.currentData()
        self.sender.button.reset()
        self.config["button_pin"] = self.sender.button.pin
        save(self.store, self.config)

    def button_changed(self, on):
        self.config["button"] = bool(on)
        save(self.store, self.config)

    def handle(self, event):
        window = self.window
        if event[0] == "button" and self.surface_waits:
            if self.window.has("start_button") and self.use_button.isChecked() and not self.button_taken():
                self.surface_go.set()
            return
        if event[0] == "button":
            if (self.window.has("start_button") and self.use_button.isChecked() and not self.hard_limits()
                    and not self.button_taken() and self.shown() and QApplication.activeModalWidget() is None):
                self.start_or_resume("Taster")
            return
        kind, text, lost = event
        if lost:
            self.aligned = None
            window.forget_reuse(quiet=True)
            window.reset_measurement()
            self.warn(tr("{} Vor dem nächsten Start neu nullen.").format(text))
        elif kind == "failed":
            self.warn(text)
        elif kind == "change":
            QApplication.beep()
            window.status(text)
            return
        elif kind == "done":
            seconds = dict(list(self.config["seconds"].items())[-30:])
            seconds[str(self.job.path)] = round(self.sender.seconds, 1)
            self.config["seconds"] = seconds
            save(self.store, self.config)
            text = tr("Fertig in {}. Bereit für das nächste Teil.").format(clock(self.sender.seconds))
            client = window.link
            if (window.has("end_switches") and self.switch_config["auto"] and client is not None and client.switches and client.armed
                    and not client.settings.get(21)):
                self.check_after_program(tr("Fertig in {}. ").format(clock(self.sender.seconds)))
                return
        self.confirmed = self.confirmed if kind == "done" else None
        window.status(text)

    # -- display -----------------------------------------------------------------------------------
    def expected_seconds(self):
        return self.config["seconds"].get(str(self.job.path), self.job.total_seconds) if self.job else 0.0

    def refresh(self):
        sender, window = self.sender, self.window
        while True:
            try:
                event = sender.events.get_nowait()
            except queue.Empty:
                break
            self.handle(event)
        if not sender.running:
            link = window.link
            sender.client = link if link is not None and link.can("stream") else None
        out = window.panels.out("program", "zero", "preview", "override")
        sender.watch = self.shown() or out or window.live_shown()
        self.sync_switches()
        self.check_surface()
        report = sender.report
        if report is not None:
            window.last_xyz = report["work"] if window.link is not None and window.link.relative else report["machine"]
            window.position_text = " / ".join(f"{value:.3f}" for value in window.last_xyz)
        if not self.isVisible() and not out:
            return
        self.banner_box.setVisible(bool(self.alert))
        self.banner.setText(f"⚠  {self.alert}")
        self.verdict.setVisible(self.checking and not sender.running)
        running, paused = sender.running, sender.paused
        client = window.link
        ready = client is not None and client.checked and client.armed and not client.abort.is_set()
        waiting = sender.waiting()
        self.files.setEnabled(not running and not waiting and not self.probing)
        for widget in self.zero_buttons:
            widget.setEnabled(ready and not running)
        self.pause_button.setEnabled(running and not paused)
        self.stop_button.setEnabled(running or waiting is not None)
        self.view.show_background(window.work_photo(), self.surface[0] if self.surface else None)
        self.show_surface(ready)
        self.view.show_state(sender.done if running or waiting else 0, report["work"] if report else None)
        zeroed = client.zeroed if ready else set()
        if report:
            self.place.setText("\n".join(f"{axis} {value:9.3f}  {'✓' if axis in zeroed else '?'}"
                                         for axis, value in zip("XYZ", report["work"])))
            self.show_overrides()
            for kind, value in zip(("feed", "rapid", "spindle"), report["overrides"]):
                self.values[kind].setText(f"{value} %")
        else:
            self.place.setText("X –\nY –\nZ –")
        self.button_state.setText(self.button_text())
        self.show_switches(client, ready, report)
        colour = "#e2efee"
        if running:
            elapsed = time.monotonic() - sender.started
            left = self.expected_seconds() * (1 - sender.fraction)
            if sender.stopping:
                text, colour = tr("Wird abgebrochen …"), "#f6dfc4"
            elif paused:
                text, colour = tr("PAUSE · Enter halten = weiter, Esc = abbrechen"), "#f6dfc4"
            else:
                text, colour = tr("LÄUFT"), "#c9ecd6"
                if report and report["feed"]:
                    text += f" · {report['feed']:.0f} mm/min"
            text += (tr("\n{:.0f} % · Zeile {} von {} · {} gelaufen, noch ca. {}").format(
                        sender.fraction * 100, sender.done, len(sender.job.lines), clock(elapsed), clock(left)))
            self.bar.setValue(int(sender.fraction * 1000))
            self.start_button.setText(tr("WEITER  (Enter halten)"))
            self.start_button.setEnabled(paused and not sender.stopping)
        else:
            self.bar.setValue(int(sender.fraction * 1000) if waiting else 0)
            self.start_button.setText(tr("WEITER  (Enter halten)") if waiting else tr("START  (Enter halten)"))
            problems, warnings = self.problems()
            self.start_button.setEnabled(not problems)
            name = display_name(self.job.path) if self.job else ""
            if waiting and waiting.pause:
                text, colour = tr("PAUSE IM PROGRAMM · Weiter mit Enter halten.\nDer Fräser fährt hoch, über die letzte "
                                  "Stelle und fräst weiter."), "#f6dfc4"
                if problems:
                    text += "\n• " + "\n• ".join(problems)
            elif waiting:
                text, colour = (tr("WERKZEUGWECHSEL · {} einsetzen\nFräser frei fahren, wechseln, Z an derselben "
                                   "Stelle wie vorher nullen, Tastplatte weg.").format(
                                   waiting.tool or tr("nächstes Werkzeug"))), "#f6dfc4"
                if problems:
                    text += "\n• " + "\n• ".join(problems)
                else:
                    text += (tr("\nBereit. ") + (tr("Spindel einschalten, dann") if window.link_cfg["manual_spindle"] else "")
                             + tr(" WEITER: fährt hoch, über die letzte Stelle und fräst weiter.")).replace("  ", " ")
            elif problems:
                text, colour = tr("Noch nicht startbereit:\n• ") + "\n• ".join(problems), "#f1e3e4"
            elif warnings:
                text, colour = (tr("Bitte prüfen:\n• ") + "\n• ".join(warnings)
                                + tr("\nSTART drücken zum Bestätigen, noch einmal zum Losfahren.")), "#f6dfc4"
            else:
                tools = tr(" · {} Werkzeuge").format(
                    sum(not change.pause for change in self.job.changes) + 1) if any(
                    not change.pause for change in self.job.changes) else ""
                tool = tr("\nBeginnt mit {}").format(self.job.tool) if self.job.tool and self.job.changes else ""
                text, colour = (tr("BEREIT · {}\nDauer ca. {}{}{}").format(
                                   name, clock(self.expected_seconds()), tools, tool)
                                + (tr(" · Spindel einschalten, dann starten.") if window.link_cfg["manual_spindle"]
                                   else "")), "#c9ecd6"
        self.state.setText(text)
        self.state.setStyleSheet(f"background: {colour}; padding: 10px; border-radius: 5px; font-size: 14px;")

    def close_sender(self):
        self.timer.stop()
        QApplication.instance().removeEventFilter(self.keys)
        self.sender.close()
