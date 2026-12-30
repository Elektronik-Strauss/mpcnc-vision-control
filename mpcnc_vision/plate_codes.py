"""Optional QR code of a plate: its number and where it sits, taught by hand like the crosses.

Kept in a file of its own, next to the plates: older versions ignore it, plates without a code need nothing."""
from dataclasses import dataclass
import logging
from pathlib import Path

import numpy as np

from .plate_teach import carry_origin
from .store import coordinates, read, save

LOG = logging.getLogger(__name__)
FILE = "qr-codes.json"


@dataclass(frozen=True)
class PlateCode:
    number: int
    point: tuple        # in the coordinates of the plate's crosses
    references: tuple   # crosses A, B, C it was measured with: taught again means the place is out of date


def _crosses(carrier):
    return tuple(tuple(float(v) for v in p) for p in carrier.references[:3])


class PlateCodes:
    def __init__(self, folder):
        self.path = Path(folder) / FILE
        self.codes = {}
        try:
            for key, row in read(self.path, {}).items():
                point, refs = coordinates([row["point"]], 2), coordinates(row["references"], 2)
                self.codes[key] = PlateCode(int(row["number"]), tuple(point[0].tolist()), tuple(map(tuple, refs.tolist())))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            LOG.warning("QR-Codes der Platten nicht lesbar: %s", error)

    def of(self, carrier):
        """Code of the plate, None = the plate works without."""
        code = self.codes.get(carrier.id)
        return code if code and np.allclose(code.references, _crosses(carrier), atol=1e-6) else None

    def owner(self, number):
        return next((key for key, code in self.codes.items() if code.number == number), None)

    def put(self, carrier, number, point):
        self.codes[carrier.id] = PlateCode(int(number), tuple(float(v) for v in point), _crosses(carrier))
        self._save()

    def remove(self, key):
        if self.codes.pop(key, None) is not None:
            self._save()

    def carrier_changed(self, before, after):
        """Plate renamed or its crosses taught again: the code still sticks at the same place."""
        code = self.of(before)
        if code is None or (before.id == after.id and _crosses(before) == _crosses(after)):
            return
        point = code.point
        if _crosses(before) != _crosses(after):
            point, _ = carry_origin(before.references, point, after.references)
        self.codes.pop(before.id)
        if point is not None:
            self.codes[after.id] = PlateCode(code.number, tuple(float(v) for v in point), _crosses(after))
        self._save()

    def _save(self):
        save(self.path, {key: {"number": c.number, "point": c.point, "references": c.references}
                         for key, c in self.codes.items()})
