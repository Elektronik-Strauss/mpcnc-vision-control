"""Questions of attended controllers (see controllers/attended.py) as small windows."""
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QApplication, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)


def place(target):
    return "   ".join(f"{axis} {value:.2f}" for axis, value in target.items())


def command(target):
    return "G90 G0 " + " ".join(f"{axis}{value:.2f}" for axis, value in target.items())


class OperatorDialog(QDialog):
    TEXTS = {"position": "Welche Position zeigt deine Steuerung?",
             "move": "Fahre die Maschine genau auf diese Position:",
             "zero": "Fahre genau auf diese Position und setze X und Y dort auf 0:",
             "zero_z": "Setze Z in deiner Steuerung bei dieser Anzeige auf 0:"}
    DONE = {"position": "Übernehmen", "move": "Steht dort", "zero": "Genullt", "zero_z": "Genullt"}

    def __init__(self, parent, request):
        super().__init__(parent)
        self.setWindowTitle("Steuerung")
        self.setMinimumWidth(420)
        self.answer = None
        kind = request["kind"]
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.TEXTS[kind]))
        self.fields = []
        if kind == "position":
            form = QFormLayout()
            layout.addLayout(form)
            for axis, value in zip("XYZ", request["last"]):
                field = QDoubleSpinBox()
                field.setRange(-9999, 9999)
                field.setDecimals(3)
                field.setSuffix(" mm")
                field.setValue(value)
                form.addRow(axis, field)
                self.fields.append(field)
            self.fields[0].selectAll()
        else:
            target = QLabel(place(request["target"]))
            target.setObjectName("xyz")
            target.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(target)
            if request.get("note"):
                note = QLabel(f"⚠ {request['note']}")
                note.setWordWrap(True)
                layout.addWidget(note)
        line = QHBoxLayout()
        layout.addLayout(line)
        if kind in ("move", "zero"):
            copy = QPushButton("Als G-Code kopieren")
            copy.setToolTip("Zum Einfügen in die Befehlszeile (MDI) deiner Steuerung")
            copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(command(request["target"])))
            line.addWidget(copy)
        line.addStretch()
        cancel = QPushButton("Abbrechen")
        cancel.clicked.connect(self.reject)
        line.addWidget(cancel)
        done = QPushButton(self.DONE[kind])
        done.setObjectName("primary")
        done.setDefault(True)
        done.clicked.connect(self.accept)
        line.addWidget(done)

    def accept(self):
        self.answer = tuple(field.value() for field in self.fields) if self.fields else True
        super().accept()


class OperatorBridge(QObject):
    """Called in the worker thread, asks in the window thread and waits for the answer."""
    asked = Signal(object, object)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.closed = False
        self.asked.connect(self._show, Qt.ConnectionType.QueuedConnection)

    def __call__(self, request):
        box = {"done": threading.Event(), "answer": None}
        self.asked.emit(request, box)
        while not box["done"].wait(0.2):
            if self.closed:
                return None
        return box["answer"]

    def _show(self, request, box):
        try:
            active = QApplication.activeWindow()
            dialog = OperatorDialog(active or self.window, request)
            dialog.exec()
            box["answer"] = dialog.answer
        finally:
            box["done"].set()
