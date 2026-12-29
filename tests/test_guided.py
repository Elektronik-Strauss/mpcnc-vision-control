import numpy as np
import pytest

from mpcnc_vision.geometry import machine_point, project
from mpcnc_vision.guided import coverage, guided_plane

MATRIX = [[.05, .001, -48], [-.0012, -.05, 27], [1e-7, 2e-7, 1]]
TARGET = np.array([150.0, 120.0])


def captures(pixels, z=40.0):
    return [(u, v, *(TARGET - project(MATRIX, [(u, v)])[0]), z) for u, v in pixels]


FIT = [(u, v) for u in (200, 960, 1700) for v in (150, 540, 930)]
CHECK = [(500, 300), (1300, 700), (900, 800)]
CENTERS = [(150.02, 119.99, 2.0), (149.97, 120.01, 2.1), (150.01, 120.02, 2.0)]


def test_guided_plane_recovers_marker_and_spindle_offset():
    plane = guided_plane(captures(FIT), captures(CHECK), CENTERS)
    spindle = (100.0, 90.0)
    pixel = (700.0, 400.0)
    expected = project(MATRIX, [pixel])[0] + spindle
    assert machine_point(plane, pixel, spindle) == pytest.approx(expected, abs=.03)
    assert plane["z"] == pytest.approx(40)
    assert plane["centre_spread_mm"] < .06


def test_guided_plane_rejects_bad_centring_and_height():
    with pytest.raises(ValueError, match="streuen"):
        guided_plane(captures(FIT), captures(CHECK), [*CENTERS[:2], (150.4, 120, 2)])
    mixed = captures(FIT)
    mixed[0] = (*mixed[0][:4], 41.0)
    with pytest.raises(ValueError, match="Z-Höhe"):
        guided_plane(mixed, captures(CHECK), CENTERS)
    with pytest.raises(ValueError, match="Mindestens"):
        guided_plane(captures(FIT[:5]), captures(CHECK), CENTERS)


def test_coverage_cells():
    assert len(coverage(captures(FIT), (1920, 1080))) == 9


def test_intrinsics_from_synthetic_chessboards():
    import cv2 as cv
    from mpcnc_vision.geometry import fit_intrinsics
    rng = np.random.default_rng(3)
    square, cols, rows = 40, 9, 6
    board = np.full(((rows + 3) * square, (cols + 3) * square), 255, np.uint8)
    for r in range(rows + 1):
        for c in range(cols + 1):
            if (r + c) % 2 == 0:
                board[(r+1)*square:(r+2)*square, (c+1)*square:(c+2)*square] = 0
    h, w = board.shape
    camera = np.array([[1100, 0, 640], [0, 1100, 360], [0, 0, 1.]])
    images = []
    for _ in range(12):
        corners = np.float32([[0, 0, 0], [w, 0, 0], [w, h, 0], [0, h, 0]]) * .25
        pixels, _ = cv.projectPoints(corners, rng.normal(0, .25, 3),
                                     np.array([rng.uniform(-80, 20), rng.uniform(-50, 10), 400.]), camera, None)
        warp = cv.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(pixels[:, 0]))
        images.append(cv.warpPerspective(board, warp, (1280, 720), borderValue=200))
    result = fit_intrinsics(images, cols, rows, 10)
    assert result["size"] == [1280, 720] and result["control_rms_px"] < 1


def test_sheet_transform_maps_label_corner_and_checks_print_scale():
    from mpcnc_vision.geometry import sheet_transform
    from mpcnc_vision.printout import sheet_layout
    _, rings, _ = sheet_layout(150, 110, 25)
    angle = np.radians(90)
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    taught = np.asarray(rings) @ rotation.T + (200, 50)
    to_machine, error = sheet_transform(rings, taught)
    assert to_machine((0, 0)) == pytest.approx((200, 50)) and error < 1e-9
    with pytest.raises(ValueError, match="100 %"):
        sheet_transform(rings, np.asarray(rings) * 1.02)
