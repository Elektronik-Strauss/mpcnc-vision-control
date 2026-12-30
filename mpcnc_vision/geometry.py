"""Calibration and carrier geometry. All machine quantities are in millimetres."""
from dataclasses import dataclass

import cv2 as cv
import numpy as np

from .i18n import tr


def coordinates(values, columns):
    points = np.asarray(values, dtype=float)
    if points.ndim != 2 or points.shape[1] != columns or not np.isfinite(points).all():
        raise ValueError(tr("Endliche Punktliste mit {} Koordinaten pro Zeile erforderlich").format(columns))
    return points


def project(matrix, points):
    points = coordinates(points, 2)
    homogeneous = np.column_stack((points, np.ones(len(points)))) @ np.asarray(matrix).T
    if np.any(np.abs(homogeneous[:, 2]) < 1e-10):
        raise ValueError(tr("Projektionspunkt liegt außerhalb der gültigen Ebene"))
    return homogeneous[:, :2] / homogeneous[:, 2:]


def convex_domain(points):
    hull = cv.convexHull(np.float32(points))
    if cv.contourArea(hull) < 1e-4:
        raise ValueError(tr("Kalibrierpunkte müssen eine Fläche abdecken"))
    return hull[:, 0].tolist()


LENS_FIT_LIMIT = 1.0        # px RMS over all used views
LENS_CONTROL_LIMIT = 1.5    # px RMS, every view checked against a model fitted without it
MIN_LENS_VIEWS = 10
# Lens models from simple to rich. The simple one (no k3) is preferred: with small boards k3
# overfits and ruins the image corners. Wide-angle lenses need the rational model.
LENS_MODELS = (cv.CALIB_FIX_K3, 0, cv.CALIB_RATIONAL_MODEL)
LENS_MODEL_NAMES = ("Standard", tr("Standard + k3"), tr("Weitwinkel"))
REGIONS = (tr("oben links"), tr("oben Mitte"), tr("oben rechts"), tr("links Mitte"), tr("Mitte"), tr("rechts Mitte"),
           tr("unten links"), tr("unten Mitte"), tr("unten rechts"))


class LensCheckError(ValueError):
    """Lens check failed. `bad` holds the 0-based indices of views that should be replaced."""

    def __init__(self, message, bad=()):
        super().__init__(message)
        self.bad = tuple(sorted(set(int(index) for index in bad)))


def find_chessboard(gray, columns, rows):
    found, corners = cv.findChessboardCornersSB(gray, (columns, rows), flags=cv.CALIB_CB_ACCURACY)
    # OpenCV 4 gives (N, 1, 2), newer versions (N, 2). The rest of the app expects (N, 1, 2).
    return np.asarray(corners, np.float32).reshape(-1, 1, 2) if found else None


def view_signature(corners, columns):
    return np.asarray(corners)[[0, columns-1, -1, -columns], 0].ravel()


def similar_view(signature, signatures, resolution):
    """Index of an earlier view in almost the same place (also when turned by 180°), else None."""
    turned = signature.reshape(4, 2)[[2, 3, 0, 1]].ravel()
    for index, previous in enumerate(signatures):
        if min(np.linalg.norm(signature - previous), np.linalg.norm(turned - previous)) <= min(resolution)*0.04:
            return index
    return None


def uncovered_regions(patterns, resolution):
    """3×3 image regions without any chessboard corner."""
    w, h = resolution
    seen = set()
    for corners in patterns:
        for u, v in np.asarray(corners).reshape(-1, 2):
            seen.add(min(int(3*v/h), 2)*3 + min(int(3*u/w), 2))
    return [REGIONS[index] for index in range(9) if index not in seen]


def _names(numbers):
    numbers = [number + 1 for number in sorted(numbers)]
    return (tr("Bild ") if len(numbers) == 1 else tr("Bilder ")) + ", ".join(map(str, numbers))


def fit_intrinsics(images, columns, rows, square_mm):
    if len(images) < MIN_LENS_VIEWS or min(columns, rows) < 3 or square_mm <= 0:
        raise ValueError(tr("Mindestens {} Schachbrettbilder und gültige Rasterdaten erforderlich").format(
                            MIN_LENS_VIEWS))
    resolution = (images[0].shape[1], images[0].shape[0])
    patterns, missing = {}, []
    for index, image in enumerate(images):
        gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY) if image.ndim == 3 else image
        if gray.shape[::-1] != resolution:
            raise ValueError(tr("Die Bilder haben unterschiedliche Auflösungen"))
        corners = find_chessboard(gray, columns, rows)
        if corners is None:
            missing.append(index)
        else:
            patterns[index] = corners
    if len(patterns) < MIN_LENS_VIEWS:
        raise LensCheckError(
            tr("Schachbrett nur in {} von {} Bildern erkannt ({} ohne Brett). Prüfen, ob „{} × {} innere Ecken“ "
               "zum gedruckten Brett passt (Ecken zählen, an denen sich vier Felder berühren), das ganze Brett im "
               "Bild liegt und es scharf ist.").format(
               len(patterns), len(images), _names(missing), columns, rows), missing)
    return fit_lens(patterns, resolution, columns, rows, square_mm)


def _calibrate(template, patterns, indices, resolution, model, guess=None):
    flags = model | (cv.CALIB_USE_INTRINSIC_GUESS if guess is not None else 0)
    matrix, distortion = (None, None) if guess is None else (guess[0].copy(), guess[1].copy())
    criteria = (cv.TERM_CRITERIA_COUNT + cv.TERM_CRITERIA_EPS, 30 if guess is not None else 60, 1e-7)
    rms, matrix, distortion, _, _, _, _, per_view = cv.calibrateCameraExtended(
        [template]*len(indices), [patterns[i] for i in indices], resolution, matrix, distortion, flags=flags,
        criteria=criteria)
    return float(rms), matrix, distortion, per_view.ravel()


def _held_out_error(template, observed, matrix, distortion):
    """Pose from alternate corners, error on the remaining corners."""
    ok, rotation, translation = cv.solvePnP(np.ascontiguousarray(template[::2]),
                                            np.ascontiguousarray(observed[::2]), matrix, distortion)
    if not ok:
        return np.array([np.inf])
    predicted, _ = cv.projectPoints(np.ascontiguousarray(template[1::2]), rotation, translation, matrix, distortion)
    return np.linalg.norm((observed[1::2] - predicted)[:, 0], axis=1)


def _robust_fit(template, patterns, indices, resolution, model):
    # Drop single bad views (shaken, bent, refocused) as long as enough remain.
    used, dropped = list(indices), []
    while True:
        rms, matrix, distortion, per_view = _calibrate(template, patterns, used, resolution, model)
        worst = int(np.argmax(per_view))
        if len(used) <= MIN_LENS_VIEWS or per_view[worst] <= max(3*np.median(per_view), 0.5):
            break
        dropped.append(used.pop(worst))
    by_view = {}
    for index in used:
        others = [i for i in used if i != index]
        _, other_matrix, other_distortion, _ = _calibrate(template, patterns, others, resolution, model,
                                                          (matrix, distortion))
        by_view[index] = _held_out_error(template, patterns[index], other_matrix, other_distortion)
    control = float(np.sqrt(np.mean(np.square(np.concatenate(list(by_view.values()))))))
    return {"rms": rms, "matrix": matrix, "distortion": distortion, "per_view": per_view, "used": used,
            "dropped": dropped, "by_view": by_view, "control": control if np.isfinite(control) else np.inf}


def fit_lens(patterns, resolution, columns, rows, square_mm):
    """patterns: {view index: detected corners}. Indices are reported to the user as numbers from 1."""
    template = np.zeros((columns*rows, 3), np.float32)
    template[:, :2] = np.mgrid[:columns, :rows].T.reshape(-1, 2) * square_mm
    indices = sorted(patterns)
    distinct, twins = [], []
    for index in indices:
        signature = view_signature(patterns[index], columns)
        if similar_view(signature, [view_signature(patterns[i], columns) for i in distinct], resolution) is None:
            distinct.append(index)
        else:
            twins.append(index)
    gaps = uncovered_regions(patterns.values(), resolution)
    if len(distinct) < MIN_LENS_VIEWS - 2:
        raise LensCheckError(
            tr("Zu viele fast gleiche Bilder ({}). Das Brett für jedes Bild deutlich verschieben oder ankippen").format(
               _names(twins)) + (tr(", vor allem nach {}").format(', '.join(gaps)) if gaps else "") + ".", twins)
    best = None
    for name, model in zip(LENS_MODEL_NAMES, LENS_MODELS):
        fit = _robust_fit(template, patterns, indices, resolution, model)
        fit["model"] = name
        # A richer model must clearly beat the simpler one in the independent check.
        if best is None or (fit["control"] < 0.85 * best["control"] and len(fit["used"]) >= len(best["used"])):
            best = fit
        if best["rms"] <= LENS_FIT_LIMIT and best["control"] <= LENS_CONTROL_LIMIT:
            break
    rms, matrix, distortion = best["rms"], best["matrix"], best["distortion"]
    used, dropped, control_by_view, control = best["used"], best["dropped"], best["by_view"], best["control"]
    per_view = best["per_view"]
    if not np.isfinite(rms + control) or min(matrix[0, 0], matrix[1, 1]) <= 0:
        raise LensCheckError(tr("Linsenmodell nicht bestimmbar. Neu aufnehmen: Brett ganz im Bild, scharf, in "
                                "Mitte, Ecken und Rändern und einige Male schräg."), used)
    view_rms = dict(zip(used, per_view))
    if rms > LENS_FIT_LIMIT:
        bad = [i for i in used if view_rms[i] > LENS_FIT_LIMIT] + dropped
        if len(bad) > len(used) // 2:
            raise LensCheckError(
                tr("Linsenprüfung nicht bestanden: Bildfehler {:.2f} px (erlaubt {:.1f} px) in fast allen Bildern. "
                   "Das liegt meist nicht an einzelnen Bildern, sondern an: 1. Papier nicht ganz eben (vollflächig "
                   "auf eine feste, ebene Platte kleben, keine Wellen oder Blasen). 2. Autofokus der Kamera aktiv "
                   "(Einstellungen → „Alle Kamerawerte als Text bearbeiten“: autofocus auf 0 setzen). 3. Brett "
                   "oder Maschine beim Übernehmen nicht still. Danach alle Bilder neu aufnehmen.").format(
                   rms, LENS_FIT_LIMIT))
        raise LensCheckError(
            tr("Linsenprüfung nicht bestanden: Bildfehler {:.2f} px (erlaubt {:.1f} px). Auffällig: {}. Typische "
               "Ursachen: Brett beim Übernehmen bewegt, Papier an dieser Stelle nicht eben oder Autofokus hat "
               "nachgestellt. Brett ruhig hinlegen und diese Bilder neu aufnehmen.").format(
               rms, LENS_FIT_LIMIT, _names(bad)), bad)
    if control > LENS_CONTROL_LIMIT:
        typical = np.median([np.sqrt(np.mean(np.square(e))) for e in control_by_view.values()])
        bad = [i for i, e in control_by_view.items() if np.sqrt(np.mean(np.square(e))) > max(2*typical, 1.0)]
        where = tr(" Noch kein Brett {}: {}.").format(
                   tr("bei") if len(gaps) == 1 else tr("in den Bereichen"), ', '.join(gaps)) if gaps else ""
        raise LensCheckError(
            tr("Linsenprüfung nicht bestanden: Gegenprobe {:.2f} px (erlaubt {:.1f} px). Die Bilder decken das "
               "Kamerabild nicht gut genug ab.").format(control, LENS_CONTROL_LIMIT) + where +
            tr(" Weitere Bilder mit dem Brett in den Ecken und an den Rändern aufnehmen und 3–4 Bilder schräg "
               "angekippt (etwa 20–30°).") + (tr(" {} passen schlecht zu den übrigen.").format(_names(bad))
                                          if bad else ""), bad)
    return {"size": list(resolution), "matrix": matrix.tolist(), "distortion": distortion.ravel().tolist(),
            "rms_px": rms, "control_rms_px": control, "views_used": len(used), "lens_model": best["model"],
            "views_dropped": [index + 1 for index in sorted(dropped)]}


def fit_plane(z, fit, check, offset_check, tolerance, repeat_limit):
    """Rows: [u, v, target_machine_x, target_machine_y, spindle_machine_x, spindle_machine_y].
    Coordinate terms on the output side include the camera-to-spindle offset.
    """
    fit = coordinates(fit, 6)
    check = coordinates(check, 6)
    offset_check = coordinates(offset_check, 6)
    if len(fit) < 6 or len(check) < 3 or len(offset_check) < 3:
        raise ValueError(tr("Mindestens 6 Fit-, 3 Kontroll- und 3 Offset-/Wiederholmessungen erforderlich"))
    if min(tolerance, repeat_limit) <= 0 or max(tolerance, repeat_limit) > 0.1:
        raise ValueError(tr("XY-Prüfgrenzen müssen > 0 und ≤ 0,1 mm sein"))
    domain = convex_domain(fit[:, :2])
    desired = fit[:, 2:4] - fit[:, 4:6]
    convex_domain(desired)
    matrix, _ = cv.findHomography(fit[:, :2], desired, method=0)
    if matrix is None or not np.isfinite(matrix).all() or abs(np.linalg.det(matrix)) < 1e-10:
        raise ValueError(tr("Homographie konnte nicht bestimmt werden"))
    if any(cv.pointPolygonTest(np.float32(domain), tuple(row[:2]), False) < 0
           for row in np.vstack((check, offset_check))):
        raise ValueError(tr("Kontrollpunkte müssen innerhalb der Kalibrierfläche liegen"))
    if any(np.min(np.linalg.norm(fit[:, :2] - row[:2], axis=1)) < 1 for row in check):
        raise ValueError(tr("Kontrollpunkte müssen andere Bildpositionen als die Fit-Punkte verwenden"))
    accuracy = lambda rows: float(np.max(np.linalg.norm(
        project(matrix, rows[:, :2]) + rows[:, 4:6] - rows[:, 2:4], axis=1)))
    fit_error, check_error, offset_error = (accuracy(rows) for rows in (fit, check, offset_check))
    if not np.allclose(offset_check[:, 2:4], offset_check[0, 2:4], atol=0.005, rtol=0):
        raise ValueError(tr("Offsetprüfung benötigt denselben, unabhängig mit der Spindel vermessenen Referenzpunkt"))
    returns = project(matrix, offset_check[:, :2]) + offset_check[:, 4:6]
    repeat = float(np.max(np.linalg.norm(returns[:, None] - returns[None, :], axis=2)))
    if max(fit_error, check_error, offset_error) > tolerance or repeat > repeat_limit:
        raise ValueError(tr("Kalibrierprüfung fehlgeschlagen (Fit {:.3f}, Kontrolle {:.3f}, Offset {:.3f}, "
                            "Wiederholung {:.3f} mm)").format(fit_error, check_error, offset_error, repeat))
    return {"z": float(z), "matrix": matrix.tolist(), "domain": domain, "fit_mm": fit_error,
            "control_mm": check_error, "offset_mm": offset_error, "repeat_mm": repeat}


def plane_at(calibration, relative_height, tolerance):
    if not np.isfinite(relative_height) or not 0 < tolerance <= 1:
        raise ValueError(tr("Ungültige Messhöhe bzw. Abstandstoleranz"))
    by_distance = sorted(calibration["planes"], key=lambda plane: abs(plane["z"] - relative_height))
    if not by_distance or abs(by_distance[0]["z"] - relative_height) > tolerance:
        raise ValueError(tr("Für diesen Kameraabstand liegt keine geprüfte Kalibrierebene vor"))
    return by_distance[0]


def machine_point(plane, pixel, spindle_xy):
    hull = np.float32(plane["domain"])
    if cv.pointPolygonTest(hull, tuple(map(float, pixel)), False) < 0:
        raise ValueError(tr("Marker liegt außerhalb der kalibrierten Bildfläche"))
    return project(plane["matrix"], [pixel])[0] + np.asarray(spindle_xy)


def plane_diagnostics(plane, resolution):
    center = (np.asarray(resolution) - 1) / 2
    origin, x_plus = project(plane["matrix"], [center, center + (1, 0)])
    dx = x_plus - origin
    return tuple(origin), float(np.degrees(np.arctan2(dx[1], dx[0]))), float(np.linalg.norm(dx))


def signed_area(points):
    points = np.asarray(points, float)
    ab, ac = points[1:3] - points[0]
    return float(ab[0] * ac[1] - ab[1] * ac[0])


@dataclass(frozen=True)
class Alignment:
    angle: float
    translation: tuple
    origin: tuple
    residual_c: float
    distance_error: float
    linear: tuple = None          # 2×2 XY matrix (rotation, stretch, skew) with cross D, else None
    stretch: tuple = (0.0, 0.0)   # relative stretch along the two principal directions (0.001 = 0,1 %)
    skew: float = 0.0             # degrees, how far the plate axes are from 90° to each other
    rigid_residual: float = None  # largest residual of the rigid fit (for the display)
    crosses: int = 4              # crosses behind ``linear``; with 3 there is no cross check

    def correction_text(self):
        """Short German description of the distortion correction, '' without cross D."""
        if self.linear is None:
            return ""
        a, b = (value * 100 for value in self.stretch)
        if self.crosses == 3:
            return (tr("Schiefe der Maschine ausgeglichen: {:+.3f}° gegenüber dem Einlernen, Streckung {:+.3f} % / "
                       "{:+.3f} % (ohne Ausgleich bis {:.2f} mm daneben)").format(
                       self.skew, a, b, self.rigid_residual))
        return (tr("Verzerrungsausgleich mit Kreuz D: Streckung {:+.3f} % / {:+.3f} %, Schiefe {:+.3f}°, "
                   "Restfehler {:.3f} mm").format(a, b, self.skew, self.residual_c))


LABELS4 = "ABCD"
MAX_STRETCH = 0.003     # 0,3 %, setting max_stretch: larger means wrong plate, wrong cross or a damaged plate
MAX_SKEW = 0.3          # degrees
SKEW_FROM = 0.1         # mm: three crosses that fit better than this are only turned and shifted
MAX_SKEW_3 = 0.8        # degrees, machine skew with three crosses (0.57° seen on a real MPCNC)


def _check_set(taught, measured):
    taught, measured = coordinates(taught, 2), coordinates(measured, 2)
    if taught.ndim != 2 or taught.shape[1] != 2 or len(taught) not in (3, 4) or measured.shape != taught.shape:
        raise ValueError(tr("Drei Referenzen A, B, C (optional D) erforderlich, gleich viele gemessen wie "
                            "eingelernt"))
    if abs(signed_area(taught)) < 1 or abs(signed_area(measured)) < 1:
        raise ValueError(tr("Referenzdreieck entartet"))
    if signed_area(taught) * signed_area(measured) <= 0:
        raise ValueError(tr("Referenzorientierung gespiegelt oder vertauscht"))
    return taught, measured


def _pair_errors(taught, measured):
    pairs = [(i, j) for i in range(len(taught)) for j in range(i + 1, len(taught))]
    return pairs, [abs(np.linalg.norm(taught[i]-taught[j]) - np.linalg.norm(measured[i]-measured[j]))
                   for i, j in pairs]


def _rigid_fit(taught, measured):
    centers = [points.mean(axis=0) for points in (taught, measured)]
    a, b = taught - centers[0], measured - centers[1]
    radians = float(np.arctan2(np.sum(a[:, 0]*b[:, 1] - a[:, 1]*b[:, 0]), np.sum(a[:, 0]*b[:, 0] + a[:, 1]*b[:, 1])))
    cos, sin = np.cos(radians), np.sin(radians)
    rotation = np.array([[cos, -sin], [sin, cos]])
    shift = centers[1] - rotation @ centers[0]
    errors = np.linalg.norm((rotation @ taught.T).T + shift - measured, axis=1)
    return radians, rotation, shift, errors


def _residual_error(errors, tolerance, what=tr("nach dem Ausgleich")):
    worst = float(np.max(errors))
    if worst > tolerance:
        label = LABELS4[int(np.argmax(errors))]
        each = ", ".join(f"{LABELS4[i]} {e:.3f}" for i, e in enumerate(errors))
        raise ValueError(tr("Restfehler {} außerhalb der Toleranz: Kreuz {} {:.3f} mm ({}, erlaubt {:g} mm)").format(
                            what, label, worst, each, tolerance))
    return worst


def _finish(angle, linear, shift, origin, max_angle, max_shift):
    origin = coordinates([origin], 2)[0]
    new_origin = linear @ origin + shift
    if abs(angle) > max_angle:
        raise ValueError(tr("Platte ist um {:+.1f}° verdreht, erlaubt sind {:g}° (Platten › Erweiterte Angaben). "
                            "Platte gerader hinlegen oder den Wert erhöhen.").format(angle, max_angle))
    if max_shift is not None and np.linalg.norm(new_origin - origin) > max_shift:
        raise ValueError(tr("Platte liegt zu weit verdreht oder verschoben (Toleranzen unter „Platten“)"))
    return origin, new_origin


def rigid_alignment(taught, measured, origin, distance_tol, residual_tol, max_angle, max_shift):
    """Best rigid fit (rotation + shift, no scale) of the taught crosses onto the measured ones.

    All crosses count equally (least squares). Before, A and B alone set the pose and
    the whole error landed on C. Every cross must fit within ``residual_tol`` (``residual_c`` is the
    largest residual). The distance check stays as a coarse "right plate?" test; with every residual
    within r a distance can differ by at most 2 r, so it uses max(distance_tol, 2 * residual_tol).
    """
    taught, measured = _check_set(taught, measured)
    _, residuals = _pair_errors(taught, measured)
    max_distance_error = float(max(residuals))
    if max_distance_error > max(distance_tol, 2 * residual_tol):
        raise ValueError(tr("Referenzabstände außerhalb der Toleranz ({:.3f} mm)").format(max_distance_error))
    radians, rotation, shift, errors = _rigid_fit(taught, measured)
    worst = _residual_error(errors, residual_tol)
    angle = (np.degrees(radians) + 180) % 360 - 180
    origin, new_origin = _finish(angle, rotation, shift, origin, max_angle, max_shift)
    return Alignment(float(angle), tuple(new_origin-origin), tuple(new_origin), worst, max_distance_error,
                     rigid_residual=worst)


def affine_alignment(taught, measured, origin, distance_tol, residual_tol, max_angle, max_shift,
                     max_stretch=MAX_STRETCH, max_skew=MAX_SKEW):
    """With cross D (four crosses): rotation, shift, stretch and skew of the plate (affine, least squares).

    Six unknowns from eight coordinates leave two for a cross check: after the fit every cross must lie
    within half of ``residual_tol``. Stretch and skew have fixed upper limits; beyond them the run stops
    (wrong cross, damaged plate) instead of bending the program. The program is then transformed with
    ``linear`` about the workpiece zero, so the cut follows the plate as it lies now.
    """
    taught, measured = _check_set(taught, measured)
    if len(taught) != 4:
        raise ValueError(tr("Für den Verzerrungsausgleich sind vier Kreuze A, B, C, D nötig"))
    pairs, residuals = _pair_errors(taught, measured)
    lengths = [np.linalg.norm(taught[i] - taught[j]) for i, j in pairs]
    allowed = [max(distance_tol, 2 * residual_tol) + max_stretch * length for length in lengths]
    worst_pair = max(range(len(pairs)), key=lambda k: residuals[k] - allowed[k])
    if residuals[worst_pair] > allowed[worst_pair]:
        raise ValueError(tr("Referenzabstände außerhalb der Toleranz ({:.3f} mm, {}–{})").format(
                            residuals[worst_pair], LABELS4[pairs[worst_pair][0]], LABELS4[pairs[worst_pair][1]]))
    _, _, _, rigid_errors = _rigid_fit(taught, measured)
    design = np.column_stack((taught, np.ones(len(taught))))
    solution, *_ = np.linalg.lstsq(design, measured, rcond=None)
    linear, shift = solution[:2].T, solution[2]
    if np.linalg.det(linear) <= 0:
        raise ValueError(tr("Referenzorientierung gespiegelt oder vertauscht"))
    errors = np.linalg.norm(design @ solution - measured, axis=1)
    worst = _residual_error(errors, residual_tol / 2, tr("nach dem Verzerrungsausgleich (Gegenprobe mit D)"))
    # Stretch along the plate's own X and Y (length of the mapped unit axes), skew = angle between them.
    u, _, vt = np.linalg.svd(linear)
    rotation = u @ vt
    ex, ey = linear[:, 0], linear[:, 1]
    stretch = (float(np.linalg.norm(ex) - 1), float(np.linalg.norm(ey) - 1))
    skew = float(np.degrees(np.arccos(np.clip(ex @ ey / np.linalg.norm(ex) / np.linalg.norm(ey), -1, 1))) - 90)
    if max(abs(v) for v in stretch) > max_stretch:
        raise ValueError(tr("Platte wirkt um {:+.2f} % gestreckt, erlaubt sind {:g} %. Richtige Platte und "
                            "richtiges Kreuz D? Die Grenze steht unter „Einstellungen“, „Max. Abweichung beim Nullen“.").format(
                            max(stretch, key=abs) * 100, max_stretch * 100))
    if abs(skew) > max_skew:
        raise ValueError(tr("Platte wirkt um {:+.2f}° schief, erlaubt sind {:g}°. Richtiges Kreuz D? Kreuze neu "
                            "einlernen oder Maschine auf Rechtwinkligkeit prüfen.").format(skew, max_skew))
    angle = float((np.degrees(np.arctan2(rotation[1, 0], rotation[0, 0])) + 180) % 360 - 180)
    origin, new_origin = _finish(angle, linear, shift, origin, max_angle, max_shift)
    return Alignment(angle, tuple(new_origin-origin), tuple(new_origin), worst, float(max(residuals)),
                     linear=tuple(map(tuple, linear.tolist())), stretch=stretch, skew=skew,
                     rigid_residual=float(np.max(rigid_errors)))


def _axes_change(linear):
    """(stretch along plate X and Y, skew in degrees, rotation in degrees) of a 2×2 matrix."""
    ex, ey = linear[:, 0], linear[:, 1]
    stretch = (float(np.linalg.norm(ex) - 1), float(np.linalg.norm(ey) - 1))
    skew = float(np.degrees(np.arccos(np.clip(ex @ ey / np.linalg.norm(ex) / np.linalg.norm(ey), -1, 1))) - 90)
    u, _, vt = np.linalg.svd(linear)
    rotation = u @ vt
    return stretch, skew, float((np.degrees(np.arctan2(rotation[1, 0], rotation[0, 0])) + 180) % 360 - 180)


def skew_alignment(taught, measured, origin, max_angle, max_shift, max_stretch=MAX_STRETCH, max_skew=MAX_SKEW_3):
    """Three crosses, machine axes no longer at the angle they had when the plate was taught.

    The plate is rigid. If its crosses form another triangle than before, the machine moved differently.
    The affine map through A, B, C describes exactly that, so a program mapped with it meets the plate at
    all three crosses. There is no spare measurement to check it: the limits on stretch and skew reject a
    wrong cross, and the caller measures cross A a second time (PlateRun.check_return).
    """
    taught, measured = _check_set(taught, measured)
    if len(taught) != 3:
        raise ValueError(tr("Ausgleich der Schiefe braucht genau A, B und C"))
    pairs, residuals = _pair_errors(taught, measured)
    _, _, _, rigid_errors = _rigid_fit(taught, measured)
    solution = np.linalg.solve(np.column_stack((taught, np.ones(3))), measured)
    linear, shift = solution[:2].T, solution[2]
    stretch, skew, angle = _axes_change(linear)
    if max(abs(v) for v in stretch) > max_stretch:
        axis = "A–C (X)" if abs(stretch[0]) >= abs(stretch[1]) else "A–B (Y)"
        raise ValueError(tr("Referenzabstände außerhalb der Toleranz: {} ist {:+.2f} % länger oder kürzer als beim "
                            "Einlernen, erlaubt sind {:g} %. Das ist keine Schiefe, sondern falsches Kreuz, "
                            "falsche Platte oder Schrittverlust. Die Grenze steht unter „Einstellungen“, „Max. Abweichung "
                            "beim Nullen“").format(
                            axis, max(stretch, key=abs) * 100, max_stretch * 100))
    if abs(skew) > max_skew:
        raise ValueError(tr("Referenzabstände außerhalb der Toleranz: X und Y stehen {:+.2f}° anders zueinander "
                            "als beim Einlernen, ausgeglichen werden höchstens {:g}°. Maschine neu rechtwinklig "
                            "stellen").format(skew, max_skew))
    origin, new_origin = _finish(angle, linear, shift, origin, max_angle, max_shift)
    return Alignment(angle, tuple(new_origin-origin), tuple(new_origin), 0.0, float(max(residuals)),
                     linear=tuple(map(tuple, linear.tolist())), stretch=stretch, skew=skew,
                     rigid_residual=float(np.max(rigid_errors)), crosses=3)


def plate_alignment(taught, measured, origin, distance_tol, residual_tol, max_angle, max_shift,
                    max_stretch=MAX_STRETCH):
    """Four crosses: affine with cross check. Three: rigid if they fit, else skew."""
    if len(taught) == 4:
        return affine_alignment(taught, measured, origin, distance_tol, residual_tol, max_angle, max_shift,
                                max_stretch)
    checked = _check_set(taught, measured)
    if float(np.max(_rigid_fit(*checked)[3])) > min(SKEW_FROM, residual_tol):
        return skew_alignment(taught, measured, origin, max_angle, max_shift, max_stretch)
    return rigid_alignment(taught, measured, origin, distance_tol, residual_tol, max_angle, max_shift)


def sheet_transform(sheet_refs, taught, distance_tol=0.5):
    """Rigid transform from printed-sheet coordinates to machine XY, from the three taught markers.

    Checks the printed scale: marker distances must match the sheet layout.
    """
    sheet_refs, taught = coordinates(sheet_refs, 2), coordinates(taught, 2)
    errors = [abs(np.linalg.norm(sheet_refs[i]-sheet_refs[j]) - np.linalg.norm(taught[i]-taught[j]))
              for i, j in ((0, 1), (0, 2), (1, 2))]
    if max(errors) > distance_tol:
        raise ValueError(tr("Markerabstände weichen {:.2f} mm vom Etikett ab. Wurde mit 100 % gedruckt? "
                            "Kontrollmaß nachmessen.").format(max(errors)))
    if signed_area(sheet_refs) * signed_area(taught) <= 0:
        raise ValueError(tr("Etikett erscheint gespiegelt. Marker-Reihenfolge prüfen."))
    ref, seen = sheet_refs[1] - sheet_refs[0], taught[1] - taught[0]
    radians = float(np.arctan2(seen[1], seen[0]) - np.arctan2(ref[1], ref[0]))
    rotation = np.array([[np.cos(radians), -np.sin(radians)], [np.sin(radians), np.cos(radians)]])
    shift = taught.mean(axis=0) - rotation @ sheet_refs.mean(axis=0)
    return lambda point: rotation @ np.asarray(point, float) + shift, float(max(errors))
