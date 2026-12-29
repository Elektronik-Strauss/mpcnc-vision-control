"""Software travel interlocks in homed machine coordinates, millimetres."""
from dataclasses import dataclass
from math import isfinite

from .i18n import tr


@dataclass
class Limits:
    minimum: tuple
    maximum: tuple
    clearance: float
    max_feed: float
    keepouts: tuple = ()
    margin: float = 0.0

    def __post_init__(self):
        if len(self.minimum) != 3 or len(self.maximum) != 3:
            raise ValueError(tr("Fahrbereich benötigt XYZ-Grenzen"))
        if not all(isfinite(x) for x in (*self.minimum, *self.maximum, self.clearance,
                                         self.max_feed, self.margin)):
            raise ValueError(tr("Fahrgrenzen müssen endlich sein"))
        if (self.margin < 0 or self.max_feed <= 0
            or any(b - a <= 2 * self.margin for a, b in zip(self.minimum, self.maximum))
            or not self.minimum[2] + self.margin <= self.clearance <= self.maximum[2] - self.margin):
            raise ValueError(tr("Ungültiger Fahrbereich, Sicherheitsabstand oder Z-Rückzug"))
        for low, high in self.keepouts:
            if len(low) != 3 or len(high) != 3 or any(
                not isfinite(a) or not isfinite(b) or a >= b for a, b in zip(low, high)
            ):
                raise ValueError(tr("Ungültiger Kollisionsbereich"))

    def check_move(self, start, end):
        for point in (start, end):
            if len(point) != 3 or not all(a + self.margin <= x <= b - self.margin
                                         for a, x, b in zip(self.minimum, point, self.maximum)):
                raise ValueError(tr("Fahrt liegt außerhalb der freigegebenen XYZ-Grenzen"))
        changed = [i for i in range(3) if start[i] != end[i]]
        if len(changed) != 1:
            raise ValueError(tr("Genau eine Achse pro Fahrt erforderlich"))
        if end[2] < start[2]:
            raise ValueError(tr("Abwärtsfahrten erfolgen bedienergeführt mit den Tipptasten"))
        if changed[0] != 2 and min(start[2], end[2]) < self.clearance:
            raise ValueError(tr("Vor XY-Fahrt zuerst auf sichere Z-Höhe zurückziehen"))
        for low, high in self.keepouts:
            if all(max(s, e) >= a - self.margin and min(s, e) <= b + self.margin
                   for s, e, a, b in zip(start, end, low, high)):
                raise ValueError(tr("Fahrt schneidet einen Kollisionsbereich"))

