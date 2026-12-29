"""ArUco identification and optional independent concentric precision target."""
from collections import Counter
from dataclasses import dataclass
from math import ceil

import cv2 as cv
import numpy as np

from .i18n import tr

DICTIONARY = cv.aruco.getPredefinedDictionary(cv.aruco.DICT_5X5_1000)
SIZE = 140
# Fine crosshair below the code, in code pixels (code square = 0..SIZE). The camera finds the code,
# then measures the cross lines; a centring tip can be set onto the same crossing by eye.
CROSS_CENTER = (70, 193)
CROSS_ARM = 30
CROSS_LINE_MM = 0.3


def marker_tile(marker_id, precision=True, cross=True, line_px=2):
    """Marker image. With cross=False the cross is left out, for drawing it as a fine vector line."""
    if not 0 <= marker_id < 1000:
        raise ValueError(tr("ArUco-ID muss zwischen 0 und 999 liegen"))
    code = cv.aruco.generateImageMarker(DICTIONARY, marker_id, SIZE)
    if not precision:
        return cv.copyMakeBorder(code, 20, 20, 20, 20, cv.BORDER_CONSTANT, value=255)
    tile = np.full((251, SIZE + 40), 255, np.uint8)
    tile[20:160, 20:160] = code
    if cross:
        x, y = CROSS_CENTER[0] + 20, CROSS_CENTER[1] + 20
        half = line_px / 2
        tile[int(round(y - half)):int(round(y + half)), x - CROSS_ARM:x + CROSS_ARM + 1] = 0
        tile[y - CROSS_ARM:y + CROSS_ARM + 1, int(round(x - half)):int(round(x + half))] = 0
    return tile


@dataclass(frozen=True)
class Hit:
    center: tuple
    quality: float


class Detector:
    def __init__(self, min_edge=45, min_contrast=70, min_quality=0.76):
        params = cv.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv.aruco.CORNER_REFINE_SUBPIX
        self.detector = cv.aruco.ArucoDetector(DICTIONARY, params)
        self.min_edge = min_edge
        self.min_contrast = min_contrast
        self.min_quality = min_quality
        self.square = np.float32([[0, 0], [SIZE-1, 0], [SIZE-1, SIZE-1], [0, SIZE-1]])

    def detect(self, image, precision=False):
        gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY) if image.ndim == 3 else image
        corners, ids, _ = self.detector.detectMarkers(gray)
        hits = {}
        counts = Counter([] if ids is None else ids.ravel())
        for points, marker_id in zip(corners, [] if ids is None else ids.ravel()):
            if counts[marker_id] != 1:
                continue
            quad = points.reshape(4, 2).astype(np.float32)
            edges = np.linalg.norm(quad - np.roll(quad, 1, axis=0), axis=1)
            if edges.min() < self.min_edge or np.min(quad) < 3 or (
                quad[:, 0].max() >= gray.shape[1]-3 or quad[:, 1].max() >= gray.shape[0]-3
            ):
                continue
            warp = cv.getPerspectiveTransform(quad, self.square)
            width, height = (SIZE, 231) if precision else (SIZE, SIZE)
            if precision:
                roi = cv.perspectiveTransform(np.float32([[[0, SIZE], [SIZE-1, 230],
                                                          [0, 230], [SIZE-1, SIZE]]]),
                                              np.linalg.inv(warp))[0]
                if (roi.min() < 3 or roi[:, 0].max() >= gray.shape[1]-3
                        or roi[:, 1].max() >= gray.shape[0]-3):
                    continue
            rectified = cv.warpPerspective(gray, warp, (width, height))
            code = rectified[:SIZE]
            reference = cv.aruco.generateImageMarker(DICTIONARY, int(marker_id), SIZE)
            white = float(np.median(code[reference > 0]))
            black = float(np.median(code[reference == 0]))
            if white - black < self.min_contrast:
                continue
            mismatch = np.mean(((code > (white + black)/2) != (reference > 0)).reshape(7, 20, 7, 20)[:, 4:16, :, 4:16], axis=(1, 3))
            if mismatch.max() > 0.16:
                continue
            quality = float(1 - mismatch.max())
            center = ((SIZE-1)/2, (SIZE-1)/2)
            if precision:
                found = self._cross(gray, warp, white, black)
                if found is None:
                    continue
                center, cross_quality = found
                quality = min(quality, cross_quality)
            if quality < self.min_quality:
                continue
            xy = cv.perspectiveTransform(np.float32([[center]]), np.linalg.inv(warp))[0, 0]
            hits[int(marker_id)] = Hit(tuple(float(v) for v in xy), quality)
        return hits

    @staticmethod
    def _cross(gray, warp, white, black, factor=4):
        """Subpixel crossing of the two thin lines, in code coordinates, plus a quality value."""
        half = 40
        cx, cy = CROSS_CENTER
        scale = np.array([[factor, 0, -factor*(cx - half)], [0, factor, -factor*(cy - half)], [0, 0, 1]])
        size = 2*half*factor
        roi = cv.warpPerspective(gray, scale @ warp, (size, size), flags=cv.INTER_LINEAR).astype(np.float32)
        limit = white - 0.25*(white - black)
        darkness = np.clip(limit - roi, 0, None)
        c = half*factor
        inner, outer = 6*factor, (CROSS_ARM - 3)*factor
        offsets = np.abs(np.arange(size) - c)
        arm = (offsets >= inner) & (offsets <= outer)

        def locate(profile):
            peak = int(np.argmax(profile))
            if profile[peak] <= 0 or abs(peak - c) > 5*factor:
                return None
            window = slice(max(0, peak - 3*factor), peak + 3*factor + 1)
            weights = profile[window]
            return float(np.sum(weights * np.arange(size)[window]) / np.sum(weights))

        x = locate(darkness[arm].sum(axis=0))
        y = locate(darkness[:, arm].sum(axis=1))
        if x is None or y is None:
            return None
        xi, yi = int(round(x)), int(round(y))
        band, side = 2*factor, 6*factor
        contrast = 0.25*(white - black)

        def continuous(rows):
            """Each arm sample must be darker than its own neighbourhood on both sides."""
            line = rows[:, xi-band:xi+band+1].min(axis=1)
            left = np.median(rows[:, xi-side-band:xi-side+band+1], axis=1)
            right = np.median(rows[:, xi+side-band:xi+side+band+1], axis=1)
            return ((np.minimum(left, right) - line) > contrast).mean()

        vertical = continuous(roi[arm])
        xi, yi = yi, xi
        horizontal = continuous(roi[:, arm].T)
        quality = float(min(vertical, horizontal))
        if quality < 0.9:
            return None
        return (cx - half + x/factor, cy - half + y/factor), quality


def aggregate(hits, *, total_frames, min_ratio=0.8, max_jitter=0.55):
    minimum = max(3, ceil(total_frames * min_ratio))
    if len(hits) < minimum:
        raise ValueError(tr("Marker fehlt in zu vielen Einzelbildern oder ist beschädigt"))
    points = np.asarray([hit.center for hit in hits])
    distances = np.linalg.norm(points - np.median(points, axis=0), axis=1)
    inliers = distances <= max_jitter
    if sum(inliers) < minimum:
        raise ValueError(tr("Markerposition schwankt zu stark"))
    points = points[inliers]
    mean = points.mean(axis=0)
    if np.max(np.linalg.norm(points - mean, axis=1)) > max_jitter:
        raise ValueError(tr("Streuung der Markerposition zu hoch"))
    return Hit(tuple(mean), min(hit.quality for hit, keep in zip(hits, inliers) if keep))



def find_cross(image, *, min_area_ratio=0.0001, search=1.0, near=None, report=None):
    """Centre of a dark cross on a light background, nearest to ``near`` (default: image centre).

    Works with thin, faint and hand-drawn crosses: dark thin lines are first separated from large dark
    areas (black table mat, shadows) by a black-hat filter, which also boosts weak contrast. A blob counts
    as a cross if it consists of two straight lines through one point, at any rotation and at an angle
    of 45° to 135° to each other, with four arms. Wood grain, OSB flakes, screws, rings and letters are
    ignored. The centre is the intersection of the two lines fitted with sub-pixel weights.
    ``report`` (dict) receives diagnostics for error messages. Returns Hit or None.
    """
    info = {"reason": tr("kein dunkles Objekt im Suchbereich"), "contrast": 0.0, "score": 0.0, "candidates": 0}

    def give_up(reason):
        info["reason"] = reason
        if report is not None:
            report.update(info)
        return None

    if report is not None:
        report.clear()
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY) if image.ndim == 3 else image
    gray = cv.GaussianBlur(gray, (3, 3), 0)
    h, w = gray.shape
    centre = np.array([(w - 1) / 2, (h - 1) / 2]) if near is None else np.asarray(near, float)
    reach = search * min(w, h) / 2
    margin = 0.25 * min(w, h)
    x0, y0 = max(0, int(centre[0] - reach - margin)), max(0, int(centre[1] - reach - margin))
    x1, y1 = min(w, int(centre[0] + reach + margin) + 1), min(h, int(centre[1] + reach + margin) + 1)
    if x1 - x0 < 16 or y1 - y0 < 16:
        return give_up(tr("Suchbereich liegt außerhalb des Bildes"))
    region = gray[y0:y1, x0:x1]
    size = max(15, int(0.03 * min(w, h)) | 1)
    kernel = cv.getStructuringElement(cv.MORPH_ELLIPSE, (size, size))
    lines = cv.morphologyEx(region, cv.MORPH_BLACKHAT, kernel)  # thin dark lines, independent of the background
    otsu, _ = cv.threshold(lines, 0, 255, cv.THRESH_BINARY | cv.THRESH_OTSU)
    top = float(np.percentile(lines, 99.9))
    best = None
    # Several thresholds: faint pen lines need a low one, a cross next to texture or a paper edge a higher one.
    for level in sorted({max(12.0, otsu * f) for f in (1.0, 1.6, 2.4, 3.5)}):
        if level >= 0.8 * top and best is not None:
            break
        found = _cross_candidates(lines, level, min_area_ratio * w * h, centre - (x0, y0), reach, info)
        if found is not None and (best is None or found[0] < best[0] - 2 or
                                  (abs(found[0] - best[0]) <= 2 and found[3] > best[3])):
            best = found
    if best is None:
        found = _search_arms(region, lines, centre - (x0, y0), reach, min(w, h))
        if found is not None:
            crossing, contrast = found
            info.update(reason="", contrast=contrast)
            if report is not None:
                report.update(info)
            return Hit((float(crossing[0] + x0), float(crossing[1] + y0)), min(1.0, max(contrast, 1.0) / 255 * 2))
    if best is None:
        return give_up(tr("kein Kreuz im Suchbereich") if info["candidates"] == 0 else
                       tr("dunkle Flecken gefunden, aber keiner hat die Form eines Kreuzes"))
    _, crossing, (x, y, bw, bh, mask, level), _, angles = best
    # Dirt that touches the lines shifts the blob fit: measure both lines again along their arms.
    exact = _measure_arms(region, crossing, angles, min(w, h))
    if exact is not None:
        crossing = exact[0]
    patch = region[y:y + bh, x:x + bw]
    around = (slice(max(0, y - 10), y + bh + 10), slice(max(0, x - 10), x + bw + 10))
    paper = float(np.median(region[around][lines[around] < level]))
    contrast = float(paper - np.percentile(patch[mask], 10))
    info.update(reason="", contrast=contrast)
    if report is not None:
        report.update(info)
    return Hit((float(crossing[0] + x0), float(crossing[1] + y0)), min(1.0, max(contrast, 1.0) / 255 * 2))


def _cross_candidates(lines, level, min_area, centre, reach, info):
    """Best cross at one threshold: (distance to centre, crossing, blob, score, line angles) or None."""
    _, dark = cv.threshold(lines, level, 255, cv.THRESH_BINARY)
    dark = cv.morphologyEx(dark, cv.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv.connectedComponentsWithStats(dark, 8)
    rh, rw = dark.shape
    best = None
    for index in range(1, count):
        x, y, bw, bh, area = stats[index]
        if area < min_area or max(bw, bh) < 20 or not 0.3 <= bw / max(bh, 1) <= 3.3:
            continue
        if area / float(bw * bh) > 0.5 or x <= 0 or y <= 0 or x + bw >= rw or y + bh >= rh:
            continue  # filled blob, or cut by the image or search edge
        ys, xs = np.nonzero(labels[y:y + bh, x:x + bw] == index)
        points = np.column_stack((xs + x, ys + y)).astype(float)
        weights = lines[ys + y, xs + x].astype(float)
        info["candidates"] += 1
        shape = _two_lines(points, weights)
        if shape is None:
            continue
        score, balance, crossing, angles = shape
        info["score"] = max(info["score"], score * balance)
        if score < 0.6 or balance < 0.2:
            continue  # not two straight lines crossing
        distance = float(np.linalg.norm(crossing - centre))
        if distance > reach + max(bw, bh) / 2:
            continue
        if best is None or distance < best[0]:
            mask = labels[y:y + bh, x:x + bw] == index
            best = (distance, crossing, (x, y, bw, bh, mask, level), score, angles)
    return best


def _line_fit(points, weights):
    """Weighted straight line: (point on line, unit direction)."""
    c = np.average(points, axis=0, weights=weights)
    d = points - c
    cov = (d * weights[:, None]).T @ d
    values, vectors = np.linalg.eigh(cov)
    return c, vectors[:, 1], float(values[0] / max(values[1], 1e-9))


def _two_lines(points, weights):
    """(score, balance, crossing, line angles in degrees) for a blob made of two crossing lines, or None."""
    total = float(weights.sum())
    if total <= 0 or len(points) < 30:
        return None
    c = np.average(points, axis=0, weights=weights)
    d = points - c
    r = np.hypot(d[:, 0], d[:, 1])
    outer = np.percentile(r, 97)
    ring = (r >= 0.25 * outer) & (r <= outer)
    if ring.sum() < 20 or outer < 8:
        return None
    angles = np.degrees(np.arctan2(d[ring, 1], d[ring, 0])) % 180  # orientation of each line pixel
    hist = np.bincount(np.int32(angles) % 180, weights=weights[ring], minlength=180)
    wrapped = np.concatenate((hist[-9:], hist, hist[:9]))
    window = np.convolve(wrapped, np.ones(19), mode="valid")[:180]  # ±9°
    first = int(np.argmax(window))
    distance = np.minimum(np.abs(np.arange(180) - first), 180 - np.abs(np.arange(180) - first))
    second = int(np.argmax(np.where(distance >= 45, window, -1)))
    ring_total = float(hist.sum())
    score = float((window[first] + window[second]) / max(ring_total, 1e-9))
    full = np.degrees(np.arctan2(d[ring, 1], d[ring, 0])) % 360
    arms = []
    groups = []
    for orientation in (first, second):
        for side in (orientation, orientation + 180):
            gap = np.abs((full - side + 180) % 360 - 180)
            arms.append(float(weights[ring][gap <= 12].sum()))
        gap = np.abs((angles - orientation + 90) % 180 - 90)
        groups.append(gap <= 12)
    balance = min(arms) / max(max(arms), 1e-9)
    fits = []
    for group in groups:
        if group.sum() < 10:
            return None
        fits.append(_line_fit(points[ring][group], weights[ring][group]))
    (p, u, thin_a), (q, v, thin_b) = fits
    if max(thin_a, thin_b) > 0.05:  # arms must be thin lines, not wedges (chessboard corners, shadows)
        return None
    matrix = np.column_stack((u, -v))
    if abs(np.linalg.det(matrix)) < 0.5:  # lines closer than 30° to parallel
        return None
    t = np.linalg.solve(matrix, q - p)
    crossing = p + t[0] * u
    if np.linalg.norm(crossing - c) > 0.5 * outer:
        return None
    return score, balance, crossing, tuple(float(np.degrees(np.arctan2(d[1], d[0]))) for d in (u, v))


ARM_STEP = 5                       # degrees between the searched directions
ARM_LENGTHS = (0.045, 0.075, 0.105)  # searched arm lengths, fraction of the shorter image side
ARM_CONTRAST = 14.0                # grey levels an arm must be darker than the paper on both sides


def _search_arms(region, lines, centre, reach, side):
    """Second search for crosses that touch dirt, chips or scratches, so that they are no separate blob.

    Looks for a point with four thin dark arms, in every rotation. Each candidate is then checked at full
    resolution by ``_measure_arms``. Returns (crossing, contrast) or None.
    """
    factor = max(1.0, side / 240.0)
    small = lines if factor == 1.0 else cv.resize(lines, None, fx=1 / factor, fy=1 / factor,
                                                  interpolation=cv.INTER_AREA)
    small = cv.blur(small.astype(np.float32), (3, 3))
    scale = np.array([lines.shape[1] / small.shape[1], lines.shape[0] / small.shape[0]])
    height, width = small.shape
    directions = 360 // ARM_STEP
    quarter = directions // 4
    border = int(np.ceil(max(ARM_LENGTHS) * side / factor)) + 1
    padded = cv.copyMakeBorder(small, border, border, border, border, cv.BORDER_CONSTANT, value=0)
    turns = np.radians(np.arange(directions) * ARM_STEP)
    total = np.zeros((directions, height, width), np.float32)  # darkness summed along each arm
    candidates = []
    radius, count = 0.012 * side / factor, 0
    for length in ARM_LENGTHS:
        while radius <= length * side / factor:
            for index, angle in enumerate(turns):
                u, v = border + int(round(radius * np.cos(angle))), border + int(round(radius * np.sin(angle)))
                cv.add(total[index], padded[v:v + height, u:u + width], total[index])
            radius += 2.0
            count += 1
        halves = directions // 2
        pairs = np.stack([cv.min(total[k], total[k + halves]) for k in range(halves)])  # both halves of a line
        for skew in range(-3, 4):  # the second line stands at 75° to 105°
            score = np.stack([cv.min(pairs[k], pairs[(k + quarter + skew) % halves]) for k in range(quarter + 3)])
            peak = score.max(axis=0)
            for _ in range(4):
                _, value, _, (u, v) = cv.minMaxLoc(peak)
                if value < 0.4 * ARM_CONTRAST * count:
                    break
                first = int(score[:, v, u].argmax())
                point = (np.array([u, v]) + 0.5) * scale - 0.5
                candidates.append((value / count, point, first * ARM_STEP, (first + quarter + skew) * ARM_STEP))
                cv.circle(peak, (u, v), 5, 0, -1)
    candidates.sort(key=lambda c: -c[0])
    found, tried = [], []
    for value, point, first, second in candidates:
        if np.linalg.norm(point - centre) > reach * 1.1 + 10:
            continue
        if sum(np.linalg.norm(point - other) < 8 for other in tried) >= 3:
            continue
        tried.append(point)
        if len(tried) > 24:
            break
        measured = _measure_arms(region, point, (first, second), side)
        if measured is not None and np.linalg.norm(measured[0] - centre) <= reach:
            found.append(measured)
    if not found:
        return None
    return min(found, key=lambda f: np.linalg.norm(f[0] - centre))


def _arm_samples(image, point, angle, distances, half):
    """Per distance along one arm: offset of the dark line across the arm (nan if there is none), depth."""
    along = np.array([np.cos(angle), np.sin(angle)])
    across = np.array([-along[1], along[0]])
    offsets = np.arange(-half, half + 1, dtype=np.float32)
    grid = point + distances[:, None, None] * along + offsets[None, :, None] * across
    grid = grid.astype(np.float32)
    profile = cv.remap(image, grid[..., 0], grid[..., 1], cv.INTER_LINEAR, borderMode=cv.BORDER_CONSTANT,
                       borderValue=0)
    smooth = cv.blur(profile, (1, 5), borderType=cv.BORDER_REPLICATE)  # average along the arm
    n = len(offsets)
    third = max(2, n // 4)
    paper = np.minimum(np.median(smooth[:, :third], axis=1), np.median(smooth[:, -third:], axis=1))
    middle = smooth[:, third:n - third]
    depth = paper - middle.min(axis=1)
    weights = np.clip(paper[:, None] - 0.5 * depth[:, None] - middle, 0, None)
    total = weights.sum(axis=1)
    good = (depth > ARM_CONTRAST) & (total > 0)
    position = np.full(len(distances), np.nan)
    position[good] = (weights[good] * offsets[third:n - third]).sum(axis=1) / total[good]
    return position, depth


def _measure_arms(region, point, angles, side):
    """Fit both lines of a cross at full resolution. None unless all four arms are straight, unbroken,
    about equally long and end inside the image."""
    image = region.astype(np.float32)
    half = max(8, int(round(0.016 * side)))
    point = np.asarray(point, float)
    angles = [np.radians(a) for a in angles]
    near = np.arange(0.012 * side, 0.045 * side, 1.0)
    fits = None
    for turn in range(4):
        if turn == 2:  # position and angles are good now: use the whole visible arm length
            lengths = [_arm_length(image, point, a + t, side, half) for a in angles for t in (0, np.pi)]
            if min(lengths) < 0.035 * side or max(lengths) > 1.7 * min(lengths) or max(lengths) > 0.3 * side:
                return None
            near = np.arange(0.012 * side, 0.92 * min(lengths), 1.0)
        fits = []
        for angle in angles:
            along = np.array([np.cos(angle), np.sin(angle)])
            across = np.array([-along[1], along[0]])
            t, d, depths = [], [], []
            for sign in (1, -1):
                position, depth = _arm_samples(image, point, angle if sign > 0 else angle + np.pi, near, half)
                ok = np.isfinite(position)
                if ok.mean() < (0.6 if turn < 2 else 0.8):
                    return None
                t.append(sign * near[ok])
                d.append(sign * position[ok])
                depths.append(depth[ok])
            t, d = np.concatenate(t), np.concatenate(d)
            keep = np.ones(len(t), bool)
            for _ in range(4):  # straight line, ignoring dirt next to the arm
                slope, shift = np.polyfit(t[keep], d[keep], 1)
                rest = np.abs(d - slope * t - shift)
                keep = rest <= max(0.0012 * side, 2.5 * np.median(rest))
            straight = min((rest[t > 0] < 0.0025 * side).mean(), (rest[t < 0] < 0.0025 * side).mean())
            if turn >= 2 and straight < 0.75:
                return None
            fits.append((point + shift * across, along + slope * across, float(np.median(np.concatenate(depths)))))
        (p, u, _), (q, v, _) = fits
        u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
        if abs(u @ v) > np.cos(np.radians(65)):
            return None
        crossing = p + np.linalg.solve(np.column_stack((u, -v)), q - p)[0] * u
        if np.linalg.norm(crossing - point) > (0.02 if turn < 2 else 0.006) * side:
            return None
        point = crossing
        angles = [np.arctan2(u[1], u[0]), np.arctan2(v[1], v[0])]
    return point, min(fits[0][2], fits[1][2])


def _arm_length(image, point, angle, side, half):
    """Distance from the crossing to the end of one arm, small gaps allowed."""
    distances = np.arange(0.012 * side, 0.32 * side, 1.0)
    position, _ = _arm_samples(image, point, angle, distances, half)
    on = np.isfinite(position) & (np.abs(np.nan_to_num(position, nan=99.0)) < 0.004 * side + 0.015 * distances)
    gap, last = 0, 0.0
    for distance, present in zip(distances, on):
        gap = 0 if present else gap + 1
        if present:
            last = distance
        if gap > max(4, 0.01 * side):
            break
    return float(last)
