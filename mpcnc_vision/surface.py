"""Height of the workpiece surface on a grid, probed by the machine. The program then follows it.

All heights are work coordinates: 0 where Z was zeroed. The map belongs to one X/Y zero."""
import math
import time

import numpy as np

from .controllers.base import LinkError
from .i18n import tr

MOST = 15            # points per axis
LEAST = 5.0          # mm between two points


class Surface:
    """Bilinear height map. Outside the grid the nearest edge counts."""

    def __init__(self, xs, ys, heights):
        self.xs, self.ys = np.asarray(xs, float), np.asarray(ys, float)
        self.heights = np.asarray(heights, float)          # heights[row of y][column of x]
        if self.heights.shape != (len(self.ys), len(self.xs)) or not np.isfinite(self.heights).all():
            raise ValueError(tr("Höhenraster unvollständig"))

    @staticmethod
    def _cell(values, value):
        if len(values) == 1:
            return 0, 0, 0.0
        index = int(np.clip(np.searchsorted(values, value) - 1, 0, len(values) - 2))
        share = (value - values[index]) / (values[index + 1] - values[index])
        return index, index + 1, float(np.clip(share, 0.0, 1.0))

    def __call__(self, x, y):
        i, j, u = self._cell(self.xs, x)
        k, m, v = self._cell(self.ys, y)
        h = self.heights
        return float((h[k, i] * (1 - u) + h[k, j] * u) * (1 - v) + (h[m, i] * (1 - u) + h[m, j] * u) * v)

    def covers(self, bounds, reserve=0.5):
        x0, y0, x1, y1 = bounds

        def inside(values, low, high):
            more = LEAST if len(values) == 1 else reserve      # a narrow program has one row of points
            return values[0] - more <= low and high <= values[-1] + more

        return inside(self.xs, x0, x1) and inside(self.ys, y0, y1)

    def span(self):
        return float(self.heights.min()), float(self.heights.max())

    def points(self):
        return [(x, y, self.heights[row, column]) for row, y in enumerate(self.ys) for column, x in enumerate(self.xs)]


def cut_bounds(job):
    """(x0, y0, x1, y1) of everything the program mills, without rapid moves."""
    points = [(x, y) for _, rapid, x, y, _ in job.path_points if not rapid]
    if not points:
        raise ValueError(tr("Das Programm fräst nichts"))
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def axis_points(low, high, spacing):
    length = high - low
    if length < LEAST:
        return [(low + high) / 2]
    count = min(MOST, max(2, math.ceil(length / max(spacing, LEAST)) + 1))
    return [low + length * index / (count - 1) for index in range(count)]


def grid(bounds, spacing):
    x0, y0, x1, y1 = bounds
    return axis_points(x0, x1, spacing), axis_points(y0, y1, spacing)


def probe(client, xs, ys, *, thickness, height, reach, travel_feed, feed, slow_feed, wait=None, say=None):
    """Probe every grid point and return the Surface. Needs X, Y and Z zeroed.

    ``height``: gap above the probing surface while travelling. ``reach``: largest accepted deviation.
    ``wait(number, total)`` is called over every point (touch plate moved by hand), else nothing."""
    if client.zeroed != set("XYZ"):
        raise ValueError(tr("Erst X, Y und Z nullen"))
    say = say or (lambda text: None)
    total = len(xs) * len(ys)
    heights = np.full((len(ys), len(xs)), np.nan)
    top = client.wco[2] + thickness + height
    z = client.stable_position()[2]
    if top - z > 0.01:                               # up first
        client.jog_step({"Z": top - z}, max(feed, 300.0))
    number = 0
    for row, y in enumerate(ys):
        columns = range(len(xs)) if row % 2 == 0 else range(len(xs) - 1, -1, -1)
        for column in columns:
            number += 1
            if client.abort.is_set():
                raise LinkError(tr("STOPP gedrückt. Abtasten beendet."))
            say(tr("Punkt {} von {}").format(number, total))
            client.move_to_work_xy((xs[column], y), travel_feed)
            if wait is not None:
                wait(number, total)
            z = client.stable_position()[2]
            if abs(z - top) > 0.01:                  # start high above the plate, or moved while waiting
                client.jog_step({"Z": top - z}, max(feed, 300.0))
            contact = client.probe_z(height + reach, feed, slow_feed)
            value = contact - client.wco[2] - thickness
            if abs(value) > reach:
                raise ValueError(tr("Punkt {} liegt {:+.2f} mm neben Z0, erlaubt sind {:g} mm. Tastplatte und "
                                    "Klemme prüfen.").format(number, value, reach))
            heights[row, column] = value
    return Surface(xs, ys, heights)


def wait_for(event, client, pause=1.0):
    """Block the worker until the operator goes on. The pause gives time to take the hand away."""
    event.clear()
    while not event.wait(0.1):
        if client.abort.is_set():
            raise LinkError(tr("STOPP gedrückt. Abtasten beendet."))
    deadline = time.monotonic() + pause
    while time.monotonic() < deadline:
        if client.abort.is_set():
            raise LinkError(tr("STOPP gedrückt. Abtasten beendet."))
        time.sleep(0.05)
