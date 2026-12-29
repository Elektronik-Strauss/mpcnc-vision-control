"""Camera mounted at any angle (new holder: 45°), slightly tilted, and dirty crosses."""
import math

from types import SimpleNamespace

import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision.plate_teach import CentreCalibration, PlateRun, relative_measurement
from mpcnc_vision.vision import _search_arms, find_cross
from mpcnc_vision.workflow import Measurement
from tests.test_find_cross import MATRIX, TAUGHT
from tests.test_plate_teach import CENTRE, carrier, session

TIP = np.array([60.0, 70.0])


def mounted(angle, tilt=0.0):
    """Pixel -> mm matrix of a camera turned about its axis and tilted (1/px, along the image diagonal)."""
    r = math.radians(angle)
    c, s = math.cos(r), math.sin(r)
    to, back = np.eye(3), np.eye(3)
    to[:2, 2], back[:2, 2] = -CENTRE, CENTRE
    turn = np.array([[c, -s, 0], [s, c, 0], [tilt, tilt, 1.0]])
    return MATRIX @ back @ turn @ to


def dirty(angle, seed=0, cross=True):
    """Cross on a soiled sheet; chips touch the lines."""
    rng = np.random.default_rng(seed)
    image = np.full((540, 960), 175, np.float32)
    centre = np.array([480.3, 269.6])
    for _ in range(70):
        p = rng.uniform(centre - 150, centre + 150)
        t = rng.uniform(0, math.pi)
        q = p + rng.uniform(6, 20) * np.array([math.cos(t), math.sin(t)])
        cv.line(image, tuple(int(v) for v in p), tuple(int(v) for v in q), 40, int(rng.integers(2, 6)), cv.LINE_AA)
    if cross:
        for turn in (0, 90):
            d = np.array([math.cos(math.radians(angle + turn)), math.sin(math.radians(angle + turn))]) * 62
            a, b = (tuple(int(round(v * 16)) for v in centre + k * d) for k in (-1, 1))
            cv.line(image, a, b, 50, 6, cv.LINE_AA, 4)
    image = cv.GaussianBlur(image, (0, 0), 1.2) + rng.normal(0, 5, image.shape)
    return np.clip(image, 0, 255).astype(np.uint8), centre


@pytest.mark.parametrize("angle", range(0, 90, 15))
def test_dirty_cross_is_found_in_every_rotation(angle):
    image, centre = dirty(angle, seed=angle)
    hit = find_cross(image)
    assert hit is not None and hit.center == pytest.approx(tuple(centre), abs=1.3)  # half resolution, heavy dirt


def test_arm_search_does_not_take_dirt_for_a_cross():
    """The second search must not add mistakes (the blob search may still take two crossed chips for a cross)."""
    kernel = cv.getStructuringElement(cv.MORPH_ELLIPSE, (17, 17))
    for seed in range(12):
        image = cv.GaussianBlur(dirty(0, seed, cross=False)[0], (3, 3), 0)
        lines = cv.morphologyEx(image, cv.MORPH_BLACKHAT, kernel)
        assert _search_arms(image, lines, np.array([479.5, 269.5]), 270, 540) is None


def calibrated(matrix, manual=False, off=(1.0, -0.8)):
    client, simulator, camera, _, _ = session((0, 0))
    camera.crosses, camera.matrix = [TIP], matrix
    offset = (matrix @ np.append(CENTRE, 1))[:2]
    simulator.machine.update(X=TIP[0] - offset[0] + off[0], Y=TIP[1] - offset[1] + off[1])
    calibration = CentreCalibration(camera, client, TIP, None, 1500)
    calibration.begin(manual=manual)
    return calibration.run(), client, simulator, camera, offset


def test_plate_is_nulled_with_a_camera_at_45_degrees():
    plane, client, simulator, camera, offset = calibrated(mounted(45))
    assert plane["control_mm"] < .05
    r = math.radians(2)
    rot = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    camera.crosses = [rot @ np.asarray(p) + (12, 9) for p in TAUGHT]
    start = camera.crosses[0] - offset + (3, -2)
    simulator.machine.update(X=start[0], Y=start[1])
    client.stable_position()
    run = PlateRun(camera, client, plane, None, 1500, TAUGHT)
    run.centre_on("A")
    run.drive_to("B")
    run.drive_to("C")
    assert relative_measurement(carrier(), run.points(), Measurement).alignment.angle == pytest.approx(2.0, abs=.05)


def test_tilted_camera_at_45_degrees_is_calibrated():
    plane, *_ = calibrated(mounted(45, tilt=2.5e-4))
    assert plane["control_mm"] < .05 and abs(plane["matrix"][2][0]) > 1e-5


def test_cross_only_roughly_on_the_crosshair_is_refined():
    plane, *_ = calibrated(mounted(45), manual=True, off=(0.4, -0.3))
    assert plane["fit_mm"] < .05


def test_camera_drives_over_the_cross_before_the_small_moves():
    matrix = mounted(135)
    plane, client, simulator, camera, offset = calibrated(matrix, off=(7.0, 4.0))
    here = np.array([simulator.machine["X"], simulator.machine["Y"]])
    assert here + offset == pytest.approx(TIP, abs=.05)          # ends with the cross in the image centre
    assert plane["control_mm"] < .05


def test_readings_of_the_real_machine_are_accepted():
    """Log of 2026-12-29 12:04: the lens correction leaves a bend that a straight fit refused (0.191 mm)."""
    readings = [(756.44, 637.64, 49.86, 117.72), (889.68, 765.35, 55.86, 117.72), (876.30, 513.70, 49.86, 123.72),
                (1009.24, 640.64, 55.86, 123.72), (746.46, 390.23, 43.86, 123.72), (627.88, 513.46, 43.86, 117.72),
                (756.28, 636.72, 49.86, 117.72), (507.90, 643.93, 43.86, 111.72), (635.01, 766.19, 49.86, 111.72),
                (766.62, 893.36, 55.86, 111.72), (756.86, 637.49, 49.86, 117.72)]
    camera = SimpleNamespace(config={"width": 1920, "height": 1080})
    calibration = CentreCalibration(camera, None, (0.0, 0.0), None, 400)
    calibration.z = 10.0
    calibration.centre = lambda: np.array([756.5, 637.3])         # as if the cross had been centred
    calibration.samples = [(np.array([u, v]), np.array([x, y]), False) for u, v, x, y in readings]
    good = calibration.result()
    assert good["fit_mm"] < .04 and good["control_mm"] < .02
    u, v, x, y = readings[4]
    calibration.samples[4] = (np.array([u + 12, v - 9]), np.array([x, y]), False)   # one wrong position (0.5 mm)
    with pytest.raises(ValueError, match="nicht genau genug"):
        calibration.result()


def test_large_camera_offset_does_not_count_as_plate_size():
    """Real plate and offset of 2026-12-29: C was refused although the plate had not moved."""
    plate = np.array([(-277.781, -77.602), (-301.756, 97.505), (-19.985, -95.692)])
    matrix = mounted(45)
    matrix[:2, :] += np.outer(np.array([-51.4, -56.2]) - (matrix @ np.append(CENTRE, 1))[:2], [0, 0, 1])
    client, simulator, camera, _, _ = session((0, 0))
    camera.crosses, camera.matrix = [p + (278.8, 146.2) for p in plate], matrix
    offset = (matrix @ np.append(CENTRE, 1))[:2]
    assert offset == pytest.approx((-51.4, -56.2))
    start = camera.crosses[0] - offset + (0.5, -0.5)
    simulator.machine.update(X=start[0], Y=start[1])
    client.stable_position()
    plane = {"z": 35.0, "matrix": matrix.tolist(), "domain": [[0, 0], [959, 0], [959, 539], [0, 539]]}
    run = PlateRun(camera, client, plane, None, 1500, plate)
    run.centre_on("A")
    run.drive_to("B")
    run.drive_to("C")
    assert np.array(run.points()) == pytest.approx(np.array(camera.crosses), abs=.05)
    run._travel(run.readings["A"].point)                          # spindle tip over cross A
    with pytest.raises(ValueError, match="höchstens"):
        run._travel(start + (320, 0))
