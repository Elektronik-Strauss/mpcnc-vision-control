"""Read and rigidly transform GRBL G-code files (XY rotation about the program origin).

GRBL has no program rotation, so the app writes a rotated copy of the CAM file. Only the
subset that a 2.5D router CAM emits is accepted. Anything that could move the machine outside
the program coordinate system or change its meaning under rotation is refused.
"""
import math
import re
from pathlib import Path

from .i18n import tr

AXES = "XYZ"
WORD = re.compile(r"([A-Z])\s*([+-]?(?:\d+\.?\d*|\.\d+))")
COMMENT = re.compile(r"\([^)]*\)|;.*$")
# G-codes that bypass the work coordinate system, change it, or are not rotation-safe.
REFUSED = {"G10": tr("Koordinatensystem ändern"), "G18": tr("Bogenebene XZ"), "G19": tr("Bogenebene YZ"),
           "G28": tr("Referenzposition"), "G30": tr("Referenzposition"),
           "G43.1": tr("Werkzeuglänge"), "G53": tr("Maschinenkoordinaten"), "G55": tr("Koordinatensystem"),
           "G56": tr("Koordinatensystem"), "G57": tr("Koordinatensystem"), "G58": tr("Koordinatensystem"),
           "G59": tr("Koordinatensystem"), "G92": tr("Koordinatenverschiebung"), "G91.1": tr("inkrementelle Bogenmitten")}
MOTION = {"G0", "G1", "G2", "G3", "G38.2", "G38.3", "G38.4", "G38.5", "G80"}


class ProgramError(ValueError):
    pass


def _code(letter, value):
    number = float(value)
    if letter in "GM":
        return f"{letter}{number:g}"
    return None


CHANGE = re.compile(r"M0*6(?!\d)", re.I)
INCH, LENGTHS = 25.4, "XYZIJKRF"
IGNORED = {"G43", "G49", "G64"}   # tool length and path blending: Z is probed again for every tool


def _plain(raw):
    """Line without comment. Tool changes keep theirs: it often names the tool."""
    return raw.rstrip() if CHANGE.search(COMMENT.sub("", raw)) else COMMENT.sub("", raw).rstrip()


def read_lines(path):
    """Text of a G-code file. Many CAM programs write umlauts in comments in the Windows encoding."""
    data = Path(path).read_bytes()
    try:
        return data.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace").splitlines()


def cleaned(lines):
    """The same program in millimetres and without words that mean nothing here (O numbers, G43, G64)."""
    out, inch = [], False
    for number, raw in enumerate(lines, 1):
        text = COMMENT.sub("", raw).strip().upper()
        if re.fullmatch(r"O\d+", text):
            out.append("")
            continue
        words = parse_line(raw, number)
        codes = [_code(letter, value) for letter, value in words]
        inch = True if "G20" in codes else False if "G21" in codes else inch
        dropped = IGNORED & set(codes)
        if not inch and not dropped:
            out.append(raw)
            continue
        parts = []
        for letter, value in words:
            code = _code(letter, value)
            if code in IGNORED or (letter in "HP" and dropped):
                continue
            if code == "G20":
                parts.append("G21")
            elif inch and letter in LENGTHS:
                parts.append(f"{letter}{float(value) * INCH:.4f}")
            else:
                parts.append(f"{letter}{value}")
        out.append("".join(parts) + "".join(re.findall(r"\([^)]*\)", raw) if CHANGE.search(text) else []))
    return out


def parse_line(raw, number):
    text = COMMENT.sub("", raw).strip().upper()
    if not text or text in ("%",):
        return []
    words = []
    position = 0
    for match in WORD.finditer(text):
        if text[position:match.start()].strip():
            raise ProgramError(tr("Zeile {}: nicht lesbar: {!r}").format(number, raw.strip()))
        words.append((match.group(1), match.group(2)))
        position = match.end()
    if text[position:].strip():
        raise ProgramError(tr("Zeile {}: nicht lesbar: {!r}").format(number, raw.strip()))
    return words


class Program:
    """Parsed G-code with absolute XYZ end points of every motion block."""

    def __init__(self, path, lines=None, numbers=None):
        self.path = Path(path).resolve(strict=True)
        if not self.path.is_file():
            raise ProgramError(tr("CNC-Programmdatei nicht gefunden"))
        self.lines = cleaned(read_lines(self.path)) if lines is None else lines
        self.numbers = numbers or list(range(1, len(self.lines) + 1))     # line numbers in the file
        self.points = []
        self._walk()
        if not self.points:
            raise ProgramError(tr("Programm enthält keine XYZ-Bewegung"))

    def _walk(self, emit=None):
        absolute = True
        motion = None
        position = [0.0, 0.0, 0.0]
        known = [False, False, False]
        for number, raw in enumerate(self.lines, 1):
            words = parse_line(raw, number)
            codes = [_code(letter, value) for letter, value in words if letter in "GM"]
            for code in codes:
                if code in REFUSED:
                    raise ProgramError(tr("Zeile {}: {} ({}) wird nicht unterstützt").format(
                                          number, code, REFUSED[code]))
            if "G90" in codes:
                absolute = True
            if "G91" in codes:
                absolute = False
            for code in codes:
                if code in MOTION:
                    motion = None if code == "G80" else code
            axis_words = {letter: float(value) for letter, value in words if letter in AXES}
            arc = {letter: float(value) for letter, value in words if letter in "IJ"}
            if not axis_words and not arc:
                if emit:
                    emit(raw, None)
                continue
            if motion is None:
                raise ProgramError(tr("Zeile {}: Achswerte ohne Bewegungsart").format(number))
            start = list(position)
            for index, axis in enumerate(AXES):
                if axis in axis_words:
                    position[index] = axis_words[axis] if absolute else position[index] + axis_words[axis]
                    known[index] = True
            if ("X" in axis_words or "Y" in axis_words) and not (known[0] and known[1]):
                if absolute:
                    raise ProgramError(tr("Zeile {}: XY-Startpunkt unbekannt (X und Y vorher setzen)").format(number))
            if all(known) and emit is None:
                self.points.append(tuple(position))
            if emit:
                emit(raw, dict(words=words, absolute=absolute, start=start, end=list(position),
                               axis_words=axis_words, arc=arc, motion=motion, known=list(known)))

    def leveled(self, surface, longest=5.0):
        """The same program with ``surface(x, y)`` added to every Z. Long moves are split, arcs become lines."""
        out, numbers = [], []

        def add(text):
            out.append(text)
            numbers.append(state["number"])

        state = {"number": 0}

        def emit(raw, block):
            state["number"] += 1
            if block is None:
                add(_plain(raw))
                return
            if not block["absolute"]:
                raise ProgramError(tr("Programm verwendet G91 (inkrementell). Höhenausgleich nur mit "
                                      "G90-Programmen."))
            motion, start, end = block["motion"], block["start"], block["end"]
            rest = "".join(f"{l}{v}" for l, v in block["words"]
                           if l not in "XYZIJKR" and not (l == "G" and _code(l, v) in MOTION))
            if motion not in ("G0", "G1", "G2", "G3"):
                raise ProgramError(tr("Antastfahrt im Programm wird nicht unterstützt"))
            if not all(block["known"]):          # before the first full position: nothing to correct yet
                add(rest + motion + "".join(f"{a}{v:.4f}" for a, v in block["axis_words"].items()))
                return
            if motion in ("G2", "G3"):
                points = arc_points(start, end, arc_centre(start, end, block["words"], motion == "G2"), motion == "G2")
                motion = "G1"
            else:
                count = max(1, math.ceil(math.dist(start[:2], end[:2]) / longest))
                if not state.get("placed"):      # where this move starts is only known from here on
                    count = 1
                points = [tuple(a + (b - a) * i / count for a, b in zip(start, end)) for i in range(1, count + 1)]
            state["placed"] = True
            for x, y, z in points:
                add(f"{rest}{motion}X{x:.4f}Y{y:.4f}Z{z + surface(x, y):.4f}")
                rest = ""

        self._walk(emit)
        return Program(self.path, out, [self.numbers[n - 1] for n in numbers])

    def summary(self):
        """First point, extent and bounds."""
        result = {f"{axis}1": self.points[0][index] for index, axis in enumerate(AXES)}
        for index, axis in enumerate(AXES):
            values = [point[index] for point in self.points]
            result[f"MIN {axis}"], result[f"MAX {axis}"] = min(values), max(values)
            result[f"D{axis}"] = max(values) - min(values)
        return result

    def rotated(self, angle_ccw_degrees, target):
        """Write a copy rotated counter-clockwise about the program origin and return it parsed."""
        radians = math.radians(angle_ccw_degrees)
        cos, sin = math.cos(radians), math.sin(radians)
        out = [f"(MPCNC Vision Control: {self.path.name} um {angle_ccw_degrees:.5f} Grad gedreht, "
               "mathematisch positiv um den Programmnullpunkt)"]

        def turn(x, y):
            return x * cos - y * sin, x * sin + y * cos

        def emit(raw, block):
            if block is None:
                out.append(_plain(raw))
                return
            parts = []
            xy_done = ij_done = False
            for letter, value in block["words"]:
                if letter in "XY":
                    if xy_done:
                        continue
                    xy_done = True
                    if block["absolute"]:
                        x, y = turn(block["end"][0], block["end"][1])
                    else:
                        x, y = turn(block["end"][0] - block["start"][0], block["end"][1] - block["start"][1])
                    parts.append(f"X{x:.4f}Y{y:.4f}")
                elif letter in "IJ":
                    if ij_done:
                        continue
                    ij_done = True
                    i, j = turn(block["arc"].get("I", 0.0), block["arc"].get("J", 0.0))
                    parts.append(f"I{i:.4f}J{j:.4f}")
                elif letter in "GM":
                    parts.append(_code(letter, value))
                else:
                    parts.append(f"{letter}{value}")
            out.append("".join(parts))

        self._walk(emit)
        target = Path(target)
        target.write_text("\n".join(out) + "\n", encoding="utf-8")
        return Program(target)


ARC_TOLERANCE = 0.005   # mm, largest gap between a true arc and the short lines replacing it
ARC_SEGMENT = 1.0       # mm, longest line of a replaced arc


def arc_centre(start, end, words, clockwise):
    """Arc centre in XY from I/J (incremental, GRBL default) or R."""
    letters = {letter: float(value) for letter, value in words}
    if "R" in letters:
        radius = letters["R"]
        dx, dy = end[0] - start[0], end[1] - start[1]
        chord = math.hypot(dx, dy)
        if chord < 1e-9 or abs(radius) * 2 < chord - 1e-6:
            raise ProgramError(tr("R-Bogen ohne gültigen Mittelpunkt"))
        height = math.sqrt(max(radius * radius - chord * chord / 4, 0.0))
        # GRBL: positive R = arc up to 180°. Centre to the right of start→end for G2, to the left for G3.
        side = (-1 if clockwise else 1) * (1 if radius > 0 else -1)
        return ((start[0] + end[0]) / 2 - side * height * dy / chord,
                (start[1] + end[1]) / 2 + side * height * dx / chord)
    return start[0] + letters.get("I", 0.0), start[1] + letters.get("J", 0.0)


def arc_points(start, end, centre, clockwise, tolerance=ARC_TOLERANCE, longest=ARC_SEGMENT):
    """Points along a G2/G3 arc (XY, Z linear for helices) after the start point, the last is ``end``."""
    radius = math.hypot(start[0] - centre[0], start[1] - centre[1])
    a0 = math.atan2(start[1] - centre[1], start[0] - centre[0])
    a1 = math.atan2(end[1] - centre[1], end[0] - centre[0])
    sweep = a1 - a0
    if clockwise:
        sweep = sweep - 2 * math.pi if sweep >= -1e-12 else sweep
    else:
        sweep = sweep + 2 * math.pi if sweep <= 1e-12 else sweep
    if math.hypot(end[0] - start[0], end[1] - start[1]) > 1e-6 and abs(abs(sweep) - 2 * math.pi) < 1e-9:
        sweep = 0.0
    step = longest if radius <= tolerance else min(longest, 2 * math.sqrt(max(2 * radius * tolerance, 1e-12)))
    count = max(1, int(math.ceil(abs(sweep) * radius / step)))
    points = []
    for index in range(1, count + 1):
        t = index / count
        angle = a0 + sweep * t
        points.append((centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle),
                       start[2] + (end[2] - start[2]) * t))
    points[-1] = tuple(end)
    return points


def _transformed(self, linear, target):
    """Copy with every XY point mapped by the 2×2 matrix ``linear`` about the program origin.

    Used with cross D: rotation plus the measured stretch and skew of the plate. A stretched arc is
    no longer a circle, so G2/G3 are replaced by short G1 lines (at most ARC_TOLERANCE off the true
    curve). Z, feeds and all other words stay. Incremental programs (G91) are refused."""
    m = [[float(v) for v in row] for row in linear]

    def turn(x, y):
        return m[0][0] * x + m[0][1] * y, m[1][0] * x + m[1][1] * y

    out = [f"(MPCNC Vision Control: {self.path.name} mit Verzerrungsausgleich, Matrix "
           f"{m[0][0]:.6f} {m[0][1]:.6f} / {m[1][0]:.6f} {m[1][1]:.6f} um den Programmnullpunkt, Bögen als Linien)"]

    def emit(raw, block):
        if block is None:
            out.append(_plain(raw))
            return
        if not block["absolute"]:
            raise ProgramError(tr("Programm verwendet G91 (inkrementell). Verzerrungsausgleich nur mit "
                                  "G90-Programmen."))
        words, motion = block["words"], block["motion"]
        others = [(l, v) for l, v in words if l not in "XYZIJRG"]
        gcodes = [_code(l, v) for l, v in words if l == "G" and _code(l, v) not in ("G2", "G3", "G0", "G1")]
        if motion in ("G2", "G3"):
            if not all(block["known"]):
                raise ProgramError(tr("Bogen ohne bekannten Startpunkt"))
            clockwise = motion == "G2"
            start, end = block["start"], block["end"]
            centre = arc_centre(start, end, words, clockwise)
            first = True
            for x, y, z in arc_points(start, end, centre, clockwise):
                tx, ty = turn(x, y)
                head = ("".join(gcodes) + "G1") if first else ""
                tail = "".join(f"{l}{v}" for l, v in others) if first else ""
                out.append(f"{head}X{tx:.4f}Y{ty:.4f}Z{z:.4f}{tail}")
                first = False
            return
        parts, xy_done = [], False
        has_motion = any(l == "G" and _code(l, v) in MOTION for l, v in words)
        if not has_motion and motion is not None:
            parts.append(motion)  # explicit, because replaced arcs leave G1 active
        for letter, value in words:
            if letter in "XY":
                if xy_done:
                    continue
                xy_done = True
                x, y = turn(block["end"][0], block["end"][1])
                parts.append(f"X{x:.4f}Y{y:.4f}")
            elif letter in "IJR":
                raise ProgramError(tr("Bogenwerte ohne G2/G3"))
            elif letter in "GM":
                parts.append(_code(letter, value))
            else:
                parts.append(f"{letter}{value}")
        out.append("".join(parts))

    self._walk(emit)
    target = Path(target)
    target.write_text("\n".join(out) + "\n", encoding="utf-8")
    return Program(target)


def _path(self, step=0.5):
    """Dense XY(Z) samples of the whole tool path, arcs included (for checks)."""
    samples = []

    def emit(raw, block):
        if block is None or not all(block["known"]):
            return
        if block["motion"] in ("G2", "G3"):
            clockwise = block["motion"] == "G2"
            centre = arc_centre(block["start"], block["end"], block["words"], clockwise)
            samples.extend(arc_points(block["start"], block["end"], centre, clockwise, longest=step))
        else:
            start, end = block["start"], block["end"]
            count = max(1, int(math.ceil(math.dist(start, end) / step))) if all(block["known"]) else 1
            samples.extend(tuple(a + (b - a) * i / count for a, b in zip(start, end)) for i in range(1, count + 1))

    self._walk(emit)
    return samples


Program.transformed = _transformed
Program.samples = _path
