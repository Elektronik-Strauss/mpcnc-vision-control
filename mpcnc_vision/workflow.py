"""Measurement provenance and guarded application workflow."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path

from .camera import undistort
from .controllers.base import LinkError
from .gcode import Program, ProgramError
from .geometry import machine_point, rigid_alignment

from .i18n import tr
from .vision import Detector, aggregate


def signature(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


@dataclass
class Sample:
    xy: tuple
    quality: float


@dataclass
class Measurement:
    alignment: object
    carrier_id: str
    frame: str
    token: str
    created: float


def inspect_burst(camera, raw, intrinsics, precision_modes):
    cfg = camera.config
    detector = Detector(cfg["min_marker_edge"], cfg["min_marker_contrast"], cfg["min_marker_quality"])
    images = [undistort(image, intrinsics) for image, focus in raw if focus >= cfg["min_focus"]]
    result = {}
    for precision in precision_modes:
        frames = [detector.detect(image, precision) for image in images]
        for key in {key for frame in frames for key in frame}:
            hits = [frame[key] for frame in frames if key in frame]
            try:
                result[precision, key] = aggregate(hits, total_frames=len(raw),
                                                   max_jitter=cfg["max_jitter"])
            except ValueError:
                continue
    return result


def visible_codes(camera, intrinsics, abort=None):
    """{number: pixel} of all codes in the picture now."""
    seen = inspect_burst(camera, camera.burst(abort), intrinsics, {False})
    return {key: hit.center for (_, key), hit in seen.items()}


def identify_groups(candidates, hits, plane, spindle_xy):
    results = {}
    for carrier in candidates:
        samples = {}
        for key in carrier.marker_ids:
            hit = hits.get((carrier.precision, key))
            if hit is None:
                continue
            try:
                xy = machine_point(plane, hit.center, spindle_xy)
                samples[key] = Sample(tuple(float(x) for x in xy), hit.quality)
            except ValueError:
                continue
        if samples:
            results[carrier.id] = samples
    if len(results) != 1:
        if results:
            raise ValueError(tr("Mehrere Platten im Bild. Platte von Hand wählen."))
        raise ValueError(tr("Kein bekanntes QR-Etikett erkannt"))
    return next(iter(results.items()))


def capture_groups(camera, controller, candidates, plane, intrinsics, expected_z=None):
    current = controller.stable_position()
    if expected_z is not None and abs(current[2] - expected_z[0]) > expected_z[1]:
        raise ValueError(tr("Kamera steht nicht auf der kalibrierten Höhe Z {:.3f} mm (aktuell {:.3f} mm)").format(
                            expected_z[0], current[2]))
    raw = camera.burst(controller.cancel)
    controller.expect_position(current, tolerance=0.01)
    hits = inspect_burst(camera, raw, intrinsics, {carrier.precision for carrier in candidates})
    return identify_groups(candidates, hits, plane, current[:2])


def make_measurement(carrier, samples, nest, frame):
    measured = [samples[key].xy for key in carrier.marker_ids]
    alignment = rigid_alignment(carrier.references, measured, carrier.nests.get(nest, carrier.origin),
                                carrier.distance_tol, carrier.residual_tol, carrier.max_angle, carrier.max_shift)
    return Measurement(alignment, carrier.id, frame, uuid.uuid4().hex, time.monotonic())


def claim(path, measurement):
    with sqlite3.connect(path) as database:
        database.execute("CREATE TABLE IF NOT EXISTS changes (token TEXT PRIMARY KEY, carrier TEXT, "
                         "timestamp TEXT, state TEXT)")
        try:
            database.execute("INSERT INTO changes VALUES (?, ?, ?, ?)", (measurement.token,
                             measurement.carrier_id, datetime.now(timezone.utc).isoformat(), "begonnen"))
        except sqlite3.IntegrityError as error:
            raise LinkError(tr("Diese Einmessung wurde schon verwendet. Platte neu nullen.")) from error


def apply_correction(controller, measurement, journal, position_abs, current_work, baseline,
                     *, max_age=300, surface=None):
    if time.monotonic() - measurement.created > max_age:
        raise ValueError(tr("Die Einmessung ist zu alt. Platte neu nullen."))
    if surface is not None and not surface.accepted:
        raise ValueError(tr("Höhenmessung außerhalb der Toleranz"))
    correction = measurement.alignment
    desired = dict(zip("XY", (a-b for a, b in zip(position_abs, correction.origin))))
    if surface is not None:
        desired["Z"] = position_abs[2] - surface.zero_z
    controller.expect_position(current_work)
    claim(journal, measurement)
    try:
        if getattr(correction, "linear", None) is not None:
            # Cross D: rotation, stretch and skew of the plate, measured and cross-checked.
            controller.transform_program(correction.linear, baseline)
        else:
            # The geometry angle is counter-clockwise, rotate_program takes clockwise.
            controller.rotate_program(-correction.angle, baseline)
        current = controller.set_work_position(current_work, desired)
    except Exception:
        controller.stop()
        raise
    with sqlite3.connect(journal) as database:
        database.execute("UPDATE changes SET state = ? WHERE token = ?", ("rückgelesen", measurement.token))
    return current



def is_aligned_output(path):
    """Files this app wrote ("…-ausgerichtet-YYYYmmdd-HHMMSS…") must never be aligned a second time."""
    return "-ausgerichtet-" in Path(path).stem


def realign_program(path, alignment, output_dir=None, beside_source=True):
    """Align a further (or changed) program with an earlier plate nulling, without the machine.

    Writes the copy turned (three crosses) or turned, stretched and skewed (cross D) about the program
    origin, exactly as "Programm ausrichten" did, and checks it point by point. G54 is not touched: the
    work zero set at that time (plate origin) must still hold in the sender."""
    from .controllers.base import ProgramCheckError, rotation_matrix, write_aligned
    if is_aligned_output(path):
        raise ValueError(tr("Das ist schon eine ausgerichtete Datei. Bitte die ungedrehte CAM-Datei wählen."))
    try:
        program = Program(path)
    except (ProgramError, UnicodeDecodeError) as error:
        raise ValueError(tr("CNC-Programm nicht verwendbar: {}").format(error)) from error
    if alignment.linear is not None:
        linear = alignment.linear
        make = lambda source, target: source.transformed(linear, target)
    else:
        linear = rotation_matrix(alignment.angle)
        make = lambda source, target: source.rotated(alignment.angle, target)
    try:
        return write_aligned(program, linear, make, output_dir, beside_source)
    except ProgramCheckError as error:
        raise ValueError(str(error)) from error
