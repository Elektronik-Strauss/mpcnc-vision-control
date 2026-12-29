"""Plate teaching and nulling relative to the current machine position (no homing needed)."""
import math
from types import SimpleNamespace

import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.plate_teach import NotFound, PlateRun, carry_origin, relative_measurement, taught_geometry
from mpcnc_vision.workflow import Measurement
from tests.test_find_cross import H, MATRIX, PLANE, TAUGHT, W

CENTRE = np.array([(W - 1) / 2, (H - 1) / 2])


def render(crosses_mm, spindle, matrix):
    inverse = np.linalg.inv(matrix)
    s = 4
    image = np.full((H * s, W * s), 225, np.uint8)
    for point in crosses_mm:
        rel = np.append(np.asarray(point) - spindle, 1) @ inverse.T
        u, v = rel[:2] / rel[2]
        if not (-50 < u < W + 50 and -50 < v < H + 50):
            continue
        centre = np.array([u, v]) * s + (s - 1) / 2
        for angle in (0, 90):
            d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))]) * 60 * s
            p1, p2 = centre - d, centre + d
            cv.line(image, tuple(int(round(c * 16)) for c in p1), tuple(int(round(c * 16)) for c in p2),
                    25, 4 * s, cv.LINE_AA, 4)
    image = cv.resize(image, (W, H), interpolation=cv.INTER_AREA)
    return cv.cvtColor(image, cv.COLOR_GRAY2BGR)


class Camera:
    def __init__(self, simulator, crosses, scale=1.0, tilt=(0.0, 0.0)):
        self.simulator, self.crosses = simulator, crosses
        self.matrix = scaled(scale, tilt)
        self.config = {"width": W, "height": H, "min_focus": 0, "max_jitter": .55, "frames": 5, "settle_time": 0}

    def burst(self, abort=None):
        spindle = np.array([self.simulator.machine["X"], self.simulator.machine["Y"]])
        return [(render(self.crosses, spindle, self.matrix), 100.0)] * 5


def scaled(scale, tilt=(0.0, 0.0)):
    """Camera higher (scale > 1) or lower; a tilted camera also moves the image centre by tilt * (scale - 1)."""
    matrix = MATRIX.copy()
    matrix[:2, :2] *= scale
    centre = np.append(CENTRE, 1)
    matrix[:2, 2] += (MATRIX @ centre)[:2] - (matrix @ centre)[:2] + np.asarray(tilt) * (scale - 1)
    return matrix


def session(start, *, angle=0.0, shift=(0.0, 0.0), scale=1.0, tilt=(0.0, 0.0)):
    simulator = GrblSimulator()
    simulator.machine.update(X=start[0], Y=start[1], Z=35.0)
    client = Grbl(simulator, "sim", timeout=.08)
    client.connect()
    client.arm()
    r = math.radians(angle)
    rot = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    actual = [rot @ np.asarray(p) + shift for p in TAUGHT]
    return client, simulator, Camera(simulator, actual, scale, tilt), actual, rot


def over(point, dx=0.0, dy=0.0):
    offset = (MATRIX @ np.append(CENTRE, 1))[:2]
    return (point[0] - offset[0] + dx, point[1] - offset[1] + dy)


def carrier():
    return SimpleNamespace(id="P-0001", references=TAUGHT, origin=(25.0, 35.0), distance_tol=.12,
                           residual_tol=.1, max_angle=8.0, max_shift=12.0)


def test_null_far_from_taught_position_after_restart():
    # Machine zero moved by ~ -230/+140 mm after a GRBL restart; plate also turned by 3°.
    shift = np.array([-230.0, 140.0])
    actual = [math.radians(3)]
    client, simulator, camera, crosses, rot = session((0, 0), angle=3.0, shift=shift)
    simulator.machine.update(dict(zip("XY", over(crosses[0], 4.0, -3.0))))  # roughly over A
    run = PlateRun(camera, client, PLANE, None, 9000, TAUGHT)
    run.centre_on("A")
    run.drive_to("B")
    run.drive_to("C")
    result = relative_measurement(carrier(), run.points(), Measurement)
    assert result.alignment.angle == pytest.approx(3.0, abs=.02)
    assert result.alignment.origin == pytest.approx(tuple(rot @ np.array([25.0, 35.0]) + shift), abs=.03)
    assert abs(run.scale_error) < .005
    feeds = [c for c in simulator.commands if c.startswith("G53 G1")]
    assert feeds and all(float(c.rsplit("F", 1)[1]) <= 1500 for c in feeds)


def test_teach_by_moving_roughly_over_each_cross():
    client, simulator, camera, crosses, _ = session((0, 0), angle=-1.0, shift=(50.0, 20.0))
    run = PlateRun(camera, client, PLANE, None, 600)
    for label, point, (dx, dy) in zip("ABC", crosses, ((3, 2), (-5, 4), (2, -6))):
        simulator.machine.update(dict(zip("XY", over(point, dx, dy))))
        run.centre_on(label)
    refs = taught_geometry(run.points())
    assert np.asarray(refs) == pytest.approx(np.asarray(crosses), abs=.03)


@pytest.mark.parametrize("scale", [1.04, 0.96, 1.12])
def test_other_height_is_compensated(scale):
    shift = np.array([-40.0, 25.0])
    client, simulator, camera, crosses, rot = session((0, 0), angle=1.0, shift=shift, scale=scale)
    simulator.machine.update(dict(zip("XY", over(crosses[0], 4.0, 3.0))))
    run = PlateRun(camera, client, PLANE, None, 600, TAUGHT)
    run.centre_on("A")
    run.drive_to("B")
    run.drive_to("C")
    assert run.scale() == pytest.approx(scale, abs=.005)
    result = relative_measurement(carrier(), run.points(), Measurement)
    assert result.alignment.origin == pytest.approx(tuple(rot @ np.array([25.0, 35.0]) + shift), abs=.03)


def test_tilted_camera_with_two_calibrated_heights():
    tilt = (3.5, -2.0)   # mm of centre shift per 100 % scale change
    high = dict(PLANE, matrix=scaled(1.08, tilt).tolist())
    client, simulator, camera, crosses, _ = session((0, 0), scale=1.03, tilt=tilt)
    simulator.machine.update(dict(zip("XY", over(crosses[0], 4.0, 3.0))))
    run = PlateRun(camera, client, PLANE, None, 600, TAUGHT, planes=[PLANE, high])
    run.centre_on("A")
    assert run.readings["A"].point == pytest.approx(tuple(crosses[0]), abs=.02)
    single = PlateRun(camera, client, PLANE, None, 600, TAUGHT)
    single.centre_on("A")
    assert np.linalg.norm(np.subtract(single.readings["A"].point, crosses[0])) > .08  # tilt not known


def test_far_off_scale_is_refused():
    client, simulator, camera, crosses, _ = session((0, 0), scale=1.45)
    simulator.machine.update(dict(zip("XY", over(crosses[0], 3.0, 2.0))))
    run = PlateRun(camera, client, PLANE, None, 600, TAUGHT)
    with pytest.raises(ValueError, match="Bildmaßstab"):
        run.centre_on("A")


def test_missing_cross_asks_operator():
    client, simulator, camera, crosses, _ = session((0, 0))
    camera.crosses = crosses[:1] + crosses[2:]
    simulator.machine.update(dict(zip("XY", over(crosses[0], 1, 1))))
    run = PlateRun(camera, client, PLANE, None, 600, TAUGHT)
    run.centre_on("A")
    with pytest.raises(NotFound) as caught:
        run.drive_to("B")
    assert caught.value.label == "B" and "ungefähr über Kreuz B" in str(caught.value)


def test_origin_follows_a_retaught_plate():
    old = np.asarray(TAUGHT)
    r = math.radians(2)
    rot = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    new = old @ rot.T + (300, -40)
    origin, error = carry_origin(old, (25, 35), new)
    assert origin == pytest.approx(rot @ np.array([25, 35]) + (300, -40), abs=1e-6) and error < 1e-6
    assert carry_origin(old, (25, 35), old * 1.1)[0] is None


def test_wrong_order_is_rejected():
    with pytest.raises(ValueError, match="Reihenfolge"):
        taught_geometry([TAUGHT[0], TAUGHT[2], TAUGHT[1]])


def test_hand_drawn_faint_cross_next_to_black_mat():
    from mpcnc_vision.vision import find_cross
    image = np.full((480, 640), 220, np.uint8)
    image[:, :150] = 25                                  # black table mat right next to the paper
    rng = np.random.default_rng(1)
    image = np.clip(image + rng.normal(0, 6, image.shape), 0, 255).astype(np.uint8)
    centre = np.array([260.0, 200.0])
    for angle, length in ((-13.6, 80), (94.8, 95)):      # not at right angles, rotated, grey pen
        d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))]) * length
        cv.line(image, tuple(np.int32(centre - d)), tuple(np.int32(centre + d)), 120, 3, cv.LINE_AA)
    hit = find_cross(cv.cvtColor(image, cv.COLOR_GRAY2BGR), near=(230, 180), search=.4)
    assert hit is not None and hit.center == pytest.approx(tuple(centre), abs=.6)


def test_centre_calibration_with_small_moves():
    from mpcnc_vision.plate_teach import CentreCalibration
    from mpcnc_vision.geometry import project
    tip = np.array([60.0, 70.0])
    client, simulator, camera, _, _ = session((0, 0))
    camera.crosses = [tip]
    simulator.machine.update(dict(zip("XY", over(tip, 1.5, -1.0))))
    calibration = CentreCalibration(camera, client, tip, None, 1000)
    calibration.begin()
    plane = calibration.run()
    assert plane["control_mm"] < .05 and plane["repeat_mm"] < .02
    moves = [c for c in simulator.commands if c.startswith("G53 G1")]
    xs = [float(c.split("X")[1].split()[0]) for c in moves]
    assert max(xs) - min(xs) < 2 * 6 + 2                   # stays within ±6 mm (+1 mm backlash approach)
    assert project(plane["matrix"], [CENTRE])[0] == pytest.approx((MATRIX @ np.append(CENTRE, 1))[:2], abs=.03)


def test_centre_calibration_asks_for_a_click_and_continues():
    from mpcnc_vision.plate_teach import CentreCalibration, NeedClick
    tip = np.array([60.0, 70.0])
    client, simulator, camera, _, _ = session((0, 0))
    camera.crosses = [tip]
    simulator.machine.update(dict(zip("XY", over(tip))))
    calibration = CentreCalibration(camera, client, tip, None, 1000)
    calibration.begin()
    real = camera.burst
    calls = {"n": 0}

    def flaky(abort=None):          # the cross "disappears" at the third position
        calls["n"] += 1
        frames = real(abort)
        return [(np.full_like(f, 225), q) for f, q in frames] if len(calibration.samples) == 2 else frames
    camera.burst = flaky
    with pytest.raises(NeedClick) as caught:
        calibration.run()
    assert caught.value.number == 3
    camera.burst = real
    spindle = np.array([simulator.machine["X"], simulator.machine["Y"]])
    truth = np.linalg.inv(MATRIX) @ np.append(tip - spindle, 1)
    plane = calibration.run(clicked=truth[:2] / truth[2] + (0.4, -0.3))   # operator click, slightly off
    assert plane["clicked"] == 1 and plane["control_mm"] < .1


def test_distance_deviations_name_the_pair():
    from mpcnc_vision.camera_assist import distance_deviations
    refs = [[0, 0], [0, 100], [200, 0]]
    seen = [[10, 10], [10, 110], [210.3, 10]]
    assert distance_deviations(refs, seen) == "A–B +0.00, A–C +0.30, B–C +0.27 mm"
