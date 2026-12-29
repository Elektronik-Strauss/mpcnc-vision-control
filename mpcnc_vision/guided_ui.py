"""Guided calibration dialogs: chessboard capture in the app and camera-to-spindle calibration."""
from pathlib import Path

import cv2 as cv
import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QMessageBox, QSpinBox, QVBoxLayout)

from .camera import write_image
from .geometry import (LensCheckError, find_chessboard, fit_intrinsics, similar_view, uncovered_regions,
                       view_signature)
from .guided import MIN_CENTERS, MIN_CHECK, MIN_FIT, coverage, guided_plane
from .printout import SETUP_MARKER
from .vision import marker_tile
from .widgets import JogPanel, button, note
from .workflow import inspect_burst

MIN_CHESSBOARDS = 12
DPI = 300
STILL_PX = 0.6       # max. corner motion within one capture burst
VIEW_FOLDER = "Linsenbilder"


def frame_motion(gray, earlier, corners):
    """Largest movement of the board corners between an earlier frame and this one (optical flow)."""
    if earlier is None or earlier.shape != gray.shape:
        return 0.0
    points = np.float32(corners).reshape(-1, 1, 2)
    moved, status, _ = cv.calcOpticalFlowPyrLK(gray, earlier, points, None, winSize=(21, 21), maxLevel=3)
    if moved is None or not status.all():
        return float("inf")
    return float(np.max(np.linalg.norm((moved - points).reshape(-1, 2), axis=1)))


def save_views(directory, images):
    """Keep the last set of lens images for later diagnosis."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for old in directory.glob("bild-*.png"):
        old.unlink()
    for number, image in enumerate(images, 1):
        write_image(str(directory / f"bild-{number:02d}.png"), image)


def chessboard_png(path, per_row, per_column, square_mm):
    px_per_mm = DPI / 25.4
    square = int(round(square_mm * px_per_mm))
    margin = int(round(10 * px_per_mm))
    cols, rows = per_row + 1, per_column + 1
    image = np.full((rows*square + 2*margin, cols*square + 2*margin), 255, np.uint8)
    for r in range(rows):
        for c in range(cols):
            if (r + c) % 2 == 0:
                image[margin + r*square:margin + (r+1)*square, margin + c*square:margin + (c+1)*square] = 0
    qimage = QImage(image.data, image.shape[1], image.shape[0], image.strides[0],
                    QImage.Format.Format_Grayscale8).copy()
    dots_per_meter = int(round(DPI / 0.0254))
    qimage.setDotsPerMeterX(dots_per_meter)
    qimage.setDotsPerMeterY(dots_per_meter)
    if not qimage.save(str(path), "PNG"):
        raise ValueError(f"PNG konnte nicht gespeichert werden: {path}")


class IntrinsicsDialog(QDialog):
    """Collect chessboard views directly from the live camera, then fit the lens model."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.images, self.corners, self.signatures = [], [], []
        self.setWindowTitle("Linse kalibrieren")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.addWidget(note(
            f"Schachbrett auf eine ebene Platte kleben und mindestens {MIN_CHESSBOARDS} Bilder aufnehmen: Mitte, Ecken, "
            "Ränder, einige davon schräg. Vor jedem Bild muss alles stillstehen. Fokus nicht verstellen."))
        form = QFormLayout()
        layout.addLayout(form)
        self.per_row = QSpinBox()
        self.per_row.setRange(3, 30)
        self.per_row.setValue(7)
        self.per_column = QSpinBox()
        self.per_column.setRange(3, 30)
        self.per_column.setValue(5)
        self.square = QDoubleSpinBox()
        self.square.setRange(1, 200)
        self.square.setDecimals(3)
        self.square.setValue(6)
        self.per_row.valueChanged.connect(self.pattern_changed)
        self.per_column.valueChanged.connect(self.pattern_changed)
        form.addRow("Innere Ecken pro Reihe", self.per_row)
        form.addRow("Innere Ecken pro Spalte", self.per_column)
        form.addRow("Quadratseite in mm, nachgemessen", self.square)
        line = QHBoxLayout()
        layout.addLayout(line)
        line.addWidget(button("Schachbrett als Bild speichern", lambda: window.guard(self.export)))
        line.addWidget(button("Bild übernehmen", lambda: window.guard(self.capture)))
        line.addWidget(button("Letztes Bild verwerfen", lambda: window.guard(self.drop)))
        self.state = note("")
        layout.addWidget(self.state)
        layout.addWidget(JogPanel(window))
        layout.addWidget(button("Berechnen und speichern", lambda: window.guard(self.calculate)))
        self.update_state()

    def pattern(self):
        return self.per_row.value(), self.per_column.value()

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Schachbrett speichern", "Schachbrett.png", "PNG (*.png)")
        if path:
            chessboard_png(path, *self.pattern(), self.square.value())
            self.window.status("Schachbrett gespeichert. Mit 100 % drucken und ein Quadrat nachmessen.")

    def capture(self):
        camera = self.window.camera
        if camera is None or camera.latest() is None:
            raise ValueError("Kein aktuelles Kamerabild")
        pattern = self.pattern()

        def find():
            # Several fresh frames: the board must stand still between the first and the last one.
            raw = camera.burst()
            gray = [cv.cvtColor(image, cv.COLOR_BGR2GRAY) if image.ndim == 3 else image
                    for image in (raw[0][0], raw[-1][0])]
            corners = find_chessboard(gray[1], *pattern)
            if corners is None:
                return None, None, None
            return raw[-1][0].copy(), corners, frame_motion(gray[1], gray[0], corners)

        def checked(result):
            image, corners, motion = result
            if image is None:
                raise ValueError(f"Schachbrett nicht erkannt. Es muss mit etwas Rand ganz im Bild liegen und "
                                 f"{pattern[0]} × {pattern[1]} innere Ecken haben.")
            if motion > STILL_PX:
                moved = f"um {motion:.1f} px " if np.isfinite(motion) else "stark "
                raise ValueError(f"Bild nicht übernommen: Das Brett hat sich {moved}bewegt. Ablegen und noch einmal.")
            resolution = image.shape[1::-1]
            signature = view_signature(corners, pattern[0])
            twin = similar_view(signature, self.signatures, resolution)
            if twin is not None:
                raise ValueError(f"Bild nicht übernommen: fast gleiche Lage wie Bild {twin + 1}." + self.gaps_hint())
            self.images.append(image)
            self.corners.append(corners)
            self.signatures.append(signature)
            self.update_state()

        self.window.submit(find, checked)

    def drop(self):
        if self.images:
            self.images.pop()
            self.corners.pop()
            self.signatures.pop()
        self.update_state()

    def remove(self, indices):
        for index in sorted(indices, reverse=True):
            if 0 <= index < len(self.images):
                del self.images[index], self.corners[index], self.signatures[index]
        self.update_state()

    def pattern_changed(self):
        if self.images:
            self.images, self.corners, self.signatures = [], [], []
            self.window.status("Eckenanzahl geändert · bisherige Bilder verworfen.")
        self.update_state()

    def gaps(self):
        if not self.images:
            return []
        return uncovered_regions(self.corners, self.images[0].shape[1::-1])

    def gaps_hint(self):
        gaps = self.gaps()
        return f" Noch kein Brett: {', '.join(gaps)}." if gaps else ""

    def update_state(self):
        text = f"{len(self.images)} von mindestens {MIN_CHESSBOARDS} Bildern übernommen."
        gaps = self.gaps()
        if gaps:
            text += f"\nNoch kein Brett in diesen Bildbereichen: {', '.join(gaps)}."
        elif self.images:
            text += "\nAlle neun Bildbereiche abgedeckt."
        self.state.setText(text)

    def calculate(self):
        if len(self.images) < MIN_CHESSBOARDS:
            raise ValueError(f"Mindestens {MIN_CHESSBOARDS} Bilder aufnehmen (jetzt {len(self.images)})."
                             + self.gaps_hint())
        images, (per_row, per_column), size = list(self.images), self.pattern(), self.square.value()
        folder = self.window.directory / VIEW_FOLDER

        def work():
            try:
                save_views(folder, images)
            except OSError:
                pass
            try:
                return fit_intrinsics(images, per_row, per_column, size)
            except LensCheckError as error:
                return error

        def saved(result):
            if isinstance(result, LensCheckError):
                message = str(result)
                if result.bad and len(result.bad) <= len(self.images) // 2:
                    self.remove(result.bad)
                    missing = max(0, MIN_CHESSBOARDS - len(self.images))
                    message += (f"\n\nDie genannten Bilder sind entfernt. Jetzt {len(self.images)} Bilder" +
                                (f", noch mindestens {missing} aufnehmen" if missing else "") +
                                ", dann erneut „Berechnen und speichern“.")
                raise ValueError(message)
            self.window.save_calibration({"intrinsics": result, "planes": [],
                                          "camera": self.window.camera_identity()})
            dropped = result.get("views_dropped") or []
            note_dropped = (f"\nNicht verwendet (passten nicht): Bild {', '.join(map(str, dropped))}."
                            if dropped else "")
            QMessageBox.information(self, "Linse kalibriert",
                                    f"Gespeichert. Genauigkeit {result['control_rms_px']:.2f} px aus "
                                    f"{result['views_used']} Bildern.{note_dropped}\n"
                                    "Jetzt „Kamera zur Spindel“ wiederholen.")
            self.accept()

        self.window.submit(work, saved)


class GuidedPlaneDialog(QDialog):
    """Fixed marker, machine moves, spindle tip centring. Progress survives closing the dialog."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        state = getattr(window, "guided_state", None) or {"fit": [], "check": [], "centers": []}
        window.guided_state = state
        self.data = state
        self.setWindowTitle("Kamera zur Spindel mit Einrichtmarker")
        self.setMinimumWidth(620)
        layout = QVBoxLayout(self)
        layout.addWidget(note(
            "Einrichtmarker fest auf den Tisch kleben, Kamera auf Arbeitshöhe stellen. Z danach nur für C ändern.\n\n"
            f"A. Marker nacheinander in alle neun Bildbereiche bringen, mindestens {MIN_FIT} Punkte.\n"
            f"B. {MIN_CHECK} weitere Stellen innerhalb dieser Fläche.\n"
            f"C. Fräserspitze genau auf die Kreuzmitte, {MIN_CENTERS}× aus verschiedenen Richtungen."))
        form = QFormLayout()
        layout.addLayout(form)
        self.marker = QSpinBox()
        self.marker.setRange(0, 999)
        self.marker.setValue(state.get("marker", SETUP_MARKER))
        self.precision = QCheckBox("Marker mit Kreuz")
        self.precision.setChecked(state.get("precision", True))
        self.tolerance = QDoubleSpinBox()
        self.tolerance.setRange(.02, .1)
        self.tolerance.setDecimals(3)
        self.tolerance.setValue(.1)
        form.addRow("Marker-Nummer", self.marker)
        form.addRow("", self.precision)
        form.addRow("Max. Kontrollfehler in mm", self.tolerance)
        line = QHBoxLayout()
        layout.addLayout(line)
        line.addWidget(button("Marker als PNG", lambda: window.guard(self.export_marker)))
        line.addWidget(button("Alles neu beginnen", lambda: window.guard(self.reset)))
        steps = QHBoxLayout()
        layout.addLayout(steps)
        steps.addWidget(button("A. Messpunkt erfassen", lambda: window.guard(lambda: self.capture("fit"))))
        steps.addWidget(button("B. Kontrollpunkt erfassen", lambda: window.guard(lambda: self.capture("check"))))
        steps.addWidget(button("C. Spitze steht über Kreuzmitte", lambda: window.guard(self.centre)))
        self.state = note("")
        layout.addWidget(self.state)
        undo = QHBoxLayout()
        layout.addLayout(undo)
        for key, label in (("fit", "A"), ("check", "B"), ("centers", "C")):
            undo.addWidget(button(f"Letzten {label}-Punkt löschen",
                                  lambda _=False, k=key: window.guard(lambda: self.drop(k))))
        layout.addWidget(JogPanel(window))
        layout.addWidget(button("Berechnen und speichern", lambda: window.guard(self.calculate)))
        self.update_state()

    def remember(self):
        self.data["marker"] = self.marker.value()
        self.data["precision"] = self.precision.isChecked()

    def export_marker(self):
        path, _ = QFileDialog.getSaveFileName(self, "Kalibriermarker speichern",
                                              f"Kalibriermarker-{self.marker.value():03d}.png", "PNG (*.png)")
        if path:
            image = marker_tile(self.marker.value(), self.precision.isChecked())
            ok, data = cv.imencode(".png", image)
            if not ok:
                raise ValueError("PNG konnte nicht erzeugt werden")
            data.tofile(path)
            self.window.status("Marker gespeichert. 30 bis 40 mm breit drucken.")

    def reset(self):
        if self.window.ask("Neu beginnen", "Alle erfassten Punkte dieser Kalibrierung verwerfen?"):
            for key in ("fit", "check", "centers"):
                self.data[key].clear()
            self.update_state()

    def drop(self, key):
        if self.data[key]:
            self.data[key].pop()
        self.update_state()

    def capture(self, key):
        self.remember()
        client = self.window.link_required()
        intrinsics = self.window.calibration.get("intrinsics")
        if not intrinsics:
            raise ValueError("Zuerst die Linse kalibrieren")
        camera = self.window.camera
        marker, precision = self.marker.value(), self.precision.isChecked()

        def acquire():
            xyz = client.stable_position()
            raw = camera.burst(client.abort)
            client.expect_position(xyz, tolerance=.01)
            return xyz, inspect_burst(camera, raw, intrinsics, {precision})

        def accepted(result):
            (x, y, z), hits = result
            hit = hits.get((precision, marker))
            if hit is None:
                seen = sorted(key for _, key in hits)
                raise ValueError(f"Marker {marker} nicht sicher erkannt"
                                 + (f" (sichtbar: {', '.join(map(str, seen))})" if seen else "")
                                 + ". Bild scharf? Marker ganz im Bild und nicht am Rand?")
            u, v = hit.center
            if any(np.hypot(u - row[0], v - row[1]) < 15 for row in self.data["fit"] + self.data["check"]):
                raise ValueError("Diese Bildstelle ist schon erfasst. Maschine weiter verfahren.")
            self.data[key].append((u, v, x, y, z))
            self.update_state()
            self.window.status(f"Punkt erfasst · u={u:.1f} v={v:.1f} px · Maschine {x:.3f} / {y:.3f} / {z:.3f}")

        self.window.submit(acquire, accepted)

    def centre(self):
        client = self.window.link_required()

        def accepted(xyz):
            self.data["centers"].append(tuple(xyz))
            self.update_state()
            self.window.status(f"Zentrierung erfasst · {xyz[0]:.3f} / {xyz[1]:.3f}")

        self.window.submit(client.stable_position, accepted)

    def update_state(self):
        size = self.window.camera_cfg["width"], self.window.camera_cfg["height"]
        intrinsics = self.window.calibration.get("intrinsics")
        if intrinsics:
            size = tuple(intrinsics["size"])
        cells = len(coverage(self.data["fit"], size))
        centers = np.asarray([c[:2] for c in self.data["centers"]]) if self.data["centers"] else None
        spread = ""
        if centers is not None and len(centers) > 1:
            spread = f" · Streuung {np.max(np.linalg.norm(centers[:, None] - centers[None], axis=2)):.3f} mm"
        self.state.setText(
            f"A. Messpunkte: {len(self.data['fit'])}/{MIN_FIT} · Bildbereiche abgedeckt: {cells}/9\n"
            f"B. Kontrollpunkte: {len(self.data['check'])}/{MIN_CHECK}\n"
            f"C. Zentrierungen: {len(self.data['centers'])}/{MIN_CENTERS}{spread}")

    def calculate(self):
        fit, check, centers = (list(self.data[key]) for key in ("fit", "check", "centers"))
        tolerance = self.tolerance.value()

        def saved(plane):
            calibration = self.window.calibration
            planes = [p for p in calibration["planes"] if abs(p["z"] - plane["z"]) > 1e-6]
            self.window.save_calibration(dict(calibration, planes=[*planes, plane],
                                              camera=self.window.camera_identity()))
            self.window.guided_state = None
            QMessageBox.information(
                self, "Kalibrierung gespeichert",
                f"Kontrollfehler {plane['control_mm']:.3f} mm. Zum Einmessen die Kamera auf Z {plane['z']:.3f} fahren.")
            self.accept()

        self.window.submit(lambda: guided_plane(fit, check, centers, tolerance, tolerance), saved)
