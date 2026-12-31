"""Jogging by hand must stay smooth: no lost taps, no gaps while held, no slow picture search in the window."""
import time

import cv2 as cv
import numpy as np
import pytest
from PySide6 import QtWidgets

from mpcnc_vision import camera, marks
from mpcnc_vision.camera_assist import SpindleWindow
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.mark_finder import Track
from test_sender_ui import spin, window  # noqa: F401


class RealTime(GrblSimulator):
    """Jogs run in real time through a queue, as on the machine. ``dry`` counts how often it ran empty."""
    def __init__(self):
        super().__init__()
        self.queue, self.clock, self.dry, self.held_down = [], time.monotonic(), 0, False

    def _advance(self):
        now = time.monotonic()
        if hasattr(self, "queue"):
            spare, self.clock = now - self.clock, now
            while self.queue and spare > 0:
                step = min(spare, self.queue[0][1])
                axis, left, speed = self.queue[0]
                self.machine[axis] += speed * step
                self.queue[0][1] -= step
                spare -= step
                if self.queue[0][1] <= 1e-9:
                    self.queue.pop(0)
                    if not self.queue:
                        self.state = "Idle"
                        self.dry += self.held_down
        super()._advance()

    def _execute(self, line):
        if line.startswith("$J=G91"):
            axis = line.split()[2][0]
            distance, feed = float(line.split()[2][1:]), float(line.split("F")[1])
            self.queue.append([axis, abs(distance) / feed * 60, np.sign(distance) * feed / 60])
            self.state = "Jog"
            self.out.append("ok")
        else:
            super()._execute(line)

    def write(self, data):
        if data == b"\x85":
            self._advance()
            self.queue.clear()
            self.state = "Idle"
            return
        super().write(data)


@pytest.fixture
def machine(window):  # noqa: F811
    simulator = RealTime()
    simulator.settings |= {110: 3000.0, 111: 3000.0, 112: 500.0}
    client = Grbl(simulator, "sim", timeout=0.5)
    client.connect()
    client.arm()
    old, window.link = window.link, client
    window.sender_page.sender.client = None
    yield window, simulator
    window.jog_keep.stop()
    spin(lambda: window.job is None)
    window.link = old


def test_held_travel_has_no_gaps_even_when_the_window_is_slow(machine):
    window, simulator = machine  # noqa: F811
    jog = window.side_jog
    jog.feed.setValue(1000)
    jog.press({"X": 1})
    spin(lambda: jog.holding)
    speed = window.link.jog_plan["feed"]                # the demo plate allows less
    simulator.held_down, began, start = True, time.monotonic(), simulator.machine["X"]
    while time.monotonic() - began < 4:                 # every pass blocks the window for almost half a second
        QtWidgets.QApplication.processEvents()
        time.sleep(0.45)
    window.jog_keep_alive()
    simulator._advance()
    way = simulator.machine["X"] - start
    assert simulator.dry == 0 and way == pytest.approx((time.monotonic() - began) * speed / 60, rel=.05)
    simulator.held_down = False
    jog.release()
    spin(lambda: window.job is None)
    assert simulator.state == "Idle"


def test_slow_axis_does_not_queue_ever_more(machine):
    window, simulator = machine  # noqa: F811
    window.link.jog_start({"Z": 1}, 1000)
    assert "F500.0" in simulator.commands[-1]
    window.link.jog_stop()


def test_fast_taps_are_all_driven(machine):
    window, simulator = machine  # noqa: F811
    jog, start = window.side_jog, simulator.machine["X"]
    for _ in range(4):
        jog.press({"X": 1})
        jog.release()
    spin(lambda: window.job is None and not window.taps)
    assert simulator.machine["X"] - start == pytest.approx(4, abs=.01)
    began = time.monotonic()
    jog.press({"X": 1})
    jog.release()
    spin(lambda: window.job is None)
    assert time.monotonic() - began < 0.35              # was 0.5 s and more
    jog.press({"X": 1})
    jog.release()
    jog.press({"X": 1})
    jog.release()
    window.halt()
    spin(lambda: window.job is None)
    assert not window.taps


def test_holding_during_a_step_starts_as_soon_as_possible(machine):
    window, simulator = machine  # noqa: F811
    jog = window.side_jog
    jog.feed.setValue(60)
    jog.press({"X": 1})
    jog.release()                                       # 1 mm in one second
    jog.press({"X": 1})
    spin(lambda: jog.holding)
    jog.release()
    spin(lambda: window.job is None)
    commands = [c for c in simulator.commands if c.startswith("$J")]
    assert len(commands) >= 2 and "Bitte warten" not in window.footer.text()


def test_search_does_not_hold_up_the_window(window, monkeypatch):  # noqa: F811
    picture = np.full((1080, 1920, 3), 235, np.uint8)
    cv.line(picture, (860, 600), (940, 600), (0, 0, 0), 4)
    cv.line(picture, (900, 560), (900, 640), (0, 0, 0), 4)
    real = marks.find_mark

    def slow(*args, **options):
        time.sleep(0.6)
        return real(*args, **options)

    monkeypatch.setattr(marks, "find_mark", slow)
    window.timer.stop()
    window.live_views.clear()
    dialog = SpindleWindow(window)
    dialog.timer.stop()
    longest = 0
    began = time.monotonic()
    for step in range(60):
        frame = np.roll(picture, (0, 10 * step), axis=(0, 1))
        window.shown_frame = frame
        since = time.monotonic()
        dialog.live.show_frame(frame)
        dialog.detect() if step % 4 == 0 else None
        longest = max(longest, time.monotonic() - since)
        if dialog.live.marks:                           # the circle is on the cross in this very picture
            assert dialog.live.marks[0][0] == pytest.approx(900 + 10 * step, abs=4)
        time.sleep(0.03)
    assert dialog.live.marks and longest < 0.25, (longest, time.monotonic() - began)
    dialog.close()


def test_track_loses_what_is_gone():
    picture = np.full((1080, 1920, 3), 235, np.uint8)
    cv.circle(picture, (700, 500), 30, (0, 0, 0), 5)
    track = Track(picture, (700, 500))
    assert np.allclose(track.locate(np.roll(picture, 100, axis=1)), (800, 500), atol=3)
    assert track.locate(np.full_like(picture, 235)) is None


def test_corrected_picture_is_the_same_as_before():
    image = np.random.default_rng(1).integers(0, 255, (480, 640, 3), np.uint8)
    lens = {"size": [640, 480], "matrix": [[600, 0, 320], [0, 610, 242], [0, 0, 1]], "distortion": [.1, -.05, .001, 0, 0]}
    before = cv.undistort(image, np.asarray(lens["matrix"], float), np.asarray(lens["distortion"], float))
    assert np.abs(camera.undistort(image, lens).astype(int) - before).max() <= 1
