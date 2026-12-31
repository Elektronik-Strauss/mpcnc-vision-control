"""Shows the mark in the live image without holding up the window. No Qt.

Searching a full HD picture takes a tenth of a second or more, on a slow computer half a second. In the window
that would delay every key and button, also the release that stops the machine. So the search runs in the
background, and in between a small cut-out of the picture is found again in every new picture (a few ms)."""
import logging
import threading

import cv2 as cv
import numpy as np

from . import marks

LOG = logging.getLogger("marks")
SHRINK = 4           # following works on a quarter of the size
HALF = 20            # px in the small picture around the mark
REACH = 90           # px in the small picture that a mark may move between two pictures
SAME = 0.7           # least similarity


def _small(frame):
    small = cv.resize(frame, (frame.shape[1] // SHRINK, frame.shape[0] // SHRINK), interpolation=cv.INTER_AREA)
    return cv.cvtColor(small, cv.COLOR_BGR2GRAY) if small.ndim == 3 else small


class Track:
    """A mark found in one picture, found again in the next ones."""

    def __init__(self, frame, point):
        self.point = np.asarray(point, float)
        small = _small(frame)
        x, y = (int(v / SHRINK) for v in self.point)
        self.left, self.top = max(0, x - HALF), max(0, y - HALF)
        self.patch = small[self.top:y + HALF + 1, self.left:x + HALF + 1].copy()
        self.inside = self.point / SHRINK - (self.left, self.top)
        self.shape = frame.shape

    def locate(self, frame):
        """Place in ``frame`` or None."""
        if frame.shape != self.shape:
            return None
        small, (h, w) = _small(frame), self.patch.shape
        left, top = max(0, self.left - REACH), max(0, self.top - REACH)
        region = small[top:self.top + h + REACH, left:self.left + w + REACH]
        scores = cv.matchTemplate(region, self.patch, cv.TM_CCOEFF_NORMED)
        scores[~np.isfinite(scores)] = 0
        _, best, _, (u, v) = cv.minMaxLoc(scores)
        if best < SAME:
            return None
        self.left, self.top = left + u, top + v
        self.point = (np.array([self.left, self.top]) + self.inside) * SHRINK
        return self.point


class MarkFinder:
    """One search at a time in the background."""

    def __init__(self):
        self.lock = threading.Lock()
        self.busy = False
        self.found = None           # (frame, point or None) of the last search

    def look(self, frame, near=None):
        with self.lock:
            if self.busy:
                return False
            self.busy = True
        threading.Thread(target=self._search, args=(frame, near), daemon=True).start()
        return True

    def _search(self, frame, near):
        point = None
        try:
            factor = 2 if frame.shape[1] > 1000 else 1          # half size is enough for the hint
            small = frame if factor == 1 else cv.resize(frame, (frame.shape[1] // 2, frame.shape[0] // 2),
                                                        interpolation=cv.INTER_AREA)
            options = {} if near is None else {"near": np.asarray(near, float) / factor, "search": 0.3}
            hit = marks.find_mark(small, **options)
            point = None if hit is None else np.asarray(hit.center, float) * factor
        except Exception:
            LOG.exception("Suche im Livebild fehlgeschlagen")
        with self.lock:
            self.found, self.busy = (frame, point), False

    def take(self):
        """Result of the last search, once."""
        with self.lock:
            found, self.found = self.found, None
            return found
