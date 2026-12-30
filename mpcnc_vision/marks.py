"""The mark on the plate: printed crosses, or any other mark the user has shown to the camera once."""
from dataclasses import dataclass
import json
import logging
from pathlib import Path

import cv2 as cv
import numpy as np

from .camera import read_image, write_image
from .i18n import tr
from .vision import Hit, find_cross

LOG = logging.getLogger("vision")
FILE = "markierung"
ROOM = 1.5              # the stored picture reaches this far beyond the mark, so that it can be turned
COARSE = 12             # radius of the mark in pixels for the first search
FINE = 60               # and for the exact measurement
STEP = 10               # degrees between the searched directions
SCORE = 0.8             # least similarity (1 = identical), brightness and contrast do not matter
current = None          # learned mark, None = crosses


def _gray(image):
    return cv.cvtColor(image, cv.COLOR_BGR2GRAY) if image.ndim == 3 else image


def _disc(half):
    y, x = np.mgrid[-half:half + 1, -half:half + 1]
    return ((x * x + y * y) <= half * half).astype(np.uint8)


def _similarity(a, b, mask):
    a, b = a[mask > 0].astype(float), b[mask > 0].astype(float)
    a, b = a - a.mean(), b - b.mean()
    size = float(np.sqrt((a @ a) * (b @ b)))
    return float(a @ b) / size if size > 1e-6 else 0.0


def _cut(image, centre, half, scale=1.0, angle=0.0):
    """Square around ``centre``, turned and scaled: pixel (half, half) of the result is ``centre``."""
    c, s = np.cos(np.radians(angle)) / scale, np.sin(np.radians(angle)) / scale
    matrix = np.array([[c, -s, 0], [s, c, 0]], float)
    matrix[:, 2] = np.asarray(centre, float) - matrix[:, :2] @ (half, half)
    if scale < 0.7:         # shrinking: blur first, otherwise fine lines flicker
        image = cv.GaussianBlur(image, (0, 0), 0.4 / scale)
    return cv.warpAffine(image, matrix, (2 * half + 1,) * 2, flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP,
                         borderMode=cv.BORDER_REPLICATE)


def _align(template, image, start, mask):
    """Exact affine map from the template into the image, None if they do not fit."""
    criteria = (cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 60, 1e-5)
    try:
        _, warp = cv.findTransformECC(template, image, np.float32(start), cv.MOTION_AFFINE, criteria, mask, 5)
    except cv.error:
        return None
    return warp


@dataclass
class Mark:
    picture: np.ndarray     # grey, the mark is in the middle
    radius: float           # of the mark, in pixels
    width: int              # width of the camera picture it was learned from

    def __post_init__(self):
        self.middle = (self.picture.shape[0] - 1) / 2
        self.turned = {}

    def template(self, scale, half, angle=0):
        key = (round(scale, 5), half, angle)
        picture = self.turned.get(key)      # used by the live view and by measurements at the same time
        if picture is None:
            if len(self.turned) > 200:
                self.turned = {}
            picture = self.turned[key] = _cut(self.picture, (self.middle, self.middle), half, scale, angle)
        return picture

    def find(self, image, *, search=1.0, near=None, report=None, **_):
        """Same call and answer as ``vision.find_cross``."""
        info = {"reason": tr("angelernte Markierung nicht gefunden"), "contrast": 0.0, "score": 0.0, "candidates": 0}
        gray = _gray(image)
        h, w = gray.shape
        centre = np.array([(w - 1) / 2, (h - 1) / 2]) if near is None else np.asarray(near, float)
        reach = search * min(w, h) / 2
        radius = self.radius * w / self.width       # the live view searches in a smaller copy of the picture
        best = None
        for point, angle in self._candidates(gray, centre, reach, radius):
            info["candidates"] += 1
            found = self._measure(gray, point, angle, radius)
            if found is None:
                continue
            place, score = found
            info["score"] = max(info["score"], score)
            distance = float(np.linalg.norm(place - centre))
            if score >= SCORE and distance <= reach + 2 and (best is None or distance < best[0]):
                best = (distance, place, score)
        if best is not None:
            info["reason"] = ""
        if report is not None:
            report.clear()
            report.update(info)
        return None if best is None else Hit((float(best[1][0]), float(best[1][1])), best[2])

    def _candidates(self, gray, centre, reach, radius):
        factor = min(1.0, COARSE / radius)
        margin = reach + 1.2 * radius
        x0, y0 = (int(max(0, v - margin)) for v in centre)
        region = gray[y0:int(centre[1] + margin) + 1, x0:int(centre[0] + margin) + 1]
        if min(region.shape) < 2 * radius:
            return []
        small = cv.resize(region, None, fx=factor, fy=factor, interpolation=cv.INTER_AREA)
        half = max(4, int(round(radius * factor * 0.75)))      # square inside the round mark
        if min(small.shape) <= 2 * half + 1:
            return []
        ratio = np.array([region.shape[1] / small.shape[1], region.shape[0] / small.shape[0]])
        scale = factor * radius / self.radius
        scores = np.stack([cv.matchTemplate(small, self.template(scale, half, angle), cv.TM_CCOEFF_NORMED)
                           for angle in range(0, 360, STEP)])
        scores[~np.isfinite(scores)] = 0
        peak, turn = scores.max(axis=0), scores.argmax(axis=0)
        found = []
        for _ in range(8):
            _, value, _, (u, v) = cv.minMaxLoc(peak)
            if value < 0.5:
                break
            point = (np.array([u, v]) + half + 0.5) * ratio - 0.5 + (x0, y0)
            if np.linalg.norm(point - centre) <= reach + radius:
                found.append((point, int(turn[v, u]) * STEP))
            cv.circle(peak, (u, v), max(2, half // 2), 0, -1)
        return found

    def _measure(self, gray, point, angle, radius):
        factor = min(1.0, FINE / radius)
        half = int(round(radius * factor))
        template, mask = self.template(factor * radius / self.radius, half), _disc(half)
        room = int(half * ROOM)
        image = _cut(gray, point, room, factor)
        # The template turned by ``angle`` was the best: pixel offsets d of the template lie at R(-angle) d.
        c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        turn = np.array([[c, s], [-s, c]])
        start = np.column_stack((turn, np.array([room, room]) - turn @ (half, half)))
        around = cv.copyMakeBorder(mask, *(room - half,) * 4, cv.BORDER_CONSTANT, value=0)     # in the camera picture
        warp = _align(template, image, start, around)
        if warp is None:
            return None
        sizes = np.linalg.svd(warp[:, :2], compute_uv=False)
        if sizes.min() < 0.8 or sizes.max() > 1.25:
            return None                                 # another size or shape: not this mark
        seen = cv.warpAffine(image, warp, template.shape[::-1], flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP)
        place = warp @ (half, half, 1)
        if np.linalg.norm(place - room) > 0.5 * half:
            return None
        return np.asarray(point) + (place - room) / factor, _similarity(template, seen, mask)


def learn(image, click, radius):
    """Mark from one camera picture. The click only has to be close: a symmetric mark is centred exactly.
    Returns (mark, whether the centre was found by symmetry)."""
    gray = _gray(image)
    h, w = gray.shape
    click = np.asarray(click, float)
    room = int(np.ceil(radius * ROOM))
    if np.any(click < room) or click[0] + room >= w or click[1] + room >= h:
        raise ValueError(tr("Die Markierung liegt zu nah am Bildrand. Kamera näher darüber fahren."))
    if radius < 12:
        raise ValueError(tr("Die Markierung ist im Bild zu klein. Näher heranfahren oder eine größere nehmen."))
    symmetric = False
    for _ in range(3):
        moved = _symmetry_centre(gray, click, radius)
        if moved is None or np.linalg.norm(moved - click) > 0.4 * radius:
            break
        symmetric, done, click = True, np.linalg.norm(moved - click) < 0.02, moved
        if done:
            break
    half = int(round(radius))
    patch, mask = _cut(gray, click, half), _disc(half)
    if patch[mask > 0].std() < 8:
        raise ValueError(tr("Hier ist zu wenig zu erkennen. Die Markierung braucht deutliche helle und dunkle Stellen."))
    for turn in range(0, 360, 45):                      # a single line looks the same when moved along itself
        away = click + 0.25 * radius * np.array([np.cos(np.radians(turn)), np.sin(np.radians(turn))])
        if _similarity(patch, _cut(gray, away, half), mask) > 0.9:
            raise ValueError(tr("Die Markierung ist nicht eindeutig. Sie darf nicht nur aus einer Linie oder einem "
                                "gleichmäßigen Muster bestehen."))
    return Mark(_cut(gray, click, room), float(radius), w), symmetric


def _symmetry_centre(gray, click, radius):
    """Centre of a mark that looks the same upside down (cross, circle, target), else None."""
    half = int(round(radius))
    upright, turned, mask = _cut(gray, click, half), _cut(gray, click, half, 1.0, 180), _disc(half)
    shifts = cv.phaseCorrelate(np.float32(upright), np.float32(turned), cv.createHanningWindow((2*half + 1,) * 2, cv.CV_32F))[0]
    best = None
    for start in ((0.0, 0.0), shifts):
        try:
            _, warp = cv.findTransformECC(upright, turned, np.float32([[1, 0, start[0]], [0, 1, start[1]]]),
                                          cv.MOTION_TRANSLATION,
                                          (cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 80, 1e-6), mask, 5)
        except cv.error:
            continue
        centre = click - warp[:, 2] / 2
        score = _similarity(_cut(gray, centre, half), _cut(gray, centre, half, 1.0, 180), mask)
        if score > 0.85 and (best is None or score > best[0]):
            best = (score, centre)
    return None if best is None else best[1]


def find_mark(image, **options):
    return find_cross(image, **options) if current is None else current.find(image, **options)


def use(mark):
    global current
    current = mark


def save(folder, mark):
    """None = crosses again."""
    picture, values = Path(folder) / f"{FILE}.png", Path(folder) / f"{FILE}.json"
    if mark is None:
        values.unlink(missing_ok=True)
        picture.unlink(missing_ok=True)
    else:
        write_image(str(picture), mark.picture)
        values.write_text(json.dumps({"radius": mark.radius, "width": mark.width}), encoding="utf-8")
    use(mark)


def load(folder):
    """``folder`` None = crosses (simulator)."""
    use(None)
    if folder is None:
        return
    values = Path(folder) / f"{FILE}.json"
    if not values.exists():
        return
    try:
        row = json.loads(values.read_text(encoding="utf-8"))
        picture = _gray(read_image(str(Path(folder) / f"{FILE}.png")))
        use(Mark(picture, float(row["radius"]), int(row["width"])))
    except (OSError, ValueError, KeyError, TypeError) as error:
        LOG.warning("Angelernte Markierung nicht lesbar, es gelten Kreuze: %s", error)
