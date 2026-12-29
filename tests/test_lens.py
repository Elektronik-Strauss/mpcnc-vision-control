"""Lens check with the chessboard: robust against single bad views, clear messages for the user."""
import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision.geometry import LensCheckError, fit_lens, uncovered_regions
from mpcnc_vision.guided_ui import frame_motion

W, H = 1920, 1080
K = np.array([[1450., 0, 955], [0, 1450., 545], [0, 0, 1]])
DIST = np.array([-0.38, 0.18, 0.001, -0.0005, -0.04])
COLS, ROWS, SQUARE = 7, 5, 6.0          # boards on Schachbrett-A4.pdf
TEMPLATE = np.zeros((COLS*ROWS, 3))
TEMPLATE[:, :2] = np.mgrid[:COLS, :ROWS].T.reshape(-1, 2) * SQUARE


def views(seed=1, n=12, z=85, spread=.33, bend=(), smear=(), noise=.08):
    rng = np.random.default_rng(seed)
    out = {}
    for i in range(n):
        cx, cy = rng.uniform(-1, 1) * W/1450*z*spread, rng.uniform(-1, 1) * H/1450*z*spread
        tilt = .15 if i >= n - 3 else .05
        rotation = np.array([rng.normal(0, tilt), rng.normal(0, tilt), rng.uniform(-.3, .3)])
        matrix, _ = cv.Rodrigues(rotation)
        translation = np.array([cx, cy, z]) - matrix @ TEMPLATE.mean(axis=0)
        points = TEMPLATE.copy()
        if i in bend:       # paper not flat
            points[:, 2] += 1.0 * np.sin(np.pi * points[:, 0] / points[:, 0].max())
        pixels, _ = cv.projectPoints(points, rotation, translation, K, DIST)
        pixels += rng.normal(0, 4 if i in smear else noise, pixels.shape)
        out[i] = pixels.astype(np.float32)
    return out


def test_single_bent_view_is_dropped():
    result = fit_lens(views(bend=(5,)), (W, H), COLS, ROWS, SQUARE)
    assert result["views_dropped"] == [6]
    assert result["rms_px"] < .3 and result["control_rms_px"] < .3 and result["views_used"] == 11


def test_too_many_bad_views_are_named():
    with pytest.raises(LensCheckError, match="Bildfehler") as error:
        fit_lens(views(smear=(1, 4, 7, 10)), (W, H), COLS, ROWS, SQUARE)
    assert {1, 4, 7, 10} <= set(error.value.bad)
    assert "Bilder 2, 5, 8, 11" in str(error.value)


def test_same_view_repeated_is_reported():
    base = views()
    repeated = {i: base[i % 3] + np.float32(.5) for i in range(12)}
    with pytest.raises(LensCheckError, match="fast gleiche"):
        fit_lens(repeated, (W, H), COLS, ROWS, SQUARE)


def test_uncovered_regions_named():
    corners = [np.float32([[[100, 100]], [[960, 540]]])]
    gaps = uncovered_regions(corners, (W, H))
    assert "oben links" not in gaps and "Mitte" not in gaps and "unten rechts" in gaps


def test_capture_rejects_moving_board():
    board = np.full((400, 560), 230, np.uint8)
    for r in range(6):
        for c in range(8):
            if (r + c) % 2 == 0:
                board[20 + r*60:80 + r*60, 40 + c*60:100 + c*60] = 30
    board = cv.GaussianBlur(board, (0, 0), 1.2)
    found, corners = cv.findChessboardCornersSB(board, (7, 5))
    assert found
    assert frame_motion(board, board.copy(), corners) < .05
    shifted = cv.warpAffine(board, np.float32([[1, 0, 3], [0, 1, 0]]), board.shape[::-1], borderValue=230)
    assert frame_motion(board, shifted, corners) == pytest.approx(3, abs=.3)


def test_find_chessboard_shape_is_stable():
    """OpenCV 4 returns (N, 1, 2), newer versions (N, 2); the app needs (N, 1, 2) everywhere."""
    from mpcnc_vision.geometry import find_chessboard
    board = np.full((400, 500), 255, np.uint8)
    for r in range(7):
        for c in range(9):
            if (r + c) % 2 == 0:
                board[50 + r * 40:90 + r * 40, 50 + c * 40:90 + c * 40] = 0
    corners = find_chessboard(board, 8, 6)
    assert corners is not None and corners.shape == (48, 1, 2)
