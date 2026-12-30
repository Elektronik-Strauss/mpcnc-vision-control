"""Runs a G-code program: checking the file, pause, stop, overrides and the start button. No Qt.

One background thread owns the port while a program runs. How lines are sent depends on the firmware, see
``make_stream`` of the controller classes.

What this can and cannot notice: the controllers have no feedback from the motors. An alarm, a restart, a
lost connection, a refused line or a program that ends at the wrong commanded position are detected. Steps
lost in a collision are NOT visible; for those there is the visual check over X0/Y0 and the end switches.
"""
import logging
import math
from pathlib import Path
import queue
import re
import threading
import time

from .controllers.base import AXES, LinkError
from .controllers.grbl_stream import RX_BUFFER  # noqa: F401  (used by tests)
from .gcode import Program, ProgramError, arc_centre, arc_points, parse_line
from .i18n import tr

LOG = logging.getLogger("sender")

MAX_LINE = 79             # line buffer of GRBL
G_OK = {"G0", "G1", "G2", "G3", "G4", "G17", "G21", "G40", "G49", "G54", "G61", "G80", "G90", "G91", "G94"}
M_OK = {"M0", "M1", "M2", "M3", "M4", "M5", "M8", "M9", "M30"}
MOVES = {"G0", "G1", "G2", "G3"}
LETTERS = set("FGIJKLMNPRSTXYZ")


class ToolChange:
    """Stop in the program (M6). ``index`` is the first line after it, ``place`` where the program stands."""

    def __init__(self, index, tool, place, restore, stop=None, pause=False):
        self.index, self.tool, self.place, self.restore = index, tool, place, restore
        self.stop = stop or place       # where the machine waits
        self.pause = pause              # M0 of the program: the tool stays


class SenderJob:
    """A checked program, ready to stream: cleaned lines, time estimate per line and preview path."""

    def __init__(self, path, rapid=2400.0, surface=None, park=None):
        """``surface(x, y)``: measured height that is added to every Z. ``park``: X/Y (work) where the machine
        waits after the program and at its stops, instead of where the program would leave it."""
        self.park = park
        self.path = Path(path)
        stat = self.path.stat()
        self.stamp = (stat.st_mtime_ns, stat.st_size)
        try:
            program = Program(self.path)
            if surface is not None:
                program = program.leveled(surface)
        except (ProgramError, UnicodeDecodeError) as error:
            raise ValueError(tr("CNC-Programm nicht verwendbar: {}").format(error)) from error
        self.program = program
        self.summary = program.summary()
        self.rapid = rapid
        self.end = program.points[-1]
        self.lines = []         # what is sent
        self.blocks = []        # parsed form of each sent line: (words, motion block or None)
        self.numbers = []       # line number in the file, for messages
        self.seconds = []       # estimated time per sent line
        self.path_points = []   # (index of the sent line, rapid?, x, y, z)
        self.moves_xy_first = False
        self.changes = []       # tool changes after the first cut
        self.tool = ""          # tool the program starts with, if it names one
        self._prepare(rapid)
        if not self.lines:
            raise ValueError(tr("Programm enthält keine Befehle"))
        self.total_seconds = sum(self.seconds)
        if self.parks:
            for axis, value in zip("XY", park):
                self.summary[f"MIN {axis}"] = min(self.summary[f"MIN {axis}"], value)
                self.summary[f"MAX {axis}"] = max(self.summary[f"MAX {axis}"], value)

    def changed(self):
        """True when the file was written again (or is gone) since it was read."""
        try:
            stat = self.path.stat()
        except OSError:
            return True
        return (stat.st_mtime_ns, stat.st_size) != self.stamp

    def resume_lines(self, change, work):
        """Way back to where the program stopped for ``change``: first up, then over the place, then down."""
        top = max(self.summary["MAX Z"], change.place[2])
        lines = [f"G0Z{top:.4f}"] if work[2] < top else []
        x, y, z = change.place
        return lines + change.restore + [f"G0X{x:.4f}Y{y:.4f}", f"G0Z{z:.4f}"]

    def _go_park(self, state):
        """Way to the parking place: up to the travel height of the program, then across. The rapid moves with
        which the program would leave the part (usually to X0/Y0) are dropped. Returns the place or None."""
        top = self.summary["MAX Z"]
        if self.park is None or not state["cut"] or not state["absolute"] or top <= 0:
            return None
        first = self.changes[-1].index if self.changes else 0
        last = next((i for i in range(len(self.lines) - 1, first - 1, -1)
                     if self.blocks[i][1] is not None and self.blocks[i][1]["motion"] != "G0"), first - 1)
        rest = list(zip(self.blocks[last + 1:], self.numbers[last + 1:]))
        place = state["place"]
        if all(block is None or block["absolute"] for (_, block), _ in rest):
            for items in (self.lines, self.blocks, self.numbers, self.seconds):
                del items[last + 1:]
            self.path_points = [point for point in self.path_points if point[0] <= last]
            before = next((block for _, block in reversed(self.blocks) if block is not None), None)
            place = before["end"] if before else place
        else:
            rest = []
        way = [("Z", (place[0], place[1], top)), ("XY", (*self.park, top))]

        def drive():
            here = place
            for axes, end in way:
                values = {axis: end[AXES.index(axis)] for axis in axes}
                words = [("G", "0"), *((axis, f"{value:.4f}") for axis, value in values.items())]
                block = dict(words=words, absolute=True, start=list(here), end=list(end), axis_words=values, arc={},
                             motion="G0", known=[True] * 3)
                self.path_points.append((len(self.lines), True, *end))
                self._append(words, block, self.numbers[-1] if self.numbers else 1,
                             math.dist(here, end) / self.rapid * 60.0)
                here = end
            way.clear()

        for (words, block), number in rest:
            if block is not None:
                drive()
                words = [(l, v) for l, v in words if l not in "XYZ" and not (l == "G" and float(v) == 0)]
            if words:
                self._append(words, None, number, 0.0)
        drive()
        self.parks = True
        return (*self.park, top)

    def _append(self, words, block, number, seconds):
        self.lines.append("".join(f"{letter}{value}" for letter, value in words))
        self.blocks.append((words, block))
        self.numbers.append(number)
        self.seconds.append(seconds)

    def _pause(self, state):
        """M0 with a parking place: stop there, then go on from here. False = the usual M0 on the spot."""
        if self.park is None or not state["cut"] or not state["absolute"] or state["place"][2] <= 0:
            return False
        place = tuple(state["place"])
        stop = self._go_park(state)
        self.changes.append(ToolChange(len(self.lines), "", place, self._restore(state), stop, pause=True))
        state["fresh"] = True
        return True

    @staticmethod
    def _restore(state):
        restore = [f"F{state['feed']:g}"] if state["feed"] else []
        if state["spindle"]:
            restore.append(state["spindle"] + (f"S{state['speed']:g}" if state["speed"] else ""))
        elif state["speed"]:
            restore.append(f"S{state['speed']:g}")
        return restore

    def _tool_change(self, raw, words, state, refuse):
        """M6, or M0 right after a new tool number. Returns the words left on the line."""
        name = " ".join(re.findall(r"[(;]\s*([^();]+)", raw)).strip()
        tool = f"T{state['tool']}" if state["tool"] else ""
        tool = " · ".join(text for text in (tool, name) if text)
        state["changed"] = state["tool"]
        if not state["cut"]:
            self.tool = tool
            return
        if not state["absolute"]:
            refuse(tr("Werkzeugwechsel (M6) nur mit G90"))
        if state["place"][2] <= 0:
            refuse(tr("Werkzeugwechsel (M6), während der Fräser im Material steht"))
        place = tuple(state["place"])
        stop = self._go_park(state)
        self.changes.append(ToolChange(len(self.lines), tool, place, self._restore(state), stop))
        state["fresh"] = True

    def _prepare(self, rapid):
        self.parks = False      # the program really goes to the parking place
        state = {"number": 0, "feed": None, "ended": False, "first": None, "tool": 0, "changed": 0, "cut": False,
                 "absolute": True, "place": None, "spindle": "", "speed": 0.0, "fresh": False}

        def refuse(text):
            raise ValueError(tr("Zeile {}: {}").format(self.program.numbers[state['number'] - 1], text))

        def emit(raw, block):
            state["number"] += 1
            number = state["number"]
            words = [(l, v) for l, v in parse_line(raw, number) if l != "N"]
            if not words or state["ended"]:
                return
            codes = {f"{letter}{float(value):g}" for letter, value in words}
            tools = [int(float(value)) for letter, value in words if letter == "T"]
            state["tool"] = tools[-1] if tools else state["tool"]
            if "M6" in codes or ("M0" in codes and state["tool"] != state["changed"]):
                if block is not None:
                    refuse(tr("Werkzeugwechsel (M6) und Fahrt in einer Zeile"))
                self._tool_change(raw, words, state, refuse)
                words = [(l, v) for l, v in words if f"{l}{float(v):g}" not in ("M6", "M0")]
            elif "M0" in codes and block is None and self._pause(state):
                words = [(l, v) for l, v in words if f"{l}{float(v):g}" != "M0"]
            words = [(l, v) for l, v in words if l != "T"]
            if not words:
                return
            for letter, value in words:
                code = f"{letter}{float(value):g}"
                if letter not in LETTERS:
                    refuse(tr("{}{} wird nicht unterstützt").format(letter, value))
                if (letter == "G" and code not in G_OK) or (letter == "M" and code not in M_OK):
                    refuse(tr("{} wird nicht unterstützt").format(code))
                if letter == "F":
                    state["feed"] = float(value)
                if code in ("M2", "M30"):
                    state["ended"] = True
                if letter == "S":
                    state["speed"] = float(value)
                if code in ("M3", "M4", "M5"):
                    state["spindle"] = "" if code == "M5" else code
                if code in ("G90", "G91"):
                    state["absolute"] = code == "G90"
            if block is not None:
                if state["fresh"] and not any(l == "G" and f"G{float(v):g}" in MOVES for l, v in words):
                    words = [("G", block["motion"][1:]), *words]     # the way back has left G0 active
                state["fresh"] = False
                state["place"] = block["end"]
                state["cut"] = state["cut"] or (block["motion"] != "G0" and all(block["known"]))
            text = "".join(f"{letter}{value}" for letter, value in words)
            if len(text) > MAX_LINE:
                refuse(tr("Zeile zu lang"))
            seconds = 0.0
            if state["ended"] and block is None:
                self.end = self._go_park(state) or self.end
            if block is None:
                if any(l == "G" and float(v) == 4 for l, v in words):
                    seconds = sum(float(v) for l, v in words if l == "P")
            else:
                seconds = self._move(block, len(self.lines), state, rapid, refuse)
            self.lines.append(text)
            self.blocks.append((words, block))
            self.numbers.append(self.program.numbers[number - 1])
            self.seconds.append(seconds)

        try:
            self.program._walk(emit)
        except ProgramError as error:
            raise ValueError(tr("CNC-Programm nicht verwendbar: {}").format(error)) from error
        if not state["ended"]:
            self.end = self._go_park(state) or self.end

    def _move(self, block, index, state, rapid, refuse):
        motion, start, end = block["motion"], block["start"], block["end"]
        if motion not in ("G0", "G1", "G2", "G3"):
            refuse(tr("Antastfahrt im Programm wird nicht unterstützt"))
        if motion != "G0" and not (state["feed"] and state["feed"] > 0):
            refuse(tr("Vorschub F fehlt"))
        if state["first"] is None:
            state["first"] = block
            self.moves_xy_first = "X" in block["axis_words"] or "Y" in block["axis_words"]
        points = [tuple(end)]
        if motion in ("G2", "G3"):
            clockwise = motion == "G2"
            try:
                centre = arc_centre(start, end, block["words"], clockwise)
            except ProgramError as error:
                refuse(str(error))
            r0, r1 = math.dist(start[:2], centre), math.dist(end[:2], centre)
            gap = abs(r0 - r1)
            if r0 < 1e-6 or gap > 0.5 or (gap > 0.005 and gap > 0.001 * r0):   # GRBL error:33
                refuse(tr("Bogen passt nicht zum Endpunkt"))
            points = arc_points(start, end, centre, clockwise, tolerance=0.05, longest=5.0)
        length, last = 0.0, start
        for point in points:
            length += math.dist(last, point)
            last = point
            if all(block["known"]):
                self.path_points.append((index, motion == "G0", *point))
        return length / (rapid if motion == "G0" else state["feed"]) * 60.0


class StartButton:
    """Start button on a limit input, normally Z (Pn:Z of the status report).

    Counts a short press and release only: 2 reports or more, at most 2 s, machine standing still. The
    level at rest is learned, so normally open and normally closed contacts both work. A broken wire, a
    carriage standing on the switch or a button that is held changes the level for good and starts nothing.
    Reaching or leaving the switch while the machine moves starts nothing either."""
    LONGEST = 2.0

    def __init__(self, pin="Z"):
        self.pin = pin
        self.reset()

    def reset(self):
        self.rest = None           # level when not pressed, None = not known yet
        self.level = None          # last level, for the display
        self.place = None
        self.count = self.pressed = 0
        self.since = 0.0

    def update(self, report):
        """True once when the button was pressed and let go."""
        level, now = self.pin in report["pins"], time.monotonic()
        still = report["state"] == "Idle" or (report["state"] == "Hold" and report["sub"] == 0)
        if not still or report["machine"] != self.place:
            self.reset()
            self.level, self.place = level, report["machine"]
            return False
        if self.rest is None:
            self.count = self.count + 1 if level == self.level else 1
            self.level = level
            if self.count >= 3:
                self.rest, self.pressed = level, 0
            return False
        self.level = level
        if level != self.rest:
            self.since = self.since if self.pressed else now
            self.pressed += 1
            if now - self.since > self.LONGEST:
                self.rest, self.count = None, 0
            return False
        fired, self.pressed = self.pressed >= 2, 0
        return fired


class Sender:
    """Background thread: live status while the page is shown, and the running program."""

    def __init__(self):
        self.events = queue.SimpleQueue()   # ("done"|"stopped"|"failed", text, position_lost) and ("button",)
        self.client = None
        self.watch = False         # poll the live status (sender page visible)
        self.report = None         # last status report
        self.job = None
        self.sent = self.done = 0
        self.fraction = 0.0
        self.started = None
        self.seconds = 0.0         # run time of the last or current program
        self._go = threading.Event()
        self.first = self.last = 0 # lines of the program that run now: up to the next tool change or the end
        self.lead = []             # lines sent before them
        self.change = None         # tool change the program waits for
        self.change_at = None      # (client, work zero X/Y) at that moment
        self.stream = None         # how the running program is sent
        self._close = threading.Event()
        self.button = StartButton()
        self.thread = threading.Thread(target=self._loop, name="sender", daemon=True)
        self.thread.start()

    # -- called by the window ----------------------------------------------------------------
    @property
    def running(self):
        return self._go.is_set()

    @property
    def paused(self):
        return self.running and self.report is not None and self.report["state"] in ("Hold", "Door")

    @property
    def stopping(self):
        return self.running and self.stream.stopping

    @property
    def goal(self):
        """Work position at the end of the lines that run now."""
        return self.change.stop if self.change else self.job.end

    def waiting(self):
        """The tool change the program waits for. Ends when the X/Y zero is no longer the same."""
        if self.change is None or self.running:
            return None
        client, zero = self.change_at
        if (client is not self.client or client.abort.is_set() or not {"X", "Y"} <= client.zeroed
                or math.dist(zero, client.wco[:2]) > 0.002):
            self.change = None
        return self.change

    def give_up(self):
        """Do not go on after the tool change."""
        if not self.running:
            self.change = None

    def start(self, client, job, resume=False):
        """Run ``job`` up to the next tool change, or go on after one."""
        if self.running:
            raise ValueError(tr("Es läuft schon ein Programm"))
        if not client.armed or client.abort.is_set():
            raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
        change = self.waiting() if resume else None
        if resume and (change is None or job is not self.job):
            raise ValueError(tr("Kein Werkzeugwechsel offen"))
        self.client, self.job = client, job
        self.first = change.index if change else 0
        self.resumed = change
        self.change = next((item for item in job.changes if item.index >= self.first and item is not change), None)
        self.last = self.change.index if self.change else len(job.lines)
        self.sent = self.done = self.first
        before = sum(job.seconds[:self.first])
        self.fraction = before / (job.total_seconds or 1.0)
        self.seconds = self.seconds if change else 0.0
        self.started = time.monotonic() - self.seconds
        self.stream = client.make_stream(self)
        client.running = True
        self._go.set()

    def pause(self):
        if self.running:
            self._now(self.stream.pause)

    def resume(self):
        if self.running and not self.stream.stopping:
            self._now(self.stream.resume)

    def stop(self):
        """End the program in a controlled way. The position stays valid."""
        if self.running:
            self._now(self.stream.stop)

    def override(self, kind, step):
        if self.client is not None and self.client.checked and not self.client.abort.is_set():
            self._now(lambda: self.client.override(kind, step))

    def close(self):
        self._close.set()
        self.thread.join(2)

    def _now(self, action):
        try:
            action()
        except Exception as error:
            LOG.exception("Echtzeitbefehl nicht gesendet")
            self.client.stop()
            raise LinkError(tr("Verbindung unterbrochen: {}").format(error)) from error

    # -- thread --------------------------------------------------------------------------------
    def _loop(self):
        while not self._close.is_set():
            client = self.client
            if self._go.is_set():
                self._run(client)
                continue
            if client is None or not self.watch or not client.checked or client.abort.is_set():
                self.report = None
                self.button.reset()
                self._close.wait(0.1)
                continue
            try:
                report = client.poll()
                if report is not None:
                    self.report = report
                    self._watch_button(report)
            except Exception as error:
                self.report = None
                client.zeroed.clear()
                self.events.put(("failed", str(error), True))
            self._close.wait(0.08)

    def _watch_button(self, report):
        if self.button.update(report):
            self.events.put(("button",))

    def _run(self, client):
        kind, text, lost = "failed", tr("Unbekannter Fehler"), True
        LOG.info("Programmstart %s (%d Zeilen)", self.job.path, len(self.job.lines))
        try:
            with client.lock:
                client.moving = True       # STOPP then halts the machine
                try:
                    self.lead = []
                    if self.resumed:
                        _, machine = client.status()
                        work = [m - o for m, o in zip(machine, client.wco)]
                        self.lead = self.job.resume_lines(self.resumed, work)
                    kind, text, lost = self.stream.run()
                except Exception:
                    client.stop()          # halt while the port still answers
                    raise
                finally:
                    client.moving = False
        except LinkError as error:
            text = str(error)
        except Exception as error:
            LOG.exception("Programmlauf abgebrochen")
            text = tr("Verbindung unterbrochen: {}").format(error)
        if kind == "failed" and lost:
            client.stop()
        if kind == "done" and self.change:
            kind = "change"
            text = tr("Pause im Programm") if self.change.pause else (
                tr("Werkzeugwechsel") + (f": {self.change.tool}" if self.change.tool else ""))
            if not self.change.pause:
                client.zeroed.discard("Z")      # the next tool has another length
            self.change_at = (client, tuple(client.wco[:2]))
        else:
            self.change = None
        if lost:
            client.zeroed.clear()
        self.seconds = time.monotonic() - self.started
        LOG.info("Programmende: %s · %s · %.1f s", kind, text, self.seconds)
        self.button.reset()
        client.running = False
        self._go.clear()
        self.events.put((kind, text, lost))


def start_problems(client, job, limits=None):
    """Reasons why the program must not start now. Empty list: ready."""
    problems = []
    if client is None or not client.checked or client.abort.is_set():
        return [tr("Steuerung verbinden")]
    if not client.armed:
        problems.append(tr("Fahren freigeben"))
    if job is None:
        problems.append(tr("Programm wählen"))
    missing = [axis for axis in AXES if axis not in client.zeroed]
    if missing:
        problems.append(tr("{} noch nicht genullt").format(', '.join(missing)))
    if job is None or missing:
        return problems
    if limits is not None:
        for index, axis in enumerate(AXES):
            low = client.wco[index] + job.summary[f"MIN {axis}"]
            high = client.wco[index] + job.summary[f"MAX {axis}"]
            if low < limits.minimum[index] or high > limits.maximum[index]:
                problems.append(tr("Programm verlässt den Fahrbereich in {}").format(axis))
    return problems


def start_warnings(client, job, report, aligned_for_zero):
    """Things that are unusual but can be right. The operator confirms them once with a second press."""
    warnings = []
    if job.moves_xy_first and report is not None and report["work"][2] < 1.0:
        warnings.append(tr("Programm fährt zuerst in X/Y, die Spitze steht aber tief. Erst Z hochfahren."))
    if "-ausgerichtet-" in job.path.stem and not aligned_for_zero:
        warnings.append(tr("Diese Datei wurde nicht mit der jetzigen Nullung ausgerichtet."))
    if job.summary["MIN Z"] >= 0:
        warnings.append(tr("Programm fährt nie unter Z0, es würde nur in der Luft fräsen."))
    return warnings


ALIGNED = re.compile(r"-ausgerichtet-(\d{8}-\d{6})")


def aligned_files(folders, known=(), limit=40):
    """Programs written by this app, newest first."""
    found = {}
    for path in known:
        found[str(Path(path)).lower()] = Path(path)
    for folder in folders:
        try:
            for path in Path(folder).glob("*-ausgerichtet-*"):
                found[str(path).lower()] = path
        except OSError:
            continue
    dated = []
    for path in found.values():
        try:
            if path.is_file():
                dated.append((path.stat().st_mtime, path))
        except OSError:
            continue
    return [path for _, path in sorted(dated, key=lambda item: item[0], reverse=True)[:limit]]


def display_name(path):
    """"Teil · 27.12. 11:14" instead of "Teil-ausgerichtet-20261227-111434.nc"."""
    path = Path(path)
    match = ALIGNED.search(path.stem)
    if not match:
        return path.name
    stamp = match.group(1)
    return f"{path.stem[:match.start()]} · {stamp[6:8]}.{stamp[4:6]}. {stamp[9:11]}:{stamp[11:13]}"
