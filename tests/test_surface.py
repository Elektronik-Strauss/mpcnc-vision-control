"""Probing the surface grid, camera pictures in place and sections in their own window."""
import time

import numpy as np
import pytest

from mpcnc_vision import photo, surface
from mpcnc_vision.sender import SenderJob

from test_sender import rig  # noqa: F401
from test_sender_ui import spin, window, zero  # noqa: F401


def slope(x, y):
    return 0.4 + 0.01 * x - 0.02 * y


def tilted(simulator, client, extra=0.0):
    """Surface under the tool rises with the place."""
    def height():
        x, y = simulator.machine["X"] - client.wco[0], simulator.machine["Y"] - client.wco[1]
        return client.wco[2] + slope(x, y) + extra
    type(simulator).sensor_z = property(lambda self: height(), lambda self, value: None)


@pytest.fixture
def slanted():
    from mpcnc_vision.controllers.grbl_sim import GrblSimulator
    yield tilted
    if "sensor_z" in GrblSimulator.__dict__:
        del GrblSimulator.sensor_z


def test_bilinear_between_and_edge_outside():
    grid = surface.Surface([0, 10], [0, 10], [[0, 1], [2, 3]])
    assert grid(5, 5) == 1.5 and grid(10, 0) == 1 and grid(-5, 99) == 2
    assert grid.covers((0, 0, 10, 10)) and not grid.covers((0, 0, 20, 5))
    assert surface.axis_points(0, 100, 20) == [0, 20, 40, 60, 80, 100]
    assert len(surface.axis_points(0, 1000, 20)) == surface.MOST and surface.axis_points(3, 4, 20) == [3.5]


def test_probes_the_grid_and_finds_the_slope(rig, slanted):  # noqa: F811
    client, simulator, _ = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 5})
    slanted(simulator, client, extra=2.0)                # 2 mm touch plate
    calls = []
    grid = surface.probe(client, [0, 20], [0, 20], thickness=2.0, height=3.0, reach=2.0, travel_feed=1000, feed=100,
                         slow_feed=20, wait=lambda n, total: calls.append((n, total)))
    assert calls == [(1, 4), (2, 4), (3, 4), (4, 4)]
    assert grid(10, 10) == pytest.approx(slope(10, 10), abs=.002) and grid(20, 0) == pytest.approx(.6, abs=.002)
    with pytest.raises(ValueError, match="Tastplatte"):
        surface.probe(client, [0], [0], thickness=0.0, height=3.0, reach=2.0, travel_feed=1000, feed=100, slow_feed=20)


def test_page_probes_levels_and_forgets_with_a_new_zero(window, slanted):  # noqa: F811
    page = window.sender_page
    zero(window)
    slanted(window.link.transport, window.link)
    page.surface_wait.setChecked(True)
    slanted(window.link.transport, window.link, extra=2.0)
    page.probe_surface()
    points = 0
    while page.probing:
        spin(lambda: page.surface_waits or not page.probing, 20)
        if page.surface_waits:
            page.refresh()
            assert page.surface_next.isVisibleTo(page) and page.problems()[0]
            page.surface_next.click()
            points += 1
            spin(lambda: not page.surface_waits)
    spin(lambda: window.job is None)
    assert points == 2 and page.job.leveled          # 6 × 4 mm: one row
    cut = [p for p in page.job.path_points if not p[1]][5]
    assert cut[4] == pytest.approx(-1 + slope(cut[2], 2), abs=.01)
    zero(window)
    assert page.surface is None and not getattr(page.job, "leveled", False)


def test_tool_change_on_the_page(window):  # noqa: F811
    page = window.sender_page
    folder = window.directory / "programme"
    from test_tool_change import TWO_TOOLS
    path = folder / "zwei-ausgerichtet-20261228-111434.nc"
    path.write_text(TWO_TOOLS)
    page.reload(path)
    zero(window)
    page.start_or_resume()
    page.start_or_resume()
    spin(lambda: page.sender.waiting() is not None)
    page.refresh()
    assert "WERKZEUGWECHSEL · T2" in page.state.text() and "Z noch nicht genullt" in page.state.text()
    assert not page.start_button.isEnabled() and page.stop_button.isEnabled()
    with pytest.raises(ValueError, match="nur Z"):
        page.zero("X")
    page.zero("Z")
    spin(lambda: window.job is None and page.sender.report["work"][2] == pytest.approx(0))
    page.refresh()
    assert page.start_button.isEnabled()
    page.start_or_resume()
    spin(lambda: not page.sender.running)
    page.refresh()
    assert page.sender.waiting() is None and not page.alert


def test_view_matrix_scales_around_the_image_centre():
    plane = {"matrix": [[.1, 0, 20], [0, -.1, 30], [0, 0, 1]]}
    size = (201, 101)
    plain, higher = photo.view_matrix(plane, size), photo.view_matrix(plane, size, 1.5)
    centre = photo.apply(plain, [(100, 50)])
    assert np.allclose(centre, photo.apply(higher, [(100, 50)]))
    assert np.allclose(photo.apply(higher, [(110, 50)]) - centre, 1.5 * (photo.apply(plain, [(110, 50)]) - centre))
    assert photo.field(plain, size) == pytest.approx((20.1, 10.1), abs=.01)


def test_only_visible_milling_moves_are_drawn():
    matrix = np.array([[.1, 0, 0], [0, -.1, 10], [0, 0, 1.0]])
    pieces = photo.segments([(0, 0), (5, 5), (6, 6), (500, 500), (501, 501)], [True, False, True, False, False])
    seen = photo.visible(pieces, matrix, (100, 100))
    assert len(pieces) == 3 and np.allclose(seen, [[[0, 100], [50, 50]]])


def test_scan_covers_the_area():
    places = photo.scan_positions((0, 0), (100, 50), (40, 30))
    xs, ys = {round(x, 3) for x, _ in places}, {round(y, 3) for _, y in places}
    assert min(xs) == 20 and max(xs) == 80 and min(ys) == 15 and max(ys) == 35
    assert photo.scan_positions((0, 0), (10, 10), (40, 30)) == [(5, 5)]


def test_plate_photo_is_at_the_right_place(window):  # noqa: F811
    from mpcnc_vision import ui
    window.nav.setCurrentRow(0)
    carrier = ui.DEMO
    old, carrier.calibration_tag = carrier.calibration_tag, "kamera"
    try:
        from mpcnc_vision.camera import DEMO_SCENE
        angle = np.deg2rad(DEMO_SCENE["angle"])
        turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        middle = np.mean(carrier.references, axis=0)
        window.set_plate_pose(carrier.id, turn, middle - turn @ middle + DEMO_SCENE["shift"])
        window.photograph_plate()
        spin(lambda: window.job is None, 40)
        image, matrix = window.plate_photo(carrier)
        for cross in carrier.references:            # the middle of a cross is dark, its surroundings are light
            x, y = photo.apply(matrix, [cross])[0]
            around = [image.pixelColor(int(x) + i, int(y) + j).lightness() for i in range(-1, 3) for j in range(-1, 3)]
            assert min(around) < 110
        assert window.carrier_page.preview.photo is not None and window.carrier_page.preview.pieces is not None
        window.sender_page.zero("XYZ")
        spin(lambda: window.job is None)
        assert window.work_photo() is not None
        window.refresh()
        spin(lambda: window.live.overlay is not None)
    finally:
        carrier.calibration_tag = old


def test_section_goes_out_and_comes_back(window):  # noqa: F811
    panel = window.panels.items["machine"]
    home = panel.frame.parentWidget()
    window.panels.items["preview"].detach()
    panel.detach()
    assert panel.floating.isVisible() and panel.frame.window() is panel.floating
    assert window.panels.places().keys() == {"machine", "preview"}
    window.nav.setCurrentRow(0)
    window.sender_page.refresh()                      # the preview still runs
    panel.floating.close()
    assert panel.floating is None and panel.frame.parentWidget() is home and panel.frame.isVisible()
    assert panel.frame.maximumWidth() == 270
    window.panels.items["preview"].attach()


def test_tooltips_have_one_look():
    from PySide6.QtWidgets import QToolTip
    from mpcnc_vision.widgets import info, tooltip
    assert "white-space:pre" in tooltip("Kurz") and "width='320'" in tooltip("Ein langer Satz. " * 9)
    assert tooltip("") == "" and "&lt;" in tooltip("a < b")
    mark = info("Hilfe")
    mark.show()
    mark.click()
    assert "Hilfe" in QToolTip.text()
    QToolTip.hideText()
    time.sleep(0)


def test_program_with_unreadable_file_draws_nothing(window, tmp_path):  # noqa: F811
    path = tmp_path / "kaputt.nc"
    path.write_text("G90\nG0 X0 Y0 Z1\nG96 X3\n")
    assert window.milling_moves(path) is None and window.milling_moves(tmp_path / "fehlt.nc") is None
    with pytest.raises(ValueError):
        SenderJob(path)
