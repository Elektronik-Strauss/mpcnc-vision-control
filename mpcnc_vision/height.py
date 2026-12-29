"""Passive height acquisition and reference-surface analysis."""
from dataclasses import dataclass
from typing import Protocol

import cv2 as cv
import numpy as np

from .geometry import coordinates
from .i18n import tr


class HeightSource(Protocol):
    def measure(self, x: float, y: float) -> float: ...


@dataclass
class ManualInput:
    samples: dict

    def measure(self, x, y):
        return float(self.samples[(x, y)])


class DemoHeight:
    def measure(self, x, y):
        return 2.0 + 0.0015*x - 0.002*y + 0.065*np.sin(x/22)*np.cos(y/19)


@dataclass
class Surface:
    points: np.ndarray
    coefficients: tuple
    tilt_deg: float
    max_residual: float
    span: float
    zero_z: float
    accepted: bool


def analyze(samples, mode, zero_xy, max_span, max_residual, max_tilt, nominal_z=None,
            max_z_error=None):
    points = coordinates(samples, 3)
    if len({tuple(row[:2]) for row in points}) != len(points):
        raise ValueError(tr("Doppelte XY-Messposition"))
    if mode == "single" and len(points) == 1:
        a, b, c = 0.0, 0.0, points[0, 2]
    elif mode in ("plane", "grid") and len(points) >= 3:
        design = np.column_stack((points[:, :2], np.ones(len(points))))
        (a, b, c), _, rank, _ = np.linalg.lstsq(design, points[:, 2], rcond=None)
        if rank != 3:
            raise ValueError(tr("Mindestens drei nicht kollineare Messpunkte erforderlich"))
        hull = cv.convexHull(np.float32(points[:, :2]))
        if cv.pointPolygonTest(hull, tuple(map(float, zero_xy)), False) < 0:
            raise ValueError(tr("Nullpunkt liegt außerhalb der vermessenen Fläche"))
        if mode == "grid":
            nx, ny = map(len, (np.unique(points[:, 0]), np.unique(points[:, 1])))
            if nx < 2 or ny < 2 or len(points) != nx*ny:
                raise ValueError(tr("Raster muss vollständig kartesisch sein"))
    else:
        raise ValueError(tr("Messpunktanzahl passt nicht zum Messmodus"))
    residuals = points[:, 2] - (points[:, :2] @ (a, b) + c)
    max_error = float(np.max(np.abs(residuals)))
    span = float(np.ptp(points[:, 2]))
    tilt = float(np.degrees(np.arctan(np.hypot(a, b))))
    zero = float(a*zero_xy[0] + b*zero_xy[1] + c)
    accepted = bool(span <= max_span and max_error <= max_residual and tilt <= max_tilt
                    and (nominal_z is None or abs(zero - nominal_z) <= max_z_error))
    return Surface(points, (a, b, c), tilt, max_error, span, zero, accepted)

