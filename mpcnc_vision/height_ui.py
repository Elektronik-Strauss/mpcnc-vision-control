"""Operator-entered probing values in a shared machine datum."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHeaderView, QHBoxLayout,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .height import analyze, DemoHeight
from .i18n import tr
from .widgets import button, HeightMap, note


class HeightPanel(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.surface = None
        self.measured_for = None
        self.positions = []
        layout = QVBoxLayout(self)
        intro = note(tr("Platte nullen, dann jeden Punkt antasten und die Z-Höhe der Oberfläche eintragen."))
        intro.setObjectName("hint")
        layout.addWidget(intro)
        line = QHBoxLayout()
        layout.addLayout(line)
        self.mode = QComboBox()
        for mode, title in (("single", tr("Einzelpunkt")), ("plane", tr("Ebene")), ("grid", tr("Raster"))):
            self.mode.addItem(title, mode)
        self.mode.setToolTip(tr("Einzelpunkt: nur am Nullpunkt. Ebene und Raster: Punkte aus den Plattendaten."))
        self.mode.currentTextChanged.connect(self.invalidate)
        line.addWidget(self.mode)
        line.addWidget(button(tr("1  Messpunkte holen"), lambda: window.guard(self.prepare)))
        if window.simulation:
            line.addWidget(button(tr("Demo-Werte"), lambda: window.guard(self.demo_values)))
        evaluate = button(tr("2  Auswerten"), lambda: window.guard(self.evaluate))
        evaluate.setObjectName("primary")
        line.addWidget(evaluate)
        line.addStretch()
        self.checked = QCheckBox(tr("Spindel aus, Werte geprüft"))
        self.checked.toggled.connect(self.invalidate)
        layout.addWidget(self.checked)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels((tr("Maschine X in mm"), tr("Maschine Y in mm"), tr("Oberfläche Z in mm")))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.itemChanged.connect(self.invalidate)
        layout.addWidget(self.table)
        self.status = note("")
        layout.addWidget(self.status)
        self.map = HeightMap()
        layout.addWidget(self.map)

    def invalidate(self, *_):
        self.surface = None
        self.measured_for = None
        self.map.surface = None
        self.map.update()
        self.status.setText("")
        if getattr(self.window, "height", None) is self:
            self.window.update_summary()

    def prepare(self):
        carrier = self.window.carrier()
        measurement = self.window.require_measurement()
        if self.mode.currentData() == "single":
            self.positions = [measurement.alignment.origin]
        else:
            if not carrier.height_positions:
                raise ValueError(tr("Für diese Platte sind keine Messpunkte hinterlegt (Platten, Mehr, Als Text "
                                    "bearbeiten: height_positions)"))
            # Offsets are relative to the selected fixture zero. Transform to machine XY.
            import numpy as np
            angle = np.deg2rad(measurement.alignment.angle)
            rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
            center = np.asarray(measurement.alignment.origin)
            self.positions = [tuple(np.round(center + rotation @ p, 3)) for p in carrier.height_positions]
        self.checked.setChecked(False)
        self.origin = measurement.alignment.origin
        self.token = measurement.token
        self.table.setRowCount(len(self.positions))
        for index, point in enumerate(self.positions):
            for column, value in enumerate((*point, "")):
                item = QTableWidgetItem(f"{value:.3f}" if column < 2 else value)
                if column < 2:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(index, column, item)
        self.invalidate()

    def demo_values(self):
        if not self.window.simulation or not self.positions:
            raise ValueError(tr("Zuerst Messpunkte holen"))
        for index, point in enumerate(self.positions):
            self.table.item(index, 2).setText(f"{DemoHeight().measure(*point):.3f}")
        self.checked.setChecked(True)

    def evaluate(self):
        measurement = self.window.require_measurement()
        if not self.checked.isChecked() or not self.positions or self.token != measurement.token:
            raise ValueError(tr("Messpunkte holen, Werte eintragen und den Haken setzen"))
        carrier = self.window.carrier()
        points = [(*xy, float(self.table.item(i, 2).text().replace(",", ".")))
                  for i, xy in enumerate(self.positions)]
        # A rotated rectangular raster is a Cartesian raster in the carrier frame.
        raster = self.mode.currentData() == "grid"
        if raster:
            local = [(*xy, point[2]) for xy, point in zip(carrier.height_positions, points)]
        result = analyze(local if raster else points, self.mode.currentData(),
                         (0, 0) if raster else self.origin,
                         carrier.max_height_span, carrier.max_height_residual, carrier.max_tilt,
                         carrier.nominal_z, carrier.max_z_error)
        self.surface = result
        self.measured_for = measurement.token
        self.map.surface = result
        self.map.update()
        status = tr("innerhalb der Toleranzen") if result.accepted else tr("außerhalb der Toleranzen")
        self.status.setText(tr("{} · Neigung {:.2f}° · Spanne {:.2f} mm · Abweichung {:.2f} mm · Oberfläche am "
                               "Nullpunkt Z {:.3f}").format(
                               status, result.tilt_deg, result.span, result.max_residual, result.zero_z))
        self.window.update_summary()

