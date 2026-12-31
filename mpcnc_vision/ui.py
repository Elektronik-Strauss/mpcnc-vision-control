"""German desktop workflow for production, teaching and commissioning."""
from dataclasses import asdict
import json
import logging
import math
from math import dist
from pathlib import Path
import time
from types import SimpleNamespace

import numpy as np

from PySide6.QtCore import QThreadPool, QTimer, QUrl, Qt, Slot
from PySide6.QtGui import QAction, QDesktopServices, QImage
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog,
                               QLabel, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import __version__, marks
from .arrow_keys import ArrowKeys
from .camera_assist import CAMERA_TAG, MarkWindow, PlateWindow, SpindleWindow
from .cross_calibration import calibrate_with_cross
from .calibration_ui import calibration_summary, intrinsics_inputs, PlaneDialog
from .camera import Camera, DEMO_IDS, DEMO_REFERENCE, undistort, write_image
from .controllers.base import Cancelled, LinkError
from .controllers.grbl import Grbl
from .controllers.marlin import Marlin
from .controllers.transport import open_transport
from .controllers.grbl_sim import GrblSimulator
from .geometry import plane_at, sheet_transform, signed_area
from .i18n import tr
from .photo import (PlatePhoto, apply, field, load_photo, scan_positions, segments, shifted, view_matrix,
                    visible)
from .plate_teach import camera_distance, image_centre, taught_geometry
from .sender import SenderJob
from .sheet_ui import WorkpieceSheetDialog
from .guided_ui import GuidedPlaneDialog, IntrinsicsDialog
from .height_ui import HeightPanel
from .panels import Panels
from .plate_codes import PlateCodes
from .pages import CarrierPage, SettingsPage, big_button, card, more_menu
from .sender_ui import GCODE_FILES, SenderPage
from .safety import Limits
from .devices import list_cameras, list_ports, position_among, resolve_index
from .printout import SETUP_MARKER, write_chessboards, write_code_sheet, write_cross_sheet, write_print_pack
from .setup_ui import SetupDialog
from .store import (Carrier, DEFAULT_CAMERA, DEFAULT_LINK, load_settings, measurement_camera, read, save,
                    save_settings, validate_camera, validate_link)
from .theme import CSS, apply_light_theme, narrow_combo, scrolling
from .vision import marker_tile
from .widgets import Job, JogPanel, LiveImage, PhotoDialog, Toast, button, note
from .workflow import (apply_correction, capture_groups, inspect_burst, is_aligned_output, make_measurement,
                       realign_program, signature)

LOG = logging.getLogger(__name__)
SPINDLE_TAG = "spindel"
ASSETS = Path(__file__).resolve().parent / "assets"
DEMO = Carrier("demo", tr("Demo-Platte"), [140, 80], DEMO_IDS,
               DEMO_REFERENCE.tolist(), [84, 95], str(ASSETS / "demo.nc"),
               {"minimum": [0, 0, 0], "maximum": [280, 220, 80], "clearance": 35,
                "max_feed": 480, "margin": 1, "keepouts": [[[160, 100, 1], [190, 130, 45]]]},
               [[x, y] for x in (-20, 0, 20) for y in (-10, 0, 10)],
               {"Aufnahme 2": [103, 95]}, nominal_z=2.0, max_z_error=.8)
DEMO_SENSOR_Z = 7.0  # simulated touch plate top (2 mm plate on the 5 mm demo surface), machine Z
class MainWindow(QMainWindow):
    def __init__(self, directory, *, demo=False, smoke=False):
        super().__init__()
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.logfile = self.directory / "vision.log"
        self.cal_path = self.directory / "calibration.json"
        self.carriers_path = self.directory / "carriers.json"
        self.camera_cfg, self.link_cfg, self.features, self.first_start = load_settings(self.directory)
        if demo or smoke:
            self.features = {key: True for key in self.features}
        self.gates = []             # (feature, widget or menu entry) to show or hide
        self.menus = []             # menu buttons, hidden when nothing is left in them
        LiveImage.set_view(self.camera_cfg["display_rotation"], self.camera_cfg["display_mirror"])
        self.calibration = read(self.cal_path, {"intrinsics": None, "planes": []})
        self.carriers = {row["id"]: Carrier(**row) for row in read(self.carriers_path, [])}
        self.validate_carriers(self.carriers)
        self.codes = PlateCodes(self.directory)
        self.camera = self.link = None
        self.spindle_refs = {}
        self.live_views = set()     # live images of open camera windows
        self.shown_frame = None     # last undistorted frame, for cross detection in those windows
        self.plate_pose_state = None  # plate -> machine transform of the current connection
        self.camera_height = None     # image scale measured by the last plate run, with the machine Z of that moment
        self.programs = {}            # program file -> its milling moves, for the drawings
        self.photos = {}              # plate -> its photo as loaded
        self.worker_text = ""         # progress of a long job, set by the worker, shown by refresh
        self.panels = Panels(self)
        self.mode = "ABS"
        self.sensor_state = None      # last tool sensor contact of the current connection
        self.sensor_tested = None     # connection whose probe pin passed the test
        # Demo mode with synthetic camera and simulated GRBL exists only for tests (--demo, --smoke).
        self.simulation = demo or smoke
        self.smoke = smoke
        self.devices = []
        self.last_xyz = None
        self.guided_state = None
        self.job = None
        self.job_poll = self.accepting = False
        self.jog_job, self.taps = None, []
        self.last_watch = time.monotonic()
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.position_text = tr("Verbindung ausstehend")
        self.setWindowTitle(f"MPCNC Vision Control · {__version__}")
        self.resize(1240, 830)
        app = QApplication.instance()
        if app is not None:
            apply_light_theme(app)
        else:
            self.setStyleSheet(CSS)
        central = QWidget()
        root = QVBoxLayout(central)
        self.setCentralWidget(central)
        header = QHBoxLayout()
        root.addLayout(header)
        title = QLabel("MPCNC Vision Control")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch(1)
        self.source = QComboBox()
        self.source.setMinimumWidth(280)
        self.source.setToolTip(tr("Kamera für Livebild und Messung"))
        self.source.activated.connect(lambda _: self.guard(self.camera_selected))
        marks.load(None if self.simulation else self.directory)
        if self.simulation:
            demo_label = QLabel(tr("DEMO · Kamera und Maschine simuliert"))
            demo_label.setStyleSheet("color: #8e3439; font-weight: bold;")
            header.addWidget(demo_label)
            self.source.setVisible(False)
        else:
            header.addWidget(QLabel(tr("Kamera")))
        header.addWidget(self.source)
        self.rescan = button(tr("Kameras suchen"), lambda: self.guard(self.scan_cameras))
        self.rescan.setVisible(not self.simulation)
        header.addWidget(self.rescan)
        stop = button(tr("STOPP"), self.abort)
        stop.setObjectName("abort")
        stop.setToolTip(tr("Hält die Maschine an und sperrt die Verbindung, danach neu verbinden und nullen. Nur den "
                           "Vorgang beenden: „Anhalten“ im Steuerkreuz. Ersetzt nicht den Not-Aus."))
        header.addWidget(stop)
        body = QHBoxLayout()
        root.addLayout(body, 1)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFixedWidth(170)
        body.addWidget(self.nav)
        self.tabs = QStackedWidget()
        body.addWidget(self.tabs, 1)
        self.nav.currentRowChanged.connect(self.tabs.setCurrentIndex)
        side = QWidget()
        side.setLayout(self.machine_panel())
        side.layout().setContentsMargins(0, 0, 0, 0)
        side_scroll = scrolling(side)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side_scroll.setFixedWidth(270 + 22)  # card width plus room for the scroll bar
        body.addWidget(side_scroll)
        self.production()
        self.sender_page = SenderPage(self)
        self.add_page("Sender", self.sender_page, "sender")
        self.carrier_page = CarrierPage(self)
        self.add_page(tr("Platten"), self.carrier_page)
        self.height = HeightPanel(self)
        self.add_page(tr("Höhe messen"), self.height, "height_map")
        self.calibration_tab()
        self.settings_page = SettingsPage(self)
        self.add_page(tr("Einstellungen"), self.settings_page)
        self.diagnostic_tab()
        self.nav.setCurrentRow(0)
        self.footer = note("")
        self.footer.setObjectName("footer")
        root.addWidget(self.footer)
        self.apply_features()
        self.start_session()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(160)
        self.jog_keep = QTimer(self)    # keep-alive for held jogs (button or arrow key)
        self.jog_keep.timeout.connect(self.jog_keep_alive)
        self.arrow_keys = ArrowKeys(self)
        QApplication.instance().installEventFilter(self.arrow_keys)
        if not smoke:
            QTimer.singleShot(0, self.panels.restore)
        self.reuse_timer = QTimer(self)
        self.reuse_timer.timeout.connect(self.update_reuse)
        self.reuse_timer.start(30000)
        self.camera_lost = None        # since when the selected camera delivers no image
        self.camera_timer = QTimer(self)
        self.camera_timer.timeout.connect(self.watch_camera)
        if not self.simulation:
            self.camera_timer.start(3000)

    def gate(self, feature, widget):
        """Show ``widget`` (or a menu entry) only while the function is switched on."""
        self.gates.append((feature, widget))
        return widget

    def usable(self, feature):
        """Can the chosen controller do it, and is the function it builds on switched on?"""
        if feature == "surface":
            return self.features["sender"] and self.features["touch_plate"]
        if feature in ("start_button", "end_switches"):
            return self.features["sender"] and (self.simulation or self.link_cfg["controller"] == "grbl")
        return True

    def has(self, feature):
        return self.features[feature] and self.usable(feature)

    def apply_features(self):
        for feature, widget in self.gates:
            if isinstance(widget, QListWidgetItem):
                widget.setHidden(not self.has(feature))
            else:
                widget.setVisible(self.has(feature))
        for tool in self.menus:
            tool.setVisible(any(entry.isVisible() and not entry.isSeparator() for entry in tool.menu().actions()))
        current = self.nav.currentItem()
        if current is not None and current.isHidden():
            self.nav.setCurrentRow(0)
        number = 0
        for frame, title, label in self.steps:
            if not frame.isHidden():
                number += 1
                label.setText(f"{number}  {title}")
        if not self.has("height_map"):
            self.use_z.setChecked(False)
        if not self.has("touch_plate"):
            self.sensor_state = None
        self.settings_page.features_changed()
        self.carrier_page.features_changed()
        self.sender_page.features_changed()
        self.update_z_state()

    def add_page(self, label, widget, feature=None):
        """Every page sits in a scroll area: in a small window it scrolls (also with the mouse wheel)
        instead of squeezing fields on top of each other."""
        self.tabs.addWidget(scrolling(widget))
        item = QListWidgetItem(label, self.nav)
        if feature:
            self.gate(feature, item)
        return widget

    def layout_tab(self, label):
        widget = QWidget()
        self.add_page(label, widget)
        return QVBoxLayout(widget)

    def action(self, label, action):
        return button(label, lambda: self.guard(action))

    def machine_panel(self):
        """Right side: everything needed to connect, release and move the machine. Visible on every page."""
        side = QVBoxLayout()
        frame, box = card(tr("Maschine"))
        frame.setFixedWidth(270)
        self.panels.add("machine", tr("Maschine"), frame, frame.title, frame.head)
        side.addWidget(frame)
        self.machine_state = QLabel(tr("Getrennt"))
        self.machine_state.setObjectName("state")
        box.addWidget(self.machine_state)
        self.side_position = QLabel("X –\nY –\nZ –")
        self.side_position.setObjectName("xyz")
        box.addWidget(self.side_position)
        self.connect_button = big_button(self, tr("Verbinden"), self.toggle_connection)
        self.motion_button = big_button(self, tr("Fahren freigeben"), self.toggle_motion, primary=True)
        box.addWidget(self.connect_button)
        box.addWidget(self.motion_button)
        self.side_jog = JogPanel(self)
        box.addWidget(self.side_jog)
        self.side_more = more_menu(self, tr("Mehr …"), [
            (tr("Position neu lesen"), self.read_position),
            (tr("Z auf sichere Höhe"), lambda: self.move("Z")),
            (tr("Maschinen-X anfahren …"), lambda: self.move("X")),
            (tr("Maschinen-Y anfahren …"), lambda: self.move("Y")),
        ])
        box.addWidget(self.side_more)
        side.addStretch()
        return side

    def program_running(self):
        return hasattr(self, "sender_page") and self.sender_page.sender.running

    def machine_coordinates(self):
        """Leave the work display after "Programm ausrichten", so the next plate can be measured without
        reconnecting (which may restart the controller and lose the zero). Nothing is sent to change."""
        if self.mode == "REL" and self.link is not None and not self.link.abort.is_set():
            self.on_position(self.link.leave_relative())
            self.mode = "ABS"
            self.abs_position = self.work_position = self.baseline = None

    def toggle_connection(self):
        if self.link is not None and self.link.checked and not self.link.abort.is_set():
            self.disconnect_link()
        else:
            self.connect_link()

    def toggle_motion(self):
        if self.link is not None and self.link.armed and not self.link.abort.is_set():
            self.lock_motion()
        else:
            self.release_motion()

    def production(self):
        page = QWidget()
        self.add_page(tr("Fräsen"), page)
        row = QHBoxLayout(page)
        steps = QVBoxLayout()
        row.addLayout(steps, 2)
        # Hidden state holders: set by "Fahren freigeben" on the right and by the menu.
        self.confirm_optics = QCheckBox()
        self.confirm_optics.toggled.connect(lambda checked: None if checked else self.reset_measurement())
        self.auto_id = QCheckBox()
        self.auto_id.setChecked(True)
        self.auto_id.toggled.connect(self.reset_measurement)

        self.steps = []

        def step(title, tip, feature=None):
            frame, box = card(title, tip)
            steps.addWidget(frame)
            self.steps.append((frame, title, frame.title))
            if feature:
                self.gate(feature, frame)
            return box

        box = step(tr("Platte"), tr("Welche Platte liegt auf der Maschine? Mit QR-Etikett wird sie beim Nullen erkannt."))
        self.tray = narrow_combo()
        self.nest = narrow_combo()
        self.tray.currentIndexChanged.connect(self.carrier_changed)
        self.nest.currentIndexChanged.connect(self.reset_measurement)
        box.addWidget(self.tray)
        self.nest_row = QWidget()
        nest_line = QHBoxLayout(self.nest_row)
        nest_line.setContentsMargins(0, 0, 0, 0)
        nest_line.addWidget(QLabel(tr("Aufnahme")))
        nest_line.addWidget(self.nest, 1)
        box.addWidget(self.nest_row)

        box = step(tr("Platte nullen"), tr("Kamera ungefähr über Kreuz A fahren. Den Rest misst die App selbst."))
        line = QHBoxLayout()
        box.addLayout(line)
        line.addWidget(big_button(self, tr("Platte nullen"), lambda: self.open_plate_window("null"), primary=True), 1)
        auto = QAction(tr("Platte am QR-Code erkennen"), self)
        auto.setCheckable(True)
        auto.setChecked(True)
        auto.toggled.connect(self.auto_id.setChecked)
        menu = more_menu(self, "…", [
            (tr("Mit QR-Etikett einmessen"), lambda: self.collect(False), "labels"),
            (tr("Nullung verwerfen"), self.reset_measurement),
        ])
        menu.menu().addAction(self.gate("labels", auto))
        line.addWidget(menu)

        box = step(tr("Z antasten"), tr("Tastplatte auf das Werkstück legen, Klemme an den Fräser, Fräser darüber "
                                    "fahren. Nach jedem Werkzeugwechsel wiederholen."), "touch_plate")
        self.z_label = QLabel("–")
        self.z_label.setObjectName("hint")
        self.z_label.setWordWrap(True)
        box.addWidget(self.z_label)
        line = QHBoxLayout()
        box.addLayout(line)
        line.addWidget(big_button(self, tr("Z antasten"), lambda: self.probe_sensor(), primary=True), 1)
        line.addWidget(more_menu(self, "…", [
            (tr("Tastplatte testen"), lambda: self.test_sensor(False)),
            (tr("Dicke der Tastplatte …"), self.set_probe_thickness),
            (tr("Antastung verwerfen"), self.clear_sensor),
        ]))

        box = step(tr("Programm ausrichten"), tr("Schreibt das Programm passend zur Lage der Platte und setzt den "
                                             "Nullpunkt. Die Originaldatei bleibt unverändert."))
        self.program_label = QLabel("–")
        self.program_label.setObjectName("hint")
        self.program_label.setWordWrap(True)
        box.addWidget(self.program_label)
        self.use_z = QCheckBox(tr("Z0 aus „Höhe messen“"))
        self.use_z.setToolTip(tr("Statt der Tastplatte die Werte der Seite „Höhe messen“ verwenden"))
        box.addWidget(self.gate("height_map", self.use_z))
        line = QHBoxLayout()
        box.addLayout(line)
        line.addWidget(big_button(self, tr("Ausrichten"), self.align_all, primary=True), 1)
        zero = big_button(self, tr("Zum Nullpunkt"), self.go_to_zero)
        zero.setToolTip(tr("Fährt die Spindel in X/Y über den Nullpunkt, Z bleibt."))
        line.addWidget(zero)
        line.addWidget(more_menu(self, "…", [
            (tr("Weiteres Programm, gleiche Nullung …"), self.realign),
            (tr("Gemerkte Nullung vergessen"), self.forget_reuse),
            None,
            (tr("Einzelschritt: Programm laden und prüfen"), self.load_program, "expert"),
            (tr("Einzelschritt: Werkstückkoordinaten"), self.prepare_work, "expert"),
            (tr("Einzelschritt: Korrektur anwenden"), self.apply, "expert"),
        ]))

        self.reuse = None   # last successful alignment, for further programs without nulling again
        self.reuse_row = QWidget()
        reuse_line = QHBoxLayout(self.reuse_row)
        reuse_line.setContentsMargins(0, 0, 0, 0)
        self.reuse_label = note("")
        self.reuse_label.setObjectName("hint")
        reuse_line.addWidget(self.reuse_label, 1)
        reuse_line.addWidget(big_button(self, tr("Weiteres Programm …"), self.realign))
        self.reuse_row.setVisible(False)
        box.addWidget(self.reuse_row)

        self.summary = note("")
        self.summary.setObjectName("result")
        steps.addWidget(self.summary)
        steps.addStretch()
        frame, right = card(tr("Livebild"))
        row.addWidget(frame, 3)
        self.show_program = QCheckBox(tr("Programm einblenden"))
        self.show_program.setToolTip(tr("Zeichnet das Fräsprogramm dorthin, wo es fräsen wird. Nach „Platte "
                                        "nullen“ oder wenn X und Y genullt sind."))
        self.show_program.setChecked(self.camera_cfg["overlay"])
        self.show_program.toggled.connect(self.overlay_changed)
        frame.head.addWidget(self.show_program)
        self.panels.add("live", tr("Livebild"), frame, frame.title, frame.head)
        self.live = LiveImage()
        self.live.clicked.connect(lambda x, y: self.status(tr("Bildkoordinate u={:.2f} px, v={:.2f} px").format(
                                                              x, y)))
        right.addWidget(self.live, 1)
        self.camera_info = note("")
        self.camera_info.setObjectName("hint")
        right.addWidget(self.camera_info)

    def calibration_tab(self):
        page = QWidget()
        self.add_page(tr("Kalibrieren"), page)
        layout = QVBoxLayout(page)
        intro = QLabel(tr("Einmalig. Wiederholen, wenn Kamera, Halter, Fokus oder Auflösung geändert wurden."))
        intro.setObjectName("hint")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        frame, box = card(tr("Kamera zur Spindel"), tr("Misst, wo die Kamera neben der Spindel sitzt. Dauert etwa zwei "
                                                   "Minuten. Du brauchst nur ein Kreuz auf dem Tisch."))
        layout.addWidget(frame)
        line = QHBoxLayout()
        box.addLayout(line)
        self.cross_state = QLabel("")
        self.cross_state.setObjectName("state")
        line.addWidget(self.cross_state, 1)
        line.addWidget(big_button(self, tr("Starten"), self.open_spindle_window, primary=True))
        self.cal_steps = []
        frame, box = card(tr("Linse (optional)"), tr("Gleicht die Verzerrung der Linse mit einem gedruckten "
                                                 "Schachbrett aus. Danach „Kamera zur Spindel“ wiederholen."))
        layout.addWidget(frame)
        line = QHBoxLayout()
        box.addLayout(line)
        state = QLabel("")
        state.setObjectName("state")
        line.addWidget(state, 1)
        line.addWidget(big_button(self, tr("Starten"), self.guided_intrinsics))
        self.cal_steps.append(state)
        frame, box = card(tr("Markierung"), tr("Woran die Kamera Platten erkennt: gedruckte Kreuze oder eine eigene "
                                               "Markierung, die du ihr einmal zeigst."))
        layout.addWidget(frame)
        line = QHBoxLayout()
        box.addLayout(line)
        self.mark_state = QLabel("")
        self.mark_state.setObjectName("state")
        line.addWidget(self.mark_state, 1)
        line.addWidget(big_button(self, tr("Anlernen"), self.open_mark_window))
        line = QHBoxLayout()
        layout.addLayout(line)
        line.addWidget(big_button(self, tr("Kreuze drucken (PDF)"), self.cross_sheet))
        line.addWidget(big_button(self, tr("Schachbrett drucken (PDF)"), self.chessboard_pdf))
        line.addStretch()
        line.addWidget(more_menu(self, tr("Experte …"), [
            (tr("Kamera zur Spindel mit Einrichtmarker"), self.guided_plane, "expert"),
            (tr("Kamera mit gelerntem Kreuz A einer Platte"), self.calibrate_cross, "expert"),
            (tr("Einrichtmarker drucken (PDF)"), self.print_pack, "expert"),
            (tr("Linse aus Bilddateien berechnen"), self.calibrate_intrinsics, "expert"),
            (tr("Messebene aus CSV-Dateien"), self.calibrate_plane, "expert"),
            (tr("Markerpixel messen"), self.calibration_pixels, "expert"),
            (tr("Entzerrtes Bild speichern"), lambda: self.snapshot(True), "expert"),
        ]))
        self.cal_details = QCheckBox(tr("Messwerte anzeigen"))
        layout.addWidget(self.cal_details)
        self.cal_summary = note("")
        self.cal_summary.setObjectName("hint")
        self.cal_summary.setVisible(False)
        self.cal_details.toggled.connect(self.cal_summary.setVisible)
        layout.addWidget(self.cal_summary)
        layout.addStretch()
        self.update_calibration_view()

    def update_calibration_view(self):
        data = self.calibration
        self.cal_summary.setText(calibration_summary(data))
        self.mark_state.setText(tr("eigene Markierung") if marks.current else tr("gedruckte Kreuze"))
        lens = data.get("intrinsics")
        guided = [p for p in data.get("planes", []) if p.get("method") == "geführt"]
        if guided:
            plane = guided[-1]
            self.cross_state.setText(tr("✓ erledigt · Kontrolle {:.3f} mm").format(plane.get('control_mm', 0)))
        else:
            self.cross_state.setText(tr("noch offen"))
        if lens and lens.get("method") == "kreuz":
            self.cal_steps[0].setText(tr("nicht gemacht"))
        else:
            self.cal_steps[0].setText(tr("✓ erledigt · {:.2f} px").format(lens['rms_px']) if lens else tr("nicht gemacht"))

    def diagnostic_tab(self):
        page = QWidget()
        self.add_page(tr("Diagnose"), page)
        layout = QVBoxLayout(page)
        self.connection = note("")
        self.connection.setObjectName("result")
        layout.addWidget(self.connection)
        line = QHBoxLayout()
        layout.addLayout(line)
        actions = [
            (tr("Kamera"), [(tr("Kamerawerte anzeigen"), self.camera_diagnostics),
                        (tr("Rohbild speichern"), lambda: self.snapshot(False))]),
        ]
        if self.simulation:
            actions.append(("Simulator", [(tr("Fehler auslösen"), self.inject_failure)]))
        for title, items in actions:
            line.addWidget(more_menu(self, f"{title} …", items))
        line.addStretch()
        line.addWidget(big_button(self, tr("Ordner öffnen"), self.open_folder))
        line.addWidget(big_button(self, tr("Protokoll laden"), self.show_log))
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        layout.addWidget(self.log_view, 1)

    def status(self, text):
        self.footer.setText(text)
        LOG.info("%s", text)

    def saved(self, text=None):
        """Something was stored: say so briefly in the window in use, nobody has to click it away."""
        text = text or tr("Änderung übernommen")
        self.status(text)
        active = QApplication.activeWindow()
        Toast(active if isinstance(active, (QMainWindow, QDialog)) else self, text)

    def guard(self, callback):
        if self.job is not None and self.job_poll:       # only the position is being read: a moment later
            QTimer.singleShot(20, self, lambda: self.guard(callback))
            return
        if self.job is not None:
            self.status(tr("Bitte warten, die Maschine ist noch beschäftigt."))
            return
        try:
            callback()
        except Cancelled as error:
            self.status(str(error))
        except Exception as error:
            LOG.exception("Bedienaktion fehlgeschlagen")
            self.status(str(error))
            if not self.smoke:
                QMessageBox.warning(self, "MPCNC Vision Control", str(error))

    # -- "Anhalten": end the current operation, keep the session ------------------------------------
    def routine_running(self):
        return not self.program_running() and (self.jog_keep.isActive() or self.job is not None and not self.job_poll)

    def halt(self):
        """The machine stops at once, whatever it does. Connection, position and zero stay."""
        if self.program_running():
            self.sender_page.pause()
            self.status(tr("Programm angehalten. Auf der Seite „Sender“ weiter oder abbrechen."))
            return
        self.arrow_keys.release()
        self.taps.clear()
        if self.jog_keep.isActive():
            self.jog_hold_stop()
        elif self.job is not None and self.link is not None:
            self.link.halt()                 # every routine asks for it, see Controller.check_cancel
            if not self.job_poll:
                self.status(tr("Wird angehalten …"))

    def halted(self):
        return self.link is not None and self.link.cancel.is_set() and not self.link.abort.is_set()

    def reason(self, error):
        """What ended an operation: waiting for the camera reports "Anhalten" as a camera error."""
        return Cancelled() if self.halted() else error

    def read_after_halt(self):
        """Show where the machine stands now."""
        link = self.link
        if self.job is None and link is not None and link.checked and not link.abort.is_set():
            self.submit(link.position, self.on_position, visible=False, poll=True)

    def submit(self, operation, accepted, *, visible=True, poll=False):
        if not poll and self.accepting and self.halted():       # pressed at the very end of the step before: no next step
            raise Cancelled()
        if self.link is not None:
            self.link.ready_again()
        if visible and self.program_running():     # would grey out the pause button
            raise ValueError(tr("Ein Programm läuft. Erst abbrechen oder das Ende abwarten."))
        if visible:
            self.source.setEnabled(False)
            self.rescan.setEnabled(False)
            self.tabs.setEnabled(False)
            self.nav.setEnabled(False)
        self.last_watch = time.monotonic()
        job = Job(operation)
        self.job = job
        self.job_poll = poll
        self.job_accepted = accepted
        self.job_visible = visible
        job.signals.finished.connect(self.job_complete, Qt.ConnectionType.QueuedConnection)
        job.signals.failed.connect(self.job_failed, Qt.ConnectionType.QueuedConnection)
        self.pool.start(job)

    def finish_job(self):
        self.job = None
        self.worker_text = ""
        self.source.setEnabled(True)
        self.rescan.setEnabled(True)
        self.tabs.setEnabled(True)
        self.nav.setEnabled(True)

    @Slot(object)
    def job_complete(self, value):
        self.finish_job()
        if self.link is not None and self.link.abort.is_set():
            self.reset_measurement()
            self.status(tr("Sitzung gesperrt. Neu verbinden."))
            return
        self.accepting = True
        try:
            self.guard(lambda: self.job_accepted(value))
        finally:
            self.accepting = False

    @Slot(str)
    def job_failed(self, message):
        self.finish_job()
        self.taps.clear()
        if self.halted():
            message = str(Cancelled())
            self.status(message)
            self.read_after_halt()
            Toast(self, message)
            return
        if self.link is not None and self.link.abort.is_set():
            self.reset_measurement()
        self.status(message)
        if self.job_visible and not self.smoke:
            QMessageBox.warning(self, tr("Aktion abgebrochen"), message)

    def ask(self, title, prompt):
        return QMessageBox.question(self, title, prompt, defaultButton=QMessageBox.StandardButton.No
                                    ) == QMessageBox.StandardButton.Yes

    def start_session(self):
        self.confirm_optics.setChecked(False)
        self.drop_link()
        self.refresh_carriers()
        if self.simulation:
            self.restart_camera()
            self.connect_link()
            return
        self.scan_cameras(restart=False)
        QTimer.singleShot(0, self.first_steps)
        self.restart_camera()
        self.status(tr("Bereit. Rechts „Verbinden“ drücken."))

    def first_steps(self):
        """First start: controller and functions, then the camera."""
        if self.first_start:
            self.first_start = False
            self.open_setup(first=True)
        if not self.camera_cfg["device_name"] and any(
                name not in self.camera_cfg["hidden"] for _, name in self.devices):
            self.guard(self.choose_camera)

    def open_setup(self, first=False):
        SetupDialog(self, first).exec()

    def scan_cameras(self, restart=True):
        """Fill the camera list with the names Windows reports, in OpenCV index order."""
        self.devices = list_cameras(self.camera_cfg["backend"])
        self.source.blockSignals(True)
        self.source.clear()
        hidden = set(self.camera_cfg["hidden"])
        for index, name in self.devices:
            if name not in hidden or name == self.camera_cfg["device_name"]:
                self.source.addItem(name, index)
        try:
            current = resolve_index(self.camera_cfg, self.devices)
        except RuntimeError:
            self.source.addItem(tr("{} · nicht angeschlossen").format(self.camera_cfg['device_name']), None)
            current = None
        if not self.camera_cfg["device_name"]:
            self.source.insertItem(0, tr("Bitte Kamera wählen …"), None)
            self.source.setCurrentIndex(0)
        elif current is None:
            self.source.setCurrentIndex(self.source.count() - 1)
        else:
            self.source.setCurrentIndex(max(0, self.source.findData(current)))
        self.source.blockSignals(False)
        if hasattr(self, "settings_page"):
            self.settings_page.show_cameras()
        if restart:
            self.restart_camera()
            self.status(tr("{} Kamera(s) gefunden.").format(len(self.devices)))

    def watch_camera(self):
        """Every 3 s: if the chosen camera gives no picture, look whether it is plugged in (again) and
        start it. No app restart needed after plugging the camera in while the app runs."""
        if self.simulation or self.job is not None or QApplication.activeModalWidget() is not None:
            return
        camera = self.camera
        if camera is None:
            return
        working = camera.error is None and camera.thread.is_alive() and camera.latest() is not None
        if working:
            self.camera_lost = None
            return
        now = time.monotonic()
        if self.camera_lost is None:
            self.camera_lost = now
            if camera.error is None:
                return  # give a starting camera a moment
        if camera.error is None and now - self.camera_lost < 6:
            return
        try:
            devices = list_cameras(self.camera_cfg["backend"])
        except Exception:
            LOG.exception("Kameraliste nicht lesbar")
            return
        names = [name for _, name in devices]
        if names != [name for _, name in self.devices]:
            LOG.info("Kameraliste geändert: %s", ", ".join(names) or "keine")
        wanted = self.camera_cfg["device_name"]
        if not wanted:
            if names != [name for _, name in self.devices]:
                self.scan_cameras(restart=False)
            return
        changed = names != [name for _, name in self.devices]
        if wanted in names and (changed or now - getattr(self, "camera_retry", 0) > 15):
            self.camera_retry = now
            self.devices = devices
            self.scan_cameras(restart=True)
            self.status(tr("Kamera „{}“ erkannt und gestartet.").format(wanted))
        elif changed:
            self.scan_cameras(restart=False)

    def choose_camera(self):
        if not self.devices:
            raise ValueError(tr("Keine Kamera gefunden. Kamera anschließen und „Kameras suchen“ drücken."))
        offered = [(index, name) for index, name in self.devices if name not in self.camera_cfg["hidden"]]
        if not offered:
            raise ValueError(tr("Alle gefundenen Kameras sind unter Einstellungen ausgeblendet."))
        labels = [name for _, name in offered]
        selected, ok = QInputDialog.getItem(self, tr("Kamera wählen"),
                                            tr("Welche Kamera sitzt an der Maschine?"),
                                            labels, len(labels) - 1, False)
        if ok:
            self.use_camera(offered[labels.index(selected)][0])

    def camera_selected(self):
        index = self.source.currentData()
        if index is None:
            self.scan_cameras()
            return
        self.use_camera(index)

    def use_camera(self, index):
        name = dict(self.devices)[index]
        full = self.camera_cfg | {"device_name": name, "index": index,
                                  "device_position": position_among(self.devices, index)}
        validate_camera(full)
        changed = full["device_name"] != self.camera_cfg["device_name"]
        self.camera_cfg = full
        self.save_config()
        self.scan_cameras()
        if changed and (self.calibration.get("intrinsics") or self.calibration.get("planes")):
            QMessageBox.information(self, tr("Kamera gewechselt"),
                                    tr("Die Kalibrierung gehört zur anderen Kamera. Bitte neu kalibrieren."))
        self.saved(tr("Kamera „{}“ gewählt und gespeichert.").format(name))

    def restart_camera(self):
        if self.camera:
            old_camera = self.camera
            old_camera.close()
            if old_camera.thread.is_alive():
                old_camera.thread.join(.35)
            if old_camera.thread.is_alive():
                # After unplugging, the driver can block the old reader forever. Leave it behind (daemon
                # thread, stops by itself) instead of refusing the new camera until the app restarts.
                LOG.warning("Alte Kamera hängt im Treiber, wird zurückgelassen")
        self.camera_lost = None
        self.reset_measurement()
        if self.simulation:
            self.camera = Camera(dict(self.camera_cfg), True)
        elif not self.camera_cfg["device_name"]:
            self.camera = Camera(dict(self.camera_cfg), False,
                                 error=tr("Keine Kamera gewählt. Oben rechts auswählen."))
        else:
            try:
                index = resolve_index(self.camera_cfg, self.devices)
                self.camera = Camera(dict(self.camera_cfg), False, index=index,
                                     label=self.camera_cfg["device_name"])
            except RuntimeError as error:
                self.camera = Camera(dict(self.camera_cfg), False, error=str(error))
        if self.simulation and self.link:
            emulator = self.link.transport
            self.camera.sim_position = lambda: (emulator.machine["X"], emulator.machine["Y"])
        self.camera.start()
        self.live.clear()

    def drop_link(self):
        if self.link:
            self.link.close()
            self.link = None
        self.mode = "ABS" if self.simulation else "unbestätigt"
        self.plate_pose_state = None
        self.sensor_state = self.sensor_tested = None
        self.reset_measurement()
        self.position_text = tr("Getrennt")

    def link_required(self, armed=False):
        if self.link is None or not self.link.checked or self.link.abort.is_set():
            raise ValueError(tr("Erst „Verbinden“ drücken"))
        if self.program_running():
            raise ValueError(tr("Ein Programm läuft. Erst abbrechen oder das Ende abwarten."))
        if armed and not self.link.armed:
            raise ValueError(tr("Erst „Fahren freigeben“ drücken"))
        return self.link

    def connect_link(self):
        self.sender_page.idle()
        self.drop_link()
        self.confirm_optics.setChecked(False)
        if not self.simulation:
            self.connect_machine()
            return
        transport = GrblSimulator()
        transport.sensor_z = DEMO_SENSOR_Z
        self.camera.sim_position = lambda: (transport.machine["X"], transport.machine["Y"])
        self.link = Grbl(transport, transport.title, timeout=self.link_cfg["timeout"],
                         move_timeout=self.link_cfg["move_timeout"], output_dir=self.directory / "programme",
                         beside_source=False)  # demo: keep the app's own folder clean
        self.submit(self.link.connect, lambda position: self.on_position(position, tr("Verbunden")))

    def link_options(self):
        cfg = self.link_cfg
        return {"timeout": cfg["timeout"], "move_timeout": cfg["move_timeout"],
                "output_dir": self.directory / "programme", "beside_source": cfg["beside_source"]}

    def connect_machine(self):
        cfg, options = self.link_cfg, self.link_options()
        port = cfg["port"]
        if not port:
            found = [device for device, _ in list_ports()]
            if len(found) != 1:
                raise ValueError((tr("Keine Steuerung am USB gefunden. ") if not found else
                                  tr("Mehrere Anschlüsse gefunden: {}. ").format(', '.join(found)))
                                 + tr("Anschluss unter „Einstellungen“ wählen."))
            port = found[0]

        def open_and_read():
            try:
                transport = open_transport(port, cfg["baud"])
            except Exception as error:
                raise LinkError(tr("{} lässt sich nicht öffnen. Ist noch ein anderes Programm mit der Steuerung "
                                   "verbunden?\n\n{}").format(port, error)) from error
            if cfg["controller"] == "marlin":
                client = Marlin(transport, tr("Marlin an {}").format(port), rapid_xy=cfg["rapid_xy"], rapid_z=cfg["rapid_z"],
                                **options)
            else:
                client = Grbl(transport, tr("GRBL an {}").format(port), **options)
            client.switch_side = {"X": cfg["switch_side_x"], "Y": cfg["switch_side_y"]}
            client.switch_tolerance = cfg["switch_tolerance"]
            try:
                return client, client.connect()
            except Exception:
                client.close()
                raise

        def connected(result):
            client, position = result
            self.link = client
            text = tr("Verbunden mit {} {} an {}.").format(client.firmware, client.version, port)
            if client.reset_seen:
                text += tr(" Steuerung wurde neu gestartet, bitte neu nullen.")
            if client.note:
                text += f" {client.note}"
            self.on_position(position, text)

        self.submit(open_and_read, connected)

    def disconnect_link(self):
        self.sender_page.idle()
        self.drop_link()
        self.status(tr("Getrennt. Nach dem nächsten Verbinden neu nullen."))

    def jog_client(self):
        client = self.link_required(armed=True)
        limits = None
        if self.tray.currentData() is not None and self.carrier().limits:
            limits = Limits(**self.carrier().limits)
        return client, limits

    TAPS = 5             # steps that may wait while one runs

    def jog_tap(self, delta, feed):
        """One step. Taps while the step before still runs are added up, none gets lost."""
        if self.job is not None and self.job is self.jog_job:
            if len(self.taps) < self.TAPS:
                self.taps.append((delta, feed))
            return
        if self.job is not None and self.job_poll:
            QTimer.singleShot(20, self, lambda: self.jog_tap(delta, feed))
            return
        self.guard(lambda: self.jog_step(delta, feed))

    def next_taps(self):
        if not self.taps:
            return
        taps, self.taps = self.taps, []
        total = {}
        for delta, _ in taps:
            for axis, value in delta.items():
                total[axis] = total.get(axis, 0.0) + value
        total = {axis: value for axis, value in total.items() if abs(value) > 1e-9}
        length = math.sqrt(sum(value * value for value in total.values()))
        if length:
            self.jog_step({axis: value * min(1.0, 100 / length) for axis, value in total.items()}, taps[-1][1])

    def jog_step(self, delta, feed):
        client, limits = self.jog_client()
        feed = min(feed, limits.max_feed) if limits else feed
        text = " ".join(f"{axis} {value:+g}" for axis, value in delta.items())

        def done(position):
            self.on_position(position, tr("{} mm gefahren").format(text))
            self.next_taps()

        self.submit(lambda: client.jog_step(delta, feed, limits, quick=True), done, visible=False)
        self.jog_job = self.job

    def jog_hold_start(self, direction, feed):
        """Start continuous travel. True when the machine was told to move, None = busy for a moment, ask again."""
        if self.job is not None and (self.job is self.jog_job or self.job_poll):
            self.taps.clear()
            return None
        try:
            if self.job is not None:
                raise ValueError(tr("Bitte warten, die Maschine ist noch beschäftigt"))
            if self.accepting and self.halted():
                raise Cancelled()
            client, limits = self.jog_client()
            client.ready_again()
            client.jog_start(direction, min(feed, limits.max_feed) if limits else feed, limits)
            self.jog_keep.start(int(client.JOG_TICK * 1000))
            self.status(tr("Fährt … loslassen zum Anhalten"))
            return True
        except Exception as error:
            self.status(str(error))
            return False

    def jog_keep_alive(self):
        client = self.link
        try:
            if client is None or not client.jog_continue():
                self.jog_keep.stop()
        except Exception as error:
            self.jog_keep.stop()
            LOG.exception("Dauerfahrt abgebrochen")
            self.status(str(error))

    def jog_hold_stop(self, then=None):
        """Stop a held jog. ``then`` runs after the machine stands and was read back (direction change)."""
        self.jog_keep.stop()
        client = self.link
        if client is None:
            return
        try:
            client.cancel_jog_now()  # cancel at once, read back in the background
        except Exception:
            LOG.exception("Jog-Abbruch konnte nicht gesendet werden")
            client.stop()
            return
        if self.job is not None:
            QTimer.singleShot(60, lambda: self.jog_hold_stop(then))
            return

        def stopped(position):
            self.on_position(position, tr("Angehalten"))
            if then is not None:
                then()
            self.next_taps()

        self.submit(client.jog_stop, stopped, visible=False)
        self.jog_job = self.job

    def read_position(self):
        client = self.link_required()
        self.submit(client.stable_position, lambda position: self.on_position(position, tr("XYZ gelesen")))

    def on_position(self, position, label=None):
        self.last_xyz = tuple(position)
        self.position_text = " / ".join(f"{value:.3f}" for value in position)
        if label:
            self.status(label)

    def confirm_absolute(self):
        self.machine_coordinates()
        if self.mode == "REL":
            raise ValueError(tr("Bitte neu verbinden"))
        if not self.simulation and not self.confirm_optics.isChecked():
            raise ValueError(tr("Erst „Fahren freigeben“ drücken"))
        self.mode = "ABS"

    def release_motion(self):
        """One confirmation for everything that moves the machine."""
        client = self.link_required()
        self.machine_coordinates()
        if not self.simulation and not self.link_cfg["allow_real_writes"]:
            raise ValueError(tr("Unter „Einstellungen“ ist das Bewegen der Maschine ausgeschaltet"))
        if not self.simulation and not self.ask(
                tr("Fahren freigeben"), tr("Spindel aus, Not-Aus erreichbar, Arbeitsraum frei?")):
            return
        self.confirm_optics.setChecked(True)
        self.mode = "ABS"
        self.submit(client.arm, lambda _: self.status(tr("Fahren freigegeben.")))

    def lock_motion(self):
        self.sender_page.idle()
        if self.link:
            self.link.armed = False
        self.status(tr("Fahren gesperrt. Lesen bleibt möglich."))

    def abort(self):
        if self.program_running() and not self.sender_page.sender.stopping and self.link.gentle_stop:
            # A running program: controlled stop, position and zero stay valid. Pressed again before that is
            # confirmed, or on a firmware that would first finish its planned moves: hard stop as below.
            self.sender_page.stop()
            self.status(tr("STOPP: Programm wird abgebrochen. Im Zweifel Not-Aus."))
            return
        if self.link:
            self.link.stop()
        self.reset_measurement()
        self.forget_reuse(quiet=True)
        self.status(tr("STOPP: angehalten und gesperrt. Zum Weiterarbeiten neu verbinden und neu nullen."))

    def carrier(self):
        key = self.tray.currentData()
        if key is None:
            raise ValueError(tr("Platte wählen oder unter „Platten“ anlegen"))
        return DEMO if self.simulation else self.carriers[key]

    def refresh_carriers(self, select=None):
        former = select or self.tray.currentData()
        self.tray.blockSignals(True)
        self.tray.clear()
        source = [DEMO] if self.simulation else list(self.carriers.values())
        ordered = sorted(source, key=lambda row: row.name)
        for carrier in ordered:
            self.tray.addItem(f"{carrier.name} [{carrier.id}]", carrier.id)
        self.tray.setPlaceholderText("" if ordered else tr("Neue Platte unter „Platten“ anlegen"))
        if ordered:
            self.tray.setCurrentIndex(max(0, self.tray.findData(former)))
        self.tray.blockSignals(False)
        self.carrier_page.refresh(ordered, self.tray.currentData())
        self.carrier_changed()

    def carrier_changed(self, *_):
        self.nest.blockSignals(True)
        self.nest.clear()
        self.nest.addItem(tr("Hauptaufnahme"), None)
        if self.tray.currentData() is not None:
            carrier = self.carrier()
            for name in carrier.nests:
                self.nest.addItem(name, name)
            self.program_label.setText(tr("Programm: {}").format(Path(carrier.program).name) if carrier.program
                                       else tr("Noch kein Programm. Unter „Platten“ eine Datei wählen."))
        else:
            carrier = None
            self.program_label.setText("–")
        self.nest_row.setVisible(self.nest.count() > 1)
        self.nest.blockSignals(False)
        self.carrier_page.select(carrier)
        self.reset_measurement()
        self.update_reuse()

    def reset_measurement(self, *_):
        self.measurement = None
        self.samples = {}
        self.sample_time = 0
        self.baseline = None
        self.abs_position = None
        self.height.invalidate()
        self.use_z.setChecked(False)
        self.update_summary()

    def update_summary(self):
        self.update_z_state()
        if not self.measurement:
            self.summary.setText(tr("Platte noch nicht genullt"))
            return
        alignment = self.measurement.alignment
        z = tr("ausstehend")
        if self.height.surface is not None:
            z = f"{self.height.surface.zero_z-self.carrier().nominal_z:+.3f} mm"
            if not self.height.surface.accepted:
                z += tr(" (gesperrt)")
        self.summary.setText(tr("{}\nΔX {:+.3f} mm · ΔY {:+.3f} mm\nΔZ {} · Winkel {:+.3f}°\nRestfehler {:.3f} mm "
                                "· Abstandsfehler {:.3f} mm").format(
                                self.carrier().name, alignment.translation[0], alignment.translation[1], z,
                                alignment.angle, alignment.residual_c, alignment.distance_error)
                             + (tr("\n{}: Streckung {:+.3f} % / {:+.3f} % · Schiefe {:+.3f}°").format(
                                   tr("Mit Kreuz D") if alignment.crosses == 4 else tr("Maschine ausgeglichen"),
                                   alignment.stretch[0] * 100, alignment.stretch[1] * 100, alignment.skew)
                                if alignment.linear is not None else ""))

    def require_measurement(self):
        if self.measurement is None or self.measurement.carrier_id != self.carrier().id:
            raise ValueError(tr("Erst „Platte nullen“"))
        if time.monotonic() - self.measurement.created > self.link_cfg["measurement_max_age"]:
            self.reset_measurement()
            raise ValueError(tr("Die Nullung ist zu alt. Platte neu nullen."))
        return self.measurement

    # -- camera nulling and teaching, relative to the current machine position -------------------
    def save_config(self):
        save_settings(self.directory, self.camera_cfg, self.link_cfg, self.features)

    def camera_plane(self):
        """Lens and camera-to-spindle calibration. No absolute Z check: the plate run checks the height
        by the image scale, because without homing the machine Z changes after every restart."""
        intrinsics = self.calibration.get("intrinsics")
        guided = [item for item in self.calibration.get("planes", []) if item.get("method") == "geführt"]
        if self.simulation:
            if self.camera is None or self.camera.plane is None:
                raise ValueError(tr("Kamerasimulation startet noch"))
            return None, self.camera.plane
        if not guided:
            raise ValueError(tr("Zuerst unter „Kalibrieren“ die „Kamera zur Spindel“ einmessen"))
        self.check_calibration_camera()
        return intrinsics, guided[-1]

    def camera_planes(self):
        """All camera-to-spindle calibrations (one per height)."""
        if self.simulation:
            return [self.camera_plane()[1]]
        return [item for item in self.calibration.get("planes", []) if item.get("method") == "geführt"]

    def usable_carriers(self):
        source = [DEMO] if self.simulation else list(self.carriers.values())
        return [c for c in source if c.calibration_tag]

    def select_carrier(self, key):
        index = self.tray.findData(key)
        if index >= 0 and index != self.tray.currentIndex():
            self.tray.setCurrentIndex(index)

    def set_plate_pose(self, carrier_id, rotation, shift):
        self.plate_pose_state = {"carrier": carrier_id, "link": self.link, "rotation": np.asarray(rotation),
                                 "shift": np.asarray(shift)}

    def plate_pose(self, carrier):
        state = self.plate_pose_state
        if state and state["carrier"] == carrier.id and state["link"] is self.link and self.link is not None:
            return state["rotation"], state["shift"]
        return None

    # -- camera pictures in place: program in the live image, photo of the plate ------------------------
    def remember_camera(self, run):
        """How large the picture is at this height, measured while the crosses were found."""
        self.camera_height = {"link": self.link, "z": run.z, "scale": run.scale(),
                              "distance": camera_distance(run.plane, run.intrinsics, image_centre(self.camera))}

    def camera_view(self, z):
        """Matrix pixel -> millimetres from the spindle for the machine height ``z``."""
        _, plane = self.camera_plane()
        state, scale = self.camera_height, 1.0
        if state is not None and state["link"] is self.link and state["z"] is not None:
            scale = state["scale"]
            if state["distance"]:
                scale += (z - state["z"]) / state["distance"]
        return view_matrix(plane, (self.camera_cfg["width"], self.camera_cfg["height"]), max(scale, 0.1))

    def machine_xyz(self):
        """Last known machine position, or None."""
        link, report = self.link, self.sender_page.sender.report
        if link is None or not link.checked or link.abort.is_set():
            return None
        if report is not None and time.monotonic() - report["time"] < 1:
            return report["machine"]
        if self.last_xyz is None:
            return None
        return tuple(v + o for v, o in zip(self.last_xyz, link.wco)) if link.relative else self.last_xyz

    def milling_moves(self, path):
        """Milling moves of a program file as (n, 2, 2) array, or None. Read once."""
        try:
            stat = Path(path).stat()
            key = (str(path), stat.st_mtime_ns, stat.st_size)
            if key not in self.programs:
                try:
                    points = SenderJob(path).path_points
                    self.programs = {key: segments([p[2:4] for p in points], [p[1] for p in points])}
                except ValueError:
                    self.programs = {key: None}
            return self.programs[key]
        except OSError:
            return None

    def plate_program(self, carrier):
        """The program of a plate in plate coordinates."""
        if carrier is None or not carrier.program or not carrier.calibration_tag:
            return None
        pieces = self.milling_moves(carrier.program)
        return None if pieces is None else pieces + np.asarray(carrier.origin, float)

    def program_on_machine(self):
        """Milling moves in machine coordinates, where the program would mill now. None if that is unknown."""
        if self.tray.currentData() is not None and self.measurement is not None:
            carrier = self.carrier()
            pose, pieces = self.plate_pose(carrier), self.plate_program(carrier)
            if pose is not None and pieces is not None:
                return pieces @ pose[0].T + pose[1]
        link, job = self.link, self.sender_page.job
        if job is None or link is None or not {"X", "Y"} <= link.zeroed:
            return None
        if self.sender_page.pieces is None:
            points = job.path_points
            self.sender_page.pieces = segments([p[2:4] for p in points], [p[1] for p in points])
        return self.sender_page.pieces + np.asarray(link.wco[:2])

    def live_shown(self):
        return self.live.isVisible() and self.show_program.isChecked()

    def overlay_changed(self, on):
        self.camera_cfg = self.camera_cfg | {"overlay": bool(on)}
        self.save_config()

    def update_overlay(self, size):
        self.live.overlay = None
        place = self.machine_xyz() if self.live_shown() else None
        if place is None:
            return
        try:
            pieces = self.program_on_machine()
            if pieces is not None and len(pieces):
                self.live.overlay = visible(pieces, shifted(self.camera_view(place[2]), place[:2]), size)
        except ValueError:
            pass                       # not calibrated yet

    @staticmethod
    def photo_name(carrier):
        return "".join(c if c.isalnum() or c in "-_" else "_" for c in carrier.id)

    def plate_photo(self, carrier):
        """(QImage, matrix plate millimetres -> pixel) or None."""
        if carrier is None:
            return None
        key = (carrier.id, str(carrier.references))
        if key not in self.photos:
            found = load_photo(self.directory / "bilder", self.photo_name(carrier), carrier.references)
            if found is not None:
                image, matrix = found
                found = (QImage(image.data, image.shape[1], image.shape[0], image.strides[0],
                                QImage.Format.Format_BGR888).copy(), matrix)
            self.photos = {key: found}
        return self.photos[key]

    def work_photo(self):
        """The plate photo for the sender page: (QImage, matrix work millimetres -> pixel) or None."""
        link = self.link
        if link is None or self.tray.currentData() is None or not {"X", "Y"} <= link.zeroed:
            return None
        carrier = self.carrier()
        pose, photo = self.plate_pose(carrier), self.plate_photo(carrier)
        if pose is None or photo is None:
            return None
        plate = np.eye(3)
        plate[:2, :2], plate[:2, 2] = pose
        return photo[0], photo[1] @ np.linalg.inv(plate) @ shifted(np.eye(3), link.wco[:2])

    def photograph_plate(self):
        """Drive the camera over the plate in rows and put the pictures together."""
        client = self.link_required(armed=True)
        self.machine_coordinates()
        carrier = self.carrier()
        pose = self.plate_pose(carrier)
        if pose is None:
            raise ValueError(tr("Erst „Platte nullen“"))
        intrinsics, _ = self.camera_plane()
        here = self.machine_xyz()
        if here is None:
            raise ValueError(tr("Position wird gelesen …"))
        size = (self.camera_cfg["width"], self.camera_cfg["height"])
        points = np.array([*carrier.references, carrier.origin], float)
        pieces = self.plate_program(carrier)
        if pieces is not None and len(pieces):
            points = np.vstack((points, pieces.reshape(-1, 2)))
        low, high = points.min(axis=0) - 15, points.max(axis=0) + 15
        corners = np.array([[x, y] for x in (low[0], high[0]) for y in (low[1], high[1])]) @ pose[0].T + pose[1]
        area = corners.min(axis=0), corners.max(axis=0)
        limits = Limits(**carrier.limits) if carrier.limits else None
        feed = min(self.link_cfg["camera_feed"], limits.max_feed) if limits else self.link_cfg["camera_feed"]
        rise = 0.0
        if not self.simulation:
            tip = here[2] - client.wco[2] if "Z" in client.zeroed else None
            dialog = PhotoDialog(self, area[1] - area[0], tip)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            rise = dialog.rise.value()
        view = self.camera_view(here[2] + rise)
        places = scan_positions(*area, field(view, size))
        offset = apply(view, [image_centre(self.camera)])[0]
        plate = np.eye(3)
        plate[:2, :2], plate[:2, 2] = pose
        camera, settle, folder = self.camera, max(self.camera_cfg["settle_time"], 0.2), self.directory / "bilder"

        def run():
            photo, skipped = PlatePhoto(low, high), 0
            if rise > 0:
                client.jog_step({"Z": rise}, min(feed, 400.0), limits)
            for number, place in enumerate(places, 1):
                self.worker_text = tr("Platte fotografieren: Bild {} von {}").format(number, len(places))
                try:
                    position = client.move_xy(tuple(np.asarray(place) - offset), feed, limits)
                except ValueError:          # outside the allowed area
                    skipped += 1
                    continue
                since = time.monotonic() + settle
                while (entry := camera.latest()) is None or entry[0] < since:
                    client.pause(0.05)
                    if time.monotonic() > since + 5:
                        raise ValueError(camera.error or tr("Kein aktuelles Kamerabild"))
                photo.add(undistort(entry[1], intrinsics), np.linalg.inv(plate) @ shifted(view, position[:2]))
            if skipped == len(places):
                raise ValueError(tr("Die Platte liegt außerhalb des freigegebenen Fahrbereichs"))
            photo.save(folder, self.photo_name(carrier), carrier.references)
            return client.stable_position(), skipped

        def done(result):
            position, skipped = result
            self.photos = {}
            self.carrier_page.show(carrier)
            self.on_position(position, tr("Foto der Platte gespeichert.")
                             + (tr(" {} Stellen lagen außerhalb des Fahrbereichs.").format(skipped) if skipped else ""))

        self.submit(run, done)

    def accept_plate(self, carrier, measurement, pose):
        self.select_carrier(carrier.id)
        self.measurement = measurement
        self.set_plate_pose(carrier.id, *pose)
        self.update_summary()
        alignment = measurement.alignment
        extra = f" · {alignment.correction_text()}" if alignment.linear is not None else ""
        self.status(tr("Platte {} genullt · Winkel {:+.3f}° · Restfehler {:.3f} mm{}. Weiter: Programm ausrichten.").format(
                       carrier.id, alignment.angle, alignment.residual_c, extra))

    def open_plate_window(self, mode):
        self.link_required(armed=True)
        self.machine_coordinates()
        if self.tray.currentData() is None:
            raise ValueError(tr("Platte wählen oder unter „Platten“ anlegen"))
        carrier = self.carrier()
        if mode == "teach":
            self.real_carrier_mode()
        elif not carrier.calibration_tag:
            raise ValueError(tr("{} ist noch nicht eingelernt (Seite „Platten“).").format(carrier.name))
        self.camera_plane()
        if mode == "null":
            self.reset_measurement()
            self.forget_reuse(quiet=True)   # nulling again: the plate may have moved
        self.camera_window = PlateWindow(self, carrier, mode)
        self.camera_window.show()

    def open_spindle_window(self):
        self.real_carrier_mode()
        self.link_required()
        self.machine_coordinates()
        self.camera_window = SpindleWindow(self)
        self.camera_window.show()

    def open_mark_window(self):
        self.real_carrier_mode()
        self.camera_window = MarkWindow(self)
        self.camera_window.show()

    def set_mark(self, mark):
        """Use a learned mark from now on, None = printed crosses."""
        marks.save(self.directory, mark)
        self.update_calibration_view()
        self.saved()

    def teach(self):
        self.real_carrier_mode()
        prompt = tr("Liegt die Platte in Normallage, Kamera auf Arbeitshöhe?")
        if self.ask(tr("Referenzen einlernen"), prompt):
            self.collect(True)

    def collect(self, teaching):
        client = self.link_required()
        self.confirm_absolute()
        carrier = self.carrier()
        intrinsics = None
        if self.simulation:
            plane = self.camera.plane
            if plane is None:
                raise ValueError(tr("Kamerasimulation startet noch"))
            tag = "simulation"
        else:
            intrinsics = self.calibration.get("intrinsics")
            planes = self.calibration.get("planes", [])
            if not intrinsics or not planes:
                raise ValueError(tr("Zuerst Linse und „Kamera zur Spindel“ kalibrieren"))
            self.check_calibration_camera()
            guided = [item for item in planes if item.get("method") == "geführt"]
            if guided:
                if self.last_xyz is None:
                    raise ValueError(tr("Erst „Verbinden“ drücken"))
                height = self.last_xyz[2]
                nearest = min(guided, key=lambda item: abs(item["z"] - height))
                if abs(nearest["z"] - height) > self.camera_cfg["height_tolerance"]:
                    raise ValueError(tr("Falsche Kamerahöhe. Z auf {:.3f} mm fahren (jetzt {:.3f} mm).").format(
                                        nearest['z'], height))
                plane = nearest
            else:
                height, ok = QInputDialog.getDouble(self, tr("Messhöhe"),
                                                    tr("Tatsächlicher Kameraabstand zur Markerebene [mm]"),
                                                    float(planes[0]["z"]), 0, 2000, 3)
                if not ok:
                    return
                plane = plane_at(self.calibration, height, self.camera_cfg["height_tolerance"])
            tag = signature({"intrinsics": intrinsics, "plane": plane,
                             "camera": measurement_camera(self.camera_cfg)})
        candidates = [carrier]
        if not teaching and not self.simulation:
            usable = (tag, SPINDLE_TAG, CAMERA_TAG)  # spindle-taught references are machine XY, independent of the camera
            candidates = ([item for item in self.carriers.values() if item.calibration_tag in usable]
                          if self.auto_id.isChecked() else [item for item in candidates if item.calibration_tag in usable])
            if not candidates:
                raise ValueError(tr("Diese Platte mit der jetzigen Kamera neu einlernen"))
        if time.monotonic() - self.sample_time > 90 or getattr(self, "sample_context", None) != (teaching, tag):
            self.reset_measurement()
        pending = dict(self.samples)
        previous_id = getattr(self, "sample_carrier", None)
        previous_time = self.sample_time
        self.measurement = None
        self.baseline = self.abs_position = None
        self.height.invalidate()
        self.update_summary()

        def assessed(detection):
            detected, results = detection
            resolved = next(item for item in candidates if item.id == detected)
            if self.tray.currentData() != detected:
                self.tray.setCurrentIndex(self.tray.findData(detected))
            earlier = pending if detected == previous_id else {}
            for key, sample in results.items():
                previous = earlier.get(key)
                if previous and dist(previous.xy, sample.xy) > resolved.residual_tol:
                    self.reset_measurement()
                    raise ValueError(tr("Die Platte hat sich bewegt. Bitte von vorn beginnen."))
            self.sample_carrier = detected
            self.sample_context = (teaching, tag)
            self.samples = earlier | results
            self.sample_time = previous_time if earlier else time.monotonic()
            missing = [label for label, ident in zip("ABC", resolved.marker_ids) if ident not in self.samples]
            if missing:
                self.status(tr("{} erkannt. Marker {} ins Bild fahren und noch einmal einmessen.").format(
                               resolved.name, ', '.join(missing)))
                return
            quality = min(sample.quality for sample in self.samples.values())
            if teaching:
                row = asdict(resolved)
                row["references"] = [list(self.samples[key].xy) for key in resolved.marker_ids]
                row["calibration_tag"] = tag
                if resolved.sheet:
                    to_machine, error = sheet_transform(resolved.sheet["references"], row["references"])
                    corner = [float(v) for v in to_machine(resolved.sheet["origin"])]
                    choices = [tr("Untere linke Ecke des Etiketts (X {:.3f} / Y {:.3f})").format(
                                  corner[0], corner[1]),
                               tr("Später mit der Spindel einlernen (eigene Schaltfläche)"),
                               tr("Maschinen-X/Y selbst eintragen")]
                    choice, ok = QInputDialog.getItem(
                        self, tr("Werkstücknullpunkt"), tr("Wo liegt der Werkstücknullpunkt?"), choices, 0, False)
                    if not ok:
                        return
                    if choice == choices[1]:
                        corner = list(resolved.origin)
                    elif choice == choices[2]:
                        start = self.last_xyz or (*corner, 0)
                        x, ok_x = QInputDialog.getDouble(self, tr("Werkstücknullpunkt"), tr("Maschinen-X [mm]"),
                                                         start[0], -5000, 5000, 3)
                        y, ok_y = QInputDialog.getDouble(self, tr("Werkstücknullpunkt"), tr("Maschinen-Y [mm]"),
                                                         start[1], -5000, 5000, 3)
                        if not (ok_x and ok_y):
                            return
                        corner = [x, y]
                    row["origin"] = corner
                    LOG.info("Etikett eingelernt, Abstandsabweichung %.3f mm", error)
                self.save_carrier(Carrier(**row), resolved.id)
                self.status(tr("Referenzen A/B/C eingelernt · Markerqualität {:.2f}").format(quality))
            else:
                self.measurement = make_measurement(resolved, self.samples, self.nest.currentData(), tag)
                self.samples = {}
                self.sample_time = 0
                self.status(tr("Vermessung geprüft · Markerqualität {:.2f}").format(quality))
                self.update_summary()

        expected_z = (plane["z"], self.camera_cfg["height_tolerance"]) if plane.get("method") == "geführt" else None
        self.submit(lambda: capture_groups(self.camera, client, candidates, plane, intrinsics, expected_z),
                    assessed)

    def check_program(self, path):
        """Read a G-code file locally and describe it. Needs no machine and no plate nulling."""
        from .gcode import Program, ProgramError
        try:
            values = Program(path).summary()
        except (ProgramError, UnicodeDecodeError, OSError) as error:
            raise ValueError(tr("CNC-Programm nicht verwendbar: {}").format(error)) from error
        text = (tr("Programm geprüft: X {:.1f} … {:.1f}, Y {:.1f} … {:.1f}, Z {:.2f} … {:.2f} mm.").format(
                   values['MIN X'], values['MAX X'], values['MIN Y'], values['MAX Y'], values['MIN Z'],
                   values['MAX Z']))
        if values["MIN X"] < -0.5 or values["MIN Y"] < -0.5:
            text += tr(" Achtung: Es reicht links oder unten über den Nullpunkt hinaus.")
        if values["MIN Z"] >= 0:
            text += tr(" Achtung: Es geht nie unter Z0.")
        return text

    def load_program(self):
        if self.measurement is None or self.link is None or not self.link.armed:
            path = self.carrier().program
            if not path:
                raise ValueError(tr("Unter „Platten“ ein Programm wählen"))
            self.status(self.check_program(path))
            return
        client = self.link_required(armed=True)
        self.require_measurement()
        self.confirm_absolute()
        path = self.carrier().program
        if not path:
            raise ValueError(tr("Unter „Platten“ ein Programm wählen"))
        if not self.simulation and not self.ask(tr("CNC-Programm laden"), tr("CNC-Datei prüfen und laden?\n{}").format(
                                                                         path)):
            return
        self.baseline = None

        def loaded(values):
            self.baseline = values
            self.status(tr("Erste XY-Programmposition {:.3f} / {:.3f} mm. Programm geprüft und geladen.").format(
                           values['X1'], values['Y1']))

        self.submit(lambda: client.load_program(path), loaded)

    def prepare_work(self):
        client = self.link_required(armed=True)
        self.require_measurement()
        self.confirm_absolute()
        if self.baseline is None:
            raise ValueError(tr("Zuerst das Programm laden"))
        if not self.simulation and not self.ask(tr("Werkstückkoordinaten"),
                                               tr("Auf Werkstückkoordinaten umschalten? Platte und Maschine bis "
                                                  "zum Anwenden nicht mehr bewegen.")):
            return

        def ready(positions):
            self.abs_position, self.work_position = positions
            self.mode = "REL"
            self.on_position(self.work_position, tr("Werkstückkoordinaten aktiv. Jetzt Korrektur anwenden."))

        self.submit(client.prepare_relative, ready)

    def apply(self):
        client = self.link_required(armed=True)
        measurement = self.require_measurement()
        if self.mode != "REL" or self.abs_position is None or self.baseline is None:
            raise ValueError(tr("Zuerst Werkstückkoordinaten vorbereiten"))
        if not self.simulation and not self.confirm_optics.isChecked():
            raise ValueError(tr("Erst „Fahren freigeben“ drücken"))
        surface = self.chosen_surface(measurement)
        if not self.simulation and not self.ask(tr("Korrektur anwenden"),
                                                tr("Ausgerichtetes Programm schreiben und Nullpunkt setzen?")):
            return
        path = self.directory / ("journal-demo.sqlite" if self.simulation else "journal.sqlite")
        absolute, work, baseline = self.abs_position, self.work_position, self.baseline

        carrier = self.carrier()

        def done(position):
            self.remember_reuse(client, carrier, measurement)
            self.applied(client, position)

        self.submit(lambda: apply_correction(client, measurement, path, absolute, work, baseline,
                                             max_age=self.link_cfg["measurement_max_age"],
                                             surface=surface), done)

    def chosen_surface(self, measurement):
        if not self.use_z.isChecked():
            return self.sensor_surface()
        if self.height.measured_for != measurement.token or self.height.surface is None:
            raise ValueError(tr("Erst auf der Seite „Höhe messen“ messen"))
        if not self.height.surface.accepted:
            raise ValueError(tr("Höhenmessung außerhalb der Grenzen"))
        return self.height.surface

    # -- further programs with the same plate nulling ----------------------------------------------
    def remember_reuse(self, client, carrier, measurement):
        """After a successful alignment with a written program (GRBL): keep it for further programs."""
        output = getattr(client, "output", None)
        if output is None:
            return
        self.reuse = SimpleNamespace(carrier_id=carrier.id, references=carrier.references, origin=carrier.origin,
                                     alignment=measurement.alignment, when=time.time(),
                                     program=Path(client.loaded.path).name, simulation=self.simulation)
        self.update_reuse()

    def reuse_age(self):
        minutes = int((time.time() - self.reuse.when) // 60)
        if minutes < 1:
            return tr("gerade eben")
        if minutes < 90:
            return tr("vor {} min").format(minutes)
        return tr("vor {:.1f} h").format(minutes / 60)

    def reuse_problem(self):
        """Why the remembered nulling cannot be used for the selected plate, or None."""
        reuse = self.reuse
        if reuse is None:
            return tr("Erst Platte nullen und ein Programm ausrichten.")
        if reuse.simulation != self.simulation:
            return tr("Platte neu nullen.")
        try:
            carrier = self.carrier()
        except Exception:
            carrier = None
        if carrier is None or carrier.id != reuse.carrier_id:
            return tr("Die gemerkte Nullung gilt für Platte {}.").format(reuse.carrier_id)
        if (np.asarray(carrier.references, float).shape != np.asarray(reuse.references, float).shape
                or not np.allclose(carrier.references, reuse.references)
                or not np.allclose(carrier.origin, reuse.origin)):
            return tr("Die Platte wurde geändert. Platte neu nullen.")
        return None

    def update_reuse(self):
        if not hasattr(self, "reuse_row"):
            return
        if self.reuse is None:
            self.reuse_row.setVisible(False)
            return
        problem = self.reuse_problem()
        self.reuse_row.setVisible(True)
        alignment = self.reuse.alignment
        if problem:
            self.reuse_label.setText(f"⚠ {problem}")
        else:
            self.reuse_label.setText(
                tr("Nullung von {} gilt noch · {:+.2f}° · zuletzt {}").format(
                   self.reuse_age(), alignment.angle, self.reuse.program))

    def forget_reuse(self, *_, quiet=False):
        had = getattr(self, "reuse", None) is not None
        self.reuse = None
        self.update_reuse()
        if had and not quiet:
            self.saved(tr("Gemerkte Nullung vergessen."))

    def realign(self, path=None):
        """Align a changed or further program with the remembered nulling. No machine move, G54 untouched."""
        problem = self.reuse_problem()
        if problem:
            raise ValueError(problem)
        reuse, carrier = self.reuse, self.carrier()
        start = str(Path(carrier.program).parent) if carrier.program else ""
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, tr("Weiteres Programm (Originaldatei aus dem CAM)"), start,
                                                  GCODE_FILES)
        if not path:
            return
        if is_aligned_output(path):
            raise ValueError(tr("Das ist schon eine ausgerichtete Datei. Bitte die ungedrehte CAM-Datei wählen."))
        correction = reuse.alignment.correction_text()
        if not self.simulation and not self.ask(
                tr("Weiteres Programm, gleiche Nullung"),
                tr("{} mit der Nullung von {} ausrichten?").format(Path(path).name, self.reuse_age())
                + (f"\n{correction}." if correction else "")
                + tr("\n\nNur wenn seitdem Platte und Nullpunkt unverändert sind. Die Maschine fährt nicht.")):
            return
        if self.simulation:
            output, note_text = realign_program(path, reuse.alignment, self.directory / "programme", False)
        else:
            output, note_text = realign_program(path, reuse.alignment, self.directory / "programme",
                                                self.link_cfg["beside_source"])
        reuse.program = Path(path).name
        self.update_reuse()
        LOG.info("Weiteres Programm mit gemerkter Nullung (%s, %s): %s", reuse.carrier_id, self.reuse_age(),
                 output.path)
        client = self.link if self.link is not None and {"X", "Y"} <= getattr(self.link, "zeroed", set()) else None
        self.sender_page.program_aligned(client, output.path)
        self.status(tr("Ausgerichtet: {}").format(output.path) + (f" · {note_text}" if note_text else ""))
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.summary.setText(
            tr("✓ Ausgerichtet, Nullpunkt unverändert\n{}").format(output.path) + (f"\n⚠ {note_text}" if note_text else "")
            + tr("\n{} Werkzeug gewechselt? Dann Z neu nullen.").format(self.next_step()))

    def next_step(self):
        return (tr("Weiter auf der Seite „Sender“.") if self.has("sender")
                else tr("Jetzt diese Datei in deinem Sender laden."))

    def applied(self, client, position, parked=False):
        self.reset_measurement()
        output, note = client.output, client.output_note
        self.sender_page.program_aligned(client, output.path)
        self.on_position(position, tr("Ausgerichtet: {}").format(output.path) + (f" · {note}" if note else ""))
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.summary.setText(tr("✓ Ausgerichtet, Nullpunkt gesetzt") + (tr(", Spindel steht über X0/Y0") if parked else "")
                             + f"\n{output.path}" + (f"\n⚠ {note}" if note else "") + f"\n{self.next_step()}")

    def go_to_zero(self):
        """Drive the spindle over the workpiece zero found by "Platte nullen". Only X/Y at the current height."""
        client = self.link_required(armed=True)
        if self.mode == "REL":
            target_work = (0.0, 0.0)
        else:
            measurement = self.require_measurement()
            target = measurement.alignment.origin
        feed = min(float(self.side_jog.feed.value()), self.link_cfg["camera_feed"])
        if not self.simulation and not self.ask(
                tr("Zum Nullpunkt fahren"), tr("Die Spindel fährt in X/Y auf der jetzigen Höhe zum Nullpunkt. Weg frei?")):
            return

        def run():
            if self.mode == "REL":
                return client.move_to_work_xy(target_work, feed)
            return client.move_xy(tuple(target), feed)

        def done(position):
            self.on_position(position, tr("Spindel steht über dem Werkstücknullpunkt."))
            self.summary.setText(tr("✓ Spindel steht über X0/Y0"))

        self.submit(run, done)

    def align_all(self):
        """Load, switch to work coordinates and apply the correction with a single confirmation."""
        if self.measurement is None and not self.smoke and self.reuse is not None and self.reuse_problem() is None:
            # Already aligned once with this plate: offer the remembered nulling for the program now chosen.
            path = self.carrier().program
            if path and self.ask(tr("Gemerkte Nullung verwenden?"),
                                 tr("{} mit der Nullung von {} ausrichten? Bei „Nein“ wird die Platte neu genullt.").format(
                                    Path(path).name, self.reuse_age())):
                self.realign(path)
                return
        client = self.link_required(armed=True)
        if self.measurement is None and not self.smoke:
            if self.ask(tr("Platte noch nicht genullt"), tr("Jetzt „Platte nullen“ öffnen?")):
                self.open_plate_window("null")
            return
        measurement = self.require_measurement()
        self.confirm_absolute()
        path = self.carrier().program
        if not path:
            raise ValueError(tr("Unter „Platten“ ein Programm wählen"))
        if is_aligned_output(path):
            raise ValueError(tr("{} ist schon eine ausgerichtete Datei. Unter „Platten“ die ungedrehte CAM-Datei "
                                "wählen.").format(Path(path).name))
        surface = self.chosen_surface(measurement)
        if surface is None:
            z_text = tr("Z bleibt unverändert.")
        elif self.use_z.isChecked():
            z_text = tr("Z0 aus „Höhe messen“.")
        else:
            z_text = tr("Z0 kommt von der Tastplatte.")
        correction = measurement.alignment.correction_text()
        if correction:
            correction = f"\n{correction}."
        if not self.simulation and not self.ask(
                tr("Programm ausrichten"), tr("{} ausrichten und Nullpunkt setzen?{}\n{}\n\nDanach fährt die Spindel "
                                          "auf der jetzigen Höhe zum Nullpunkt. Weg frei und Spindel aus?").format(
                                          Path(path).name, correction, z_text)):
            return
        journal = self.directory / ("journal-demo.sqlite" if self.simulation else "journal.sqlite")
        max_age = self.link_cfg["measurement_max_age"]
        park_feed = min(float(self.side_jog.feed.value()), self.link_cfg["camera_feed"])

        def run():
            baseline = client.load_program(path)
            absolute, work = client.prepare_relative()
            apply_correction(client, measurement, journal, absolute, work, baseline,
                             max_age=max_age, surface=surface)
            # Park over the workpiece zero, so that the operator sees whether it is right.
            try:
                return client.move_to_work_xy((0.0, 0.0), park_feed), True
            except Cancelled:                # zero and program are done, only the way there was ended
                client.ready_again()
                return client.position(), False

        carrier = self.carrier()

        def done(result):
            position, parked = result
            self.mode = "REL"
            self.remember_reuse(client, carrier, measurement)
            self.applied(client, position, parked=parked)

        self.submit(run, done)

    # -- Z with the touch plate on the workpiece ----------------------------------------------------
    def sensor_valid(self):
        state = self.sensor_state
        return (state is not None and state["link"] is self.link and self.link is not None
                and not self.link.abort.is_set() and self.mode != "REL")

    def sensor_surface(self):
        """Workpiece surface in machine Z: contact on the touch plate minus its thickness."""
        if not self.sensor_valid():
            return None
        return SimpleNamespace(zero_z=self.sensor_state["z"] - self.sensor_state["thickness"], accepted=True)

    def update_z_state(self):
        if not hasattr(self, "z_label"):
            return
        if self.sensor_valid():
            self.z_label.setText(tr("✓ Angetastet. Z0 wird beim Ausrichten gesetzt."))
        else:
            self.z_label.setText(tr("Noch nicht angetastet. Z bleibt sonst unverändert."))

    def probe_client(self):
        client = self.link_required(armed=True)
        if not client.can("probe"):
            raise ValueError(tr("Mit dieser Steuerung nicht möglich"))
        self.confirm_absolute()
        return client

    def set_probe_thickness(self, required=False):
        """Ask for the touch plate thickness and keep it in the settings. Returns it or None."""
        current = self.link_cfg.get("probe_thickness")
        value, ok = QInputDialog.getDouble(
            self, tr("Tastplattendicke"), tr("Dicke der Tastplatte in mm:"),
            current if current is not None else 10.0, 0.0, 50.0, 3)
        if not ok:
            return None
        full = self.link_cfg | {"probe_thickness": round(float(value), 3)}
        validate_link(full)
        self.link_cfg = full
        self.save_config()
        self.update_z_state()
        if not required:
            self.saved(tr("Tastplattendicke {:.3f} mm gespeichert.").format(value))
        return full["probe_thickness"]

    def test_sensor(self, then_probe, then=None):
        """Pin test: the probe input must be open now, close on contact and open again."""
        client = self.probe_client()
        if self.simulation:
            self.sensor_tested = client
            if then_probe:
                self.probe_sensor(then)
            return
        if not self.ask(tr("Tastplatte testen"), tr("Nach „Ja“ innerhalb von 15 Sekunden die Klemme kurz an die "
                                                "Tastplatte halten. Die Maschine bewegt sich nicht.")):
            return

        def run():
            if client.probe_triggered():
                raise ValueError(tr("Die Tastplatte meldet Kontakt, ohne berührt zu sein. Klemme lösen, Kabel "
                                    "prüfen oder den Eingang in der Firmware umkehren (GRBL: $6)."))
            deadline = time.monotonic() + 15
            pressed = False
            while time.monotonic() < deadline:
                client.check_cancel()
                if client.probe_triggered():
                    pressed = True
                elif pressed:
                    return True
                time.sleep(0.1)
            if pressed:
                raise ValueError(tr("Der Kontakt bleibt bestehen. Klemme lösen."))
            raise ValueError(tr("Kein Signal von der Tastplatte. Kabel an Probe-Eingang und GND prüfen."))

        def passed(_):
            self.sensor_tested = client
            self.status(tr("Tastplatte funktioniert."))
            if then_probe:
                self.guard(lambda: self.probe_sensor(then))

        self.submit(run, passed)

    def probe_sensor(self, then=None):
        """Probe the touch plate. ``then(contact, thickness)`` runs afterwards (sender page: set Z0)."""
        client = self.probe_client()
        thickness = self.link_cfg.get("probe_thickness")
        if thickness is None and self.simulation:
            thickness = 2.0
        if thickness is None:
            thickness = self.set_probe_thickness(required=True)
            if thickness is None:
                return
        if self.sensor_tested is not client:
            self.test_sensor(True, then)
            return
        cfg = self.link_cfg
        travel, feed, slow = cfg["probe_travel"], cfg["probe_feed"], cfg["probe_slow_feed"]
        if not self.simulation and not self.ask(
                tr("Z antasten"),
                tr("Tastplatte ({:g} mm) liegt auf dem Werkstück, Klemme am Fräser, Fräser höchstens {:g} mm "
                   "darüber? Spindel aus?\n\nZ fährt langsam nach unten.").format(thickness, travel)):
            return

        def done(z):
            self.sensor_state = {"link": client, "z": float(z), "thickness": float(thickness)}
            self.update_z_state()
            self.status(tr("Angetastet. Tastplatte und Klemme wegnehmen."))
            if then is not None:
                then(float(z), float(thickness))

        self.submit(lambda: client.probe_z(travel, feed, slow), done)

    def clear_sensor(self):
        self.sensor_state = None
        self.update_z_state()
        self.status(tr("Antastung verworfen."))

    def apply_settings(self, camera, full, features=None):
        """Save settings from the form pages, checked first."""
        if camera:
            validate_camera(full)
            only_view = measurement_camera(full) == measurement_camera(self.camera_cfg)
            self.camera_cfg = full
            self.save_config()
            LiveImage.set_view(full["display_rotation"], full["display_mirror"])
            if not only_view:
                self.scan_cameras()
            return
        self.sender_page.idle()
        validate_link(full)
        # Values that a client gets when connecting need a new connection, everything else counts at once.
        fixed = ("controller", "port", "baud", "timeout", "move_timeout", "allow_real_writes", "rapid_xy", "rapid_z",
                 "beside_source", "switch_side_x", "switch_side_y", "switch_tolerance")
        if any(full[key] != self.link_cfg[key] for key in fixed) and not self.simulation:
            self.drop_link()
        self.link_cfg = full
        self.features = features or self.features
        self.save_config()
        self.side_jog.feed.setValue(int(full["jog_feed"]))
        self.settings_page.load()
        self.apply_features()

    def set_features(self, features):
        self.features = features
        self.save_config()
        self.apply_features()
        self.saved()

    def set_display(self, rotation, mirror):
        """Turn or mirror the live image. Only the view changes, measurements use the original image."""
        full = self.camera_cfg | {"display_rotation": int(rotation), "display_mirror": bool(mirror)}
        if full == self.camera_cfg:
            return
        validate_camera(full)
        self.camera_cfg = full
        self.save_config()
        LiveImage.set_view(full["display_rotation"], full["display_mirror"])
        self.saved(tr("Kamerabild: {}° gedreht").format(rotation) + (tr(", gespiegelt") if mirror else "")
                    + ".")

    def move(self, axis):
        client = self.link_required(armed=True)
        self.confirm_absolute()
        limits_data = self.carrier().limits
        if not limits_data:
            raise ValueError(tr("Unter „Platten“ zuerst einen Fahrbereich eintragen"))
        limits = Limits(**limits_data)
        if axis == "Z":
            target = limits.clearance
        else:
            index = "XYZ".index(axis)
            target, ok = QInputDialog.getDouble(self, tr("Einzelachs-Fahrt"), tr("Maschinen-{} in mm").format(axis),
                                                limits.minimum[index] + limits.margin,
                                                limits.minimum[index] + limits.margin,
                                                limits.maximum[index] - limits.margin, 3)
            if not ok:
                return
        rate, ok = QInputDialog.getDouble(self, tr("Vorschub"), tr("Vorschub in mm/min"),
                                          min(100, limits.max_feed), .01, limits.max_feed, 2)
        if not ok:
            return
        if not self.simulation and not self.ask(tr("Einzelfahrt freigeben"),
                                                tr("{} auf {:.3f} mm mit {:g} mm/min? Weg frei, Spindel aus?").format(
                                                   axis, target, rate)):
            return
        self.submit(lambda: client.move_machine(axis, target, limits, rate),
                    lambda position: self.on_position(position, tr("Achse {} rückgelesen").format(axis)))

    @staticmethod
    def validate_carriers(carriers):
        used = set()
        for carrier in carriers.values():
            if used.intersection(carrier.marker_ids):
                raise ValueError(tr("Diese QR-Code-Nummer hat schon eine andere Platte"))
            used.update(carrier.marker_ids)

    def save_carrier(self, carrier, previous=None):
        updated = dict(self.carriers)
        if previous is not None:
            updated.pop(previous)
        if carrier.id in updated:
            raise ValueError(tr("Diese Nummer gibt es schon"))
        updated[carrier.id] = carrier
        self.validate_carriers(updated)
        save(self.carriers_path, [asdict(item) for item in updated.values()])
        before = self.carriers.get(previous) if previous is not None else None
        if before is not None:
            self.codes.carrier_changed(before, carrier)
        kept = (self.measurement, self.height.surface, self.height.measured_for, self.height.map.surface,
                self.use_z.isChecked())
        self.carriers = updated
        self.refresh_carriers(carrier.id)
        self.keep_nulling(before, carrier, kept)

    PLATE_FIELDS = ("id", "marker_ids", "references", "origin", "precision", "distance_tol", "residual_tol",
                    "max_angle", "max_shift", "calibration_tag", "nests")
    HEIGHT_FIELDS = ("height_positions", "max_height_span", "max_height_residual", "max_tilt", "nominal_z",
                     "max_z_error")

    def keep_nulling(self, before, after, kept):
        """Saving a plate keeps this session's nulling when only program, name, limits etc. changed.

        Anything the nulling depends on (crosses, origin, tolerances, calibration) changed: it is gone,
        as before. The height measurement stays only if the height settings are unchanged too."""
        measurement = kept[0]
        if (measurement is None or before is None or measurement.carrier_id != after.id
                or self.tray.currentData() != after.id
                or any(getattr(before, key) != getattr(after, key) for key in self.PLATE_FIELDS)):
            return False
        self.measurement = measurement
        if all(getattr(before, key) == getattr(after, key) for key in self.HEIGHT_FIELDS):
            self.height.surface, self.height.measured_for, self.height.map.surface = kept[1:4]
            self.use_z.setChecked(kept[4])
        self.update_summary()
        return True

    def modify_json(self, title, initial):
        value, ok = QInputDialog.getMultiLineText(self, title, tr("Werte bearbeiten und speichern"),
                                                  json.dumps(initial, ensure_ascii=False, indent=2))
        return json.loads(value) if ok else None

    def real_carrier_mode(self):
        if self.simulation:
            raise ValueError(tr("Im Demo-Modus nicht möglich"))

    def edit_carrier(self, new=False):
        self.real_carrier_mode()
        if new:
            old = None
            row = asdict(DEMO)
            row.update(id="", name="", program="", limits={}, calibration_tag="", nests={},
                       origin=[0, 0], nominal_z=0, height_positions=[])
            row["marker_ids"] = self.free_marker_ids()
        else:
            old = self.carrier()
            row = asdict(old)
        data = self.modify_json(tr("Werkstückträger"), row)
        if data is not None:
            unchanged = old and all(data[key] == row[key] for key in ("marker_ids", "precision", "references"))
            data["calibration_tag"] = old.calibration_tag if unchanged else ""
            self.save_carrier(Carrier(**data), old.id if old else None)

    def teach_reference(self, index):
        self.real_carrier_mode()
        client = self.link_required()
        self.confirm_absolute()
        old = self.carrier()
        if index == 3:
            return self.teach_d(client, old)
        label = "ABC"[index]
        if not self.ask(tr("Kreuz {} einlernen").format(label),
                        tr("Steht die Fräserspitze genau auf der Mitte von Kreuz {}?").format(label)):
            return
        taught = self.spindle_refs.setdefault(old.id, {})

        def store(position):
            self.on_position(position)
            taught[index] = [float(position[0]), float(position[1])]
            if len(taught) < 3:
                missing = ", ".join("ABC"[i] for i in range(3) if i not in taught)
                self.status(tr("Kreuz {} gemerkt: X {:.3f} / Y {:.3f}. Noch: {}").format(
                               label, position[0], position[1], missing))
                self.carrier_page.show(old)
                return
            references = [taught[i] for i in range(3)]
            if abs(signed_area(np.asarray(references))) < 1:
                raise ValueError(tr("Kreuze liegen auf einer Linie"))
            self.spindle_refs.pop(old.id, None)
            self.save_carrier(Carrier(**(asdict(old) | {"references": references, "calibration_tag": SPINDLE_TAG})), old.id)
            self.set_plate_pose(old.id, np.eye(2), np.zeros(2))
            self.saved(tr("Kreuze A, B und C gespeichert. Jetzt noch den Nullpunkt."))

        self.submit(client.stable_position, store)

    def teach_d(self, client, old):
        """Optional cross D (top right) with the spindle tip, added to the stored plate geometry.

        Needs the plate pose of this session (nulled or just taught), because the stored crosses are in
        the frame of the teaching session, not in today's machine coordinates."""
        pose = self.plate_pose(old)
        if pose is None or not old.calibration_tag:
            raise ValueError(tr("Erst A, B und C einlernen oder die Platte nullen"))
        if len(old.references) == 4 and not self.ask(
                tr("Kreuz D ersetzen"), tr("Vorhandenes Kreuz D ersetzen?")):
            return
        if not self.ask(tr("Kreuz D einlernen"), tr("Steht die Fräserspitze genau auf der Mitte von Kreuz D (oben "
                                                "rechts)?")):
            return
        rotation, shift = pose

        def store(position):
            self.on_position(position)
            stored = np.linalg.solve(rotation, np.asarray(position[:2], float) - np.asarray(shift))
            references = [list(map(float, p)) for p in old.references[:3]] + [[float(v) for v in stored]]
            taught_geometry(references)  # D must lie top right, away from A, B, C
            self.save_carrier(Carrier(**(asdict(old) | {"references": references})), old.id)
            self.reset_measurement()
            self.saved(tr("Kreuz D gespeichert. Gilt ab dem nächsten Nullen."))

        self.submit(client.stable_position, store)

    def remove_d(self):
        old = self.carrier()
        if len(old.references) != 4:
            raise ValueError(tr("Diese Platte hat kein Kreuz D"))
        if not self.ask(tr("Kreuz D entfernen"), tr("Kreuz D dieser Platte entfernen?")):
            return
        self.save_carrier(Carrier(**(asdict(old) | {"references": [list(p) for p in old.references[:3]]})), old.id)
        self.reset_measurement()
        self.saved(tr("Kreuz D entfernt."))

    def teach_origin(self):
        """Workpiece zero with the spindle tip, stored in plate coordinates (relative to A, B, C)."""
        self.real_carrier_mode()
        client = self.link_required()
        self.confirm_absolute()
        old = self.carrier()
        if not old.calibration_tag:
            raise ValueError(tr("Zuerst die Platte einlernen"))
        pose = self.plate_pose(old)
        if pose is None:
            raise ValueError(tr("Zuerst die Platte nullen, dann die Fräserspitze auf den Nullpunkt fahren"))
        if not self.ask(tr("Nullpunkt einlernen"), tr("Steht die Fräserspitze genau auf dem Nullpunkt deines "
                                                  "CAM-Programms?")):
            return
        rotation, shift = pose

        def store(position):
            self.on_position(position)
            origin = np.linalg.solve(rotation, np.asarray(position[:2], float) - shift)
            self.save_carrier(Carrier(**(asdict(old) | {"origin": [float(v) for v in origin]})), old.id)
            self.saved(tr("Nullpunkt gespeichert. Platte neu nullen, damit er gilt."))

        self.submit(client.stable_position, store)

    def assign_program(self):
        self.real_carrier_mode()
        old = self.carrier()
        path, _ = QFileDialog.getOpenFileName(self, tr("CNC-Programm (G-Code) zuordnen"), "",
                                              GCODE_FILES)
        if path:
            text = self.check_program(path)
            self.save_carrier(Carrier(**(asdict(old) | {"program": path})), old.id)
            if self.measurement is not None:
                text += tr(" Die Nullung gilt weiter.")
            self.saved(tr("Programm zugeordnet. {}").format(text))

    def delete_carrier(self):
        self.real_carrier_mode()
        old = self.carrier()
        if self.ask(tr("Platte löschen"), tr("Platte „{}“ löschen?").format(old.name)):
            updated = {key: item for key, item in self.carriers.items() if key != old.id}
            save(self.carriers_path, [asdict(item) for item in updated.values()])
            self.carriers = updated
            self.codes.remove(old.id)
            self.refresh_carriers()

    def generate_markers(self):
        carrier = self.carrier()
        directory = QFileDialog.getExistingDirectory(self, tr("Ordner für PNG-Marker auswählen"))
        if directory:
            for label, marker_id in zip("ABC", carrier.marker_ids):
                write_image(Path(directory) / tr("Marker-{}-{:03d}.png").format(label, marker_id),
                            marker_tile(marker_id, carrier.precision))
            self.saved(tr("Marker gespeichert."))

    def snapshot(self, corrected):
        frame = self.camera.latest() if self.camera else None
        if frame is None:
            raise ValueError(tr("Kein aktuelles Kamerabild vorhanden"))
        if corrected and (self.simulation or not self.calibration.get("intrinsics")):
            raise ValueError(tr("Dafür muss erst die Linse kalibriert sein"))
        path, _ = QFileDialog.getSaveFileName(self, tr("Kamerabild speichern"), filter="PNG (*.png)")
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
            write_image(path, undistort(frame[1], self.calibration.get("intrinsics") if corrected else None))
            self.saved(tr("Kamerabild gespeichert"))

    def free_marker_ids(self):
        return self.free_numbers(0)[:3]

    def free_numbers(self, start):
        taken = {key for value in self.carriers.values() for key in value.marker_ids} | {SETUP_MARKER}
        taken |= {code.number for code in self.codes.codes.values()}
        return [key for key in range(start, 1000) if key not in taken]

    # -- QR code of a plate, taught by hand (optional) ----------------------------------------
    def plate_code(self, carrier):
        return self.codes.of(carrier) if carrier is not None and self.has("labels") else None

    def plate_with_code(self, numbers):
        """The one plate with a taught code among ``numbers``."""
        found = [c for c in self.usable_carriers() if (code := self.plate_code(c)) and code.number in numbers]
        return found[0] if len(found) == 1 else None

    def check_code_free(self, number, carrier):
        owner = self.codes.owner(number)
        if owner not in (None, carrier.id) and owner in self.carriers:
            raise ValueError(tr("QR-Code Nr. {} klebt schon auf „{}“. Jede Platte braucht eine eigene Nummer.").format(
                                number, self.carriers[owner].name))

    def set_code(self, carrier, number, point):
        self.check_code_free(number, carrier)
        self.codes.put(carrier, number, point)
        self.saved(tr("QR-Code Nr. {} gemerkt. Er wird beim Nullen geprüft.").format(number))
        self.carrier_page.select(carrier)

    def remove_code(self):
        carrier = self.carrier()
        if self.codes.of(carrier) is None:
            raise ValueError(tr("Für diese Platte ist kein QR-Code eingelernt."))
        self.codes.remove(carrier.id)
        self.saved(tr("QR-Code entfernt. Die Platte geht jetzt ohne."))
        self.carrier_page.select(carrier)

    def code_sheet(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("QR-Codes speichern"), tr("QR-Codes.pdf"), "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        write_code_sheet(path, self.free_numbers(101))
        self.saved(tr("QR-Codes gespeichert. Ausdrucken, einen ausschneiden und auf die Platte kleben."))

    def print_pack(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Referenzblatt speichern"), tr("MPCNC-Referenzblatt.pdf"),
                                              "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        write_print_pack(path)
        self.saved(tr("Referenzblatt gespeichert · Einrichtmarker {}. Mit 100 % drucken.").format(SETUP_MARKER))

    def cross_sheet(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Plattenkreuze speichern"), tr("Plattenkreuze-A-B-C-D.pdf"),
                                              "PDF (*.pdf)")
        if not path:
            return
        write_cross_sheet(path)
        self.saved(tr("Plattenkreuze gespeichert: {}. Mit 100 % drucken.").format(path))

    def chessboard_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Schachbrett speichern"), tr("Schachbrett-A4.pdf"), "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        write_chessboards(path)
        self.saved(tr("Schachbrett gespeichert. Mit 100 % drucken."))

    def workpiece_sheet(self):
        self.real_carrier_mode()
        current = self.carriers.get(self.tray.currentData()) if self.tray.currentData() else None
        WorkpieceSheetDialog(self, current if current and current.sheet else None).exec()

    def camera_identity(self):
        return {"device_name": self.camera_cfg["device_name"], "width": self.camera_cfg["width"],
                "height": self.camera_cfg["height"]}

    def check_calibration_camera(self):
        stored = self.calibration.get("camera")
        if stored and stored.get("device_name") != self.camera_cfg["device_name"]:
            raise ValueError(tr("Die Kalibrierung gehört zur Kamera „{}“. Diese Kamera wählen oder neu kalibrieren.").format(
                                stored.get('device_name')))

    def guided_intrinsics(self):
        self.real_carrier_mode()
        if self.calibration.get("planes") and not self.ask(
                tr("Neu kalibrieren"), tr("Danach muss auch „Kamera zur Spindel“ neu gemacht werden. Fortfahren?")):
            return
        IntrinsicsDialog(self).exec()

    def guided_plane(self):
        self.real_carrier_mode()
        if not self.calibration.get("intrinsics"):
            raise ValueError(tr("Zuerst die Linse kalibrieren"))
        self.check_calibration_camera()
        GuidedPlaneDialog(self).exec()

    def calibrate_cross(self):
        """Lens, scale, rotation and camera-to-spindle offset from the spindle-taught cross A."""
        self.real_carrier_mode()
        client = self.link_required(armed=True)
        self.confirm_absolute()
        carrier = self.carrier()
        if carrier.calibration_tag != SPINDLE_TAG:
            raise ValueError(tr("Kreuz A dieser Platte zuerst mit der Fräserspitze einlernen"))
        lens = self.calibration.get("intrinsics")
        keep = lens if lens and lens.get("method") != "kreuz" else None
        if keep is not None:
            self.check_calibration_camera()
        if not self.ask(tr("Kamera mit Kreuz A einlernen"),
                        tr("Steht Kreuz A ungefähr in der Bildmitte, und wurde die Steuerung seit dem Einlernen "
                           "von A nicht neu gestartet? Die Maschine fährt etwa 30 kurze Wege um das Kreuz. Weg "
                           "frei und Spindel aus?")):
            return
        limits = Limits(**carrier.limits) if carrier.limits else None
        feed = float(self.side_jog.feed.value())
        if limits:
            feed = min(feed, limits.max_feed)
        cross = carrier.references[0]

        def done(result):
            intrinsics, plane = result
            self.save_calibration({"intrinsics": intrinsics, "planes": [plane], "camera": self.camera_identity()})
            self.status(tr("Kamera eingelernt · Linse {:.2f} px · Kontrolle {:.3f} mm · Wiederholung {:.3f} mm").format(
                           intrinsics['rms_px'], plane['control_mm'], plane['repeat_mm']))

        self.submit(lambda: calibrate_with_cross(self.camera, client, cross, feed, limits=limits, intrinsics=keep,
                                                 folder=self.directory), done)

    def calibrate_intrinsics(self):
        self.real_carrier_mode()
        operation = intrinsics_inputs(self)
        if operation:
            self.submit(operation, lambda result: self.save_calibration({"intrinsics": result, "planes": []}))

    def calibration_pixels(self):
        client = self.link_required()
        self.confirm_absolute()
        intrinsic = None if self.simulation else self.calibration.get("intrinsics")
        if intrinsic is None and not self.simulation:
            raise ValueError(tr("Zuerst die Linse kalibrieren"))
        precision = self.carrier().precision if self.tray.currentData() is not None else True

        def acquire():
            xyz = client.stable_position()
            raw = self.camera.burst(client.cancel)
            client.expect_position(xyz, tolerance=.01)
            return xyz, inspect_burst(self.camera, raw, intrinsic, {precision})

        def display(result):
            (x, y, z), hits = result
            if not hits:
                raise ValueError(tr("Kein gültiger Marker im Bild"))
            rows = ["u;v;ziel_x;ziel_y;spindel_x;spindel_y"]
            rows.extend(f"{hit.center[0]:.4f};{hit.center[1]:.4f};;;{x:.4f};{y:.4f}"
                        for hit in hits.values())
            text = "\n".join(rows)
            QApplication.clipboard().setText(text)
            QMessageBox.information(self, tr("Markerpixel"), tr("Maschinen-Z {:.4f} mm · Marker {}\n\n{}\n\nIn "
                                                            "Zwischenablage kopiert. Ziel-X/Y unabhängig ergänzen.").format(
                                                            z, ', '.join(str(key) for _, key in hits), text))

        self.submit(acquire, display)

    def calibrate_plane(self):
        self.real_carrier_mode()
        if not self.calibration.get("intrinsics"):
            raise ValueError(tr("Zuerst die Linse kalibrieren"))
        dialog = PlaneDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            def saved(plane):
                planes = [value for value in self.calibration["planes"] if value["z"] != plane["z"]]
                self.save_calibration(dict(self.calibration, planes=[*planes, plane]))

            self.submit(dialog.result.calculate, saved)

    def save_calibration(self, new):
        save(self.cal_path, new)
        self.calibration = new
        self.reset_measurement()
        self.update_calibration_view()
        self.saved(tr("Kalibrierung gespeichert."))

    def edit_settings(self, camera):
        old = self.camera_cfg if camera else self.link_cfg
        cfg = self.modify_json(tr("Kamera") if camera else tr("Steuerung"), old)
        if cfg is None:
            return
        self.apply_settings(camera, (DEFAULT_CAMERA if camera else DEFAULT_LINK) | cfg)
        self.settings_page.load()

    def inject_failure(self):
        client = self.link_required()
        if not self.simulation:
            raise ValueError(tr("Fehlerinjektion nur im Simulator"))
        failure, ok = QInputDialog.getItem(self, "Simulator", tr("Nächste Antwort fehlschlagen lassen"),
                                           ("timeout", "disconnect", "invalid"), 0, False)
        if ok:
            client.transport.failure = failure
            self.read_position()

    def camera_diagnostics(self):
        QMessageBox.information(self, tr("Kamera"), json.dumps(self.camera.actual, indent=2, ensure_ascii=False)
                                + tr("\n\nTreiberfehler: {}").format(self.camera.error or tr("keiner")))

    def open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.directory)))

    def show_log(self):
        if self.logfile.is_file():
            with self.logfile.open("rb") as logfile:
                logfile.seek(max(0, self.logfile.stat().st_size-45_000))
                self.log_view.setPlainText(logfile.read().decode("utf-8", errors="replace"))

    def refresh(self):
        if self.camera:
            entry = self.camera.latest()
            if entry is None:
                self.shown_frame = None
                for view in (self.live, *self.live_views):      # no frozen picture that looks alive
                    view.clear()
                self.camera_info.setText(self.camera.error or tr("Warte auf Kamerabild …"))
            else:
                timestamp, raw, focus = entry
                key = (timestamp, id(self.calibration))
                if key != getattr(self, "live_frame", None):
                    self.live_frame = key
                    try:
                        intrinsic = self.calibration.get("intrinsics") if not self.simulation else None
                        frame = undistort(raw, intrinsic)
                        self.update_overlay((raw.shape[1], raw.shape[0]))
                        self.live.show_frame(frame)
                        self.shown_frame = frame
                        for view in list(self.live_views):
                            view.show_frame(frame)
                        self.camera_info.setText(tr("{} × {} px · Schärfe {:.0f}").format(
                                                    raw.shape[1], raw.shape[0], focus))
                    except ValueError as error:
                        self.live.clear()
                        self.camera_info.setText(str(error))
        link_state = tr("getrennt")
        if self.link:
            link_state = tr("gesperrt") if self.link.abort.is_set() else (
                tr("freigegeben") if self.link.armed else tr("nur lesen"))
        name = self.link.title if self.link else tr("Steuerung")
        self.connection.setText(f"{name} · {link_state} · XYZ {self.position_text}")
        connected = self.link is not None and self.link.checked and not self.link.abort.is_set()
        armed = connected and self.link.armed
        colour = "#146865" if armed else ("#b0681c" if connected else "#8e3439")
        state = (tr("Verbunden") if armed else tr("Verbunden, gesperrt")) if connected else (
            tr("Angehalten, neu verbinden") if self.link is not None else tr("Getrennt"))
        if connected and not armed:
            state = tr("Verbunden, noch gesperrt")
        self.side_position.setToolTip(tr("Werkstückkoordinaten") if self.mode == "REL" else tr("Maschinenkoordinaten"))
        self.machine_state.setText(f"● {state}")
        self.machine_state.setStyleSheet(f"color: {colour}; font-size: 14px;")
        if self.last_xyz is not None and self.link is not None:
            self.side_position.setText("\n".join(f"{axis} {value:9.3f}" for axis, value in zip("XYZ", self.last_xyz)))
        else:
            self.side_position.setText("X –\nY –\nZ –")
        self.connect_button.setText(tr("Trennen") if connected else tr("Verbinden"))
        self.motion_button.setText(tr("Fahren sperren") if armed else tr("Fahren freigeben"))
        self.motion_button.setEnabled(connected)
        busy = self.program_running()
        if self.camera:
            self.camera.busy = busy
        if self.worker_text and self.job is not None:
            self.footer.setText(self.worker_text)
        self.side_jog.set_keys(armed and not busy)
        self.connect_button.setEnabled(not busy)
        if busy:
            self.motion_button.setEnabled(False)
            self.machine_state.setText(tr("● Programm läuft"))
        live = self.sender_page.sender.report
        if live is not None and time.monotonic() - live["time"] < 2:
            self.last_watch = time.monotonic()     # the sender page already reads the position
        if (self.job is None and not busy and self.link and self.link.checked and not self.link.abort.is_set()
                and time.monotonic() - self.last_watch > 4 and not self.smoke
                and QApplication.activeModalWidget() is None and not self.source.view().isVisible()):
            self.submit(self.link.position, self.on_position, visible=False, poll=True)

    def closeEvent(self, event):
        if self.program_running():
            self.status(tr("Ein Programm läuft. Erst abbrechen oder das Ende abwarten."))
            event.ignore()
            return
        if self.job is not None:
            self.abort()
            self.status(tr("Maschine wird angehalten. Danach noch einmal schließen."))
            event.ignore()
            return
        self.timer.stop()
        if not self.smoke:
            self.panels.close()
        self.sender_page.close_sender()
        self.drop_link()
        if self.camera:
            self.camera.close()
        event.accept()

