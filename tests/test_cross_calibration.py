"""Calibration without a printout: the machine moves the camera over the spindle-taught cross A."""
import math

import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision.cross_calibration import calibrate_with_cross, measure
from mpcnc_vision.geometry import machine_point
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from tests.test_find_cross import H, MATRIX, W, render

K = np.array([[700.0, 0, (W - 1) / 2], [0, 700.0, (H - 1) / 2], [0, 0, 1]])
DIST = np.array([-0.25, 0.08, 0, 0, 0])
grid = np.stack(np.meshgrid(np.arange(W), np.arange(H)), -1).reshape(-1, 1, 2).astype(np.float32)
ideal = cv.undistortPoints(grid, K, DIST, P=K).reshape(H, W, 2)


class DistortedCamera:
    def __init__(self, simulator, cross):
        self.simulator, self.cross = simulator, cross
        self.config = {"width": W, "height": H, "min_focus": 0, "max_jitter": .55, "frames": 5, "settle_time": 0}

    def burst(self, abort=None):
        spindle = np.array([self.simulator.machine["X"], self.simulator.machine["Y"]])
        image = cv.remap(render([self.cross], spindle), ideal[..., 0], ideal[..., 1], cv.INTER_LINEAR,
                         borderValue=(225, 225, 225))
        return [(image, 100.0)] * 5


def test_calibration_with_cross_a():
    cross = np.array([60.0, 70.0])
    simulator = GrblSimulator()
    simulator.machine.update(X=cross[0] - 30 + 1.2, Y=cross[1] - 12 - .8, Z=35.0)  # roughly over A
    client = Grbl(simulator, "sim", timeout=.08)
    client.connect()
    client.arm()
    intrinsics, plane = calibrate_with_cross(DistortedCamera(simulator, cross), client, cross, 1500)
    assert intrinsics["rms_px"] < .5 and plane["control_mm"] < .05
    # A pixel near the corner maps to the true machine point after undistortion.
    corner = np.float32([[[140, 110]]])
    undist = cv.undistortPoints(corner, np.asarray(intrinsics["matrix"]), np.asarray(intrinsics["distortion"]),
                                P=np.asarray(intrinsics["matrix"]))[0, 0]
    truth_pixel = cv.undistortPoints(corner, K, DIST, P=K)[0, 0]
    expected = (MATRIX @ np.append(truth_pixel, 1))[:2]
    assert machine_point(plane, undist, (0, 0)) == pytest.approx(expected, abs=.03)


def session(cross):
    simulator = GrblSimulator()
    simulator.machine.update(X=cross[0] - 30 + 1.2, Y=cross[1] - 12 - .8, Z=35.0)
    client = Grbl(simulator, "sim", timeout=.08)
    client.connect()
    client.arm()
    return simulator, client


def test_chessboard_lens_is_kept():
    cross = np.array([60.0, 70.0])
    simulator, client = session(cross)
    lens = {"size": [W, H], "matrix": K.tolist(), "distortion": DIST.tolist(), "rms_px": .3, "method": "schachbrett"}
    intrinsics, plane = calibrate_with_cross(DistortedCamera(simulator, cross), client, cross, 1500, intrinsics=lens)
    assert intrinsics is lens and plane["control_mm"] < .02


class ShakyCamera(DistortedCamera):
    """First burst: the camera still swings after the move. Then it stands still."""
    def __init__(self, simulator, cross, shaky_bursts=1):
        super().__init__(simulator, cross)
        self.left = shaky_bursts

    def burst(self, abort=None):
        frames = super().burst(abort)
        if self.left > 0:
            self.left -= 1
            shift = lambda k: np.float32([[1, 0, 1.5 * math.sin(2 * k)], [0, 1, 1.5 * math.cos(2 * k)]])
            frames = [(cv.warpAffine(image, shift(k), (W, H), borderValue=(225, 225, 225)), f)
                      for k, (image, f) in enumerate(frames)]
        return frames


def test_swinging_camera_is_measured_again():
    cross = np.array([60.0, 70.0])
    simulator, client = session(cross)
    camera = ShakyCamera(simulator, cross)
    centre = np.array([(W - 1) / 2, (H - 1) / 2])
    assert measure(camera, client, centre, search=.6) == pytest.approx(measure(camera, client, centre, search=.6),
                                                                       abs=.05)


def test_swinging_camera_gives_clear_message(tmp_path):
    cross = np.array([60.0, 70.0])
    simulator, client = session(cross)
    camera = ShakyCamera(simulator, cross, shaky_bursts=5)
    with pytest.raises(ValueError, match="Ruhezeit nach dem Fahren") as error:
        measure(camera, client, np.array([(W - 1) / 2, (H - 1) / 2]), search=.6, folder=tmp_path)
    assert "px" in str(error.value)
    assert (tmp_path / "Kreuzbilder" / "markiert.png").is_file()


def test_missing_cross_names_light_and_position():
    simulator, client = session(np.array([60.0, 70.0]))
    camera = DistortedCamera(simulator, np.array([500.0, 500.0]))  # cross far outside the image
    with pytest.raises(ValueError, match="ganz im Bild"):
        measure(camera, client, np.array([(W - 1) / 2, (H - 1) / 2]), search=.6)
