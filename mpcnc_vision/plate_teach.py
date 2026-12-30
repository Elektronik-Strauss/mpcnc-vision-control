"""Plate teaching and nulling with the camera, independent of the machine zero.

Without limit switches the machine zero moves after every GRBL restart. Only two things matter:

* how the crosses A (bottom left), B (top left) and C (bottom right) lie to each other (the plate
  geometry, stored once), and
* where the plate lies relative to the current machine position (measured on every run).

The operator moves the camera roughly over a cross. The app finds the cross in the image, centres the
camera on it with small slow moves and reads its position. With the stored geometry it drives to the
next cross by itself. The camera-to-spindle offset comes from the calibration, which is also only
relative (pixel -> millimetre from the spindle), so it survives a restart as well.
"""
from dataclasses import dataclass
import logging
import time
import uuid

import cv2 as cv
import numpy as np

from .cross_calibration import approach, measure
from .geometry import MAX_STRETCH, plate_alignment, project, signed_area, skew_alignment
from .i18n import tr

LOG = logging.getLogger(__name__)

LABELS = "ABC"
LABELS_D = "ABCD"   # with the optional cross D (top right)
CAMERA_FEED = 1500.0     # mm/min, hard upper limit. The usual one is the setting camera_feed.
SEGMENT = 60.0           # long moves are split, each part is read back
CENTRE_STEP = 40.0       # largest single centring move (mm)
RECENTRE_PX = 40.0       # calibration: drive over the cross first if it is further from the image centre
CENTRE_PX = 2.0          # cross counts as centred within this many pixels
SCALE_LIMIT = 0.3        # beyond 30 % scale difference something else is wrong (wrong plate, focus)
TILT_NOTE_MM = 3.0       # height difference from which an uncorrected camera tilt is worth a hint
RETURN_LIMIT = 0.25      # mm, cross A measured again at the end may differ by this much
PROBE = 5.0              # mm, extra move for the height check when the cross was already centred


class NotFound(ValueError):
    """A cross was not where it was expected; the operator should move the camera roughly over it."""

    def __init__(self, label, message):
        super().__init__(message)
        self.label = label


@dataclass
class CrossReading:
    point: tuple          # machine XY of the cross centre (current session)
    spindle: tuple        # machine XY of the spindle while the cross was centred


def image_centre(camera):
    return np.array([(camera.config["width"] - 1) / 2, (camera.config["height"] - 1) / 2])


def to_undistorted(pixel, intrinsics):
    if intrinsics is None:
        return np.asarray(pixel, float)
    matrix, distortion = np.asarray(intrinsics["matrix"]), np.asarray(intrinsics["distortion"])
    return cv.undistortPoints(np.float32([[pixel]]), matrix, distortion, P=matrix)[0, 0].astype(float)


def to_raw(pixel, intrinsics):
    """Approximate raw pixel of an undistorted pixel (search hint only)."""
    if intrinsics is None:
        return np.asarray(pixel, float)
    matrix, distortion = np.asarray(intrinsics["matrix"]), np.asarray(intrinsics["distortion"])
    ray = np.linalg.inv(matrix) @ np.array([*pixel, 1.0])
    points, _ = cv.projectPoints(np.float32([[ray[0], ray[1], 1.0]]), np.zeros(3), np.zeros(3), matrix, distortion)
    return points[0, 0].astype(float)


def offset_mm(plane, pixel):
    """Cross position relative to the spindle for an undistorted pixel (extrapolates outside the domain)."""
    return project(plane["matrix"], [pixel])[0]


def mm_per_px(plane, centre):
    a, b = offset_mm(plane, centre), offset_mm(plane, centre + (1, 0))
    c = offset_mm(plane, centre + (0, 1))
    u, v = b - a, c - a
    return float(np.sqrt(abs(u[0] * v[1] - u[1] * v[0])))


def camera_distance(plane, intrinsics, centre):
    """Rough camera-to-plate distance in mm from the calibrated scale and the focal length."""
    if intrinsics is None:
        return None
    return float(np.asarray(intrinsics["matrix"])[0][0] * mm_per_px(plane, centre))


class PlateRun:
    """Measures the crosses of one plate in the current machine frame.

    ``geometry`` is the stored A, B, C (any frame, only their relation is used) or None when a new
    plate is taught. ``bound`` limits camera travel to a circle around the spindle position at the first cross.
    """

    def __init__(self, camera, controller, plane, intrinsics, feed, geometry=None, *, folder=None,
                 progress=None, planes=None, reach=()):
        self.camera, self.controller, self.plane, self.intrinsics = camera, controller, plane, intrinsics
        self.planes = [p for p in (planes or [plane])]
        self.notes = []
        self.height_change = None   # mm, + = camera higher than at calibration
        self.feed = min(float(feed), CAMERA_FEED)
        self.geometry = None if geometry is None else np.asarray(geometry, float)
        # Crosses this run must find: A, B, C, plus D if the plate has it. Teaching may add D (want_d).
        self.labels = LABELS_D if self.geometry is not None and len(self.geometry) == 4 else LABELS
        self.reach = [np.asarray(p, float) for p in reach]     # further places to visit, same frame as geometry
        self.folder, self.say = folder, progress or (lambda text: None)
        self.readings = {}
        self.scale_error = None
        self.manual = set()         # crosses put on the crosshair by hand
        self.drift = None           # mm, cross A at the end against cross A at the start
        self.z = None
        self.bound = None

    # -- motion -------------------------------------------------------------------------------
    def _travel(self, target):
        """Slow straight move at the current Z, split into read-back parts, never outside the bound."""
        target = np.asarray(target, float)
        if self.bound is not None and np.linalg.norm(target - self.bound[0]) > self.bound[1]:
            raise ValueError(tr("Die Fahrt wäre {:.0f} mm von der Stellung über dem ersten Kreuz entfernt, für "
                                "diese Platte sind höchstens {:.0f} mm vorgesehen. Abgebrochen.").format(
                                np.linalg.norm(target - self.bound[0]), self.bound[1]))
        here = np.asarray(self.controller.stable_position()[:2])
        steps = max(1, int(np.ceil(np.linalg.norm(target - here) / SEGMENT)))
        for index in range(1, steps):
            self.controller.move_xy(tuple(here + (target - here) * index / steps), self.feed)
        return approach(self.controller, target, self.feed, None)

    def _set_bound(self, point, spindle):
        """Limit for all later moves, around the spindle position at the first cross. Moves are spindle
        positions: measured from the cross itself, the camera offset would count as plate size."""
        if self.bound is not None:
            return
        spindle = np.asarray(spindle, float)
        if self.geometry is None:
            self.bound = (spindle, 600.0)
            return
        places = np.vstack([self.geometry, *self.reach])
        span = float(np.max(np.linalg.norm(places - self.geometry[0], axis=1)))
        tip = float(np.linalg.norm(np.asarray(point) - spindle)) + 10.0   # the tip may drive over cross A later
        self.bound = (spindle, max(span + 40.0, tip))

    # -- one cross --------------------------------------------------------------------------
    def _pixel(self, label, near_raw, search):
        raw = measure(self.camera, self.controller, near_raw, search=search, folder=self.folder,
                      where=tr(" (Kreuz {})").format(label), name=tr("Kreuz {}").format(label))
        return to_undistorted(raw, self.intrinsics)

    def centre_on(self, label, *, near=None, search=1.0):
        """Find the cross near ``near`` (undistorted pixel, default image centre) and centre the camera."""
        start = self.controller.stable_position()
        if not self.readings:
            self.z = start[2]
        elif abs(start[2] - self.z) > 0.05:
            raise ValueError(tr("Z hat sich seit Kreuz A verändert ({:.2f} → {:.2f} mm). Alle Kreuze auf derselben "
                                "Höhe messen.").format(self.z, start[2]))
        centre = image_centre(self.camera)
        spindle = np.asarray(start[:2], float)
        guess = centre if near is None else np.asarray(near, float)
        try:
            pixel = self._pixel(label, to_raw(guess, self.intrinsics), search)
        except ValueError as error:
            if near is not None:
                raise NotFound(label, tr("An der angeklickten Stelle wurde kein Kreuz {} erkannt. Genauer auf die "
                                         "Kreuzmitte klicken oder Kreuz {} mit dem Steuerkreuz genau ins "
                                         "Fadenkreuz fahren und „{} steht genau im Fadenkreuz“ drücken.").format(
                                         label, label, label)) from error
            raise NotFound(label, tr("Kreuz {} nicht sicher erkannt. Kamera ungefähr über Kreuz {} fahren und im "
                                     "Livebild auf die Kreuzmitte klicken, dann „{} hier suchen“. Oder Kreuz {} "
                                     "genau ins Fadenkreuz fahren und „{} steht genau im Fadenkreuz“.\n\nDetails: "
                                     "{}").format(label, label, label, label, label, error)) from error
        samples = [(pixel, spindle)]
        for _ in range(5):
            if np.linalg.norm(pixel - centre) <= CENTRE_PX:
                break
            point = spindle + self._off(pixel)
            target = point - self._off(centre)
            if np.linalg.norm(target - spindle) > CENTRE_STEP:
                raise NotFound(label, tr("Kreuz {} liegt zu weit am Bildrand. Kamera näher heranfahren und „{} "
                                         "hier suchen“ drücken.").format(label, label))
            self.say(tr("Kreuz {}: Kamera zentrieren …").format(label))
            spindle = self._travel(target)
            pixel = self._pixel(label, to_raw(centre, self.intrinsics), 0.35)
            samples.append((pixel, spindle))
        else:
            raise ValueError(tr("Kreuz {} lässt sich nicht zentrieren. Sitzt die Kamera fest, und passt die "
                                "Kalibrierung „Kamera zur Spindel“ zu dieser Kamera?").format(label))
        self.controller.expect_position((*spindle, self.z), tolerance=0.01)
        if self.scale_error is None:
            self._check_height(label, samples, spindle + offset_mm(self.plane, pixel), spindle, centre)
        point = spindle + self._off(pixel)
        self.readings[label] = CrossReading(tuple(float(v) for v in point), tuple(float(v) for v in spindle))
        self._set_bound(point, spindle)
        return self.readings[label]

    def _check_height(self, label, samples, point, spindle, centre):
        """The camera must stand on the calibrated height: the same cross seen off centre must give the
        same machine point. Replaces the absolute Z check, which is useless without a homed Z."""
        best = max(samples[:-1], key=lambda s: np.linalg.norm(offset_mm(self.plane, s[0])
                                                                - offset_mm(self.plane, centre)), default=None)
        if best is None or np.linalg.norm(offset_mm(self.plane, best[0]) - offset_mm(self.plane, centre)) < 3:
            self.say(tr("Kreuz {}: Höhe prüfen …").format(label))
            probe = self._travel(spindle + (PROBE, PROBE * 0.6))
            expected = centre + np.linalg.solve(self._jacobian(centre), -np.array([PROBE, PROBE * 0.6]))
            try:
                best = (self._pixel(label, to_raw(expected, self.intrinsics), 0.2), probe)
            except ValueError:
                self._travel(spindle)
                return  # cross not recognised: height stays unchecked (operator mode)
            self._travel(spindle)
        d = offset_mm(self.plane, best[0]) - offset_mm(self.plane, centre)
        seen = best[1] + offset_mm(self.plane, best[0])
        error = float(np.dot(seen - point, d) / np.dot(d, d))
        if abs(error) > SCALE_LIMIT:
            raise ValueError(tr("Der Bildmaßstab weicht {:+.0f} % von der Kalibrierung ab. Ist das Bild scharf und "
                                "steht die Kamera ungefähr auf Arbeitshöhe?").format(error * 100))
        self.scale_error = error
        distance = camera_distance(self.plane, self.intrinsics, centre)
        if distance:
            self.height_change = -error * distance
            if len(self.planes) >= 2:
                self.notes.append(tr("Kamerahöhe {:+.1f} mm, ausgeglichen.").format(self.height_change))
            elif abs(self.height_change) > TILT_NOTE_MM:
                self.notes.append(tr("Kamerahöhe {:+.1f} mm, ausgeglichen. Bei schräger Kamera kann der Nullpunkt "
                                     "um {:.2f} mm je Grad abweichen. Genauer: Z anpassen oder bei „Kamera zur "
                                     "Spindel“ eine zweite Höhe dazunehmen.").format(
                                     self.height_change, abs(self.height_change) * 0.035))
            else:
                self.notes.append(tr("Kamerahöhe {:+.1f} mm, ausgeglichen.").format(self.height_change))

    def scale(self):
        """Measured mm per pixel relative to the calibration (1 = same height)."""
        return 1.0 if self.scale_error is None else 1.0 - self.scale_error

    def _centre_offset(self):
        """Image centre relative to the spindle at the current height. With two calibrated heights a
        tilted camera is taken into account (the offset changes linearly with the height)."""
        centre = image_centre(self.camera)
        base = offset_mm(self.plane, centre)
        if self.scale_error is None or len(self.planes) < 2:
            return base
        now = self.scale() * mm_per_px(self.plane, centre)
        pairs = sorted(((mm_per_px(p, centre), offset_mm(p, centre)) for p in self.planes), key=lambda t: t[0])
        (m0, o0), (m1, o1) = pairs[0], pairs[-1]
        if m1 - m0 < 1e-6:
            return base
        return o0 + (o1 - o0) * (now - m0) / (m1 - m0)

    def _off(self, pixel):
        """Cross relative to the spindle for an undistorted pixel, at the current height."""
        centre = image_centre(self.camera)
        return self._centre_offset() + self.scale() * (offset_mm(self.plane, pixel) - offset_mm(self.plane, centre))

    def take_centre(self, label):
        """Operator mode: the cross stands exactly on the crosshair. No recognition needed."""
        here = self.controller.stable_position()
        if not self.readings:
            self.z = here[2]
        elif abs(here[2] - self.z) > 0.05:
            raise ValueError(tr("Z hat sich seit Kreuz A verändert ({:.2f} → {:.2f} mm). Alle Kreuze auf derselben "
                                "Höhe messen.").format(self.z, here[2]))
        spindle = np.asarray(here[:2], float)
        point = spindle + self._off(image_centre(self.camera))
        self.manual.add(label)
        self.readings[label] = CrossReading(tuple(float(v) for v in point), tuple(float(v) for v in spindle))
        self._set_bound(point, spindle)
        return self.readings[label]

    def _jacobian(self, centre):
        a = offset_mm(self.plane, centre)
        return np.column_stack((offset_mm(self.plane, centre + (1, 0)) - a, offset_mm(self.plane, centre + (0, 1)) - a))

    # -- several crosses -------------------------------------------------------------------
    def predict(self, label):
        """Machine XY where the cross should be, from the stored geometry and what is measured so far."""
        if self.geometry is None or not self.readings or LABELS_D.index(label) >= len(self.geometry):
            return None
        index = LABELS_D.index(label)
        known = [(LABELS_D.index(k), np.asarray(r.point)) for k, r in self.readings.items()]
        if len(known) == 1:
            i, p = known[0]
            return p + self.geometry[index] - self.geometry[i]
        (i, p), (j, q) = known[:2]
        ref, seen = self.geometry[j] - self.geometry[i], q - p
        angle = np.arctan2(seen[1], seen[0]) - np.arctan2(ref[1], ref[0])
        rot = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        return p + rot @ (self.geometry[index] - self.geometry[i])

    def use_plate(self, geometry, reach=()):
        """Cross A is known, but it is another plate than expected."""
        first = self.readings["A"]
        self.geometry, self.reach = np.asarray(geometry, float), [np.asarray(p, float) for p in reach]
        self.labels = LABELS_D if len(self.geometry) == 4 else LABELS
        self.bound = None
        self._set_bound(first.point, first.spindle)

    def drive_over(self, place):
        """Camera over a place in stored plate coordinates, turned as far as the crosses found so far tell."""
        place = np.asarray(place, float)
        known = [(LABELS_D.index(k), np.asarray(r.point)) for k, r in self.readings.items()]
        i, p = known[0]
        turn = np.eye(2)
        if len(known) > 1:
            j, q = known[1]
            ref, seen = self.geometry[j] - self.geometry[i], q - p
            angle = np.arctan2(seen[1], seen[0]) - np.arctan2(ref[1], ref[0])
            turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        self._travel(p + turn @ (place - self.geometry[i]) - self._off(image_centre(self.camera)))

    def drive_to(self, label):
        """Drive the camera over the predicted cross, then centre. Raises NotFound if it is not there."""
        predicted = self.predict(label)
        if predicted is None:
            raise NotFound(label, tr("Kamera ungefähr über Kreuz {} fahren und „{} hier suchen“ drücken.").format(
                                     label, label))
        centre = image_centre(self.camera)
        self.say(tr("Fahre Kamera zu Kreuz {} …").format(label))
        self._travel(predicted - self._off(centre))
        uncertain = len(self.readings) < 2
        return self.centre_on(label, search=0.8 if uncertain else 0.4)

    def check_return(self):
        """After the last cross: measure A once more. Lost steps or a frame that settles during the run would
        look like skew, and three crosses alone cannot tell. The later reading of A is kept."""
        first = self.readings["A"]
        if "A" in self.manual:
            self.notes.append(tr("Kreuz A nicht nachgemessen (von Hand eingestellt)."))
            return
        self.say(tr("Kontrolle: fahre zurück zu Kreuz A und messe es noch einmal …"))
        self._travel(first.spindle)
        try:
            again = self.centre_on("A", search=0.35)
        except NotFound as error:
            raise ValueError(tr("Kontrolle nicht möglich: Kreuz A wurde am Ende nicht wiedergefunden. Bitte noch "
                                "einmal von vorn.")) from error
        self.drift = float(np.linalg.norm(np.subtract(again.point, first.point)))
        LOG.info("Kontrolle Kreuz A: Start (%.3f, %.3f), Ende (%.3f, %.3f), Unterschied %.3f mm",
                 *first.point, *again.point, self.drift)

    def drift_problem(self):
        """Text if the machine moved during the run, else None."""
        if self.drift is None or self.drift <= RETURN_LIMIT:
            return None
        return (tr("Kreuz A liegt am Ende {:.2f} mm neben der ersten Messung (erlaubt {:g} mm). Die Platte liegt "
                   "fest, also hat die Maschine unterwegs Schritte verloren oder sich gesetzt. Bitte noch einmal "
                   "starten. Kommt es wieder: Riemen, Madenschrauben und Motorstrom prüfen.").format(
                   self.drift, RETURN_LIMIT))

    def points(self):
        return [self.readings[label].point for label in self.labels if label in self.readings]

    def complete(self):
        return all(label in self.readings for label in self.labels)


def taught_geometry(points):
    points = np.asarray(points, float)
    if abs(signed_area(points)) < 1:
        raise ValueError(tr("Kreuze A, B, C liegen fast auf einer Linie. Richtige Kreuze angefahren?"))
    if signed_area(points) > 0:  # A bottom left, B top left, C bottom right turns clockwise
        raise ValueError(tr("Reihenfolge stimmt nicht: A unten links, B oben links, C unten rechts."))
    if len(points) == 4:
        a, b, c, d = points
        # D top right: on the far side of the line B–C from A, away from all other crosses.
        side = lambda p: (c[0] - b[0]) * (p[1] - b[1]) - (c[1] - b[1]) * (p[0] - b[0])
        if side(a) * side(d) >= 0 or min(np.linalg.norm(d - p) for p in (a, b, c)) < 10:
            raise ValueError(tr("Kreuz D muss oben rechts liegen, gegenüber von A und mindestens 10 mm von den "
                                "anderen Kreuzen entfernt."))
    return [[float(x), float(y)] for x, y in points]


def carry_origin(old_refs, old_origin, new_refs, tolerance=1.0):
    """Workpiece zero in the new frame, if old and new crosses are the same plate (distances match)."""
    old, new = np.asarray(old_refs, float)[:3], np.asarray(new_refs, float)[:3]
    errors = [abs(np.linalg.norm(old[i] - old[j]) - np.linalg.norm(new[i] - new[j]))
              for i, j in ((0, 1), (0, 2), (1, 2))]
    try:   # same plate, but the machine axes stand at another angle than when it was taught
        return [float(v) for v in skew_alignment(old, new, old_origin, 180.0, None).origin], float(max(errors))
    except ValueError:
        pass
    if max(errors) > tolerance:
        return None, float(max(errors))
    ref, seen = old[1] - old[0], new[1] - new[0]
    angle = np.arctan2(seen[1], seen[0]) - np.arctan2(ref[1], ref[0])
    rot = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    shift = new[:2].mean(axis=0) - rot @ old[:2].mean(axis=0)
    return [float(v) for v in rot @ np.asarray(old_origin, float) + shift], float(max(errors))


def relative_measurement(carrier, points, measurement_type, max_stretch=MAX_STRETCH):
    """Alignment of the stored geometry to the crosses measured now. No absolute shift limit."""
    alignment = plate_alignment(carrier.references, points, carrier.origin, carrier.distance_tol,
                                carrier.residual_tol, carrier.max_angle, None, max_stretch)
    return measurement_type(alignment, carrier.id, "kreuze-relativ", uuid.uuid4().hex, time.monotonic())


def plate_pose(references, points):
    """(2×2 matrix, shift) mapping stored plate coordinates to current machine XY."""
    ref, seen = np.asarray(references, float), np.asarray(points, float)
    if len(ref) == 3:   # the machine may stand skewed against the teaching day: affine map through A, B, C
        solution = np.linalg.solve(np.column_stack((ref, np.ones(3))), seen)
        return solution[:2].T, solution[2]
    a, b = ref[1] - ref[0], seen[1] - seen[0]
    angle = np.arctan2(b[1], b[0]) - np.arctan2(a[1], a[0])
    rot = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    shift = seen[:2].mean(axis=0) - rot @ ref[:2].mean(axis=0)
    return rot, shift


class NeedClick(ValueError):
    """The cross was not recognised at a calibration position; the operator clicks it in the live image."""

    def __init__(self, number, message):
        super().__init__(message)
        self.number = number


PROBES = [(0, 0), (1, 0), (0, 1), (1, 1), (-1, 1), (-1, 0), (0, 0), (-1, -1), (0, -1), (1, -1), (0, 0)]


class CentreCalibration:
    """Camera-to-spindle calibration around the image centre only.

    The spindle tip was put over the cross by hand (``tip_xy``). The camera then looks at the same
    cross from a few positions within ±``step`` mm, so the cross stays near the middle of the image:
    no long moves, no image edges. Each position: recognise the cross, or let the operator click it.
    Pixels are undistorted; the result maps them to millimetres from the spindle (affine fit).
    """

    def __init__(self, camera, controller, tip_xy, intrinsics, feed, *, step=6.0, folder=None, progress=None):
        self.camera, self.controller, self.intrinsics = camera, controller, intrinsics
        self.tip = np.asarray(tip_xy, float)
        self.feed, self.step, self.folder = min(float(feed), CAMERA_FEED), float(step), folder
        self.say = progress or (lambda text: None)
        self.samples = []      # (undistorted pixel, spindle xy, clicked)
        self.start = None
        self.z = None
        self.centred = False   # the camera was driven over the cross once

    def centre(self):
        return image_centre(self.camera)

    def _detect(self, near, search, number):
        try:
            raw = measure(self.camera, self.controller, to_raw(near, self.intrinsics), search=search,
                          folder=self.folder, where=tr(" (Position {} von {})").format(
                                                       number, len(PROBES)), name=tr("Das Kreuz"))
        except ValueError as error:
            raise NeedClick(number, tr("Position {} von {}: Kreuz nicht sicher erkannt. Bitte im Livebild genau "
                                       "auf die Kreuzmitte klicken, dann geht es weiter.\n\nDetails: {}").format(
                                       number, len(PROBES), error)) from error
        return to_undistorted(raw, self.intrinsics)

    def _detect_or_click(self, clicked, number):
        """Refine a clicked pixel on the cross; if that fails the click itself counts."""
        try:
            return self._detect(np.asarray(clicked, float), 0.06, number), True
        except NeedClick:
            return np.asarray(clicked, float), True

    def begin(self, *, manual=False, clicked=None):
        """First view. manual: the operator has put the cross exactly on the crosshair."""
        here = self.controller.stable_position()
        self.start, self.z = np.asarray(here[:2], float), here[2]
        if manual:
            pixel, was_clicked = self._detect_or_click(self.centre(), 1)  # by eye, refined if recognised
        elif clicked is not None:
            pixel, was_clicked = self._detect_or_click(clicked, 1)
        else:
            try:
                pixel, was_clicked = self._detect(self.centre(), 0.6, 1), False
            except NeedClick as error:
                raise NeedClick(1, tr("Kreuz nicht sicher erkannt. Im Livebild genau auf die Kreuzmitte klicken, "
                                      "oder das Kreuz mit dem Steuerkreuz genau ins Fadenkreuz fahren und „Kreuz "
                                      "steht genau im Fadenkreuz“ drücken.\n\nDetails: {}").format(error)) from error
        self.samples = [(pixel, self.start.copy(), was_clicked)]

    def _estimate(self):
        """Affine pixel -> mm from the spindle, from the samples so far (None if too few)."""
        if len(self.samples) < 3:
            return None
        pixels = np.array([[*p, 1.0] for p, _, _ in self.samples])
        targets = np.array([self.tip - s for _, s, _ in self.samples])
        if np.linalg.matrix_rank(pixels) < 3:
            return None
        solution, *_ = np.linalg.lstsq(pixels, targets, rcond=None)
        return solution.T  # 2 x 3

    def _expected(self, spindle):
        affine = self._estimate()
        first_pixel, first_spindle, _ = self.samples[0]
        if affine is None:
            return first_pixel, 0.35
        jac = affine[:, :2]
        return first_pixel + np.linalg.solve(jac, -(spindle - first_spindle)), 0.12

    def run(self, clicked=None):
        """Visit the remaining positions. ``clicked``: the operator's pixel for the position that failed
        (the machine still stands there)."""
        if self.start is None:
            raise ValueError(tr("Zuerst die Startposition erfassen"))
        while len(self.samples) < len(PROBES):
            if len(self.samples) == 3 and clicked is None and not self.centred:
                self._drive_over_cross()
            number = len(self.samples) + 1
            target = self.start + np.asarray(PROBES[number - 1], float) * self.step
            if clicked is not None:
                pixel, was_clicked = self._detect_or_click(clicked, number)
                clicked = None
            else:
                self.say(tr("Kamera einlernen: Position {} von {} …").format(number, len(PROBES)))
                approach(self.controller, target, self.feed, None)
                expected, search = self._expected(target)
                pixel, was_clicked = self._detect(expected, search, number), False
            self.controller.expect_position((*target, self.z), tolerance=0.01)
            self.samples.append((pixel, target, was_clicked))
        approach(self.controller, self.start, self.feed, None)
        return self.result()

    def _fit(self, samples, perspective):
        """3 x 3 matrix undistorted pixel -> mm from the spindle, or None."""
        pixels = np.array([p for p, _, _ in samples], float)
        targets = np.array([self.tip - s for _, s, _ in samples])
        if perspective:
            matrix, _ = cv.findHomography(pixels, targets, 0)
            return matrix
        solution, *_ = np.linalg.lstsq(np.column_stack((pixels, np.ones(len(pixels)))), targets, rcond=None)
        return np.vstack((solution.T, [0.0, 0.0, 1.0]))

    def _judge(self, perspective):
        """(matrix, deviation per position, control deviation per position) in mm."""
        matrix = self._fit(self.samples, perspective)
        if matrix is None:
            return None
        deviation, control = [], [0.0]
        for index, (pixel, spindle, _) in enumerate(self.samples):
            deviation.append(project(matrix, [pixel])[0] + spindle - self.tip)
            if index:  # each position checked against a fit without it
                rest = self._fit(self.samples[:index] + self.samples[index + 1:], perspective)
                if rest is None:
                    return None
                control.append(float(np.linalg.norm(project(rest, [pixel])[0] + spindle - self.tip)))
        return matrix, np.array(deviation), control

    def _drive_over_cross(self):
        """Three views tell how the camera is turned. Put the cross into the image centre, then start the
        positions again from there: later the camera also measures in the image centre."""
        self.centred = True
        first_pixel, first_spindle, _ = self.samples[0]
        away = self.centre() - first_pixel
        if np.linalg.norm(away) <= RECENTRE_PX:
            return
        target = first_spindle - self._estimate()[:, :2] @ away
        if np.linalg.norm(target - first_spindle) > CENTRE_STEP:
            raise ValueError(tr("Das Kreuz liegt zu weit von der Bildmitte entfernt. Kamera mit den Pfeilen näher "
                                "über das Kreuz fahren und erneut starten."))
        self.say(tr("Kamera einlernen: fahre die Kamera genau über das Kreuz …"))
        LOG.info("Einlernen: Kreuz bei %.1f/%.1f px, fahre Kamera von %.3f/%.3f nach %.3f/%.3f",
                 *first_pixel, *first_spindle, *target)
        approach(self.controller, target, self.feed, None)
        self.controller.expect_position((*target, self.z), tolerance=0.01)
        self.start, self.samples = target, []
        self.samples = [(self._detect(self.centre(), 0.35, 1), target.copy(), False)]

    def _curved(self):
        """Fit with quadratic terms for what the lens correction leaves over. Returns the straight map that
        touches it in the middle of the positions, the deviations, and how far the middle moves (mm) if any
        single position is left out."""
        pixels = np.array([p for p, _, _ in self.samples], float)
        targets = np.array([self.tip - s for _, s, _ in self.samples])
        middle, size = self.centre(), 300.0
        x = (pixels - middle) / size
        basis = np.column_stack((np.ones(len(x)), x, x[:, 0] ** 2, x[:, 0] * x[:, 1], x[:, 1] ** 2))
        if np.linalg.matrix_rank(basis) < 6:
            return None
        solve = lambda keep: np.linalg.lstsq(basis[keep], targets[keep], rcond=None)[0]
        every = np.arange(len(x))
        full = solve(every)
        shifts = [0.0] + [float(np.linalg.norm(solve(every != i)[0] - full[0])) for i in every[1:]]
        linear = full[1:3].T / size
        matrix = np.eye(3)
        matrix[:2, :2], matrix[:2, 2] = linear, full[0] - linear @ middle
        return matrix, basis @ full - targets, shifts

    def result(self, tolerance=0.1):
        if self._estimate() is None:
            raise ValueError(tr("Zu wenige Messpositionen"))
        matrix, deviation, controls = self._judge(False)
        model = "gerade"
        if len(self.samples) == len(PROBES):
            # A camera that does not look straight down shows the plate in perspective. Only used if it
            # explains the measurements clearly better, also at the positions left out of the fit.
            tilted = self._judge(True)
            if tilted is not None and max(tilted[2]) < 0.7 * max(controls):
                matrix, deviation, controls = tilted
                model = "geneigt"
            curved = self._curved()
            worst_of = lambda values: float(np.max(np.linalg.norm(values, axis=1)))
            if curved is not None and worst_of(curved[1]) < 0.5 * worst_of(deviation):
                matrix, deviation, controls = curved
                model = "gekrümmt"
        fit, control = float(np.max(np.linalg.norm(deviation, axis=1))), max(controls)
        centres = [i for i, offset in enumerate(PROBES) if offset == (0, 0)]
        repeat_points = deviation[centres]
        repeat = float(np.max(np.linalg.norm(repeat_points[:, None] - repeat_points[None], axis=2)))
        clicked = sum(1 for _, _, c in self.samples if c)
        for number, ((pixel, spindle, by_click), off) in enumerate(zip(self.samples, deviation), 1):
            LOG.info("Einlernen Position %d: Bild %.2f/%.2f px, Spindel %.3f/%.3f, Abweichung %+.3f/%+.3f mm%s",
                     number, *pixel, *spindle, *off, " (Klick)" if by_click else "")
        LOG.info("Einlernen Ergebnis: Modell %s, Fit %.3f, Kontrolle %.3f, Wiederholung %.3f mm",
                 model, fit, control, repeat)
        limit = tolerance if not clicked else max(tolerance, 0.2)
        if max(fit, control) > limit or repeat > limit:
            worst = int(np.argmax(controls)) + 1
            raise ValueError(tr("Kamera einlernen nicht genau genug (Fit {:.3f}, Kontrolle {:.3f}, Wiederholung "
                                "{:.3f} mm, erlaubt {:.1f} mm; größte Abweichung an Position {}). Sitzt die Kamera "
                                "fest und liegt das Kreuz unverrückbar? Späne vom Kreuz wischen, beim Klicken "
                                "genau die Kreuzmitte treffen und erneut starten.").format(
                                fit, control, repeat, limit, worst))
        w, h = self.camera.config["width"], self.camera.config["height"]
        domain = [[0.15 * w, 0.15 * h], [0.85 * w, 0.15 * h], [0.85 * w, 0.85 * h], [0.15 * w, 0.85 * h]]
        return {"z": float(self.z), "matrix": matrix.tolist(), "domain": domain, "fit_mm": fit,
                "control_mm": control, "offset_mm": fit, "repeat_mm": repeat, "method": "geführt",
                "source": "mitte", "marker_xy": self.tip.tolist(), "clicked": clicked}
