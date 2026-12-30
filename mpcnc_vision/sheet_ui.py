"""Create a plate together with its printable label in one step."""
import re

from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QLineEdit, QVBoxLayout)

from .i18n import tr
from .printout import sheet_layout, write_print_pack
from .store import Carrier
from .widgets import button, note


class WorkpieceSheetDialog(QDialog):
    def __init__(self, window, carrier=None):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(tr("QR-Etikett drucken"))
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.addWidget(note(
            tr("Legt die Platte an und erzeugt ein Etikett zum Aufkleben, an dem die App sie erkennt.")))
        form = QFormLayout()
        layout.addLayout(form)
        sheet = carrier.sheet if carrier else {}
        self.number = QLineEdit(carrier.id if carrier else "")
        self.number.setPlaceholderText("z. B. P-0001")
        self.name = QLineEdit(carrier.name if carrier else "")
        self.name.setPlaceholderText(tr("optional, z. B. Frontplatte"))
        self.width = self.spin(60, 174, sheet.get("width", 150))
        self.height = self.spin(60, 215, sheet.get("height", 110))
        self.code = self.spin(10, 50, sheet.get("code_mm", 16))
        form.addRow(tr("Nummer"), self.number)
        form.addRow("Name", self.name)
        form.addRow(tr("Breite in mm"), self.width)
        form.addRow(tr("Höhe in mm"), self.height)
        form.addRow(tr("Markergröße in mm"), self.code)
        self.code.setToolTip(tr("16 mm ist so groß wie ein Kreuz. Erkennt die Kamera den Code nicht, größer drucken."))
        layout.addWidget(button(tr("PDF speichern"), lambda: window.guard(self.create)))
        self.carrier = carrier

    @staticmethod
    def spin(low, high, value):
        widget = QDoubleSpinBox()
        widget.setRange(low, high)
        widget.setDecimals(0)
        widget.setValue(value)
        return widget

    def create(self):
        number = self.number.text().strip()
        if not number:
            raise ValueError(tr("Nummer eintragen"))
        width, height, code = self.width.value(), self.height.value(), self.code.value()
        _, rings, _ = sheet_layout(width, height, code)
        existing = self.window.carriers.get(number)
        ids = existing.marker_ids if existing else self.window.free_marker_ids()
        name = self.name.text().strip() or tr("Platte {}").format(number)
        safe = re.sub(r"[^\w.-]+", "_", number)
        path, _ = QFileDialog.getSaveFileName(self, tr("Etikett speichern"), tr("Etikett-{}.pdf").format(safe), "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        sheet = {"width": width, "height": height, "code_mm": code, "references": rings, "origin": [0.0, 0.0]}
        write_print_pack(path, {"number": number, "name": name, "marker_ids": ids,
                                "width": width, "height": height, "code_mm": code})
        base = existing.__dict__.copy() if existing else {
            "program": "", "limits": {}, "height_positions": [], "nests": {}}
        base.update(id=number, name=name, dimensions=[width, height], marker_ids=list(ids), references=rings,
                    origin=[0.0, 0.0], calibration_tag="", sheet=sheet, precision=True)
        self.window.save_carrier(Carrier(**base), existing.id if existing else None)
        self.window.refresh_carriers(number)
        self.window.saved(tr("Etikett gespeichert und Platte „{}“ angelegt. Mit 100 % drucken.").format(name))
        self.accept()
