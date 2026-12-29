"""Camera pictures at the right place: the program drawn into the live image, and a photo of the plate.

``matrix`` of the calibration maps a pixel to millimetres from the spindle, for the camera height at which it
was measured. At another height the picture is larger or smaller around the image centre (``scale``)."""
import json

import cv2 as cv
import numpy as np

from .camera import read_image, write_image

DENSITY = 3.0         # pixels per mm of the plate photo
LARGEST = 4000        # pixels per side


def view_matrix(plane, size, scale=1.0):
    """3×3 matrix pixel -> millimetres from the spindle at the present camera height."""
    matrix = np.asarray(plane["matrix"], float)
    centre = matrix @ [(size[0] - 1) / 2, (size[1] - 1) / 2, 1.0]
    centre = centre[:2] / centre[2]
    grow = np.array([[scale, 0, centre[0] * (1 - scale)], [0, scale, centre[1] * (1 - scale)], [0, 0, 1.0]])
    return grow @ matrix


def shifted(matrix, xy):
    return np.array([[1, 0, xy[0]], [0, 1, xy[1]], [0, 0, 1.0]]) @ matrix


def apply(matrix, points):
    points = np.asarray(points, float).reshape(-1, 2)
    result = np.column_stack((points, np.ones(len(points)))) @ np.asarray(matrix, float).T
    return result[:, :2] / result[:, 2:]


def pixels(matrix, points, size):
    """Millimetre points as image pixels. Points far outside the image become NaN."""
    inverse = np.linalg.inv(matrix)
    points = np.asarray(points, float).reshape(-1, 2)
    raw = np.column_stack((points, np.ones(len(points)))) @ inverse.T
    middle = (inverse @ matrix @ [size[0] / 2, size[1] / 2, 1.0])[2]
    good = raw[:, 2] * middle > 1e-9                      # not behind the camera of a tilted view
    result = np.full((len(points), 2), np.nan)
    result[good] = raw[good, :2] / raw[good, 2:]
    reach = 3 * max(size)
    result[(np.abs(result) > reach).any(axis=1)] = np.nan
    return result


def segments(points, rapid):
    """Program points as line pieces that mill: array (n, 2, 2)."""
    points, rapid = np.asarray(points, float), np.asarray(rapid, bool)
    if len(points) < 2:
        return np.empty((0, 2, 2))
    pieces = np.stack((points[:-1], points[1:]), axis=1)
    return pieces[~rapid[1:]]


def visible(pieces, matrix, size):
    """Those pieces in image pixels that touch the image."""
    if not len(pieces):
        return pieces
    flat = pixels(matrix, pieces.reshape(-1, 2), size).reshape(-1, 2, 2)
    flat = flat[np.isfinite(flat).all(axis=(1, 2))]
    low, high = flat.min(axis=1), flat.max(axis=1)
    return flat[(high >= 0).all(axis=1) & (low <= size).all(axis=1)]


class PlatePhoto:
    """Photo of a plate, put together from camera pictures. ``low``/``high``: corners in millimetres."""

    def __init__(self, low, high, density=DENSITY):
        self.low = np.asarray(low, float)
        extent = np.asarray(high, float) - self.low
        self.density = min(density, LARGEST / max(float(extent.max()), 1.0))
        width, height = (int(np.ceil(v * self.density)) + 1 for v in extent)
        self.image = np.full((height, width, 3), 255, np.uint8)
        self.weight = np.zeros((height, width), np.float32)

    def to_pixel(self):
        """3×3 matrix millimetres -> pixel of the photo (top row = largest Y)."""
        d = self.density
        return np.array([[d, 0, -self.low[0] * d], [0, -d, self.image.shape[0] - 1 + self.low[1] * d], [0, 0, 1.0]])

    def add(self, frame, matrix):
        """``matrix``: pixel of ``frame`` -> millimetres of this photo. The middle of a picture wins."""
        h, w = frame.shape[:2]
        size = self.image.shape[1::-1]
        total = self.to_pixel() @ matrix
        x, y = np.meshgrid(np.linspace(-1, 1, w, dtype=np.float32), np.linspace(-1, 1, h, dtype=np.float32))
        near = 1.02 - np.maximum(np.abs(x), np.abs(y))
        weight = cv.warpPerspective(near, total, size)
        picture = cv.warpPerspective(frame, total, size, flags=cv.INTER_AREA)
        better = weight > self.weight
        self.image[better] = picture[better]
        self.weight[better] = weight[better]

    def covered(self):
        return float((self.weight > 0).mean())

    def save(self, folder, name, references):
        folder.mkdir(parents=True, exist_ok=True)
        write_image(folder / f"{name}.png", self.image)
        (folder / f"{name}.json").write_text(json.dumps({"low": self.low.tolist(), "density": self.density,
                                                       "references": np.asarray(references).tolist()}),
                                             encoding="utf-8")


def load_photo(folder, name, references):
    """(image, 3×3 matrix millimetres -> pixel), or None when there is none or the plate was taught again."""
    try:
        data = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
        if data["references"] != np.asarray(references).tolist():
            return None
        image = read_image(folder / f"{name}.png")
    except (OSError, ValueError, KeyError):
        return None
    d, low = data["density"], data["low"]
    return image, np.array([[d, 0, -low[0] * d], [0, -d, image.shape[0] - 1 + low[1] * d], [0, 0, 1.0]])


def field(matrix, size):
    """Width and height in mm of the largest upright rectangle around the image centre that the picture shows."""
    centre = np.array([size[0] / 2, size[1] / 2])
    here, right, down = apply(matrix, [centre, centre + (1, 0), centre + (0, 1)])
    inverse = np.linalg.inv(np.column_stack((right - here, down - here)))
    half = np.array([1 / np.max(np.abs(inverse[:, axis]) / centre) for axis in (0, 1)])
    corner = max(np.max(np.abs(inverse @ (half * (1, sign))) / centre) for sign in (1, -1))
    return tuple(2 * half / max(corner, 1.0))


def scan_positions(low, high, field, overlap=0.25):
    """Centres of the pictures that cover the area, in rows back and forth."""
    low, high, field = (np.asarray(v, float) for v in (low, high, field))
    lines = []
    for axis in (0, 1):
        length, step = high[axis] - low[axis], field[axis] * (1 - overlap)
        count = max(1, int(np.ceil((length - field[axis]) / step)) + 1) if length > field[axis] else 1
        first, last = low[axis] + field[axis] / 2, high[axis] - field[axis] / 2
        lines.append(np.linspace(first, last, count) if count > 1 else np.array([(low[axis] + high[axis]) / 2]))
    return [(float(x), float(y)) for row, y in enumerate(lines[1])
            for x in (lines[0] if row % 2 == 0 else lines[0][::-1])]
