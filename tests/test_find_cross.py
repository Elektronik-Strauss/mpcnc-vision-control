"""Finding a cross in a synthetic camera image."""
import math

import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision.vision import find_cross

W, H, MM_PER_PX = 640, 480, 0.05
MATRIX = np.array([[MM_PER_PX, 0, -W / 2 * MM_PER_PX + 30], [0, -MM_PER_PX, H / 2 * MM_PER_PX + 12], [0, 0, 1]])
PLANE = {"z": 35.0, "matrix": MATRIX.tolist(), "domain": [[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]]}
TAUGHT = [(20.0, 30.0), (18.0, 130.0), (160.0, 28.0)]


def render(crosses_mm, spindle):
    inverse = np.linalg.inv(MATRIX)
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


def test_find_cross_is_subpixel():
    image = render([(30.0, 12.0)], np.zeros(2))
    hit = find_cross(image)
    assert hit.center == pytest.approx((320, 240), abs=.3)  # 0.3 px = 0.015 mm


def test_find_cross_ignores_blobs_that_are_not_crosses():
    image = render([(36.0, 15.0)], np.zeros(2))
    cv.polylines(image, [np.int32([[300, 200], [300, 260], [340, 260]])], False, (25, 25, 25), 4)  # an "L"
    cv.circle(image, (330, 230), 14, (25, 25, 25), 3)  # a ring
    hit = find_cross(image)
    assert hit.center == pytest.approx((440, 180), abs=.3)


def test_find_cross_reports_why():
    image = np.full((H, W, 3), 225, np.uint8)
    cv.polylines(image, [np.int32([[300, 200], [300, 260], [340, 260]])], False, (25, 25, 25), 4)
    report = {}
    assert find_cross(image, report=report) is None
    assert "Form eines Kreuzes" in report["reason"]
