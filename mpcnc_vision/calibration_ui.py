"""Calibration assistant with explicit fit, control and repeat inputs."""
from dataclasses import dataclass
import csv
from pathlib import Path

from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QInputDialog,
                               QMessageBox, QPushButton, QVBoxLayout)

from .camera import read_image
from .geometry import LensCheckError, fit_intrinsics, fit_plane, plane_diagnostics
from .i18n import tr
from .widgets import button, note


def load_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, delimiter=";")
        header = next(reader, None)
        if header != ["u", "v", "ziel_x", "ziel_y", "spindel_x", "spindel_y"]:
            raise ValueError(tr("CSV-Kopfzeile ungültig: {}").format(path))
        return [[float(cell.replace(",", ".")) for cell in row] for row in reader if row]


@dataclass
class PlaneInput:
    height: float
    fit: str
    check: str
    repeat: str
    tolerance: float
    repeat_limit: float

    def calculate(self):
        return fit_plane(self.height, load_rows(self.fit), load_rows(self.check),
                         load_rows(self.repeat), self.tolerance, self.repeat_limit)


class PlaneDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Messebene aus CSV-Dateien"))
        self.setMinimumWidth(580)
        layout = QVBoxLayout(self)
        layout.addWidget(note(tr("Spalten: u;v;ziel_x;ziel_y;spindel_x;spindel_y mit entzerrten Pixeln und "
                                 "Maschinenkoordinaten in mm.")))
        form = QFormLayout()
        layout.addLayout(form)
        self.height = QDoubleSpinBox()
        self.height.setRange(0, 2000)
        self.height.setDecimals(3)
        self.tol = QDoubleSpinBox()
        self.repeat = QDoubleSpinBox()
        for spin in (self.tol, self.repeat):
            spin.setDecimals(3)
            spin.setRange(.005, .100)
            spin.setValue(.100)
        form.addRow(tr("Messabstand in mm"), self.height)
        form.addRow(tr("Max. Kontrollfehler in mm"), self.tol)
        form.addRow(tr("Max. Streuung in mm"), self.repeat)
        self.paths = {}
        for key, label in (("fit", tr("Mindestens 6 Messpunkte")), ("check", tr("Mindestens 3 Kontrollpunkte")),
                           ("repeat", tr("Mindestens 3 Wiederholungen"))):
            form.addRow(label, button(tr("CSV wählen"), lambda _=False, k=key: self.select(k)))
        layout.addWidget(button(tr("Berechnen"), self.verify))
        self.result = None

    def select(self, key):
        path, _ = QFileDialog.getOpenFileName(self, tr("Messdaten wählen"), filter="CSV (*.csv)")
        if path:
            sender = self.sender()
            if isinstance(sender, QPushButton):
                sender.setText(path)
            self.paths[key] = path

    def verify(self):
        if len(self.paths) != 3:
            QMessageBox.warning(self, tr("Kalibrierung"), tr("Bitte alle drei Messdateien wählen."))
            return
        self.result = PlaneInput(self.height.value(), **self.paths,
                                 tolerance=self.tol.value(), repeat_limit=self.repeat.value())
        self.accept()


def intrinsics_inputs(parent):
    rows, ok = QInputDialog.getInt(parent, tr("Linse"), tr("Innere Ecken pro Reihe"), 9, 3, 30)
    if not ok:
        return None
    cols, ok = QInputDialog.getInt(parent, tr("Linse"), tr("Innere Ecken pro Spalte"), 6, 3, 30)
    if not ok:
        return None
    size, ok = QInputDialog.getDouble(parent, tr("Linse"), tr("Quadratseite in mm, nachgemessen"), 20, .1, 200, 3)
    if not ok:
        return None
    paths, _ = QFileDialog.getOpenFileNames(parent, tr("Mindestens 10 Bilder aus verschiedenen Lagen"),
                                            filter=tr("Bilder (*.png *.jpg *.jpeg *.bmp)"))
    if not paths:
        return None

    def run():
        try:
            return fit_intrinsics([read_image(path) for path in paths], rows, cols, size)
        except LensCheckError as error:
            names = ", ".join(Path(paths[index]).name for index in error.bad if index < len(paths))
            raise ValueError(tr("{}\n\nBetroffene Dateien: {}").format(error, names) if names else str(error)) from error
    return run


def calibration_summary(data):
    intrinsic = data.get("intrinsics")
    if not intrinsic:
        return tr("Noch nicht kalibriert.")
    lines = [tr("Linse {} × {} · Fit {:.3f} px RMS · Kontrolle {:.3f} px RMS").format(
                intrinsic['size'][0], intrinsic['size'][1], intrinsic['rms_px'], intrinsic['control_rms_px'])]
    for plane in sorted(data["planes"], key=lambda item: item["z"]):
        offset, angle, scale = plane_diagnostics(plane, intrinsic["size"])
        prefix = tr("Maschinen-Z ") if plane.get("method") == "geführt" else ""
        lines.append(tr("{}{:.3f} mm · Offset Bildmitte {:+.3f} / {:+.3f} mm · Pixel-X {:+.3f}° · {:.5f} mm/px\n"
                        "Kontrolle {:.3f}, Offset {:.3f}, Wiederholspanne {:.3f} mm").format(
                        prefix, plane['z'], offset[0], offset[1], angle, scale, plane['control_mm'],
                        plane['offset_mm'], plane['repeat_mm']))
    return "\n\n".join(lines)

