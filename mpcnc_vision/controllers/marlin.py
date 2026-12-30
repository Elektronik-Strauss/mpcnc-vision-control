"""Marlin (1.1.9 and 2.x) over USB serial or network.

Marlin answers "ok" to every line and has no status report: M114 gives the planned position, M400 waits for
standstill. While M400 waits, a STOPP (M410) only works at once when the firmware has EMERGENCY_PARSER.
Therefore the app waits out the expected travel time itself and sends M400 only at the end.

Work zero is a G92 offset kept by Marlin; the machine position is M114 plus the offset known here. After a
restart both are gone, so nothing counts as zeroed after connecting.
"""
from itertools import chain
import logging
import math
import re
import threading
import time

from ..gcode import arc_centre, arc_points, parse_line
from .base import AXES, Cancelled, Controller, LinkError
from ..i18n import tr

LOG = logging.getLogger("marlin")
POSITION = re.compile(r"X:\s*([+-]?\d+(?:\.\d+)?)\s*Y:\s*([+-]?\d+(?:\.\d+)?)\s*Z:\s*([+-]?\d+(?:\.\d+)?)")
SWITCH = re.compile(r"^(\w+?)(?:_min|_max)?:\s*(TRIGGERED|open)", re.I)
RESEND = re.compile(r"^(?:Resend|rs)\s*:?\s*N?(\d+)", re.I)
SERIAL_NOISE = re.compile(r"checksum|line number", re.I)
RETRIES = 5
ARC_TOLERANCE = 0.01


def word(axis, value):
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return f"{axis}{'0' if text in ('-0', '') else text}"


def checksum(text):
    value = 0
    for byte in text.encode("ascii"):
        value ^= byte
    return value


class Marlin(Controller):
    CAN = frozenset({"move", "jog", "zero", "probe", "stream", "inputs", "feed"})
    firmware = "Marlin"
    gentle_stop = False  # planned moves run out first, so STOPP halts hard
    JOG_LEAD = 0.5       # held jog: what is queued cannot be cancelled gently, so keep it short
    PIECE = 0.15         # s of travel per line, so that "Anhalten" lets only a short rest run out
    BOOT = 8.0           # s a board may need after the port was opened

    def __init__(self, *args, rapid_xy=2400.0, rapid_z=480.0, **kwargs):
        super().__init__(*args, **kwargs)
        self.rapid_xy, self.rapid_z = float(rapid_xy), float(rapid_z)
        self.number = 0
        self.caps = {}
        self.until = 0.0          # when the moves sent so far should be finished
        self.time_scale = 1.0     # the simulator runs faster than real time
        self.probing = False
        self.planned = None       # machine position after everything sent so far
        self.wanted_feed = None   # feed override asked for while a program runs
        self.override_lock = threading.Lock()

    # -- lines -----------------------------------------------------------------------------------
    def _numbered(self, line):
        text = f"N{self.number} {line}"
        return f"{text}*{checksum(text)}\n".encode("ascii")

    def exchange(self, line, timeout=None, quiet=False):
        """Send one line, wait for its ok and return what came before. Garbled lines are sent again:
        Marlin names the line it wants, so nothing is ever executed twice."""
        with self.lock:
            self._guard()
            self.number += 1
            data = self._numbered(line)
            if not quiet:
                LOG.info("TX %s", line)
            limit = timeout or max(self.timeout, 5.0)
            try:
                for _ in range(RETRIES):
                    self.transport.write(data)
                    answer, again = self._answer(line, limit, quiet)
                    if again is None or again == self.number + 1:
                        return answer
                    if again != self.number:
                        self._fail(tr("Übertragung gestört: Zeilennummern passen nicht mehr. Neu verbinden."))
                    LOG.warning("Zeile %d gestört, wird wiederholt", self.number)
                self._fail(tr("Übertragung dauernd gestört. USB-Kabel prüfen."))
            except LinkError:
                raise
            except Exception as error:
                LOG.exception("Marlin-Sitzung gesperrt")
                self.stop()
                raise LinkError(tr("Verbindung unterbrochen: {}").format(error)) from error

    def _answer(self, line, limit, quiet):
        data, again = [], None
        deadline = time.monotonic() + limit
        stopped = False
        while True:
            if self.probing and self.cancel.is_set() and not stopped and not self.abort.is_set():
                stopped = True
                LOG.info("TX M410 (Antasten anhalten)")
                self.transport.write(b"M410\n")       # at probing speed nothing gets lost
            reply = self.transport.readline(0.05 if self.probing else 0.1)
            if self.abort.is_set():
                raise LinkError(tr("STOPP gedrückt. Neu verbinden und neu nullen."))
            if reply is None:
                if time.monotonic() > deadline:
                    self._fail(tr("Zeitüberschreitung: Marlin antwortet nicht"))
                continue
            if not reply:
                continue
            if not (quiet and reply.startswith("ok")):
                LOG.info("RX %r", reply)
            deadline = time.monotonic() + limit      # "echo:busy" and any other sign of life
            if reply == "start" or reply.startswith("Marlin "):
                self._fail(tr("Marlin wurde neu gestartet. Maschinenposition ist verloren. Neu verbinden."))
            if reply == "ok" or reply.startswith("ok "):
                if len(reply) > 3 and POSITION.search(reply):
                    data.append(reply)
                return data, again
            match = RESEND.match(reply)
            if match:
                again = int(match.group(1))
                continue
            if reply.lower().startswith("error"):
                if stopped or SERIAL_NOISE.search(reply):
                    continue                         # "Resend" follows
                self._fail(tr("Marlin meldet beim Befehl „{}“: {}").format(
                              line, reply.partition(':')[2].strip() or reply))
            if re.search(r"home\b.*\bfirst", reply, re.I):
                self._fail(tr("Marlin fährt erst nach einer Referenzfahrt (G28). In der Firmware "
                              "NO_MOTION_BEFORE_HOMING abschalten oder vorher referenzieren."))
            if not reply.startswith("echo:busy"):
                data.append(reply)

    @staticmethod
    def unknown(answer):
        return any("unknown command" in line.lower() for line in answer)

    # -- session ---------------------------------------------------------------------------------
    def connect(self):
        with self.lock:
            self._guard()
            info = self._greet()
            text = " ".join(info)
            match = re.search(r"FIRMWARE_NAME:\s*(.*?)(?:\s+(?:SOURCE_CODE_URL|PROTOCOL_VERSION|MACHINE_TYPE)|$)", text)
            name = match.group(1) if match else ""
            if "marlin" not in name.lower():
                self._fail(tr("Marlin erwartet, gemeldet: {}").format(name or text or tr("nichts")))
            number = re.search(r"\d+\.\d+[\w.]*", name)
            self.version = number.group(0) if number else "?"
            self.caps = {m.group(1): m.group(2) == "1" for m in re.finditer(r"Cap:(\w+):(\d)", text)}
            if not self.caps.get("EMERGENCY_PARSER"):
                self.note = tr("STOPP wirkt beim Antasten verzögert (Firmware ohne EMERGENCY_PARSER). Not-Aus "
                               "bereithalten.")
            for line in ("G21", "G90", "M220 S100"):
                self.exchange(line)
            self._home_frame()
            self.checked = True
            self.zeroed = set()
            return self.position()

    def _greet(self):
        """Wait for the board after opening the port, restart the line numbers and ask who it is."""
        deadline = time.monotonic() + self.BOOT
        waited = 0.0
        while time.monotonic() < deadline:
            line = self.transport.readline(1.0)
            if line is None:
                waited += 1.0
                self.number = -1
                self.transport.write(b"\nM110 N0\n")
                until = time.monotonic() + 1.5
                while time.monotonic() < until:
                    line = self.transport.readline(0.2)
                    if line is not None and line.startswith("ok"):
                        while self.transport.readline(0.2) is not None:      # answers to the empty line, noise
                            pass
                        self.number = 0
                        return self.exchange("M115")
                    if line == "start":
                        self.reset_seen = True
                if waited == 3.0 and hasattr(self.transport, "wake"):
                    self.transport.wake()
            elif line == "start":
                self.reset_seen = True
        self._fail(tr("Marlin antwortet nicht. Anschluss und Baudrate prüfen (üblich: 115200 oder 250000)."))

    def _home_frame(self):
        """Machine frame = the frame Marlin shows when connecting."""
        self.wco = (0.0, 0.0, 0.0)
        self.planned = self._read_work()

    def _read_work(self):
        for line in self.exchange("M114", quiet=True):
            match = POSITION.search(line)
            if match:
                return tuple(float(value) for value in match.groups())
        self._fail(tr("Marlin meldet keine Position (M114)"))

    def status(self):
        with self.lock:
            self._guard()
            if time.monotonic() < self.until:
                return "Run", self.planned
            self.exchange("M400", quiet=True, timeout=max(15.0, self.timeout))
            machine = tuple(w + o for w, o in zip(self._read_work(), self.wco))
            self.planned = machine
            return "Idle", machine

    def _inputs(self):
        found = {}
        for line in self.exchange("M119", quiet=True):
            match = SWITCH.match(line)
            if match:
                key = match.group(1).lower()
                found[key] = found.get(key, False) or match.group(2).upper() == "TRIGGERED"
        pins = {axis for axis in AXES if found.get(axis.lower())}
        if found.get("z_probe", found.get("probe", found.get("z", False))):
            pins.add("P")
        self.pins = pins
        return pins

    def probe_triggered(self):
        with self.lock:
            return "P" in self._inputs()

    def poll(self):
        if not self.lock.acquire(blocking=False):
            return None
        try:
            if self.abort.is_set() or not self.checked or self.moving:
                return None
            self._inputs()
            work = self._read_work()
            return self.make_report("Idle", tuple(w + o for w, o in zip(work, self.wco)))
        finally:
            self.lock.release()

    def make_report(self, state, machine, feed=0.0):
        return {"state": state, "sub": 0, "machine": tuple(machine), "wco": self.wco, "pins": set(self.pins),
                "overrides": self.overrides, "feed": feed, "time": time.monotonic(),
                "work": tuple(m - o for m, o in zip(machine, self.wco))}

    # -- moves -----------------------------------------------------------------------------------
    def _require_armed(self):
        if not self.armed:
            raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))

    def _expect(self, distance, feed):
        seconds = distance / feed * 60.0 * self.time_scale
        self.until = max(self.until, time.monotonic()) + seconds

    def send_move(self, targets, feed):
        self._require_armed()
        goal = [targets.get(axis, place) for axis, place in zip(AXES, self.planned)]
        words = " ".join(word(axis, targets[axis] - self.wco[AXES.index(axis)]) for axis in AXES if axis in targets)
        distance = math.dist(goal, self.planned)
        self.exchange(f"G1 {words} {word('F', feed)}")
        self._expect(distance, feed)
        self.planned = tuple(goal)

    def _go(self, targets, distance, feed, *, delta=False):
        """In short pieces: what Marlin has planned cannot be cancelled gently, so little is planned ahead."""
        self.check_cancel()
        start = self.planned
        goal = [here + targets.get(axis, 0.0) if delta else targets.get(axis, here) for axis, here in zip(AXES, start)]
        count = max(1, math.ceil(math.dist(start, goal) / (feed / 60.0 * self.PIECE)))
        self.moving = True
        try:
            for step in range(1, count + 1):
                while self.until - time.monotonic() > self.JOG_LEAD * self.time_scale and not self.cancel.is_set():
                    self.cancel.wait(0.01)
                if self.cancel.is_set():
                    break
                self.send_move({axis: goal[i] if step == count else start[i] + (goal[i] - start[i]) * step / count
                                for i, axis in enumerate(AXES) if axis in targets}, feed)
            self._wait_idle(self._motion_timeout(distance, feed))
        finally:
            self.moving = False

    def send_jog(self, delta, feed):
        self.send_move({axis: self.planned[AXES.index(axis)] + value for axis, value in delta.items()}, feed)

    def send_zero(self, values):
        self._require_armed()
        _, machine = self.status()
        self.exchange("G92 " + " ".join(word(axis, values[axis]) for axis in AXES if axis in values))
        work = self._read_work()
        for index, axis in enumerate(AXES):
            if axis in values and abs(work[index] - values[axis]) > 0.01:
                self._fail(tr("Nullpunkt {} wurde von Marlin nicht übernommen").format(axis))
        self.wco = tuple(m - w if axis in values else o
                         for axis, m, w, o in zip(AXES, machine, work, self.wco))

    def send_probe(self, work_z, feed, deadline):
        self._require_armed()
        self.probing = True
        try:
            answer = self.exchange(f"G38.2 {word('Z', work_z)} {word('F', feed)}",
                                   timeout=max(5.0, deadline - time.monotonic()))
        finally:
            self.probing = False
        if self.cancel.is_set() and not self.abort.is_set():
            while self.transport.readline(0.5) is not None:      # the other ok: probe and M410 answer both
                pass
            self.until = 0.0
            self.status()                    # read back where it stands
            raise Cancelled()
        if self.unknown(answer):
            self._fail(tr("Diese Marlin-Firmware kann nicht antasten (G38_PROBE_TARGET einschalten)."))
        if any("failed" in line.lower() for line in answer):
            self._fail(tr("Antasten ohne Kontakt beendet. Sensor prüfen."))
        _, machine = self.status()
        if abs(machine[2] - self.wco[2] - work_z) < 0.005 and not self.probe_triggered():
            self._fail(tr("Antasten ohne Kontakt beendet. Sensor prüfen."))
        return machine

    def halt_now(self):
        self.transport.write(b"M410\n")

    def cancel_jog_now(self):
        """Nothing more is sent, the short queued rest runs out."""
        LOG.info("Tippfahrt endet")

    # -- programs --------------------------------------------------------------------------------
    def override(self, kind, step):
        if kind != "feed":
            raise ValueError(tr("Marlin kann nur den Vorschub ändern"))
        with self.override_lock:
            value = 100 if step == 0 else self.overrides[0] + step
            self.overrides = (max(10, min(200, value)), 100, 100)
            self.wanted_feed = self.overrides[0]
        if not self.running:
            self.send_override()

    def send_override(self):
        with self.override_lock:
            value, self.wanted_feed = self.wanted_feed, None
        if value is not None:
            self.exchange(f"M220 S{value}")

    def make_stream(self, sender):
        return MarlinStream(self, sender)


class Step:
    """One line for Marlin: where it leads (work), how long it takes and which program line it belongs to."""
    __slots__ = ("text", "end", "seconds", "index", "pause")

    def __init__(self, text, end, seconds, index, pause=False):
        self.text, self.end, self.seconds, self.index, self.pause = text, end, seconds, index, pause


def translate(job, rapid_xy, rapid_z, piece=1.0):
    """The checked program as Marlin lines: absolute, every move with its own G0/G1 and F, arcs as short
    lines (ARC support and arc planes differ between builds), dwell in seconds, long moves cut into pieces
    of at most ``piece`` seconds so that a pause does not have to wait for them."""
    feed, spindle_on = None, False
    for index, (words, block) in enumerate(job.blocks):
        codes = [f"{letter}{float(value):g}" for letter, value in words if letter in "GM"]
        values = {letter: float(value) for letter, value in words}
        feed = values.get("F", feed)
        for code in codes:
            if code in ("M3", "M4"):
                spindle_on = True
                yield Step(code + (f" {word('S', values['S'])}" if "S" in values else ""), None, 0.0, index)
            elif code in ("M5", "M8", "M9"):
                spindle_on = spindle_on and code != "M5"
                yield Step(code, None, 0.0, index)
        if "S" in values and spindle_on and not {"M3", "M4"} & set(codes):
            yield Step(f"M3 {word('S', values['S'])}", None, 0.0, index)
        if "G4" in codes:
            yield Step(f"G4 {word('S', values.get('P', 0.0))}", None, values.get("P", 0.0), index)
        elif block is not None:
            yield from _moves(block, index, feed, rapid_xy, rapid_z, piece)
        if {"M0", "M1"} & set(codes):
            yield Step("", None, 0.0, index, pause=True)


def _moves(block, index, feed, rapid_xy, rapid_z, piece):
    motion, start, end = block["motion"], block["start"], block["end"]
    axes = [axis for axis in AXES if axis in block["axis_words"]]
    if motion in ("G2", "G3"):
        centre = arc_centre(start, end, block["words"], motion == "G2")
        points = arc_points(start, end, centre, motion == "G2", tolerance=ARC_TOLERANCE)
        axes = list(AXES) if "Z" in axes else ["X", "Y"]
        rate = feed
    else:
        # The start of an axis is unknown until the program has named it once: then do not cut the move.
        rate = feed if motion == "G1" else (rapid_z if "Z" in axes else rapid_xy)
        count = max(1, math.ceil(math.dist(start, end) / (rate / 60.0 * piece))) if all(block["known"]) else 1
        points = [tuple(a + (b - a) * step / count for a, b in zip(start, end)) for step in range(1, count + 1)]
    name = "G0" if motion == "G0" else "G1"
    last = start
    for point in points:
        text = " ".join([name, *(word(axis, point[AXES.index(axis)]) for axis in axes), word("F", rate)])
        yield Step(text, tuple(point), math.dist(last, point) / rate * 60.0, index)
        last = point


def way_back(lines, start, index, rapid_xy, rapid_z):
    """Lines sent after a tool change (G0 with X/Y or Z, spindle on) as Marlin steps."""
    place = list(start)
    for line in lines:
        values = {letter: float(value) for letter, value in parse_line(line, 0)}
        if "G" not in values:
            if "M" in values:
                yield Step(f"M{values['M']:g}" + (f" {word('S', values['S'])}" if "S" in values else ""), None, 0.0,
                           index)
            continue
        end = [values.get(axis, here) for axis, here in zip(AXES, place)]
        rate = rapid_z if "Z" in values else rapid_xy
        text = " ".join(["G0", *(word(axis, values[axis]) for axis in AXES if axis in values), word("F", rate)])
        yield Step(text, tuple(end), math.dist(place, end) / rate * 60.0, index)
        place = end


class MarlinStream:
    """Sends a program line by line. Only about LEAD seconds are planned ahead: pause and end mean that
    nothing more is sent and the machine comes to rest by itself, so the position stays valid."""
    LEAD = 2.0

    def __init__(self, client, sender):
        self.client, self.sender = client, sender
        self.stopping = False
        self.hold = threading.Event()

    def pause(self):
        self.hold.set()

    def resume(self):
        self.hold.clear()

    def stop(self):
        self.stopping = True

    def _check(self):
        if self.client.abort.is_set():
            raise LinkError(tr("STOPP gedrückt. Sitzung gesperrt, neu verbinden und neu nullen."))

    def _drain(self):
        """Wait until everything sent is done, returns the position read back."""
        client = self.client
        while time.monotonic() < client.until:
            self._check()
            time.sleep(0.01)
        return client.status()[1]

    def _show(self, state, feed=0.0):
        self.sender.report = self.client.make_report(state, self.client.planned, feed)

    def _wait_hold(self):
        """Standing still until resumed. The start button on an input goes on as well."""
        client, sender = self.client, self.sender
        self._drain()
        while self.hold.is_set() and not self.stopping:
            self._check()
            if sender.watch:
                client._inputs()
            self._show("Hold")
            sender._watch_button(sender.report)
            time.sleep(0.08)
        self._show("Run")

    def run(self):
        client, sender, job = self.client, self.sender, self.sender.job
        total, elapsed, shown = job.total_seconds or 1.0, sum(job.seconds[:sender.first]), 0.0
        for line in ("G21", "G90"):
            client.exchange(line)
        start = [m - o for m, o in zip(client.planned, client.wco)]
        for step in chain(way_back(sender.lead, start, sender.first, client.rapid_xy, client.rapid_z),
                          (step for step in translate(job, client.rapid_xy, client.rapid_z)
                           if sender.first <= step.index < sender.last)):
            self._check()
            if step.pause:
                self.hold.set()
            while not self.stopping and (self.hold.is_set()
                                         or client.until - time.monotonic() > self.LEAD * client.time_scale):
                self._check()
                if self.hold.is_set():
                    self._wait_hold()
                else:
                    time.sleep(0.005)
            if self.stopping:
                break
            if client.wanted_feed is not None:
                client.send_override()
            if step.text:
                answer = client.exchange(step.text, quiet=True, timeout=30.0)
                if client.unknown(answer):
                    if step.end is not None:
                        client.stop()
                        raise LinkError(tr("Marlin kennt den Befehl „{}“ nicht. Programm angehalten.").format(
                                           step.text))
                    LOG.warning("Marlin kennt %s nicht, übersprungen", step.text)
            if step.end is not None:
                client.planned = tuple(w + o for w, o in zip(step.end, client.wco))
            seconds = step.seconds * 100.0 / client.overrides[0]
            client.until = max(client.until, time.monotonic()) + seconds * client.time_scale
            if step.index >= sender.done:
                elapsed += sum(job.seconds[sender.done:step.index])
                sender.done = sender.sent = step.index
                sender.fraction = min(1.0, elapsed / total)
            now = time.monotonic()
            if now - shown > 0.1:
                shown = now
                self._show("Run")
        machine = self._drain()
        for line in ("M5", "M9"):
            client.exchange(line)
        self._show("Idle")
        if self.stopping:
            return "stopped", tr("Programm abgebrochen. Position und Nullpunkt sind erhalten."), False
        sender.done = sender.sent = sender.last
        work = [m - o for m, o in zip(machine, client.wco)]
        off = math.dist(work, sender.goal)
        if off > 0.05:
            return "failed", (tr("Programmende passt nicht: Steuerung steht {:.2f} mm neben dem letzten "
                                 "Programmpunkt. Neu nullen.").format(off)), True
        if not sender.change:
            sender.fraction = 1.0
        return "done", tr("Programm fertig"), False
