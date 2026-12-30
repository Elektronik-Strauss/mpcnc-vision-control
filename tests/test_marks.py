"""Marks the user has shown to the camera: found at any angle, with an exact centre."""
import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision import marks
from mpcnc_vision.marks import find_mark, learn

BIG = 4         # drawn larger and then shrunk, for soft edges like in a camera picture


def shape(name):
    """640 × 640 picture of the mark, centre (320, 320), about 100 px radius after shrinking by BIG."""
    size = 1600
    c = size // 2
    light, dark = (40, 220) if name == "bright cross" else (215, 35)
    image = np.full((size, size), light, np.uint8)
    if name in ("bright cross",):
        cv.line(image, (c - 320, c), (c + 320, c), dark, 28)
        cv.line(image, (c, c - 320), (c, c + 320), dark, 28)
    elif name == "target":
        cv.circle(image, (c, c), 320, dark, 40)
        cv.circle(image, (c, c), 130, dark, -1)
    elif name == "quarters":
        cv.ellipse(image, (c, c), (320, 320), 0, 0, 90, dark, -1)
        cv.ellipse(image, (c, c), (320, 320), 0, 180, 270, dark, -1)
        cv.circle(image, (c, c), 320, dark, 12)
    elif name == "arrow":
        cv.fillPoly(image, [np.array([[c, c - 300], [c + 200, c + 260], [c, c + 120], [c - 200, c + 260]])], dark)
    return image


def scene(name, centre, angle=0.0, scale=1.0, noise=4.0, light=1.0):
    source = shape(name)
    c, s = scale / BIG * np.cos(np.radians(angle)), scale / BIG * np.sin(np.radians(angle))
    turn = np.array([[c, -s], [s, c]])
    middle = np.array([800.0, 800.0])
    big = cv.GaussianBlur(source, (0, 0), 0.45 * BIG)
    matrix = np.column_stack((turn, np.asarray(centre, float) - turn @ middle))
    image = cv.warpAffine(big, matrix, (1280, 960), flags=cv.INTER_LINEAR, borderMode=cv.BORDER_CONSTANT,
                          borderValue=int(source[0, 0])).astype(float)
    image = image * light + np.random.default_rng(3).normal(0, noise, image.shape)
    return cv.cvtColor(np.uint8(np.clip(image, 0, 255)), cv.COLOR_GRAY2BGR)


@pytest.fixture(autouse=True)
def crosses_afterwards():
    yield
    marks.use(None)


@pytest.mark.parametrize("name", ["bright cross", "target", "quarters"])
def test_symmetric_mark_is_centred_and_found_turned(name):
    mark, symmetric = learn(scene(name, (640.3, 480.6)), (648, 474), 100)      # clicked 10 px off
    assert symmetric
    marks.use(mark)
    for angle, centre in ((0, (300.7, 300.2)), (27, (700.4, 500.9)), (-63, (900.2, 620.5)), (171, (420.5, 700.3))):
        hit = find_mark(scene(name, centre, angle, light=.8))
        assert hit is not None and np.linalg.norm(np.subtract(hit.center, centre)) < 0.25, (angle, hit)


def test_other_shapes_keep_the_clicked_point():
    mark, symmetric = learn(scene("arrow", (640, 480)), (640, 480), 95)
    assert not symmetric
    marks.use(mark)
    for angle in (0, 45, 110, 200, 305):
        hit = find_mark(scene("arrow", (610.4, 450.2), angle, scale=1.04))
        assert hit is not None and np.linalg.norm(np.subtract(hit.center, (610.4, 450.2))) < 0.4, (angle, hit)


def test_smaller_live_picture_and_near():
    marks.use(learn(scene("target", (640, 480)), (640, 480), 100)[0])
    two = np.minimum(scene("target", (300, 300)), scene("target", (900, 650)))
    assert np.allclose(find_mark(two, near=(880, 640), search=.4).center, (900, 650), atol=.4)
    half = cv.resize(two, None, fx=.5, fy=.5, interpolation=cv.INTER_AREA)
    assert np.allclose(find_mark(half, near=(150, 150), search=.4).center, (150, 150), atol=.6)


def test_nothing_is_found_where_no_such_mark_is():
    marks.use(learn(scene("target", (640, 480)), (640, 480), 100)[0])
    report = {}
    assert find_mark(scene("bright cross", (640, 480)), report=report) is None and report["reason"]
    assert find_mark(scene("arrow", (640, 480))) is None
    assert find_mark(np.full((960, 1280, 3), 128, np.uint8)) is None


def test_useless_marks_are_refused():
    plain = np.full((960, 1280), 200, np.uint8)
    with pytest.raises(ValueError, match="zu wenig"):
        learn(plain, (640, 480), 80)
    line = plain.copy()
    cv.line(line, (0, 480), (1279, 480), 20, 8)
    with pytest.raises(ValueError, match="eindeutig"):
        learn(line, (640, 480), 80)
    with pytest.raises(ValueError, match="Bildrand"):
        learn(plain, (50, 480), 80)


def test_saved_mark_is_used_after_a_restart(tmp_path):
    marks.save(tmp_path, learn(scene("target", (640, 480)), (640, 480), 100)[0])
    marks.load(tmp_path)
    assert np.allclose(find_mark(scene("target", (500, 400))).center, (500, 400), atol=.3)
    marks.save(tmp_path, None)
    marks.load(tmp_path)
    assert marks.current is None and list(tmp_path.iterdir()) == []
