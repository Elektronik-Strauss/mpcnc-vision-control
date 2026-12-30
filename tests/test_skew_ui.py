"""The nulling window accepts a skewed machine and refuses a run in which the machine slipped."""
import numpy as np
import pytest

from mpcnc_vision.camera_assist import PlateWindow
from mpcnc_vision.plate_teach import CrossReading
from test_sender_ui import window  # noqa: F401


class Run:
    labels, notes, scale_error, height_change = "ABC", [], 0.0, None
    z, plane, intrinsics = 35.0, {"matrix": np.eye(3).tolist()}, None

    @staticmethod
    def scale():
        return 1.0

    def __init__(self, points, problem=None):
        self.readings = {l: CrossReading(tuple(p), tuple(p)) for l, p in zip("ABC", points)}
        self.problem = problem

    def points(self):
        return [r.point for r in self.readings.values()]

    def complete(self):
        return True

    def drift_problem(self):
        return self.problem


@pytest.fixture
def nulling(window):  # noqa: F811
    carrier = window.carrier()
    return window, carrier, PlateWindow(window, carrier, "null")


def skewed(carrier):
    return [(x, y - 0.006 * x) for x, y in np.asarray(carrier.references, float)[:3]]


def test_skew_is_accepted_and_shown(nulling):
    window, carrier, dialog = nulling
    dialog.plate = Run(skewed(carrier))
    dialog.finish()
    assert dialog.result.alignment.linear is not None
    assert "Schiefe der Maschine" in dialog.message.text()
    assert "Maschine ausgeglichen" in window.summary.text() and "genullt" in window.footer.text()


def test_slipped_run_is_thrown_away(nulling):
    window, carrier, dialog = nulling
    dialog.plate = Run(skewed(carrier), "Kreuz A liegt am Ende 0.50 mm neben der ersten Messung")
    dialog.finish()
    assert dialog.result is None and dialog.plate is None and "0.50 mm" in dialog.message.text()


def test_limit_for_the_stretch_is_a_setting(nulling):
    window, carrier, dialog = nulling
    points = [(x * 1.004, y) for x, y in np.asarray(carrier.references, float)[:3]]
    carrier.residual_tol = 0.01                       # small demo plate: compare, do not just fit
    dialog.plate = Run(points)
    dialog.finish()
    assert dialog.result is None and "Max. Abweichung beim Nullen" in dialog.message.text()
    window.link_cfg["max_stretch"] = 0.5
    dialog.plate = Run(points)
    dialog.finish()
    assert dialog.result.alignment.stretch[0] == pytest.approx(0.004, abs=1e-6)
