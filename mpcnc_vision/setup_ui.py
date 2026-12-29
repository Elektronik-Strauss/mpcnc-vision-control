"""Choosing controller and functions: shown at the first start and from the settings page."""
import sys

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from .devices import list_ports
from .features import FEATURES
from .widgets import info

CONTROLLER_NAMES = {
    "grbl": ("GRBL, grblHAL, FluidNC", "Arduino, ESP32 und andere Steuerungen mit GRBL 1.1. Die App fährt selbst."),
    "marlin": ("Marlin", "3D-Drucker-Steuerungen mit Marlin 1.1.9 oder 2.x. Die App fährt selbst."),
    "estlcam": ("Estlcam (Windows)", "Die App liest die Positionsanzeige. Du fährst selbst in Estlcam."),
    "manual": ("Andere Steuerung", "Mach3, LinuxCNC, UCCNC und alle anderen. Du fährst selbst und tippst die Position ein."),
}
STREAMING = ("grbl", "marlin")
BAUDS = (115200, 250000, 500000, 230400, 57600, 38400, 19200, 9600)


class LinkForm(QWidget):
    """Controller, port and speed. Used by the setup window and the settings page."""

    def __init__(self, link):
        super().__init__()
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        self.controller = QComboBox()
        for key, (title, tip) in CONTROLLER_NAMES.items():
            if key == "estlcam" and sys.platform != "win32" and link["controller"] != key:
                continue
            self.controller.addItem(title, key)
            self.controller.setItemData(self.controller.count() - 1, tip, 3)      # tooltip
        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.lineEdit().setPlaceholderText("automatisch")
        self.port.setToolTip("USB-Anschluss oder Netzwerkadresse, z. B. 192.168.0.20:23")
        self.port.setMinimumContentsLength(14)
        self.port_row = QWidget()
        line = QHBoxLayout(self.port_row)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.port, 1)
        search = QPushButton("Suchen")
        search.clicked.connect(self.scan)
        line.addWidget(search)
        self.baud = QComboBox()
        self.baud.setToolTip("GRBL 115200, Marlin meist 115200 oder 250000. Im Netzwerk ohne Bedeutung.")
        for value in BAUDS:
            self.baud.addItem(str(value), value)
        self.allow = QCheckBox("Die App darf die Maschine bewegen")
        self.hint = QLabel()
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        form.addRow("Steuerung", self.controller)
        form.addRow("", self.hint)
        form.addRow("Anschluss", self.port_row)
        form.addRow("Baudrate", self.baud)
        form.addRow("", self.allow)
        self.form = form
        self.controller.currentIndexChanged.connect(self.changed)
        self.load(link)

    def load(self, link):
        self.controller.setCurrentIndex(max(0, self.controller.findData(link["controller"])))
        if self.baud.findData(link["baud"]) < 0:
            self.baud.addItem(str(link["baud"]), link["baud"])
        self.baud.setCurrentIndex(self.baud.findData(link["baud"]))
        self.port.setEditText(link["port"])
        self.allow.setChecked(link["allow_real_writes"])
        self.changed()

    def changed(self, *_):
        key = self.controller.currentData()
        self.hint.setText(CONTROLLER_NAMES[key][1])
        for widget in (self.port_row, self.baud, self.allow):
            self.form.setRowVisible(widget, key in STREAMING)

    def scan(self):
        current = self.port.currentText().strip()
        self.port.clear()
        for device, text in list_ports():
            self.port.addItem(device, device)
            self.port.setItemData(self.port.count() - 1, text, 3)
        self.port.setEditText(current or self.port.itemText(0))

    def values(self):
        return {"controller": self.controller.currentData(), "port": self.port.currentText().strip(),
                "baud": self.baud.currentData(), "allow_real_writes": self.allow.isChecked()}


class FeatureForm(QWidget):
    def __init__(self, features, columns=1, changed=None):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        self.boxes = {}
        for index, (key, (title, tip, _)) in enumerate(FEATURES.items()):
            box = QCheckBox(title)
            box.setToolTip(tip)
            box.setChecked(features[key])
            if changed:
                box.toggled.connect(lambda _on: changed())
            line = QHBoxLayout()
            line.addWidget(box)
            line.addWidget(info(tip))
            line.addStretch()
            grid.addLayout(line, index // columns, index % columns)
            self.boxes[key] = box

    def load(self, features):
        for key, box in self.boxes.items():
            box.blockSignals(True)
            box.setChecked(features[key])
            box.blockSignals(False)

    def show_usable(self, window):
        """Grey out what the chosen controller cannot do or what needs another function."""
        for key, box in self.boxes.items():
            box.setEnabled(window.usable(key))

    def values(self):
        return {key: box.isChecked() for key, box in self.boxes.items()}


class SetupDialog(QDialog):
    def __init__(self, window, first=False):
        super().__init__(window)
        from .pages import card
        self.window = window
        self.setWindowTitle("Einrichtung")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        frame, box = card("Womit steuerst du deine Maschine?")
        layout.addWidget(frame)
        self.link = LinkForm(window.link_cfg | ({"allow_real_writes": True} if first else {}))
        box.addWidget(self.link)
        frame, box = card("Was möchtest du benutzen?")
        layout.addWidget(frame)
        self.features = FeatureForm(window.features, columns=2)
        box.addWidget(self.features)
        text = QLabel("Alles lässt sich später unter „Einstellungen“ ändern.")
        text.setObjectName("hint")
        layout.addWidget(text)
        line = QHBoxLayout()
        layout.addLayout(line)
        line.addStretch()
        done = QPushButton("Fertig")
        done.setObjectName("primary")
        done.setDefault(True)
        done.clicked.connect(lambda: window.guard(self.finish))
        line.addWidget(done)
        self.link.scan()

    def finish(self):
        self.window.apply_settings(False, self.window.link_cfg | self.link.values(), self.features.values())
        self.accept()
