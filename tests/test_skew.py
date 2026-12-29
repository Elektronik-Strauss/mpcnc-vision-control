"""X and Y of the machine stand at another angle than on the teaching day."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from mpcnc_vision.gcode import Program
from mpcnc_vision.geometry import plate_alignment, rigid_alignment
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.plate_teach import NotFound, PlateRun, carry_origin, plate_pose, relative_measurement
from mpcnc_vision.workflow import Measurement, apply_correction
from tests.test_find_cross import PLANE, TAUGHT
from tests.test_plate_teach import carrier, over, session

REF = [(-277.7814338975636, -77.60153460241993), (-301.7564803457226, 97.5050781431349),
       (-19.984763312868132, -95.69182886277858)]
ORIGIN = (-315.7582725555385, -92.28026681326168)
RUNS = [  # measured on a real machine
    [(-5.010, 3.535), (-29.299, 178.848), (252.862, -16.184)],
    [(36.655, 12.644), (12.437, 188.116), (294.650, -7.045)],
    [(1.071, 68.579), (-23.391, 244.028), (258.655, 48.583)],
    [(130.540, 204.288), (106.124, 379.525), (388.268, 185.703)],
    [(-42.512, -209.967), (-66.928, -34.452), (215.223, -229.599)]]


@pytest.mark.parametrize("measured", RUNS)
def test_real_runs_hit_all_three_crosses(measured):
    with pytest.raises(ValueError):
        rigid_alignment(REF, measured, ORIGIN, .4, .4, 8, None)
    result = plate_alignment(REF, measured, ORIGIN, .4, .4, 8, None)
    linear = np.asarray(result.linear)
    for taught, seen in zip(REF, measured):   # program point over a cross ends up on the measured cross
        assert linear @ np.subtract(taught, ORIGIN) + result.origin == pytest.approx(seen, abs=1e-6)
    assert .2 < abs(result.skew) < .6 and "Schiefe der Maschine" in result.correction_text()


def test_wrong_cross_or_lost_steps_are_still_refused():
    # A–B 2 mm too long, that is no skew
    with pytest.raises(ValueError, match="Referenzabstände.*Schrittverlust"):
        plate_alignment(REF, [(130.912, 204.273), (106.259, 381.349), (388.530, 187.375)], ORIGIN, .4, .4, 8, None)
    moved = [REF[0], REF[1], (REF[2][0], REF[2][1] - 5)]
    with pytest.raises(ValueError, match="rechtwinklig"):
        plate_alignment(REF, moved, ORIGIN, .4, .4, 8, None)


def test_good_fit_stays_a_plain_rotation():
    measured = [(x + 10.02, y - 5.03) for x, y in REF]
    assert plate_alignment(REF, measured, ORIGIN, .4, .4, 8, None).linear is None


def test_origin_is_carried_over_when_taught_again():
    origin, error = carry_origin(REF, ORIGIN, RUNS[4])
    assert error > 1.4
    assert origin == pytest.approx(plate_alignment(REF, RUNS[4], ORIGIN, .4, .4, 8, None).origin, abs=1e-6)
    assert carry_origin(REF, ORIGIN, [(0, 0), (0, 150), (258, 0)])[0] is None


def test_pose_maps_back_to_the_plate():
    linear, shift = plate_pose(REF, RUNS[4])
    assert np.linalg.solve(linear, np.subtract(RUNS[4][2], shift)) == pytest.approx(REF[2], abs=1e-6)


def skewed(degrees=0.45):
    client, simulator, camera, crosses, _ = session((0, 0), angle=1.0, shift=(-60.0, 20.0))
    k = math.tan(math.radians(degrees))
    crosses = [np.array([x, y - k * x]) for x, y in crosses]   # moving in X drifts in Y
    camera.crosses = crosses
    simulator.machine.update(dict(zip("XY", over(crosses[0], 4.0, -3.0))))
    return client, simulator, camera, crosses


def test_run_on_a_skewed_machine_checks_a_and_cuts_on_the_crosses(tmp_path):
    client, simulator, camera, crosses = skewed()
    run = PlateRun(camera, client, PLANE, None, 1000, TAUGHT)
    run.centre_on("A")
    run.drive_to("B")
    run.drive_to("C")
    run.check_return()
    assert run.drift < .03 and run.drift_problem() is None
    assert simulator.machine["X"] == pytest.approx(over(crosses[0])[0], abs=.1)   # back over A
    client.output_dir = tmp_path
    source = tmp_path / "kreuze.nc"
    plate = carrier()
    points = [np.subtract(p, plate.origin) for p in TAUGHT]
    source.write_text("G21 G90\nG0 X0 Y0 Z5\n" + "".join(f"G1 X{x:.4f} Y{y:.4f} F300\n" for x, y in points))
    baseline = client.load_program(source)
    machine, work = client.prepare_relative()
    result = relative_measurement(plate, run.points(), Measurement)
    assert result.alignment.linear is not None
    apply_correction(client, result, tmp_path / "j.sqlite", machine, work, baseline)
    g54 = np.array([simulator.g54["X"], simulator.g54["Y"]])
    path = np.array([p[:2] for p in client.output.points]) + g54
    for cross in crosses:
        assert np.min(np.linalg.norm(path - cross, axis=1)) < .05


@pytest.mark.parametrize("lost, refused", [((0.0, 0.5), True), ((0.1, 0.0), False)])
def test_lost_steps_during_the_run_are_noticed(lost, refused):
    client, simulator, camera, crosses = skewed(0.0)
    run = PlateRun(camera, client, PLANE, None, 1000, TAUGHT)
    run.centre_on("A")
    run.drive_to("B")
    camera.crosses = [p + lost for p in crosses]   # same plate, machine coordinates slipped
    run.drive_to("C")
    run.check_return()
    assert bool(run.drift_problem()) is refused


def test_lost_a_at_the_end_is_an_error_not_a_missing_cross():
    client, simulator, camera, crosses = skewed(0.0)
    run = PlateRun(camera, client, PLANE, None, 1000, TAUGHT)
    for label in "A":
        run.centre_on(label)
    run.drive_to("B")
    run.drive_to("C")
    camera.crosses = crosses[1:]
    with pytest.raises(ValueError, match="nicht wiedergefunden") as caught:
        run.check_return()
    assert not isinstance(caught.value, NotFound)
