import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision.camera import DEMO_IDS, DEMO_REFERENCE, demo_scene
from mpcnc_vision.geometry import fit_plane, machine_point, plane_at, project, rigid_alignment
from mpcnc_vision.height import analyze
from mpcnc_vision.vision import Detector, Hit, aggregate


@pytest.mark.parametrize("precision", [False, True])
@pytest.mark.parametrize("angle", [-4.3, 0, 3.0])
def test_synthetic_camera_pose(precision, angle):
    image, plane, true_points = demo_scene(1920, 1080, angle=angle, precision=precision)
    hits = Detector().detect(image, precision)
    assert set(hits) == set(DEMO_IDS)
    measured = [machine_point(plane, hits[marker].center, (100, 100)) for marker in DEMO_IDS]
    assert np.max(np.abs(np.asarray(measured)-true_points)) < .07
    alignment = rigid_alignment(DEMO_REFERENCE, measured, DEMO_REFERENCE.mean(axis=0), .13, .11, 8, 12)
    assert alignment.translation == pytest.approx((2.6, -1.7), abs=.07)
    assert alignment.angle == pytest.approx(angle, abs=.08)


def test_damaged_precision_marker_blocks_alignment():
    image, _, _ = demo_scene(1920, 1080, damaged=True)
    hits = Detector().detect(image, True)
    assert set(hits) == set(DEMO_IDS[:2])


def test_duplicate_ids_rejected():
    code = cv.aruco.generateImageMarker(cv.aruco.getPredefinedDictionary(cv.aruco.DICT_5X5_1000), 42, 140)
    image = np.full((300, 500), 255, np.uint8)
    image[70:210, 40:180] = code
    image[70:210, 300:440] = code
    assert 42 not in Detector().detect(image)


def test_robust_burst():
    hits = [Hit((400 + i/30, 200), .9) for i in range(4)] + [Hit((600, 300), .97)]
    assert aggregate(hits, total_frames=5).center == pytest.approx((400.05, 200))
    with pytest.raises(ValueError):
        aggregate(hits[:3], total_frames=5)


def test_independent_c_checks_scale_and_reflection():
    points = DEMO_REFERENCE.copy()
    corrupt = points.copy()
    corrupt[2, 1] += .35
    with pytest.raises(ValueError, match="Restfehler.*Kreuz C"):
        rigid_alignment(points, corrupt, (84, 95), 1, .1, 8, 12)
    with pytest.raises(ValueError, match="abstände"):
        rigid_alignment(points, points*1.01, (84, 95), .1, .1, 8, 12)
    with pytest.raises(ValueError, match="orientierung"):
        rigid_alignment(points, points[[1, 0, 2]], (84, 95), .1, .1, 8, 12)


def test_homography_with_holdout_and_repeat():
    matrix = [[.1, .02, -10], [-.03, -.09, 42], [.0001, .0002, 1]]
    pixels = [(0, 0), (100, 0), (100, 100), (0, 100), (70, 70), (25, 30)]
    holdout = [(10, 10), (40, 40), (80, 20)]
    spindle = np.array([3, 11])
    fit = [(*pixel, *(xy + spindle), *spindle) for pixel, xy in zip(pixels, project(matrix, pixels))]
    check = [(*pixel, *(xy + spindle), *spindle) for pixel, xy in zip(holdout, project(matrix, holdout))]
    fixed = np.array([12, 14])
    repeat = [(*pixel, *fixed, *(fixed - xy)) for pixel, xy in zip(holdout, project(matrix, holdout))]
    plane = fit_plane(75, fit, check, repeat, .1, .05)
    assert machine_point(plane, holdout[0], spindle) == pytest.approx(check[0][2:4], abs=1e-5)
    assert plane_at({"planes": [plane]}, 75.05, .08) is plane
    with pytest.raises(ValueError, match="Kalibrierebene"):
        plane_at({"planes": [plane]}, 75.2, .08)
    check[1] = (*check[1][:2], check[1][2]+.2, *check[1][3:])
    with pytest.raises(ValueError, match="Kalibrierprüfung"):
        fit_plane(75, fit, check, repeat, .1, .05)


def test_height_modes_and_validation():
    single = analyze([(0, 0, 1.2)], "Einzelpunkt", (0, 0), .5, .15, 2, 1.2, .2)
    assert single.accepted and single.zero_z == pytest.approx(1.2)
    samples = [(0, 0, 2), (20, 0, 2.2), (0, 20, 2.1), (20, 20, 2.3)]
    raster = analyze(samples, "Raster", (10, 10), .5, .15, 2)
    assert raster.accepted and raster.zero_z == pytest.approx(2.15)
    assert .6 < raster.tilt_deg < .7
    samples[-1] = (20, 20, 3)
    assert not analyze(samples, "Raster", (10, 10), .5, .15, 2).accepted
    with pytest.raises(ValueError, match="kartesisch"):
        analyze(samples[:-1], "Raster", (10, 10), .5, .15, 2)
    with pytest.raises(ValueError, match="kollineare"):
        analyze([(1, 2, 0), (2, 3, 0), (3, 4, 0)], "Ebene", (0, 0), .5, .15, 2)



def test_error_is_shared_by_all_three_crosses():
    """Real runs. Fit over A, B, C instead of A–B plus check of C."""
    taught = np.array([[-277.7814338975636, -77.60153460241993], [-301.7564803457226, 97.5050781431349],
                       [-19.984763312868132, -95.69182886277858]])
    today = np.array([[0.31339, 1.81546], [-23.79899, 176.91325], [258.15823, -16.54435]])
    alignment = rigid_alignment(taught, today, (-315.758, -92.280), .3, .3, 8, None)
    assert alignment.residual_c < .2          # was 0.48 mm on C with the A–B pose
    # the fit is exact for a pure rotation + shift
    turn = np.radians(1.2)
    rot = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
    moved = (rot @ taught.T).T + (5.0, -3.0)
    exact = rigid_alignment(taught, moved, (-315.758, -92.280), .1, .01, 8, None)
    assert exact.angle == pytest.approx(1.2) and exact.residual_c < 1e-6
    assert exact.origin == pytest.approx(tuple(rot @ (-315.758, -92.280) + (5.0, -3.0)))
