"""Building blocks of the redesigned interface: cards, menus, plate drawing and form pages."""
from dataclasses import replace
import sys

import numpy as np
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QFrame,
                               QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QPushButton, QSpinBox, QToolButton, QVBoxLayout, QWidget)

from . import i18n
from .devices import BACKENDS
from .i18n import tr
from .setup_ui import FeatureForm, LinkForm
from .store import LINK_RANGES, Carrier, save_language
from .widgets import info


def card(title, tip=None):
    """Framed section with a bold title and a "?" that shows ``tip``. Returns (frame, layout)."""
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 10, 14, 12)
    line = QHBoxLayout()
    layout.addLayout(line)
    frame.title = QLabel(title)
    frame.title.setObjectName("cardtitle")
    line.addWidget(frame.title)
    if tip:
        line.addWidget(info(tip))
    line.addStretch()
    frame.head = line
    return frame, layout


def wrapping_form():
    """Form whose labels move above their field when the page gets narrow, instead of squeezing."""
    form = QFormLayout()
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    return form


def more_menu(window, label, items):
    """Tool button that opens a menu. items: (text, callback), (text, callback, feature) or None for a
    separator. Entries with a feature are only shown while that function is switched on."""
    tool = QToolButton()
    tool.setText(label)
    tool.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    menu = QMenu(tool)
    menu.setToolTipsVisible(True)
    for item in items:
        if item is None:
            menu.addSeparator()
            continue
        text, callback, *feature = item
        action = menu.addAction(text, lambda c=callback: window.guard(c))
        if feature:
            window.gate(feature[0], action)
    tool.setMenu(menu)
    window.menus.append(tool)
    return tool


def big_button(window, text, callback, primary=False, tip=None):
    widget = QPushButton(text)
    widget.setMinimumHeight(38)
    if primary:
        widget.setObjectName("primary")
    if tip:
        widget.setToolTip(tip)
    widget.clicked.connect(lambda: window.guard(callback))
    return widget


def spin(low, high, value, decimals=3, suffix=" mm"):
    widget = QDoubleSpinBox()
    widget.setRange(low, high)
    widget.setDecimals(decimals)
    widget.setValue(value)
    widget.setSuffix(suffix)
    return widget


class PlatePreview(QWidget):
    """Plate seen from above: A bottom left, B top left, C bottom right, zero point and status."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 240)
        self.carrier = None
        self.pending = {}
        self.photo = None       # (QImage, 3×3 matrix millimetres -> pixel of the photo)
        self.pieces = None      # program as line pieces in plate coordinates

    def show_picture(self, photo, pieces):
        self.photo, self.pieces = photo, pieces
        self.update()

    def show_carrier(self, carrier, pending=None):
        self.carrier, self.pending = carrier, dict(pending or {})
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#f7fafb"))
        if self.carrier is None:
            painter.setPen(QColor("#586971"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("Keine Platte gewählt"))
            return
        taught = self.carrier.calibration_tag != ""
        points = [list(map(float, p)) for p in self.carrier.references]
        for index, value in self.pending.items():
            points[index] = value
        a, b, c = points[:3]
        real_d = points[3] if len(points) == 4 else None
        d = real_d or [b[0] + c[0] - a[0], b[1] + c[1] - a[1]]
        origin = list(map(float, self.carrier.origin))
        corners = [a, b, c, d, origin]
        if taught and self.pieces is not None and len(self.pieces):
            corners += [self.pieces.min(axis=(0, 1)).tolist(), self.pieces.max(axis=(0, 1)).tolist()]
        xs, ys = [p[0] for p in corners], [p[1] for p in corners]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
        margin = 46
        scale = min((self.width() - 2 * margin) / max(max(xs) - min(xs), span * .2),
                    (self.height() - 2 * margin) / max(max(ys) - min(ys), span * .2))
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

        def map_point(p):  # machine Y up, screen Y down
            return QPointF(self.width() / 2 + (p[0] - cx) * scale, self.height() / 2 - (p[1] - cy) * scale)

        plate = QPolygonF([map_point(p) for p in (a, b, d, c)])
        painter.setPen(QPen(QColor("#9db5bf"), 2))
        painter.setBrush(QColor("#ffffff"))
        painter.drawPolygon(plate)
        if taught and self.photo is not None:
            image, matrix = self.photo
            inverse = np.linalg.inv(matrix)
            painter.drawImage(QRectF(map_point(inverse[:2, 2]),
                                     map_point((inverse @ [image.width(), image.height(), 1])[:2])), image)
        if taught and self.pieces is not None:
            painter.setPen(QPen(QColor("#d11fa6" if self.photo else "#2a8580"), 1.2))
            painter.drawLines([QLineF(map_point(p), map_point(q)) for p, q in self.pieces.tolist()])
        font = QFont(self.font())
        font.setBold(True)
        painter.setFont(font)
        crosses = (a, b, c) if real_d is None else (a, b, c, real_d)
        for index, (label, point) in enumerate(zip("ABCD", crosses)):
            done = taught or index in self.pending
            color = QColor("#146865") if done else QColor("#b0681c")
            center = map_point(point)
            painter.setPen(QPen(color, 3))
            painter.drawLine(center + QPointF(-11, 0), center + QPointF(11, 0))
            painter.drawLine(center + QPointF(0, -11), center + QPointF(0, 11))
            text = f"{label} {'✓' if done else '?'}"
            painter.drawText(QRectF(center.x() - 40, center.y() + 12, 80, 18), Qt.AlignmentFlag.AlignCenter, text)
        zero = map_point(origin)
        painter.setPen(QPen(QColor("#8e3439"), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(zero, 7, 7)
        painter.drawText(QRectF(zero.x() - 60, zero.y() - 26, 120, 18), Qt.AlignmentFlag.AlignCenter, tr("Nullpunkt"))
        painter.setPen(QColor("#586971"))
        painter.setFont(self.font())
        painter.drawText(QRectF(8, 4, self.width() - 16, 18), Qt.AlignmentFlag.AlignLeft,
                         tr("eingelernt") if taught else tr("noch nicht eingelernt"))


class CarrierPage(QWidget):
    """Plates: list on the left, picture, teach buttons and a short form on the right."""

    def __init__(self, window):
        super().__init__()
        self.window = window
        root = QHBoxLayout(self)
        left = QVBoxLayout()
        root.addLayout(left, 1)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self.selected)
        left.addWidget(self.list, 1)
        left.addWidget(big_button(window, tr("Neue Platte"), self.new_plate, primary=True))
        right = QVBoxLayout()
        root.addLayout(right, 3)

        top = QHBoxLayout()
        right.addLayout(top)
        self.preview = PlatePreview()
        picture = QVBoxLayout()
        top.addLayout(picture, 3)
        picture.addWidget(self.preview, 1)
        line = QHBoxLayout()
        picture.addLayout(line)
        line.addWidget(big_button(window, tr("Platte fotografieren"), window.photograph_plate,
                                  tip=tr("Die Kamera fährt die Platte ab. Das Foto liegt danach hinter dieser "
                                         "Zeichnung und hinter der Vorschau im Sender.")))
        line.addStretch()
        teach_frame, teach = card(tr("Einlernen"), tr("Einmal je Platte. Kreuz A unten links, B oben links, C unten "
                                                  "rechts. Bleibt gespeichert."))
        top.addWidget(teach_frame, 2)
        teach.addWidget(big_button(window, tr("Mit Kamera einlernen"), lambda: window.open_plate_window("teach"),
                                   primary=True))
        other = QLabel(tr("Oder Fräserspitze auf das Kreuz fahren:"))
        other.setObjectName("hint")
        other.setWordWrap(True)
        teach.addWidget(other)
        self.teach_labels = []
        for index, label in enumerate("ABCD"):
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(0, 0, 0, 0)
            line.addWidget(big_button(window, tr("Kreuz {} hier").format(label), lambda i=index: window.teach_reference(i)))
            value = QLabel("")
            value.setObjectName("hint")
            line.addWidget(value, 1)
            self.teach_labels.append(value)
            teach.addWidget(holder if label != "D" else window.gate("cross_d", holder))
        line = QHBoxLayout()
        line.addWidget(big_button(window, tr("Nullpunkt hier"), window.teach_origin,
                                  tip=tr("Fräserspitze auf X0/Y0 deines CAM-Programms fahren, dann drücken.")))
        self.origin_label = QLabel("")
        self.origin_label.setObjectName("hint")
        line.addWidget(self.origin_label, 1)
        teach.addLayout(line)
        teach.addStretch()

        form_frame, form_box = card(tr("Angaben"))
        right.addWidget(form_frame)
        form = wrapping_form()
        form_box.addLayout(form)
        self.name = QLineEdit()
        self.number = QLabel("")
        self.code = QSpinBox()
        self.code.setRange(0, 999)
        program_line = QHBoxLayout()
        self.program = QLabel("–")
        self.program.setWordWrap(True)
        program_line.addWidget(self.program, 1)
        program_line.addWidget(big_button(window, tr("Datei wählen …"), window.assign_program))
        form.addRow("Name", self.name)
        form.addRow(tr("Nummer"), self.number)
        form.addRow(tr("QR-Code-Nummer"), self.code)
        self.taught_code = QLabel("")
        self.taught_code.setWordWrap(True)
        form.addRow(tr("QR-Code"), self.taught_code)
        self.form = form
        form.addRow(tr("CNC-Programm"), program_line)

        self.advanced = QCheckBox(tr("Toleranzen und Fahrbereich"))
        form_box.addWidget(self.advanced)
        self.extra = QWidget()
        extra = QGridLayout(self.extra)
        extra.setContentsMargins(0, 0, 0, 0)
        self.fields = {}
        tolerance = wrapping_form()
        for key, label, low, high, suffix in (
                ("distance_tol", tr("Abstandstoleranz"), .01, 5, " mm"), ("residual_tol", tr("Restfehler je Kreuz"), .01, 5, " mm"),
                ("max_angle", tr("Max. Drehung"), .1, 45, " °"), ("max_shift", tr("Max. Verschiebung"), .1, 500, " mm")):
            self.fields[key] = spin(low, high, 1, 3, suffix)
            tolerance.addRow(label, self.fields[key])
        height = wrapping_form()
        for key, label, low, high, suffix in (
                ("nominal_z", tr("Nennhöhe Oberfläche"), -500, 500, " mm"), ("max_z_error", tr("Max. Höhenabweichung"), .01, 50, " mm"),
                ("max_height_span", tr("Max. Höhenspanne"), .01, 50, " mm"),
                ("max_height_residual", tr("Max. Ebenenabweichung"), .01, 50, " mm"), ("max_tilt", tr("Max. Neigung"), .01, 45, " °")):
            self.fields[key] = spin(low, high, 0, 3, suffix)
            height.addRow(label, self.fields[key])
        travel = wrapping_form()
        self.use_limits = QCheckBox(tr("Fahrbereich begrenzen"))
        travel.addRow(self.use_limits)
        self.limit_fields = {}
        for key, label in (("min", "Minimum X/Y/Z"), ("max", "Maximum X/Y/Z")):
            row = QHBoxLayout()
            boxes = [spin(-5000, 5000, 0, 1, "") for _ in range(3)]
            for box in boxes:
                row.addWidget(box)
            self.limit_fields[key] = boxes
            travel.addRow(label, row)
        self.limit_fields["clearance"] = spin(-5000, 5000, 30, 1)
        self.limit_fields["max_feed"] = spin(1, 5000, 500, 0, " mm/min")
        self.limit_fields["margin"] = spin(0, 100, 1, 1)
        travel.addRow(tr("Sichere Z-Höhe"), self.limit_fields["clearance"])
        travel.addRow(tr("Max. Vorschub"), self.limit_fields["max_feed"])
        travel.addRow(tr("Randabstand"), self.limit_fields["margin"])
        # One below the other: side by side the fields were squeezed in smaller windows.
        for row, (title, block) in enumerate(((tr("Toleranzen"), tolerance), (tr("Höhe"), height), (tr("Fahrbereich"), travel))):
            heading = QLabel(title)
            heading.setObjectName("cardtitle")
            heading.setStyleSheet("font-size: 13px; margin-top: 8px;")
            extra.addWidget(heading, 2 * row, 0)
            extra.addLayout(block, 2 * row + 1, 0)
        self.extra.setVisible(False)
        self.advanced.toggled.connect(self.extra.setVisible)
        form_box.addWidget(self.extra)

        buttons = QHBoxLayout()
        right.addLayout(buttons)
        buttons.addWidget(big_button(window, tr("Änderungen speichern"), self.save, primary=True))
        buttons.addStretch()
        buttons.addWidget(more_menu(window, tr("Mehr …"), [
            (tr("Kreuze drucken (PDF)"), window.cross_sheet),
            (tr("Kreuz D entfernen"), window.remove_d, "cross_d"),
            (tr("QR-Codes drucken (PDF)"), window.code_sheet, "labels"),
            (tr("QR-Code entfernen"), window.remove_code, "labels"),
            (tr("QR-Etikett drucken (PDF)"), window.workpiece_sheet, "labels"),
            (tr("QR-Marker als Bild speichern"), window.generate_markers, "labels"),
            (tr("Mit QR-Etikett einlernen"), window.teach, "labels"),
            None,
            (tr("Platte löschen"), window.delete_carrier),
            (tr("Als Text bearbeiten"), window.edit_carrier, "expert"),
        ]))
        right.addStretch()

    def features_changed(self):
        self.show_code(self.window.carriers.get(self.window.tray.currentData()))

    def show_code(self, carrier):
        """A code taught with the camera, or the number of a printed label to type in."""
        code = self.window.plate_code(carrier)
        self.form.setRowVisible(self.code, self.window.has("labels") and code is None)
        self.form.setRowVisible(self.taught_code, code is not None)
        if code is not None:
            self.taught_code.setText(tr("Nr. {}, wird beim Nullen geprüft").format(code.number))

    # -- data -----------------------------------------------------------------------------
    def refresh(self, carriers, current):
        self.list.blockSignals(True)
        self.list.clear()
        for carrier in carriers:
            item = QListWidgetItem(f"{carrier.name}\n{carrier.id} · {tr('eingelernt') if carrier.calibration_tag else tr('neu')}")
            item.setData(Qt.ItemDataRole.UserRole, carrier.id)
            self.list.addItem(item)
            if carrier.id == current:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.show(self.window.carriers.get(current) if not self.window.simulation else
                  next((c for c in carriers if c.id == current), None))

    def select(self, carrier):
        """Follow the plate chosen elsewhere (Fräsen page, QR detection)."""
        self.list.blockSignals(True)
        for row in range(self.list.count()):
            item = self.list.item(row)
            if carrier is not None and item.data(Qt.ItemDataRole.UserRole) == carrier.id:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.show(carrier)

    def selected(self, item, _previous=None):
        if item is not None:
            key = item.data(Qt.ItemDataRole.UserRole)
            self.window.tray.setCurrentIndex(self.window.tray.findData(key))

    def show(self, carrier):
        self.preview.show_carrier(carrier, self.window.spindle_refs.get(carrier.id) if carrier else None)
        self.preview.show_picture(self.window.plate_photo(carrier), self.window.plate_program(carrier))
        enabled = carrier is not None
        for widget in (self.name, self.code, self.advanced):
            widget.setEnabled(enabled)
        if carrier is None:
            self.number.setText("")
            self.program.setText("–")
            return
        self.show_code(carrier)
        self.name.setText(carrier.name)
        self.number.setText(carrier.id)
        self.code.setValue(carrier.marker_ids[0])
        self.program.setText(carrier.program or tr("noch keine Datei"))
        pending = self.window.spindle_refs.get(carrier.id, {})
        for index, label in enumerate(self.teach_labels):
            if index == 3 and index not in pending:
                if len(carrier.references) == 4:
                    gap = ((carrier.references[3][0] - carrier.references[0][0]) ** 2
                           + (carrier.references[3][1] - carrier.references[0][1]) ** 2) ** 0.5
                    label.setText(tr("✓ {:.2f} mm von A").format(gap))
                else:
                    label.setText(tr("optional"))
                continue
            if index in pending:
                x, y = pending[index]
                label.setText(tr("gemerkt X {:.2f} / Y {:.2f}").format(x, y))
            elif carrier.calibration_tag:
                way = tr("Kamera") if carrier.calibration_tag == "kamera" else (
                    tr("Spitze") if carrier.calibration_tag == "spindel" else tr("Etikett"))
                if index == 0:
                    label.setText(tr("✓ mit {}").format(way))
                else:
                    gap = ((carrier.references[index][0] - carrier.references[0][0]) ** 2
                           + (carrier.references[index][1] - carrier.references[0][1]) ** 2) ** 0.5
                    label.setText(tr("✓ {:.2f} mm von A").format(gap))
            else:
                label.setText(tr("offen"))
        x, y = (carrier.origin[0] - carrier.references[0][0], carrier.origin[1] - carrier.references[0][1])
        self.origin_label.setText(tr("{:+.2f} / {:+.2f} mm von A").format(x, y) if carrier.calibration_tag else tr("offen"))
        for key, widget in self.fields.items():
            widget.setValue(getattr(carrier, key))
        self.use_limits.setChecked(bool(carrier.limits))
        limits = carrier.limits or {"minimum": [0, 0, 0], "maximum": [600, 400, 80], "clearance": 30,
                                    "max_feed": 500, "margin": 1}
        for box, value in zip(self.limit_fields["min"], limits["minimum"]):
            box.setValue(value)
        for box, value in zip(self.limit_fields["max"], limits["maximum"]):
            box.setValue(value)
        for key in ("clearance", "max_feed", "margin"):
            self.limit_fields[key].setValue(limits[key])

    def save(self):
        self.window.real_carrier_mode()
        old = self.window.carrier()
        ids = list(old.marker_ids)
        code = self.code.value()
        if code != ids[0]:
            if code in ids:
                ids.remove(code)
                ids.insert(0, code)
            else:
                ids[0] = code
        values = {key: widget.value() for key, widget in self.fields.items()}
        limits = {}
        if self.use_limits.isChecked():
            limits = {"minimum": [b.value() for b in self.limit_fields["min"]],
                      "maximum": [b.value() for b in self.limit_fields["max"]],
                      "clearance": self.limit_fields["clearance"].value(),
                      "max_feed": self.limit_fields["max_feed"].value(),
                      "margin": self.limit_fields["margin"].value(),
                      "keepouts": old.limits.get("keepouts", []) if old.limits else []}
        name = self.name.text().strip()
        if not name:
            raise ValueError(tr("Name eintragen"))
        self.window.save_carrier(replace(old, name=name, marker_ids=ids, limits=limits, **values), old.id)
        self.window.saved(tr("Platte „{}“ gespeichert").format(name))

    def new_plate(self):
        window = self.window
        window.real_carrier_mode()
        number, ok = QInputDialog.getText(self, tr("Neue Platte"), tr("Nummer der Platte, z. B. P-0001"))
        if not ok or not number.strip():
            return
        number = number.strip()
        if number in window.carriers:
            raise ValueError(tr("Diese Nummer gibt es schon"))
        name, ok = QInputDialog.getText(self, tr("Neue Platte"), tr("Name, z. B. Frontplatte"), text=tr("Platte {}").format(
                number))
        if not ok:
            return
        carrier = Carrier(id=number, name=name.strip() or tr("Platte {}").format(number), dimensions=[100.0, 100.0],
                          marker_ids=window.free_marker_ids(), references=[[0.0, 0.0], [0.0, 100.0], [100.0, 0.0]],
                          origin=[0.0, 0.0], program="", limits={}, height_positions=[], calibration_tag="")
        window.save_carrier(carrier)
        window.status(tr("Platte {} angelegt. Jetzt „Mit Kamera einlernen“ drücken.").format(number))


# key: (label, tooltip, decimals, unit, functions that use it; none = always)
LINK_FIELDS = {
    "jog_feed": (tr("Tempo Steuerkreuz"), "", 0, " mm/min", ()),
    "camera_feed": (tr("Tempo bei Kamerafahrten"), tr("So schnell fährt die Maschine beim Nullen und Kalibrieren."),
                    0, " mm/min", ()),
    "max_stretch": (tr("Max. Abweichung beim Nullen"),
                    tr("So viel dürfen die Abstände der Kreuze vom Einlernen abweichen. 0,3 % sind 1 mm auf 330 mm. Die "
                       "App gleicht es im Programm aus. Ein hoher Wert übersieht falsche Kreuze und Schrittverlust."),
                    2, " %", ()),
    "probe_travel": (tr("Antastweg"), tr("So weit fährt Z beim Antasten höchstens nach unten."), 0, " mm", ("touch_plate",)),
    "probe_feed": (tr("Antasttempo"), "", 0, " mm/min", ("touch_plate",)),
    "probe_slow_feed": (tr("Antasttempo beim zweiten Mal"), "", 0, " mm/min", ("touch_plate",)),
    "surface_step": (tr("Rasterabstand"), tr("Abstand der Punkte beim Abtasten der Oberfläche."), 0, " mm", ("surface",)),
    "surface_height": (tr("Fahrhöhe beim Abtasten"), tr("So hoch über der Tastfläche fährt der Fräser von Punkt zu "
                                                    "Punkt."),
                       1, " mm", ("surface",)),
    "surface_reach": (tr("Größte Höhenabweichung"), tr("Liegt ein Punkt weiter neben Z0, bricht das Abtasten ab."), 1, " mm",
                      ("surface",)),
    "check_height": (tr("Höhe bei „Nullpunkt prüfen“"), tr("So hoch über Z0 hält der Fräser an."), 1, " mm", ("sender",)),
    "enter_hold": (tr("Enter halten zum Starten"), "", 1, " s", ("sender",)),
    "switch_tolerance": (tr("Toleranz Endschalter"), tr("Weicht der Endschalter stärker ab, gilt das als "
                                                    "Schrittverlust."),
                         2, " mm", ("end_switches",)),
    "timeout": (tr("Antwortzeit"), tr("So lange wartet die App auf eine Antwort der Steuerung."), 1, " s", ("expert",)),
    "move_timeout": (tr("Max. Fahrzeit"), tr("Längste erlaubte Dauer einer Fahrt."), 0, " s", ("expert",)),
    "measurement_max_age": (tr("Einmessung gültig"), tr("Danach muss die Platte neu genullt werden."), 0, " s", ("expert",)),
}


class SettingsPage(QWidget):
    """Machine, functions and camera as forms."""

    def __init__(self, window):
        super().__init__()
        self.window = window
        root = QHBoxLayout(self)
        left = QVBoxLayout()
        root.addLayout(left, 1)
        frame, machine = card(tr("Steuerung"))
        left.addWidget(frame)
        self.link = LinkForm(window.link_cfg)
        machine.addWidget(self.link)
        self.link_form = wrapping_form()
        machine.addLayout(self.link_form)
        self.numbers = {}
        for key, (label, tip, decimals, unit, _) in LINK_FIELDS.items():
            low, high, _ = LINK_RANGES[key]
            self.numbers[key] = spin(low, high, low, decimals, unit)
            self.numbers[key].setToolTip(tip)
            self.link_form.addRow(label, self.numbers[key])
        self.sides = {}
        for axis in "xy":
            box = QComboBox()
            box.addItem(tr("links (X−)") if axis == "x" else tr("vorn (Y−)"), -1)
            box.addItem(tr("rechts (X+)") if axis == "x" else tr("hinten (Y+)"), 1)
            box.setToolTip(tr("Auf welcher Seite der Maschine sitzt der Endschalter?"))
            self.sides[axis] = box
            self.link_form.addRow(tr("Endschalter {}").format(axis.upper()), box)
        self.manual_spindle = QCheckBox(tr("Spindel wird von Hand eingeschaltet"))
        self.manual_spindle.setToolTip(tr("Vor dem Start daran erinnern"))
        self.link_form.addRow(self.manual_spindle)
        self.beside = QCheckBox(tr("Ausgerichtetes Programm neben die Originaldatei legen"))
        self.beside.setToolTip(tr("Sonst liegt es nur im Datenordner der App."))
        self.link_form.addRow(self.beside)
        machine.addWidget(big_button(window, tr("Speichern"), self.save_link, primary=True))
        machine.addWidget(more_menu(window, tr("Mehr …"), [
            (tr("Als Text bearbeiten"), lambda: window.edit_settings(False), "expert")]))
        frame, language = card("Sprache · Language", tr("Gilt ab dem nächsten Start."))
        left.addWidget(frame)
        self.language = QComboBox()
        for code, title in i18n.LANGUAGES.items():
            self.language.addItem(title, code)
        self.language.setCurrentIndex(self.language.findData(i18n.language))
        self.language.activated.connect(self.save_language)
        language.addWidget(self.language)
        left.addStretch()

        right = QVBoxLayout()
        root.addLayout(right, 1)
        frame, functions = card(tr("Funktionen"), tr("Was du nicht brauchst, blendet die App aus."))
        right.addWidget(frame)
        self.features = FeatureForm(window.features, columns=2, changed=self.save_features)
        functions.addWidget(self.features)
        camera_frame, camera = card(tr("Kamera"), tr("Die Kamera selbst wählst du oben rechts."))
        right.addWidget(camera_frame)
        form = wrapping_form()
        camera.addLayout(form)
        self.resolution = QComboBox()
        for w, h in ((1920, 1080), (1280, 720), (2560, 1440), (3840, 2160), (640, 480)):
            self.resolution.addItem(f"{w} × {h}", (w, h))
        self.fps = QSpinBox()
        self.fps.setRange(1, 120)
        self.backend = QComboBox()
        for value, text in ({"ANY": tr("automatisch")} | BACKENDS.get(sys.platform, {})).items():
            self.backend.addItem(text, value)
        self.frames = QSpinBox()
        self.frames.setRange(3, 25)
        self.min_focus = spin(0, 1e5, 12, 1, "")
        self.height_tol = spin(.005, 1, .08, 3)
        self.settle = spin(0, 5, .6, 2, " s")
        form.addRow(tr("Auflösung"), self.resolution)
        form.addRow(tr("Bilder pro Sekunde"), self.fps)
        form.addRow(tr("Treiber"), self.backend)
        form.addRow(tr("Bilder pro Messung"), self.frames)
        form.addRow(tr("Mindest-Schärfe"), self.min_focus)
        form.addRow(tr("Höhentoleranz"), self.height_tol)
        form.addRow(tr("Ruhezeit nach dem Fahren"), self.settle)
        self.rotation = QComboBox()
        for degrees, text in ((0, tr("0° (wie geliefert)")), (90, tr("90° rechts herum")), (180, "180°"),
                              (270, tr("90° links herum"))):
            self.rotation.addItem(text, degrees)
        self.mirror = QCheckBox(tr("Bild spiegeln (links ↔ rechts)"))
        form.addRow(tr("Bild drehen"), self.rotation)
        form.addRow("", self.mirror)
        self.eco = QCheckBox(tr("Sparmodus für langsame Rechner"))
        self.eco.setToolTip(tr("Weniger Bilder pro Sekunde, vor allem während ein Programm läuft. Die Messung "
                               "bleibt gleich genau."))
        form.addRow("", self.eco)
        self.rotation.setToolTip(tr("Ändert nur die Anzeige und wirkt sofort."))
        self.mirror.setToolTip(tr("Ändert nur die Anzeige und wirkt sofort."))
        self.rotation.currentIndexChanged.connect(self.view_changed)
        self.mirror.toggled.connect(self.view_changed)
        cameras_label = QLabel(tr("Kameras zur Auswahl"))
        cameras_label.setWordWrap(True)
        camera.addWidget(cameras_label)
        self.camera_list = QListWidget()
        self.camera_list.setMaximumHeight(120)
        camera.addWidget(self.camera_list)
        camera.addWidget(big_button(window, tr("Speichern"), self.save_camera, primary=True))
        camera.addWidget(more_menu(window, tr("Mehr …"), [
            (tr("Als Text bearbeiten"), lambda: window.edit_settings(True), "expert")]))
        right.addStretch()
        self.load()

    def features_changed(self):
        window = self.window
        for key, (_, _, _, _, needs) in LINK_FIELDS.items():
            self.link_form.setRowVisible(self.numbers[key], all(map(window.has, needs)))
        for box in self.sides.values():
            self.link_form.setRowVisible(box, window.has("end_switches"))
        self.link_form.setRowVisible(self.manual_spindle, window.has("sender"))
        self.features.show_usable(window)

    def load(self):
        link, cam = self.window.link_cfg, self.window.camera_cfg
        self.link.load(link)
        for key, field in self.numbers.items():
            field.setValue(link[key])
        for axis, box in self.sides.items():
            box.setCurrentIndex(box.findData(link[f"switch_side_{axis}"]))
        self.manual_spindle.setChecked(link["manual_spindle"])
        self.beside.setChecked(link["beside_source"])
        self.features.load(self.window.features)
        index = self.resolution.findData((cam["width"], cam["height"]))
        if index < 0:
            self.resolution.addItem(f"{cam['width']} × {cam['height']}", (cam["width"], cam["height"]))
            index = self.resolution.count() - 1
        self.resolution.setCurrentIndex(index)
        self.fps.setValue(cam["fps"])
        self.backend.setCurrentIndex(max(0, self.backend.findData(cam["backend"])))
        self.frames.setValue(cam["frames"])
        self.min_focus.setValue(cam["min_focus"])
        self.height_tol.setValue(cam["height_tolerance"])
        self.settle.setValue(cam["settle_time"])
        self.loading = True
        self.rotation.setCurrentIndex(max(0, self.rotation.findData(cam["display_rotation"])))
        self.mirror.setChecked(cam["display_mirror"])
        self.eco.setChecked(cam["eco"])
        self.loading = False
        self.show_cameras()

    def view_changed(self, *_):
        if getattr(self, "loading", False):
            return
        # Not through guard: turning the view is allowed while the machine or the camera is busy.
        try:
            self.window.set_display(self.rotation.currentData(), self.mirror.isChecked())
        except ValueError as error:
            self.window.status(str(error))

    def show_cameras(self):
        cam = self.window.camera_cfg
        names = list(dict.fromkeys([name for _, name in self.window.devices] + list(cam["hidden"])))
        self.camera_list.clear()
        for name in names:
            item = QListWidgetItem(name + (tr(" · gerade gewählt") if name == cam["device_name"] else ""))
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked if name in cam["hidden"] else Qt.CheckState.Checked)
            self.camera_list.addItem(item)

    def save_link(self):
        values = self.link.values() | {key: field.value() for key, field in self.numbers.items()}
        values |= {f"switch_side_{axis}": box.currentData() for axis, box in self.sides.items()}
        values |= {"manual_spindle": self.manual_spindle.isChecked(), "beside_source": self.beside.isChecked()}
        self.window.apply_settings(False, self.window.link_cfg | values)
        self.window.saved()

    def save_features(self):
        """Counts at once. Refused while a program runs, because the page of it could vanish."""
        window = self.window
        if window.program_running() or window.job is not None:
            self.features.load(window.features)
            window.status(tr("Gerade nicht möglich, die Maschine arbeitet."))
            return
        window.set_features(self.features.values())

    def save_language(self, *_):
        code = self.language.currentData()
        save_language(self.window.directory, code)
        self.window.saved({"de": "Sprache: Deutsch, ab dem nächsten Start.",
                            "en": "Language: English, from the next start."}[code])

    def save_camera(self):
        width, height = self.resolution.currentData()
        values = {"width": width, "height": height, "fps": self.fps.value(), "backend": self.backend.currentData(),
                  "frames": self.frames.value(), "min_focus": self.min_focus.value(),
                  "height_tolerance": self.height_tol.value(), "settle_time": self.settle.value(),
                  "display_rotation": self.rotation.currentData(), "display_mirror": self.mirror.isChecked(),
                  "eco": self.eco.isChecked(),
                  "hidden": [self.camera_list.item(i).data(Qt.ItemDataRole.UserRole)
                             for i in range(self.camera_list.count())
                             if self.camera_list.item(i).checkState() == Qt.CheckState.Unchecked]}
        if self.window.camera_cfg["device_name"] in values["hidden"]:
            raise ValueError(tr("Die gerade gewählte Kamera kann nicht ausgeblendet werden. Erst oben eine andere "
                                "wählen."))
        self.window.apply_settings(True, self.window.camera_cfg | values)
        self.window.saved()
