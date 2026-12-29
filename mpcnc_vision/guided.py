"""Guided camera calibration with one fixed marker and a centring tip.

The marker stays fixed on the table at an unknown machine position T. For every camera
capture the app records the marker pixel (u, v) and the spindle position S.
The calibrated plane must map (u, v) to T - S. T itself comes from the centring step: the
tip of a centring pin or V-bit is driven onto the marker centre, then T equals S there.
This replaces hand-measured target coordinates and keeps the independent checks of
geometry.fit_plane.
"""
import numpy as np

from .geometry import coordinates, fit_plane
from .i18n import tr

MIN_FIT = 9
MIN_CHECK = 3
MIN_CENTERS = 3


def centre(centers, limit):
    points = coordinates(centers, 3)[:, :2]
    if len(points) < MIN_CENTERS:
        raise ValueError(tr("Mindestens {} Zentrierungen aus verschiedenen Richtungen erforderlich").format(
                            MIN_CENTERS))
    mean = points.mean(axis=0)
    spread = float(np.max(np.linalg.norm(points[:, None] - points[None, :], axis=2)))
    if spread > limit:
        raise ValueError(tr("Zentrierungen streuen {:.3f} mm (Grenze {:.3f} mm). Spitze sorgfältiger auf die "
                            "Kreuzmitte setzen und wiederholen.").format(spread, limit))
    return mean, spread


def guided_plane(fit, check, centers, tolerance=0.1, repeat_limit=0.1, centre_limit=0.2, z_limit=0.05):
    """fit/check rows: (u, v, machine_x, machine_y, machine_z); centers: (x, y, z)."""
    fit = coordinates(fit, 5)
    check = coordinates(check, 5)
    if len(fit) < MIN_FIT or len(check) < MIN_CHECK:
        raise ValueError(tr("Mindestens {} Messpunkte und {} Kontrollpunkte erforderlich").format(MIN_FIT, MIN_CHECK))
    heights = np.concatenate((fit[:, 4], check[:, 4]))
    if np.ptp(heights) > z_limit:
        raise ValueError(tr("Alle Kamerapunkte müssen auf derselben Maschinen-Z-Höhe erfasst werden (Abweichung "
                            "{:.3f} mm)").format(np.ptp(heights)))
    target, spread = centre(centers, centre_limit)

    def rows(points):
        return [(u, v, *target, x, y) for u, v, x, y, _ in points]

    plane = fit_plane(float(np.mean(heights)), rows(fit), rows(check), rows(check), tolerance, repeat_limit)
    plane["method"] = "geführt"
    plane["marker_xy"] = target.tolist()
    plane["centre_spread_mm"] = spread
    return plane


def coverage(points, size, cells=3):
    """Which of the cells x cells image regions already contain a captured point."""
    width, height = size
    covered = set()
    for u, v, *_ in points:
        covered.add((min(cells-1, int(u / width * cells)), min(cells-1, int(v / height * cells))))
    return covered
