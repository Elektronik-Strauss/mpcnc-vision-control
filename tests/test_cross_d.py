"""Optional cross D (top right): stretch and skew of the plate, cross-checked, built into the program."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from mpcnc_vision.gcode import Program, ProgramError, arc_centre
from mpcnc_vision.geometry import affine_alignment, plate_alignment, rigid_alignment
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.plate_teach import PlateRun, relative_measurement, taught_geometry
from mpcnc_vision.workflow import Measurement, apply_correction
from tests.test_find_cross import PLANE
from tests.test_plate_teach import Camera, over

TAUGHT4 = [(20.0, 30.0), (18.0, 130.0), (160.0, 28.0), (158.0, 128.0)]
ORIGIN = (10.0, 20.0)


def distort(points, angle=0.0, stretch=(0.0, 0.0), skew=0.0, shift=(0.0, 0.0)):
    """Plate turned by angle (deg), stretched in X/Y and skewed (deg), then shifted."""
    k = math.tan(math.radians(skew))
    matrix = np.array([[1 + stretch[0], k], [0.0, 1 + stretch[1]]])
    r = math.radians(angle)
    rot = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    linear = rot @ matrix
    return [tuple(linear @ np.asarray(p) + shift) for p in points], linear


def test_affine_finds_stretch_and_skew_and_maps_the_origin():
    measured, linear = distort(TAUGHT4, 1.5, (0.0008, -0.0005), 0.1, (-230.0, 140.0))
    alignment = affine_alignment(TAUGHT4, measured, ORIGIN, .12, .1, 8, None)
    assert np.asarray(alignment.linear) == pytest.approx(linear, abs=1e-9)
    assert alignment.origin == pytest.approx(tuple(linear @ ORIGIN + (-230.0, 140.0)))
    assert alignment.residual_c < 1e-6
    assert abs(alignment.skew) == pytest.approx(0.1, abs=0.01)
    assert "Kreuz D" in alignment.correction_text()


def test_one_bad_cross_is_caught_by_the_cross_check():
    measured, _ = distort(TAUGHT4, 0.5, (0.0005, 0.0005))
    measured[3] = (measured[3][0] + 0.65, measured[3][1])   # the fit spreads it: each cross keeps about 1/4
    with pytest.raises(ValueError, match="Gegenprobe mit D"):
        affine_alignment(TAUGHT4, measured, ORIGIN, .3, .3, 8, None)


@pytest.mark.parametrize("stretch, skew, match", [((0.005, 0.0), 0.0, "gestreckt"), ((0.0, 0.0), 0.6, "schief")])
def test_distortion_has_a_fixed_upper_limit(stretch, skew, match):
    measured, _ = distort(TAUGHT4, 0.0, stretch, skew)
    with pytest.raises(ValueError, match=match):
        affine_alignment(TAUGHT4, measured, ORIGIN, .3, .3, 8, None)


def test_without_d_nothing_changes():
    measured, _ = distort(TAUGHT4[:3], 2.0, shift=(5.0, -3.0))
    plain = plate_alignment(TAUGHT4[:3], measured, ORIGIN, .1, .1, 8, None)
    assert plain.linear is None and plain.correction_text() == ""
    assert plain == rigid_alignment(TAUGHT4[:3], measured, ORIGIN, .1, .1, 8, None)


def test_d_must_be_top_right():
    taught_geometry(TAUGHT4)
    with pytest.raises(ValueError, match="oben rechts"):
        taught_geometry(TAUGHT4[:3] + [(0.0, 0.0)])


ARCS = """G21 G90
G0 X0 Y0 Z5
G1 Z-1 F300
G1 X40 Y0
G3 X60 Y20 I0 J20
G2 X80 Y40 R20
G3 X80 Y40 I-10 J0 Z-1.5
G1 X0 Y40
G0 Z5
"""


def to_line(point, line):
    """Shortest distance from a point to a polyline (not just to its sample points)."""
    line = np.asarray(line, dtype=float)
    a, b = line[:-1], line[1:]
    ab = b - a
    t = np.clip(np.einsum("ij,ij->i", np.asarray(point) - a, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-18), 0, 1)
    return float(np.min(np.linalg.norm(a + ab * t[:, None] - point, axis=1)))


def nearest(points, line):
    return max(to_line(p, line) for p in np.asarray(points, dtype=float))


def test_arcs_become_lines_on_the_transformed_curve(tmp_path):
    source = tmp_path / "bogen.nc"
    source.write_text(ARCS)
    program = Program(source)
    _, linear = distort([(0, 0)], 1.0, (0.002, -0.001), 0.2)
    out = program.transformed(linear, tmp_path / "out.nc")
    text = (tmp_path / "out.nc").read_text()
    assert "G2" not in text.replace("G21", "") and "G3" not in text
    truth = [tuple(linear @ p[:2]) + (p[2],) for p in program.samples(0.05)]
    produced = out.samples(0.05)
    assert nearest(truth, produced) < 0.01 and nearest(produced, truth) < 0.01   # same curve, both ways
    assert min(p[2] for p in produced) == pytest.approx(-1.5)


def test_r_arc_centre_matches_ij():
    assert arc_centre((40, 0, 0), (60, 20, 0), [("R", "20")], False) == pytest.approx((40, 20))
    assert arc_centre((60, 20, 0), (80, 40, 0), [("R", "20")], True) == pytest.approx((80, 20))


def test_incremental_program_is_refused(tmp_path):
    source = tmp_path / "rel.nc"
    source.write_text("G21 G90\nG0 X0 Y0 Z5\nG91\nG1 X10 F300\n")
    with pytest.raises(ProgramError, match="G91"):
        Program(source).transformed(((1, 0), (0, 1)), tmp_path / "out.nc")


def test_end_to_end_program_follows_the_distorted_plate(tmp_path):
    """Simulated GRBL: G54 and the written program put every program point onto the plate as it lies."""
    measured, linear = distort(TAUGHT4, 2.0, (0.001, -0.0007), 0.12, (-150.0, 60.0))
    simulator = GrblSimulator()
    client = Grbl(simulator, simulator.title, timeout=.08, output_dir=tmp_path)
    client.connect()
    client.arm()
    source = tmp_path / "bogen.nc"
    source.write_text(ARCS)
    baseline = client.load_program(source)
    machine, work = client.prepare_relative()
    carrier = SimpleNamespace(id="P", references=TAUGHT4, origin=ORIGIN, distance_tol=.12, residual_tol=.1,
                              max_angle=8.0, max_shift=12.0)
    measurement = relative_measurement(carrier, measured, Measurement)
    apply_correction(client, measurement, tmp_path / "journal.sqlite", machine, work, baseline)
    g54 = np.array([simulator.g54["X"], simulator.g54["Y"]])
    path = [p[:2] for p in Program(source).samples(0.5)]
    for point in client.output.points:
        # where the tool goes in machine XY, back in the taught plate frame
        plate = np.linalg.solve(linear, np.asarray(point[:2]) + g54 - (-150.0, 60.0))
        original = plate - ORIGIN
        assert to_line(original, path) < .01


def test_plate_run_drives_to_d_when_the_plate_has_it():
    simulator = GrblSimulator()
    simulator.machine.update(X=0.0, Y=0.0, Z=35.0)
    client = Grbl(simulator, "sim", timeout=.08)
    client.connect()
    client.arm()
    measured, _ = distort(TAUGHT4, 1.0, (0.0008, 0.0), 0.05, (-100.0, 50.0))
    camera = Camera(simulator, measured)
    simulator.machine.update(dict(zip("XY", over(measured[0], 3.0, -2.0))))
    run = PlateRun(camera, client, PLANE, None, 1000, TAUGHT4)
    assert run.labels == "ABCD"
    run.centre_on("A")
    for label in "BCD":
        run.drive_to(label)
    assert run.complete()
    carrier = SimpleNamespace(id="P", references=TAUGHT4, origin=ORIGIN, distance_tol=.12, residual_tol=.1,
                              max_angle=8.0, max_shift=12.0)
    alignment = relative_measurement(carrier, run.points(), Measurement).alignment
    assert alignment.linear is not None and alignment.stretch[0] == pytest.approx(0.0008, abs=0.0003)


def test_cross_sheet_pdf(tmp_path):
    pytest.importorskip("PySide6.QtGui")
    from PySide6.QtGui import QGuiApplication
    QGuiApplication.instance() or QGuiApplication([])
    from mpcnc_vision.printout import write_cross_sheet
    path = tmp_path / "kreuze.pdf"
    write_cross_sheet(path)
    assert path.read_bytes().startswith(b"%PDF") and path.stat().st_size > 1000
