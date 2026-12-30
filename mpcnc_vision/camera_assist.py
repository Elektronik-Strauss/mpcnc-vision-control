"""Guided camera windows with live image: plate teaching/nulling and camera-to-spindle calibration.

One instruction at a time, few buttons, live image with crosshair and a green circle on the found
cross. The windows are not modal, so the machine panel on the right of the main window stays usable;
each window also has its own small steering cross.
"""
from dataclasses import asdict
import logging

import cv2 as cv
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

from . import marks
from .controllers.base import Cancelled
from .i18n import tr
from .plate_teach import (LABELS, LABELS_D, CentreCalibration, NeedClick, NotFound, PlateRun, carry_origin,
                          image_centre, plate_pose, relative_measurement, taught_geometry)
from .store import Carrier
from .widgets import JogPanel, LiveImage, note
from .workflow import Measurement, inspect_burst, visible_codes

LOG = logging.getLogger(__name__)
CAMERA_TAG = "kamera"
SAFETY = tr("Die Maschine fährt jetzt selbst in X/Y auf der jetzigen Höhe. Weg frei und Spindel aus?")


def _big(text, callback, primary=False):
    widget = QPushButton(text)
    widget.setMinimumHeight(42)
    if primary:
        widget.setObjectName("primary")
    widget.clicked.connect(callback)
    return widget


def distance_deviations(references, points):
    """Measured minus taught distances A–B, A–C, B–C as text, e.g. 'A–B -0.03, A–C +0.07, B–C +0.30 mm'."""
    ref, seen = np.asarray(references, float), np.asarray(points, float)
    count = min(len(ref), len(seen))
    parts = []
    for i in range(count):
        for j in range(i + 1, count):
            delta = np.linalg.norm(seen[i] - seen[j]) - np.linalg.norm(ref[i] - ref[j])
            parts.append(f"{LABELS_D[i]}–{LABELS_D[j]} {delta:+.2f}")
    return ", ".join(parts) + " mm"


class CameraWindow(QDialog):
    """Common frame: instruction on the left, live image and steering cross on the right."""

    def __init__(self, window, title):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(title)
        self.setModal(False)
        self.resize(1100, 680)
        self.busy_text = ""
        self.pending = False
        self.armed_once = False
        self.detect_tick = 0
        self.spot = None         # found cross in the shown picture
        root = QHBoxLayout(self)
        left = QVBoxLayout()
        root.addLayout(left, 2)
        self.heading = QLabel(title)
        self.heading.setObjectName("title")
        left.addWidget(self.heading)
        self.instruction = note("")
        self.instruction.setStyleSheet("font-size: 15px; padding: 6px 0;")
        left.addWidget(self.instruction)
        self.steps = QVBoxLayout()
        left.addLayout(self.steps)
        self.message = note("")
        self.message.setStyleSheet("padding: 8px; border-radius: 5px;")
        self.message.setMinimumHeight(70)
        left.addWidget(self.message)
        self.buttons = QVBoxLayout()
        left.addLayout(self.buttons)
        left.addStretch()
        bottom = QHBoxLayout()
        left.addLayout(bottom)
        bottom.addStretch()
        bottom.addWidget(_big(tr("Schließen"), self.close))
        right = QVBoxLayout()
        root.addLayout(right, 3)
        self.live = LiveImage()
        self.live.big_crosshair = True
        self.live.setMinimumSize(560, 340)
        right.addWidget(self.live, 1)
        self.jog = JogPanel(window, compact=True)
        right.addWidget(self.jog)
        self.live.clicked.connect(self.on_click)
        self.live.follow = self.follow
        self.click = None
        window.live_views.add(self.live)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(200)

    # -- helpers ------------------------------------------------------------------------------
    def say(self, text, kind="info"):
        colours = {"info": "#e2efee", "error": "#f6dcdc", "ok": "#dcefdc", "busy": "#fff3d6"}
        self.message.setStyleSheet(f"padding: 8px; border-radius: 5px; background: {colours[kind]};")
        self.message.setText(text)

    def progress(self, text):
        """Called from the worker thread: only store, the timer shows it."""
        self.busy_text = text

    def confirm_motion(self):
        if self.armed_once or self.window.simulation:
            self.armed_once = True
            return True
        self.armed_once = self.window.ask(tr("Maschine fährt selbst"), SAFETY)
        return self.armed_once

    def feed(self):
        return min(float(self.window.side_jog.feed.value()), self.window.link_cfg["camera_feed"])

    def run(self, operation, done):
        """Background job. Errors are shown in this window instead of a separate message box."""
        def job():
            try:
                return ("ok", operation())
            except (NotFound, NeedClick) as error:
                return ("missing", error)
            except Exception as error:  # shown to the operator in this window
                LOG.exception("Kamera-Ablauf fehlgeschlagen")
                return ("error", self.window.reason(error))

        def finished(result):
            kind, value = result
            self.pending = False
            self.busy_text = ""
            if kind == "error":
                self.window.status(str(value))
                self.failed()
                if isinstance(value, Cancelled):
                    self.window.read_after_halt()
                    self.say(str(value), "info")
                    self.refresh()
                    return
                lost = self.window.camera is None or self.window.camera.latest() is None
                self.say(str(value) + (tr("\n\nDie App startet die Kamera von selbst wieder, sobald sie da ist. Danach "
                                          "noch einmal starten.") if lost else ""), "error")
            else:
                done(kind, value)
            self.refresh()

        self.say(tr("Bitte warten …"), "busy")
        self.pending = True
        self.window.guard(lambda: self.window.submit(job, finished, visible=False))

    def tick(self):
        busy = self.window.job is not None and not self.window.job_poll
        if not busy and self.pending:
            self.pending = False
            self.busy_text = ""
            self.failed()
            self.refresh()
            self.say(tr("Abgebrochen. Rechts neu verbinden und freigeben, dann von vorn."),
                     "error")
        if busy and self.busy_text:
            self.say(self.busy_text, "busy")
        for index in range(self.buttons.count()):
            widget = self.buttons.itemAt(index).widget()
            if widget is not None:
                widget.setEnabled(not busy)
        self.detect_tick += 1
        if self.detect_tick % 3 == 0:
            self.detect()

    def on_click(self, u, v):
        if self.window.job is not None:
            return
        self.click = (float(u), float(v))
        self.clicked()

    def clicked(self):
        self.say(tr("Klickpunkt gesetzt."), "info")

    def detect(self):
        """Mark a cross in the live image so the operator sees whether the camera finds it. Searches the whole
        picture now and then; in between ``follow`` keeps the mark on the cross."""
        frame = getattr(self.window, "shown_frame", None)
        if frame is None:
            self.spot = None
            self.live.marks, self.live.caption = [], tr("Kein Kamerabild")
            return
        self.mark(frame, marks.find_mark(self.half(frame)))
        self.live.update()

    def follow(self, frame):
        """Every new picture: look for the cross close to its last place. A mark never stays behind."""
        if self.spot is None:
            return
        small = self.half(frame)
        near = np.asarray(self.spot) * small.shape[1] / frame.shape[1]
        self.mark(frame, marks.find_mark(small, near=near, search=0.5))

    @staticmethod
    def half(frame):        # half size is enough for the hint and keeps the UI fluid
        if frame.shape[1] <= 1000:
            return frame
        return cv.resize(frame, (frame.shape[1] // 2, frame.shape[0] // 2), interpolation=cv.INTER_AREA)

    def mark(self, frame, hit):
        if hit is None:
            self.spot = None
            self.live.marks = []
            self.live.caption = tr("Markierung nicht erkannt") if marks.current else tr("Kein Kreuz erkannt")
        else:
            factor = 2 if frame.shape[1] > 1000 else 1
            u, v = self.spot = hit.center[0] * factor, hit.center[1] * factor
            self.live.marks = [(u, v, "#3ee05a")]
            off = np.hypot(u - (frame.shape[1] - 1) / 2, v - (frame.shape[0] - 1) / 2)
            found = tr("Markierung erkannt") if marks.current else tr("Kreuz erkannt")
            self.live.caption = found + (" ✓" if off < 0.25 * min(frame.shape[:2])
                                         else tr(" · näher zur Mitte fahren"))
        if self.click is not None:
            self.live.marks = self.live.marks + [(self.click[0], self.click[1], "#3a8dff")]

    def closeEvent(self, event):
        if self.pending:
            self.window.halt()       # never drive on without a window
        self.timer.stop()
        self.window.live_views.discard(self.live)
        super().closeEvent(event)

    def refresh(self):
        pass

    def failed(self):
        """A run ended with an error (camera or connection lost, ...): get ready for the next try."""

    def set_buttons(self, items):
        while self.buttons.count():
            widget = self.buttons.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        for text, callback, primary in items:
            self.buttons.addWidget(_big(text, lambda _=False, c=callback: self.window.guard(c), primary))


def recognised(window, carriers, ids, chosen):
    """Plate whose QR code is in the picture. Taught codes count first, then the numbers of printed labels.
    The chosen plate stays if its own code is among them or nothing is clear."""
    own = window.plate_code(chosen)
    if own is not None and own.number in ids:
        return chosen
    other = window.plate_with_code(ids)
    if other is not None:
        return other
    hits = [c for c in carriers if ids.intersection(c.marker_ids) and window.plate_code(c) is None]
    return hits[0] if len(hits) == 1 and chosen not in hits else chosen


class PlateWindow(CameraWindow):
    """mode "teach": new geometry from the camera. mode "null": find the plate on the machine now."""

    def __init__(self, window, carrier, mode):
        self.mode, self.carrier = mode, carrier
        super().__init__(window, (tr("Platte mit Kamera einlernen") if mode == "teach" else tr("Platte nullen"))
                         + f" · {carrier.name}")
        self.plate = None
        self.waiting = "A"
        self.code_note = ""
        self.result = None
        self.labels = {}
        self.has_d = len(carrier.references) == 4
        for label, where in zip(LABELS_D, (tr("unten links"), tr("oben links"), tr("unten rechts"), tr("oben rechts"))):
            row = QLabel(tr("Kreuz {} ({}): offen").format(label, where))
            row.setObjectName("state")
            self.steps.addWidget(row)
            self.labels[label] = (row, where)
        self.code_row = QLabel()
        self.code_row.setObjectName("state")
        self.steps.addWidget(self.code_row)
        self.code_seen = False      # nulling: the QR code was checked or skipped
        self.code = None            # teaching: (number, machine XY)
        self.origin_choice = QComboBox()
        self.origin_choice.setVisible(False)
        self.steps.addWidget(self.origin_choice)
        self.refresh()

    # -- flow ------------------------------------------------------------------------------
    def refresh(self):
        for label, (row, where) in self.labels.items():
            reading = self.plate.readings.get(label) if self.plate else None
            wanted = self.plate.labels if self.plate else (LABELS_D if self.has_d else LABELS)
            row.setVisible(label in wanted or (self.mode == "teach" and self.window.has("cross_d")))
            row.setText(tr("Kreuz {} ({}): ").format(label, where) + ("✓" if reading else
                                                        tr("offen") if label in wanted else tr("optional")))
        self.show_code()
        if self.waiting == "QR":
            self.ask_code()
            return
        if self.result is not None:
            self.show_result()
            return
        label, where = self.waiting, self.labels[self.waiting][1]
        if self.mode == "null" and self.waiting == "A":
            self.instruction.setText(
                tr("Kamera ungefähr über Kreuz A ({}) fahren, bis ein grüner Kreis erscheint. Dann „Los“.").format(
                   where))
            self.set_buttons([(tr("Los"), lambda: self.find(label), True),
                              (tr("A steht genau im Fadenkreuz"), lambda: self.find(label, manual=True), False)])
        elif self.mode == "null":
            self.instruction.setText(
                tr("Kreuz {} ({}) nicht erkannt. Näher heranfahren oder im Bild auf die Kreuzmitte klicken, dann "
                   "noch einmal suchen.").format(label, where))
            self.set_buttons([(tr("{} hier suchen").format(label), lambda: self.find(label), True),
                              (tr("{} steht genau im Fadenkreuz").format(label), lambda: self.find(label, manual=True), False),
                              (tr("Von vorn beginnen"), self.restart, False)])
        else:
            first = tr(" Z danach nicht mehr verstellen.") if label == "A" else ""
            self.instruction.setText(
                tr("Kamera ungefähr über Kreuz {} ({}) fahren, bis ein grüner Kreis erscheint. Dann „{} hier "
                   "suchen“.{}\n\nKein grüner Kreis? Im Bild auf die Kreuzmitte klicken.").format(
                   label, where, label, first))
            buttons = [(tr("{} hier suchen").format(label), lambda: self.find(label), True),
                       (tr("{} steht genau im Fadenkreuz").format(label), lambda: self.find(label, manual=True), False)]
            if label == "D":
                buttons.append((tr("Ohne D weiter"), self.drop_d, False))
            if label != "A":
                buttons.append((tr("Von vorn beginnen"), self.restart, False))
            self.set_buttons(buttons)

    def restart(self):
        self.plate, self.waiting, self.result, self.click = None, "A", None, None
        self.code_seen, self.code, self.code_note = False, None, ""
        self.origin_choice.setVisible(False)
        self.say("")
        self.refresh()

    def failed(self):
        """Nulling always starts over. While teaching, the crosses found so far stay."""
        if self.result is None and (self.mode == "null" or self.plate is None or not self.plate.readings):
            self.restart()

    def geometry(self, carrier):
        return carrier.references if self.mode == "null" else None

    # -- QR code of the plate (optional) ---------------------------------------------------
    def stored_code(self, carrier=None):
        return self.window.plate_code(carrier or self.carrier)

    def show_code(self):
        stored = self.stored_code()
        self.code_row.setVisible(self.window.has("labels") and (
            self.mode == "teach" or stored is not None and self.window.auto_id.isChecked()))
        if self.mode == "teach":
            text = tr("✓ Nr. {}").format(self.code[0]) if self.code else tr("optional")
        else:
            text = "✓" if self.code_seen else tr("offen")
        self.code_row.setText(tr("QR-Code: {}").format(text))

    def ask_code(self):
        if self.mode == "null" and self.result is None:
            self.instruction.setText(tr("Der QR-Code von „{}“ fehlt an seiner Stelle. Liegt die richtige Platte "
                                        "auf der Maschine?").format(self.carrier.name))
            self.set_buttons([(tr("Noch einmal prüfen"), lambda: self.find(None), True),
                              (tr("Ohne QR-Code weiter"), self.skip_code, False),
                              (tr("Von vorn beginnen"), self.restart, False)])
            return
        self.instruction.setText(tr("Kamera ungefähr über den QR-Code fahren, bis er ganz im Bild ist. Z nicht "
                                    "verstellen."))
        self.set_buttons([(tr("QR-Code hier"), self.take_code, True), (tr("Zurück"), self.back_to_result, False)])

    def skip_code(self):
        self.code_seen = True
        self.find(None)

    def back_to_result(self):
        self.waiting = "A"
        self.refresh()

    def add_code(self):
        self.waiting = "QR"
        self.origin_choice.setVisible(False)
        self.say("")
        self.refresh()

    def take_code(self):
        """The camera stands over the code: read its number and remember the place."""
        window, plate = self.window, self.plate
        client = window.link_required()
        if plate.controller is not client:
            self.restart()
            raise ValueError(tr("Verbindung wurde neu aufgebaut. Bitte von vorn beginnen."))
        plate.camera = window.camera

        def operation():
            here = client.stable_position()
            if abs(here[2] - plate.z) > 0.05:
                raise ValueError(tr("Z hat sich seit Kreuz A verändert ({:.2f} → {:.2f} mm). Alle Kreuze auf derselben "
                                    "Höhe messen.").format(plate.z, here[2]))
            seen = visible_codes(plate.camera, plate.intrinsics, client.cancel)
            if not seen:
                raise NotFound("QR", tr("Kein QR-Code erkannt. Er muss ganz im Bild und scharf sein."))
            centre = image_centre(plate.camera)
            number = min(seen, key=lambda key: np.linalg.norm(np.subtract(seen[key], centre)))
            return number, np.asarray(here[:2]) + plate._off(np.asarray(seen[number], float))

        def done(kind, value):
            if kind == "missing":
                self.say(str(value), "error")
                return
            window.check_code_free(value[0], self.carrier)
            if self.mode == "null":
                turn, shift = plate_pose(self.carrier.references, plate.points())
                window.set_code(self.carrier, value[0], np.linalg.solve(turn, value[1] - shift))
                self.code_seen = True
            else:
                self.code = value
            self.waiting = "A"

        self.run(operation, done)

    def check_code(self, window, plate, found, first_look):
        """After cross A: look at the place of the code. Returns the plate that really lies there.
        Runs in the background."""
        stored = self.stored_code(found)
        if stored is None or not window.auto_id.isChecked():
            return found
        if stored.number not in first_look:
            self.progress(tr("QR-Code prüfen …"))
            plate.drive_over(stored.point)
            if plate.controller.cancel.wait(plate.camera.config.get("settle_time", 0.6)):
                raise RuntimeError(tr("Kameramessung abgebrochen"))
            seen = visible_codes(plate.camera, plate.intrinsics, plate.controller.cancel)
            if stored.number not in seen:
                other = window.plate_with_code(seen)
                if other is None:
                    raise NotFound("QR", tr("An der gemerkten Stelle ist QR-Code Nr. {} nicht zu sehen{}.").format(
                                            stored.number, tr(", sondern Nr. {}").format(", ".join(map(str, seen)))
                                            if seen else ""))
                found = other
                plate.use_plate(found.references, [self.stored_code(found).point])
        self.code_seen = True
        return found

    def find(self, label, manual=False):
        """Measure ``label``; nulling then goes on by itself. None = only go on."""
        window = self.window
        client = window.link_required(armed=True)
        window.machine_coordinates()
        intrinsics, plane = window.camera_plane()
        planes = window.camera_planes()
        if not self.confirm_motion():
            return
        auto = self.mode == "null"
        carriers = window.usable_carriers() if auto and label == "A" and window.auto_id.isChecked() else []
        feed = self.feed()
        if self.plate is not None:
            if self.plate.controller is not client:
                self.restart()
                if label != "A":
                    raise ValueError(tr("Verbindung wurde neu aufgebaut. Bitte von vorn beginnen."))
            else:
                self.plate.camera = window.camera       # a new one after the picture was lost
        hint, self.click = self.click, None

        def operation():
            found, ids = self.carrier, set()
            self.found = found
            if self.plate is None:
                if carriers:
                    try:
                        seen = inspect_burst(window.camera, window.camera.burst(client.cancel), intrinsics,
                                             {True, False})
                        ids = {key for _, key in seen}
                        found = self.found = recognised(window, carriers, ids, self.carrier)
                    except Exception:
                        LOG.info("Kein QR-Code beim Start gelesen", exc_info=True)     # keep the chosen plate
                stored = self.stored_code(found) if auto else None
                self.plate = PlateRun(window.camera, client, plane, intrinsics, feed, self.geometry(found),
                                      folder=window.directory, progress=self.progress, planes=planes,
                                      reach=[stored.point] if stored else [])
            if label is None:
                pass
            elif manual:
                self.plate.take_centre(label)
            else:
                self.progress(tr("Kreuz {} suchen …").format(label))
                self.plate.centre_on(label, near=hint, search=0.12 if hint else 1.0)
            if auto and not self.code_seen:
                found = self.found = self.check_code(window, self.plate, found, ids)
            if auto:
                for next_label in self.plate.labels:
                    if next_label not in self.plate.readings:
                        self.plate.drive_to(next_label)
            if self.plate.complete():
                self.plate.check_return()

        def done(kind, value):
            self.show_plate(self.found)
            if kind == "missing":
                self.waiting = value.label
                self.say(str(value), "error")
                return
            if self.plate.complete():
                self.finish()
            else:
                self.waiting = next(l for l in self.plate.labels if l not in self.plate.readings)
                self.say(tr("Kreuz {} gefunden.").format(label), "ok")

        self.run(operation, done)

    def show_plate(self, found):
        """The QR code told that another plate than the chosen one lies there."""
        if found is self.carrier:
            return
        self.code_note = tr("QR-Code: Es liegt „{}“ auf der Maschine, nicht „{}“. Platte umgestellt.\n").format(
            found.name, self.carrier.name)
        self.carrier, self.has_d = found, len(found.references) == 4
        self.window.select_carrier(found.id)
        self.setWindowTitle(tr("Platte nullen · {}").format(found.name))
        self.heading.setText(self.windowTitle())

    def finish(self):
        points = self.plate.points()
        deviations = distance_deviations(self.carrier.references, points)
        LOG.info("Kreuze gemessen %s · %s", " ".join(f"{l}=({x:.3f}, {y:.3f})" for l, (x, y) in zip(LABELS_D, points)),
                 deviations)
        problem = self.plate.drift_problem()
        if problem:
            LOG.warning("Messung verworfen: %s", problem)
            self.restart()
            self.say(problem, "error")
            return
        self.window.remember_camera(self.plate)
        if self.mode == "null":
            try:
                self.result = relative_measurement(self.carrier, points, Measurement,
                                                   self.window.link_cfg["max_stretch"] / 100)
            except ValueError as error:
                text = str(error)
                LOG.warning("Platte nullen abgelehnt: %s · %s", text, deviations)
                if tr("Referenzabstände") in text or tr("Restfehler") in text:
                    text += (tr(". Abweichung zum Einlernen: {}. Noch einmal versuchen. Bleibt es so, die Platte "
                                "neu einlernen.").format(deviations))
                self.restart()
                self.say(text, "error")
                return
            self.window.accept_plate(self.carrier, self.result, plate_pose(self.carrier.references, points))
        else:
            try:
                refs = taught_geometry(points)
            except ValueError as error:
                self.restart()
                self.say(str(error), "error")
                return
            self.result = refs
            self.origin_choice.clear()
            if self.carrier.calibration_tag:
                origin, error = carry_origin(self.carrier.references, self.carrier.origin, refs)
                if origin is not None:
                    self.origin_choice.addItem(tr("Nullpunkt wie bisher"), origin)
            self.origin_choice.addItem(tr("Nullpunkt auf Kreuz A"), list(refs[0]))
            self.origin_choice.setVisible(True)
        self.refresh()

    def show_result(self):
        if self.mode == "null":
            alignment = self.result.alignment
            self.instruction.setText(tr("Fertig. Weiter mit „Programm ausrichten“."))
            self.say(self.code_note + tr("✓ Platte {} genullt\nDrehung {:+.2f}° · Abweichung {:.2f} mm\n").format(
                        self.carrier.name, alignment.angle, alignment.distance_error)
                     + (alignment.correction_text() + "\n" if alignment.linear is not None else "")
                     + " ".join(self.plate.notes), "ok")
            buttons = [(tr("Fertig"), self.close, True),
                       (tr("Kontrolle: Fräser über Kreuz A fahren"), self.tip_over_a, False),
                       (tr("Platte fotografieren"), self.photograph, False),
                       (tr("Nochmal nullen"), self.restart, False)]
            if self.window.has("labels") and self.stored_code() is None:
                buttons.insert(3, (tr("QR-Code dazunehmen"), self.add_code, False))
            self.set_buttons(buttons)
        else:
            points = [np.asarray(p) for p in self.result]
            names = LABELS_D[:len(points)]
            self.origin_choice.setVisible(True)
            self.instruction.setText(
                tr("Alle Kreuze gefunden. Nullpunkt wählen und speichern. Liegt er woanders, danach unter "
                   "„Platten“ mit „Nullpunkt hier“ festlegen."))
            self.say(" · ".join(tr("Abstand {}–{} {:.2f} mm").format(
                                   names[i], names[j], np.linalg.norm(points[j] - points[i]))
                                for i in range(len(points)) for j in range(i + 1, len(points))), "ok")
            buttons = [(tr("Speichern"), self.save, True)]
            if len(points) == 3 and self.window.has("cross_d"):
                buttons.append((tr("Kreuz D dazunehmen"), self.add_d, False))
            if self.window.has("labels"):
                buttons.append((tr("QR-Code neu einlesen") if self.code else tr("QR-Code dazunehmen"), self.add_code,
                                False))
            buttons.append((tr("Von vorn beginnen"), self.restart, False))
            self.set_buttons(buttons)

    def add_d(self):
        """Teaching: after A, B, C also find the optional cross D (top right)."""
        self.plate.labels = LABELS_D
        self.result, self.waiting = None, "D"
        self.origin_choice.setVisible(False)
        self.say("")
        self.refresh()

    def drop_d(self):
        self.plate.labels = LABELS
        self.plate.readings.pop("D", None)
        self.waiting = "A"
        self.finish()

    def save(self):
        origin = self.origin_choice.currentData()
        updated = Carrier(**(asdict(self.carrier) | {"references": self.result, "origin": origin,
                                                     "calibration_tag": CAMERA_TAG}))
        self.window.save_carrier(updated, self.carrier.id)
        if self.code:
            self.window.set_code(updated, *self.code)
        self.window.set_plate_pose(updated.id, np.eye(2), np.zeros(2))
        self.window.saved(tr("Platte {} eingelernt.").format(updated.name))
        self.close()

    def photograph(self):
        self.window.guard(self.window.photograph_plate)

    def tip_over_a(self):
        self.window.link_required(armed=True)
        point = self.plate.readings["A"].point
        if not self.window.simulation and not self.window.ask(
                tr("Kontrolle"), tr("Der Fräser fährt in X/Y über Kreuz A. Weg frei und Spindel aus?")):
            return

        def done(kind, _):
            self.say(tr("Der Fräser sollte jetzt genau über Kreuz A stehen."), "ok")

        self.run(lambda: self.plate._travel(point), done)


class SpindleWindow(CameraWindow):
    """Camera-to-spindle offset: tip over a cross by hand, then the camera looks at the same cross from a
    few positions close to the image centre. Recognition is automatic; if it fails the operator clicks."""

    def __init__(self, window):
        super().__init__(window, tr("Kamera zur Spindel"))
        self.tip = None
        self.calibration = None
        self.need_click = None
        self.keep = []
        self.rows = []
        for text in (tr("1  Fräserspitze über ein Kreuz"), tr("2  Kamera über das Kreuz"),
                     tr("3  Kleine Fahrten um das Kreuz")):
            row = QLabel(text)
            row.setObjectName("state")
            self.steps.addWidget(row)
            self.rows.append((row, text))
        self.done_text = ""
        self.refresh()

    def refresh(self):
        stage = 3 if self.done_text else (0 if self.tip is None else (2 if self.calibration else 1))
        for index, (row, text) in enumerate(self.rows):
            mark = "✓ " if index < stage else ("➜ " if index == stage else "   ")
            row.setText(mark + text)
        if self.done_text:
            self.instruction.setText(tr("Fertig. Gilt, solange die Kamera nicht verstellt wird."))
            self.say(self.done_text, "ok")
            self.set_buttons([(tr("Fertig"), self.close, True),
                              (tr("Zweite Höhe dazunehmen (optional)"), self.second_height, False)])
        elif self.tip is None:
            self.instruction.setText(
                tr("Ein Kreuz fest auf den Tisch legen. Die Fräserspitze genau über die Kreuzmitte fahren, knapp "
                   "darüber."))
            self.set_buttons([(tr("Spitze steht über der Kreuzmitte"), self.capture_tip, True)])
        elif self.need_click is not None:
            self.instruction.setText(
                tr("Position {} von 11: Kreuz nicht erkannt. Im Bild genau auf die Kreuzmitte klicken.").format(
                   self.need_click))
            buttons = [(tr("Abbrechen und von vorn"), self.reset_tip, False)]
            if self.need_click == 1:
                buttons.insert(0, (tr("Kreuz steht genau im Fadenkreuz"), lambda: self.calibrate(True), False))
            self.set_buttons(buttons)
        else:
            self.instruction.setText(
                tr("Z hochfahren, bis das Kreuz im Bild scharf ist. Dann die Kamera ungefähr über das Kreuz "
                   "fahren, bis ein grüner Kreis erscheint, und „Einlernen“ drücken.\n\nKein grüner Kreis? Im Bild "
                   "auf die Kreuzmitte klicken."))
            self.set_buttons([(tr("Einlernen"), lambda: self.calibrate(False), True),
                              (tr("Kreuz steht genau im Fadenkreuz"), lambda: self.calibrate(True), False),
                              (tr("Spitze nochmal setzen"), self.reset_tip, False)])

    def second_height(self):
        """Keep the first result, repeat step 2 and 3 on another Z. Plate nulling then follows the height."""
        self.keep = self.window.camera_planes()[-1:]
        self.done_text, self.calibration = "", None
        self.say(tr("Zweite Höhe: Z um 5 bis 10 mm verstellen, sonst nichts. Dann wieder „Einlernen“."), "info")
        self.refresh()

    def reset_tip(self):
        self.keep = []
        self.tip, self.calibration, self.need_click, self.click = None, None, None, None
        self.say("")
        self.refresh()

    def capture_tip(self):
        client = self.window.link_required()

        def done(kind, position):
            self.tip = (tuple(float(v) for v in position), client)
            self.window.on_position(position)
            self.say(tr("Spitze gemerkt."), "ok")

        self.run(client.stable_position, done)

    def clicked(self):
        if self.need_click is None:
            super().clicked()
            return
        self.window.guard(self.continue_with_click)

    def calibrate(self, manual):
        window = self.window
        client = window.link_required(armed=True)
        position, session = self.tip
        if session is not client:
            self.reset_tip()
            raise ValueError(tr("Verbindung wurde neu aufgebaut. Spitze noch einmal über das Kreuz setzen."))
        here = window.last_xyz
        if here is not None and here[2] <= position[2] + 1:
            raise ValueError(tr("Erst Z hochfahren, bis das Kreuz scharf ist"))
        if not self.confirm_motion():
            return
        lens = window.calibration.get("intrinsics")
        if lens:
            window.check_calibration_camera()
        hint, self.click = self.click, None
        self.calibration = CentreCalibration(window.camera, client, position[:2], lens, self.feed(),
                                             folder=window.directory, progress=self.progress)
        calibration = self.calibration

        def operation():
            calibration.begin(manual=manual, clicked=hint)
            return calibration.run()

        self.run(operation, self.finished)

    def continue_with_click(self):
        click, self.click = self.click, None
        number, self.need_click = self.need_click, None
        calibration = self.calibration
        calibration.camera = self.window.camera         # a new one after the picture was lost

        def operation():
            if number == 1:
                calibration.begin(clicked=click)
                return calibration.run()
            return calibration.run(clicked=click)

        self.run(operation, self.finished)

    def finished(self, kind, value):
        if kind == "missing":
            self.need_click = value.number
            self.say(str(value), "error")
            return
        lens = self.window.calibration.get("intrinsics")
        value["tip_z"] = self.tip[0][2]
        planes = [p for p in self.keep if abs(p["z"] - value["z"]) > 2] + [value]
        self.keep = []
        self.window.save_calibration({"intrinsics": lens, "planes": planes, "camera": self.window.camera_identity()})
        note_click = tr(" · {} per Klick").format(value['clicked']) if value.get("clicked") else ""
        if len(planes) > 1:
            note_click += tr(" · zwei Höhen")
        self.done_text = (tr("✓ Kamera eingelernt · Kontrolle {:.3f} mm · Wiederholung {:.3f} mm{}").format(
                             value['control_mm'], value['repeat_mm'], note_click))


class MarkWindow(CameraWindow):
    """Shows the app another mark than the printed cross: click it, set its size, done."""

    def __init__(self, window):
        super().__init__(window, tr("Eigene Markierung anlernen"))
        self.steps.addWidget(note(tr("Größe des Kreises")))
        self.size = QSlider(Qt.Orientation.Horizontal)
        self.size.setRange(3, 60)       # percent of half the picture height
        self.size.setValue(20)
        self.size.valueChanged.connect(self.draw_ring)
        self.steps.addWidget(self.size)
        self.start()

    def start(self):
        self.click = self.live.ring = None
        self.instruction.setText(tr("Kamera auf Arbeitshöhe über die Markierung fahren. Dann ihre Mitte im Bild "
                                    "anklicken und den Kreis so groß stellen, dass sie knapp hineinpasst."))
        self.say(tr("Gut geeignet sind Kreuze, Kreise und Zielscheiben mit deutlichem Kontrast. Danach gilt nur noch "
                    "diese Markierung: Platten damit neu einlernen."))
        items = [(tr("Übernehmen"), self.take, True)]
        if marks.current:
            items.append((tr("Wieder gedruckte Kreuze"), self.back, False))
        self.set_buttons(items)
        self.live.update()

    def radius(self):
        return self.size.value() / 100 * self.live.source[1] / 2 if self.live.source else 0

    def clicked(self):
        self.draw_ring()

    def draw_ring(self, *_):
        if self.click is not None:
            self.live.ring = (*self.click, self.radius())
            self.live.update()

    def take(self):
        frame = getattr(self.window, "shown_frame", None)
        if frame is None:
            raise ValueError(tr("Kein aktuelles Kamerabild vorhanden"))
        if self.click is None:
            self.say(tr("Erst die Mitte der Markierung im Bild anklicken."), "error")
            return
        try:
            mark, exact = marks.learn(frame, self.click, self.radius())
        except ValueError as error:
            self.say(str(error), "error")
            return
        if mark.find(frame, near=self.click, search=.5) is None:
            self.say(tr("Die App findet diese Markierung nicht sicher wieder. Größe ändern oder eine andere nehmen."),
                     "error")
            return
        self.window.set_mark(mark)
        self.click = self.live.ring = None
        self.instruction.setText(tr("Zur Kontrolle hin und her fahren: Der grüne Kreis muss auf der Markierung bleiben."))
        self.say(tr("Angelernt. Die Mitte ist genau bestimmt.") if exact else
                 tr("Angelernt. Die Form ist nicht symmetrisch, deshalb gilt genau der Punkt, den du angeklickt hast."),
                 "ok")
        self.set_buttons([(tr("Fertig"), self.close, True), (tr("Noch einmal"), self.start, False)])

    def back(self):
        self.window.set_mark(None)
        self.close()
