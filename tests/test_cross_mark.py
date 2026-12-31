"""The green circle in the camera windows stays on the cross while the machine moves."""
import time

import cv2 as cv
import numpy as np
import pytest

from mpcnc_vision.camera_assist import PlateWindow
from test_sender_ui import window  # noqa: F401


def picture(place):
    image = np.full((1080, 1920, 3), 200, np.uint8)
    if place:
        x, y = place
        cv.line(image, (x - 60, y), (x + 60, y), (20, 20, 20), 5)
        cv.line(image, (x, y - 60), (x, y + 60), (20, 20, 20), 5)
    return image


@pytest.fixture
def moving(window):  # noqa: F811
    dialog = PlateWindow(window, window.carrier(), "null")
    dialog.timer.stop()

    def show(place):
        window.shown_frame = picture(place)
        dialog.live.show_frame(window.shown_frame)
        return [mark[:2] for mark in dialog.live.marks]

    window.job, before = object(), window.job         # the machine is on its way
    yield dialog, show
    window.job = before
    dialog.close()


def search(dialog):
    for _ in range(2):                                # start a search in the background, then show its result
        dialog.searched = 0.0
        for _ in range(3):
            dialog.tick()
        while dialog.finder.busy:
            time.sleep(0.005)
    dialog.detect()
    return [mark[:2] for mark in dialog.live.marks]


def test_mark_follows_the_cross_in_every_picture(moving):
    dialog, show = moving
    show((700, 400))
    assert np.allclose(search(dialog), [(700, 400)], atol=2)
    for place in ((760, 430), (820, 460), (960, 540)):
        assert np.allclose(show(place), [place], atol=2)


def test_mark_disappears_with_the_cross_and_finds_the_next_one(moving):
    dialog, show = moving
    show((700, 400))
    search(dialog)
    assert show(None) == [] and search(dialog) == []
    assert show((1200, 700)) == []                    # far away: found by the next full search
    assert np.allclose(search(dialog), [(1200, 700)], atol=2)
