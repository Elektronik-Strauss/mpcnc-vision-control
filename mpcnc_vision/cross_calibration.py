"""Camera calibration without a printout: the machine moves the camera over cross A.

Cross A was taught with the spindle tip, so its machine XY is known. The camera is moved to a grid
of known positions so that the cross appears all over the image. From pixel position and machine
position the app fits lens distortion (k1, k2) and the pixel-to-millimetre homography including the
camera-to-spindle offset. The result has the same format as the chessboard + guided calibration.
"""
import logging
from pathlib import Path
import time

import cv2 as cv
import numpy as np

from .camera import write_image
from .geometry import fit_plane
from .i18n import tr
from .marks import find_mark
from .vision import aggregate

LOG = logging.getLogger(__name__)

GRID = 5
EDGE = 0.14          # keep the cross this far (fraction of the image) from the border
BACKLASH = 1.0       # every target is approached from the same side (mm)
HELD_OUT = {(1, 1), (1, 3), (3, 1), (3, 3)}


SNAPSHOT_FOLDER = "Kreuzbilder"


def _problem(cfg, raw, hits, reports, centres, name=tr("Kreuz A")):
    """Plain-language reason with concrete hints, from one burst."""
    total = len(raw)
    focus = [f for _, f in raw]
    sharp = sum(f >= cfg["min_focus"] for f in focus)
    if sharp < total / 2:
        return ("unscharf", tr("Bild zu unscharf (Schärfe {:.0f}, nötig {:.0f}). Z verstellen oder das Objektiv "
                               "scharf drehen.").format(np.median(focus), cfg['min_focus']))
    if len(hits) < max(3, int(np.ceil(total * 0.8))):
        reasons = [r.get("reason") for r in reports if r.get("reason")]
        reason = max(set(reasons), key=reasons.count) if reasons else tr("nicht erkannt")
        contrast = [r["contrast"] for r in reports if r.get("contrast")]
        weak = tr(" Kontrast nur {:.0f} Graustufen.").format(np.median(contrast)) if contrast and np.median(contrast) < 60 else ""
        return ("fehlt", tr("{} nur in {} von {} Bildern erkannt ({}).{} Das Kreuz muss ganz im Bild sein: dunkle "
                            "Linien auf hellem, mattem Grund, ohne Schatten und Spiegelung.").format(
                            name, len(hits), total, reason, weak))
    spread = float(np.max(np.linalg.norm(centres - np.median(centres, axis=0), axis=1)))
    return ("wackelt", tr("Kreuzmitte springt zwischen den Einzelbildern um bis zu {:.2f} px (erlaubt {:.2f} px). "
                          "Kamerahalter festziehen, flackerfreies Licht verwenden oder die „Ruhezeit nach dem "
                          "Fahren“ erhöhen.").format(spread, cfg['max_jitter']))


def _keep_images(folder, raw, near, hits):
    """Save the last failed burst for diagnosis: raw frames and one annotated copy."""
    if folder is None:
        return None
    folder = Path(folder) / SNAPSHOT_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.png"):
        old.unlink()
    for number, (image, _) in enumerate(raw[:3], 1):
        write_image(str(folder / f"bild-{number}.png"), image)
    marked = raw[0][0].copy()
    cv.drawMarker(marked, tuple(int(round(v)) for v in near), (255, 128, 0), cv.MARKER_SQUARE, 40, 2)
    for hit in hits:
        cv.drawMarker(marked, tuple(int(round(v)) for v in hit.center), (0, 0, 255), cv.MARKER_CROSS, 30, 1)
    write_image(str(folder / "markiert.png"), marked)
    return folder


def measure(camera, controller, near, *, search=0.35, attempts=3, folder=None, where="", name=tr("Kreuz A")):
    """Cross centre in pixels after the machine has come to rest; repeats a disturbed burst."""
    cfg = camera.config
    settle = float(cfg.get("settle_time", 0.6))
    abort = getattr(controller, "cancel", None)      # "Anhalten" or STOPP
    problem = None
    for _ in range(attempts):
        if settle > 0:
            if abort is not None and abort.wait(settle):
                raise RuntimeError(tr("Kameramessung abgebrochen"))
            if abort is None:
                time.sleep(settle)
        raw = camera.burst(abort)
        hits, reports = [], []
        for image, focus in raw:
            report = {}
            hit = find_mark(image, near=near, search=search, report=report) if focus >= cfg["min_focus"] else None
            if focus < cfg["min_focus"]:
                report["reason"] = "unscharf"
            reports.append(report)
            if hit is not None:
                hits.append(hit)
        try:
            return np.asarray(aggregate(hits, total_frames=len(raw), max_jitter=cfg["max_jitter"]).center)
        except ValueError:
            centres = np.asarray([hit.center for hit in hits]) if hits else np.zeros((0, 2))
            problem = _problem(cfg, raw, hits, reports, centres, name)
            LOG.warning("Kreuzmessung%s: %s", where, problem[1])
            if problem[0] == "unscharf":
                break
    saved = _keep_images(folder, raw, near, hits)
    hint = tr(" Bilder zur Kontrolle: {}").format(saved) if saved else ""
    prefix = tr("Kamera einlernen") if name == tr("Kreuz A") else tr("Kreuzmessung")
    raise ValueError(f"{prefix}{where}: {problem[1]}{hint}")


def approach(controller, target, feed, limits):
    target = np.asarray(target, float)
    controller.move_xy(tuple(target - BACKLASH), feed, limits)
    return np.asarray(controller.move_xy(tuple(target), feed, limits)[:2])


def lens_model(points, objects, size):
    """Distortion from one planar 'view': object points are cross positions relative to the camera."""
    w, h = size
    guess = np.array([[float(w), 0, (w - 1) / 2], [0, float(w), (h - 1) / 2], [0, 0, 1]])
    flags = (cv.CALIB_USE_INTRINSIC_GUESS | cv.CALIB_FIX_PRINCIPAL_POINT | cv.CALIB_FIX_ASPECT_RATIO
             | cv.CALIB_FIX_FOCAL_LENGTH | cv.CALIB_ZERO_TANGENT_DIST | cv.CALIB_FIX_K3)
    obj = np.float32(np.column_stack((objects, np.zeros(len(objects)))))
    rms, matrix, distortion, rvecs, tvecs = cv.calibrateCamera([obj], [np.float32(points)], (w, h), guess,
                                                               np.zeros(5), flags=flags)
    return float(rms), matrix, distortion.ravel(), rvecs[0], tvecs[0]


def calibrate_with_cross(camera, controller, cross_xy, feed, *, limits=None, step=3.0, progress=None,
                         tolerance=0.1, repeat_limit=0.1, intrinsics=None, folder=None):
    """Camera must stand roughly over the cross. Returns (intrinsics, plane).

    With ``intrinsics`` (lens from the chessboard) the lens model is kept and only scale, rotation and
    the camera-to-spindle offset are taught. Without, k1/k2 are fitted from the cross positions.
    """
    w, h = camera.config["width"], camera.config["height"]
    centre = np.array([(w - 1) / 2, (h - 1) / 2])
    say = progress or (lambda text: None)
    start = controller.stable_position()
    z = start[2]
    s0 = approach(controller, start[:2], feed, limits)
    p0 = measure(camera, controller, centre, search=0.6, folder=folder, where=tr(" (Start über Kreuz A)"))
    # Rough pixel motion per millimetre of camera travel.
    columns = []
    for axis in range(2):
        delta = np.zeros(2)
        delta[axis] = step
        approach(controller, s0 + delta, feed, limits)
        columns.append((measure(camera, controller, p0, search=0.35, folder=folder,
                                where=tr(" (Probefahrt {})").format('XY'[axis])) - p0) / step)
    jacobian = np.column_stack(columns)
    if abs(np.linalg.det(jacobian)) < 1e-6 or min(np.linalg.norm(jacobian, axis=0)) < 0.5:
        raise ValueError(tr("Kamera einlernen: Das Kreuz bewegt sich im Bild nicht mit der Fräse. Ist die Kamera "
                            "fest am Werkzeugträger und steht Kreuz A im Bild (nicht ein Fleck am Kameragehäuse)?"))
    inverse = np.linalg.inv(jacobian)
    rows, check, repeat = [], [], []
    us = np.linspace(EDGE * w, (1 - EDGE) * w, GRID)
    vs = np.linspace(EDGE * h, (1 - EDGE) * h, GRID)
    plan = [("repeat", centre, None)]
    for i, u in enumerate(us):
        for j, v in enumerate(vs if i % 2 == 0 else vs[::-1]):
            jj = j if i % 2 == 0 else GRID - 1 - j
            plan.append(("check" if (i, jj) in HELD_OUT else "fit", np.array([u, v]), None))
        if i == GRID // 2:
            plan.append(("repeat", centre, None))
    plan.append(("repeat", centre, None))
    for number, (kind, target, _) in enumerate(plan, 1):
        say(tr("Kamera einlernen: Position {} von {} …").format(number, len(plan)))
        spindle = approach(controller, s0 + inverse @ (target - p0), feed, limits)
        controller.expect_position((*spindle, z), tolerance=0.01)
        pixel = measure(camera, controller, target, search=0.35, folder=folder,
                        where=tr(" (Position {} von {})").format(number, len(plan)))
        {"fit": rows, "check": check, "repeat": repeat}[kind].append((pixel, spindle))
    cross = np.asarray(cross_xy, float)
    pixels = np.array([p for p, _ in rows])
    objects = np.array([cross - s for _, s in rows])
    if intrinsics is not None:
        if list(intrinsics["size"]) != [w, h]:
            raise ValueError(tr("Kameraauflösung passt nicht zur Linsenkalibrierung. Linse neu einlernen."))
        matrix, distortion = np.asarray(intrinsics["matrix"]), np.asarray(intrinsics["distortion"])
    else:
        rms, matrix, distortion, rvec, tvec = lens_model(pixels, objects, (w, h))
        held = np.array([cross - s for _, s in check])
        predicted, _ = cv.projectPoints(np.float32(np.column_stack((held, np.zeros(len(held))))), rvec, tvec,
                                        matrix, distortion)
        control = float(np.sqrt(np.mean(np.sum((predicted[:, 0] - [p for p, _ in check]) ** 2, axis=1))))
        if max(rms, control) > 1.0:
            raise ValueError(tr("Linsenmodell passt nicht ({:.2f} / {:.2f} px). Fokus, Licht und festen Sitz der "
                                "Kamera prüfen.").format(rms, control))
        intrinsics = {"size": [w, h], "matrix": matrix.tolist(), "distortion": distortion.tolist(),
                      "rms_px": rms, "control_rms_px": control, "method": "kreuz"}

    def table(measured):
        flat = cv.undistortPoints(np.float32([p for p, _ in measured])[:, None], matrix, distortion, P=matrix)[:, 0]
        return [(u, v, *cross, *s) for (u, v), (_, s) in zip(flat, measured)]

    try:
        plane = fit_plane(float(z), table(rows), table(check), table(repeat), tolerance, repeat_limit)
    except ValueError as error:
        raise ValueError(tr("{}. Kamerahalter auf festen Sitz, Platte auf Verrutschen und die Achsen auf Spiel "
                            "prüfen, dann erneut starten.").format(error)) from error
    plane.update(method="geführt", source="kreuz", marker_xy=cross.tolist())
    approach(controller, s0, feed, limits)
    return intrinsics, plane
