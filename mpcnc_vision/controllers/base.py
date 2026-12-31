"""What every motion controller offers to the rest of the app.

``Controller`` holds the rules that never depend on the firmware: motion only after the operator has armed the
session, every move and every zero is confirmed from the controller's own position report, any surprise locks
the session. A firmware adds only the wire level (the methods in "wire level" below).

Machine coordinates are the frame in which plates are measured. They may start anywhere, but must not change
while connected. Work coordinates = machine - wco.
"""
import logging
import math
import threading
import time
from pathlib import Path

from ..gcode import Program, ProgramError
from ..i18n import tr

LOG = logging.getLogger("controller")
AXES = "XYZ"
PROBE_LIMITS = {"travel": (1.0, 60.0), "feed": (5.0, 300.0), "slow_feed": (2.0, 60.0)}


class LinkError(RuntimeError):
    """The connection or the machine state is not trustworthy any more."""


class Cancelled(Exception):
    """The operator pressed "Anhalten": the operation ends, the session and the position stay valid."""

    def __init__(self):
        super().__init__(tr("Angehalten. Verbindung und Position bleiben erhalten, du kannst neu starten."))


def argument(value):
    if not math.isfinite(value):
        raise ValueError(tr("Nicht endlicher Befehlsparameter"))
    return f"{value:.5f}"


class ProgramCheckError(ValueError):
    """The written program does not match the original mapped by the correction."""


def write_aligned(loaded, linear, make, output_dir=None, beside_source=True, tolerance=0.03):
    """Write the aligned copy of ``loaded`` (``make(program, target)``) and check it point by point.

    Returns (new program, note). The file goes next to the original, or into ``output_dir`` when that
    folder is not writable (or beside_source is False). Every end point of the original, mapped by
    ``linear``, must appear in this order in the new program (replaced arcs only add points in
    between), and Z must stay as it was; otherwise the file is deleted and ProgramCheckError raised.
    Needs no machine: also used to align a further program with an earlier plate nulling."""
    source = loaded.path
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = f"{source.stem}-ausgerichtet-{stamp}{source.suffix or '.nc'}"
    beside_source = beside_source or output_dir is None
    output_dir = Path(output_dir) if output_dir else None
    if not beside_source:
        output_dir.mkdir(parents=True, exist_ok=True)
    target = (source.parent if beside_source else output_dir) / name
    note = ""
    try:
        rotated = make(loaded, target)
    except OSError as error:
        if output_dir is None or target.parent == output_dir:
            raise
        LOG.warning("Ordner der Originaldatei nicht beschreibbar (%s), weiche aus", error)
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / name
        rotated = make(loaded, target)
        note = (tr("Ordner der Originaldatei nicht beschreibbar ({}). Datei liegt deshalb im App-Ordner.").format(
                   source.parent))
    before, after = loaded.summary(), rotated.summary()
    (a, b), (c, d) = linear

    def mapped(point):
        return (a * point[0] + b * point[1], c * point[0] + d * point[1], point[2])

    ok = all(abs(before[key] - after[key]) <= tolerance for key in ("Z1", "MIN Z", "MAX Z"))
    ok = ok and math.dist(mapped((before["X1"], before["Y1"], 0))[:2], (after["X1"], after["Y1"])) <= tolerance
    new_points, index = rotated.points, 0
    for point in loaded.points:
        goal = mapped(point)
        while index < len(new_points) and math.dist(new_points[index], goal) > 0.001:
            index += 1
        if index == len(new_points):
            ok = False
            break
        index += 1
    if not ok:
        target.unlink(missing_ok=True)
        raise ProgramCheckError(tr("Programmverdrehung konnte nicht bestätigt werden"))
    LOG.info("Ausgerichtetes Programm geschrieben: %s", target)
    return rotated, note


def rotation_matrix(angle_ccw):
    r = math.radians(angle_ccw)
    return ((math.cos(r), -math.sin(r)), (math.sin(r), math.cos(r)))


class Controller:
    """Base of all controllers. ``can`` names the features the user interface may offer."""

    CAN = frozenset()        # of: move, jog, zero, probe, stream, inputs, switches, feed, rapid, spindle
    firmware = tr("Steuerung")
    time_scale = 1.0         # a simulator may run faster than real time
    gentle_stop = True       # STOPP during a program ends it at once and keeps the position

    def can(self, feature):
        return feature in self.CAN

    # -- wire level, provided by the firmware classes -------------------------------------------------
    def connect(self):
        raise NotImplementedError

    def status(self):
        """(state, machine position), state "Idle" when standing still."""
        raise NotImplementedError

    def send_move(self, targets, feed):
        """Straight move to machine coordinates, e.g. {"X": 10.0, "Y": 5.0}."""
        raise NotImplementedError

    def send_jog(self, delta, feed):
        raise NotImplementedError

    def send_zero(self, values):
        """The current point gets these work coordinates. Must update ``wco`` from the controller's answer."""
        raise NotImplementedError

    def send_probe(self, work_z, feed, deadline):
        """Probe down to work Z at most. Returns the machine position of the contact."""
        raise NotImplementedError

    def halt_now(self):
        """Stop moving as fast as the firmware allows. Called from any thread."""
        raise NotImplementedError

    def cancel_jog_now(self):
        """End a held jog. Called from any thread."""
        raise NotImplementedError

    def make_stream(self, sender):
        """Object that sends the sender's program: run(), pause(), resume(), stop(), stopping."""
        raise NotImplementedError

    def override(self, kind, step):
        """Change feed, rapid or spindle speed while running. step 0 = back to 100 %."""
        raise NotImplementedError

    # -- shared by all firmwares ----------------------------------------------------------------------
    def __init__(self, transport, title, *, timeout=2.0, move_timeout=60.0, output_dir=None, beside_source=True):
        self.transport = transport
        self.title = title
        self.timeout = timeout
        self.move_timeout = move_timeout
        self.output_dir = Path(output_dir) if output_dir else None
        self.lock = threading.RLock()
        self.abort = threading.Event()       # session locked
        self.cancel = threading.Event()      # end the current operation, the session stays usable
        self.checked = self.armed = self.relative = self.reset_seen = False
        self.moving = False
        self.jog_plan = None
        self.wco = (0.0, 0.0, 0.0)
        self.pins = set()
        self.version = None
        self.note = ""          # one line the operator should know about this connection
        self.loaded = self.output = None
        self.output_note = ""
        self.beside_source = beside_source or output_dir is None
        self.running = False     # a program is being streamed: no other command may be sent
        self.zeroed = set()      # axes whose work zero is known to fit the current machine position
        self.overrides = (100, 100, 100)
        self.settings = {}
        self.switch_side = {"X": -1, "Y": -1}     # on which side the end switches sit
        self.switch_tolerance = 0.3               # mm
        self.switches = {}       # work coordinates where the taught end switches trip, see endstops.py

    def stop(self):
        self.abort.set()
        self.cancel.set()        # everything that waits for "Anhalten" ends as well
        self.checked = self.armed = False
        if self.moving:
            try:
                self.halt_now()
                LOG.warning("Vorschub-Halt gesendet")
            except Exception:
                LOG.exception("Vorschub-Halt konnte nicht gesendet werden")

    def halt(self):
        """End only the current operation. Called from any thread; whatever drives or waits polls ``cancel``."""
        self.cancel.set()
        if self.moving:
            try:
                self.cancel_jog_now()        # at once, _wait_idle repeats it until the machine stands
            except Exception:
                LOG.exception("Anhalten konnte nicht gesendet werden")
                self.stop()

    def check_cancel(self):
        """Every routine calls this before it moves and while it waits."""
        if self.abort.is_set():
            raise LinkError(tr("STOPP gedrückt. Neu verbinden und neu nullen."))
        if self.cancel.is_set():
            raise Cancelled()

    def pause(self, seconds):
        """Sleep that ends with "Anhalten" or STOPP."""
        self.cancel.wait(seconds)
        self.check_cancel()

    def ready_again(self):
        """Before the next operation. A locked session stays locked."""
        if not self.abort.is_set():
            self.cancel.clear()

    def close(self):
        self.stop()
        self.transport.close()

    def _fail(self, message):
        LOG.error(message)
        self.stop()
        raise LinkError(message)

    def _guard(self):
        if self.abort.is_set():
            raise LinkError(tr("Sitzung gesperrt. Neu verbinden."))

    def position(self):
        with self.lock:
            _, machine = self.status()
            if not self.relative:
                return machine
            return tuple(m - o for m, o in zip(machine, self.wco))

    def stable_position(self, tolerance=0.01, *, quick=False):
        with self.lock:
            state, _ = self.status()
            if state != "Idle":
                self._fail(tr("Maschine nicht im Stillstand ({})").format(state))
            first = self.position()
            if quick:                        # by hand: "Idle" is enough, waiting only makes jogging sluggish
                return first
            time.sleep(0.10)
            second = self.position()
            if math.dist(first, second) > tolerance:
                self._fail(tr("Position instabil. Messung oder Fahrt abgebrochen."))
            return second

    def arm(self):
        if not self.checked or self.abort.is_set():
            raise LinkError(tr("Erst einen erfolgreichen Lesetest durchführen"))
        self.stable_position()
        self.armed = True

    def expect_position(self, expected, tolerance=0.03, *, quick=False):
        current = self.stable_position(quick=quick)
        if math.dist(current, expected) > tolerance:
            self._fail(tr("Sollposition {}, gemessen {}. Sitzung gesperrt.").format(expected, current))
        return current

    def _write(self, line, timeout=None):
        """Send a line that moves the machine or changes it. Only after "Fahren freigeben"."""
        if not self.armed:
            raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
        return self._command(line, timeout)

    def _motion_timeout(self, distance, feed):
        """Waiting time for one move: the setting, but never shorter than the travel time plus reserve.

        A fixed 30 s cut long slow moves (e.g. 330 mm at 400 mm/min to the workpiece zero) in half."""
        travel = abs(float(distance)) / float(feed) * 60.0 if feed > 0 else 0.0
        return max(self.move_timeout, travel * 1.5 + 5.0)

    def _wait_idle(self, timeout=None):
        deadline = time.monotonic() + (timeout or self.move_timeout)
        while time.monotonic() < deadline:
            cancelled = self.cancel.is_set() and not self.abort.is_set()
            if cancelled:                    # again each time: the move may not have started before
                self.cancel_jog_now()
            state, _ = self.status()
            if state == "Idle":
                if cancelled:
                    raise Cancelled()
                return
            if state not in ("Run", "Jog"):
                self._fail(tr("Fahrt unterbrochen ({})").format(state))
            time.sleep(0.05)
        self._fail(tr("Fahrt nicht rechtzeitig beendet"))

    def _go(self, targets, distance, feed, *, delta=False):
        """Straight move to machine coordinates (or by ``delta``), ends when the machine stands. "Anhalten" ends
        it early: every firmware must slow down properly then, so that no steps are lost."""
        self.check_cancel()
        self.moving = True
        try:
            (self.send_jog if delta else self.send_move)(targets, feed)
            self._wait_idle(self._motion_timeout(distance, feed))
        finally:
            self.moving = False

    def move_machine(self, axis, target, limits, feed):
        with self.lock:
            if self.relative:
                raise ValueError(tr("Einzelfahrten nur vor dem Ausrichten"))
            current = self.stable_position()
            if axis == "Z" and target == limits.clearance and current[2] >= target:
                return current
            index = AXES.index(axis)
            expected = list(current)
            expected[index] = target
            limits.check_move(current, expected)
            if not 0 < feed <= limits.max_feed:
                raise ValueError(tr("Vorschub außerhalb der freigegebenen Grenzen"))
            self._go({axis: target}, target - current[index], feed)
            return self.expect_position(tuple(expected))

    def _jog_target(self, delta, feed, limits, max_step, quick=False):
        if not self.armed:
            raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
        if set(delta) - set(AXES) or not delta or not all(math.isfinite(v) for v in delta.values()):
            raise ValueError(tr("Ungültige Tipprichtung"))
        if not 0 < math.sqrt(sum(v * v for v in delta.values())) <= max_step:
            raise ValueError(tr("Tippschritt ungültig (höchstens {:g} mm)").format(max_step))
        if not 0 < feed <= (limits.max_feed if limits else 3000):
            raise ValueError(tr("Vorschub außerhalb der freigegebenen Grenzen"))
        current = self.stable_position(quick=quick)
        expected = [c + delta.get(axis, 0.0) for axis, c in zip(AXES, current)]
        return current, expected

    def _inside(self, point, limits):
        return limits is None or self.relative or all(
            a + limits.margin <= x <= b - limits.margin for a, x, b in zip(limits.minimum, point, limits.maximum))

    def jog(self, axis, distance, feed, limits=None):
        """Operator jog by a fixed distance ($J), read back afterwards."""
        return self.jog_step({axis: distance}, feed, limits)

    def jog_step(self, delta, feed, limits=None, *, quick=False):
        """Fixed step in one or more axes (diagonal), then read back."""
        with self.lock:
            _, expected = self._jog_target(delta, feed, limits, 100, quick)
            if not self._inside(expected, limits):
                raise ValueError(tr("Ziel liegt außerhalb des freigegebenen Fahrbereichs"))
            self._go(delta, math.sqrt(sum(v * v for v in delta.values())), feed, delta=True)
            return self.expect_position(tuple(expected), quick=quick)

    JOG_LEAD = 1.0       # s of travel queued ahead while a jog button is held

    JOG_TICK = 0.1       # s between two keep-alive calls while a button is held
    JOG_PIECE = 0.2      # s of travel, shortest piece that is added

    def _jog_room(self, start, unit, limits):
        distance = math.inf
        if limits is not None and not self.relative:
            for axis, value in unit.items():
                index = AXES.index(axis)
                room = (limits.maximum[index] - limits.margin - start[index] if value > 0
                        else start[index] - limits.minimum[index] - limits.margin)
                distance = min(distance, room / abs(value))
        return distance

    def _reachable(self, unit, feed):
        """GRBL slows down to the axis limits $110 to $112 by itself. Counting with more would queue ever more."""
        limits = [self.settings.get(110 + AXES.index(axis), 0) / abs(value) for axis, value in unit.items() if value]
        return min([feed, *(limit for limit in limits if limit > 0)])

    def _jog_segment(self, length):
        plan = self.jog_plan
        length = min(length, self._jog_room(plan["end"], plan["unit"], plan["limits"]))
        if length <= 0.01:
            return False
        self.send_jog({axis: value * length for axis, value in plan["unit"].items()}, plan["feed"])
        plan["until"] = (max(plan["until"], time.monotonic())
                         + length / plan["feed"] * 60.0 * self.time_scale)
        plan["end"] = [e + plan["unit"].get(axis, 0.0) * length for axis, e in zip(AXES, plan["end"])]
        return True

    def jog_start(self, direction, feed, limits=None, reach=None):
        """Continuous jog while a button is held. Only about JOG_LEAD seconds of travel are queued in the
        controller; jog_continue fills up by the clock, so a late call does not make the travel stutter. Released (jog_stop) or no keep-alive
        any more (app frozen, focus lost): the machine stops within about a second."""
        with self.lock:
            length = math.sqrt(sum(v * v for v in direction.values()))
            if not length:
                raise ValueError(tr("Ungültige Tipprichtung"))
            unit = {axis: value / length for axis, value in direction.items()}
            current, _ = self._jog_target({a: v * 0.001 for a, v in unit.items()}, feed, limits, 100, True)
            feed = self._reachable(unit, float(feed))
            self.jog_plan = {"unit": unit, "feed": feed, "limits": limits, "end": list(current), "until": 0.0}
            if self._jog_room(current, unit, limits) <= 0.01:
                self.jog_plan = None
                raise ValueError(tr("Rand des freigegebenen Fahrbereichs erreicht"))
            first = max(feed / 60.0 * self.JOG_LEAD, 0.5) if reach is None else float(reach)
            self.moving = True
            try:
                self._jog_segment(first)
            except Exception:
                self.moving = False
                self.jog_plan = None
                raise

    def jog_continue(self):
        """Keep-alive while held: fill up what is queued. False when nothing more may be sent."""
        if not self.lock.acquire(timeout=0.05):
            return True  # busy with a reading, try again on the next tick
        try:
            if not self.moving or getattr(self, "jog_plan", None) is None or self.abort.is_set():
                return False
            queued = max(0.0, self.jog_plan["until"] - time.monotonic()) / self.time_scale
            missing = self.JOG_LEAD - queued
            if missing < self.JOG_PIECE:
                return True
            return self._jog_segment(max(self.jog_plan["feed"] / 60.0 * missing, 0.05))
        finally:
            self.lock.release()

    def jog_stop(self):
        """Cancel a running jog (0x85), wait for standstill and read back."""
        with self.lock:
            try:
                if not self.abort.is_set():
                    self.cancel_jog_now()
                    self._wait_idle()
            finally:
                self.moving = False
                self.jog_plan = None
            return self.stable_position(quick=True)

    def move_xy(self, target, feed, limits=None):
        """Straight XY move at the current Z in machine coordinates (camera travel), read back."""
        with self.lock:
            if self.relative:
                raise ValueError(tr("Kamerafahrten nur vor dem Ausrichten"))
            if not self.armed:
                raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
            if not all(math.isfinite(v) for v in target) or not 0 < feed <= (limits.max_feed if limits else 3000):
                raise ValueError(tr("Ungültiges Fahrziel oder Vorschub"))
            current = self.stable_position()
            expected = (float(target[0]), float(target[1]), current[2])
            if not self._inside(expected, limits):
                raise ValueError(tr("Ziel liegt außerhalb des freigegebenen Fahrbereichs"))
            if math.dist(current[:2], expected[:2]) > 1500:
                raise ValueError(tr("Fahrweg unplausibel lang"))
            self._go({"X": expected[0], "Y": expected[1]}, math.dist(current[:2], expected[:2]), feed)
            return self.expect_position(expected)

    def set_work_position(self, expected_before, values):
        """Set G54 so that the current point gets the given work coordinates (G10 L20 P1)."""
        with self.lock:
            self.expect_position(expected_before)
            expected = tuple(values.get(axis, current) for axis, current in zip(AXES, expected_before))
            if not values:
                raise ValueError(tr("Keine Achsen zum Setzen angegeben"))
            self.send_zero(values)
            if {"X", "Y"} & set(values):
                self.switches = {}       # they were taught for the old zero
            position = self.expect_position(expected)
            self.zeroed |= {axis for axis in AXES if axis in values}
            return position

    def zero_axes(self, values):
        """Operator zero on the sender page: the current point gets these work coordinates, e.g. {"X": 0}.

        Works in machine and in work display, checked against the read-back offset."""
        with self.lock:
            if not values or set(values) - set(AXES) or not all(math.isfinite(v) for v in values.values()):
                raise ValueError(tr("Keine Achsen zum Nullen angegeben"))
            self.stable_position()
            self.send_zero(values)
            if {"X", "Y"} & set(values):
                self.switches = {}       # they were taught for the old zero
            _, machine = self.status()
            for index, axis in enumerate(AXES):
                if axis in values and abs(machine[index] - self.wco[index] - values[axis]) > 0.01:
                    self._fail(tr("Nullpunkt {} wurde von der Steuerung nicht übernommen").format(axis))
            self.zeroed |= set(values)
            return self.position()

    def leave_relative(self):
        """Back to machine coordinates. Only the display changes, GRBL itself is not touched."""
        with self.lock:
            self.relative = False
            return self.stable_position()

    def check_zero(self, height, feed, feed_z):
        """Drive over X0/Y0 for a visual check."""
        return self.go_over((0.0, 0.0), height, feed, feed_z)

    def go_over(self, place, height, feed, feed_z):
        """Z up to at least ``height`` (work), then XY over ``place`` (work)."""
        with self.lock:
            if self.zeroed != set(AXES):
                raise ValueError(tr("Erst X, Y und Z nullen"))
            self.stable_position()
            _, machine = self.status()
            rise = height - (machine[2] - self.wco[2])
            if rise > 0.01:
                self.jog_step({"Z": rise}, feed_z)
            return self.move_to_work_xy(place, feed)

    def prepare_relative(self):
        with self.lock:
            absolute = self.stable_position()
            if not self.armed:
                raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
            self.relative = True
            return absolute, self.stable_position()

    def program(self):
        if self.output is None and self.loaded is None:
            raise LinkError(tr("Kein Programm geladen"))
        return (self.output or self.loaded).summary()

    def load_program(self, path):
        if not self.armed:
            raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
        try:
            self.loaded, self.output = Program(path), None
        except (ProgramError, UnicodeDecodeError) as error:
            raise ValueError(tr("CNC-Programm nicht verwendbar: {}").format(error)) from error
        return self.program()

    def rotate_program(self, angle_clockwise, baseline, tolerance=0.03):
        """Write the rotated copy that the sender runs."""
        radians = math.radians(-angle_clockwise)
        rotation = ((math.cos(radians), -math.sin(radians)), (math.sin(radians), math.cos(radians)))
        return self._write_program(baseline, tolerance, rotation,
                                   lambda program, target: program.rotated(-angle_clockwise, target))

    def transform_program(self, linear, baseline, tolerance=0.03):
        """With cross D: write the copy mapped by the 2×2 matrix (rotation, stretch, skew), arcs as lines."""
        return self._write_program(baseline, tolerance, linear,
                                   lambda program, target: program.transformed(linear, target))

    def _write_program(self, baseline, tolerance, linear, make):
        with self.lock:
            if not self.armed:
                raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
            if self.loaded is None:
                raise LinkError(tr("Kein Programm geladen"))
            before = self.loaded.summary()
            if any(abs(before[key] - baseline[key]) > tolerance for key in baseline):
                self._fail(tr("Programm hat sich seit der Prüfung geändert"))
            try:
                self.output, self.output_note = write_aligned(self.loaded, linear, make, self.output_dir,
                                                              self.beside_source, tolerance)
            except ProgramCheckError as error:
                self._fail(str(error))
            return self.output.summary()

    def probe_triggered(self):
        """True while GRBL reports the probe pin as active (Pn:P)."""
        with self.lock:
            self.status()
            return "P" in self.pins

    def probe_z(self, travel=30.0, feed=100.0, slow_feed=20.0, backoff=1.5):
        """Probe straight down onto the sensor: fast, back off, slow again, then return to the start height.

        Only Z moves. The search uses G38.2 in G90 with a work-coordinate target computed from the
        read-back offset, so no modal G91 is left behind if GRBL raises an alarm. Returns the machine Z
        of the slow contact.
        """
        for key, value in (("travel", travel), ("feed", feed), ("slow_feed", slow_feed)):
            low, high = PROBE_LIMITS[key]
            if not (math.isfinite(value) and low <= value <= high):
                raise ValueError(tr("Antastwert {} außerhalb {:g} bis {:g}").format(key, low, high))
        if slow_feed > feed:
            raise ValueError(tr("Langsamer Vorschub darf nicht größer sein als der schnelle"))
        with self.lock:
            if self.relative:
                raise ValueError(tr("Antasten nur vor dem Ausrichten (Maschinenkoordinaten)"))
            if not self.armed:
                raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
            start = self.stable_position()
            if self.probe_triggered():
                raise ValueError(tr("Sensor meldet schon Kontakt. Fräser hochfahren oder Einstellung "
                                    "Öffner/Schließer prüfen."))
            wz = self.wco[2]

            def search(from_z, distance, rate):
                target = from_z - distance - wz  # work Z of the lowest allowed point
                deadline = time.monotonic() + distance / rate * 60 + 10
                self.check_cancel()
                self.moving = True
                try:
                    hit = self.send_probe(target, rate, deadline)
                finally:
                    self.moving = False
                return hit[2]

            first = search(start[2], travel, feed)
            here = self.stable_position()
            if abs(here[2] - first) > 0.2:
                self._fail(tr("Position nach dem Antasten ({:.3f}) passt nicht zur Kontaktstelle ({:.3f})").format(
                              here[2], first))
            self.jog_step({"Z": backoff}, max(feed, 100.0))
            if self.probe_triggered():
                self._fail(tr("Sensor löst nach dem Freifahren nicht. Sensor klemmt oder ist falsch eingestellt."))
            second = search(first + backoff, backoff + 1.0, slow_feed)
            if abs(second - first) > 0.3:
                self.jog_step({"Z": max(0.5, start[2] - self.stable_position()[2])}, max(feed, 100.0))
                self._fail(tr("Zwei Antastungen weichen {:.3f} mm ab. Sensor oder Fräser prüfen.").format(
                              abs(second - first)))
            rise = start[2] - self.stable_position()[2]
            if rise > 0.01:
                self.jog_step({"Z": rise}, max(feed, 100.0))
            LOG.info("Sensor angetastet: Maschinen-Z %.3f (schnell %.3f)", second, first)
            return second

    def move_to_work_xy(self, target, feed):
        """After G54 is set: drive XY (current Z, machine coordinates) to the given work XY, read back.

        Used to park the spindle over the workpiece zero, so that the operator can check in gSender that
        X/Y show 0 there, or zero them there if GRBL restarted when gSender connected."""
        with self.lock:
            if not self.armed:
                raise LinkError(tr("Schreib- und Fahrfreigabe fehlt"))
            if not all(math.isfinite(v) for v in target) or not 0 < feed <= 3000:
                raise ValueError(tr("Ungültiges Fahrziel oder Vorschub"))
            state, machine = self.status()
            if state != "Idle":
                self._fail(tr("Maschine nicht im Stillstand ({})").format(state))
            goal = (self.wco[0] + float(target[0]), self.wco[1] + float(target[1]))
            if math.dist(machine[:2], goal) > 1500:
                raise ValueError(tr("Fahrweg unplausibel lang"))
            self._go({"X": goal[0], "Y": goal[1]}, math.dist(machine[:2], goal), feed)
            _, after = self.status()
            if math.dist(after[:2], goal) > 0.03:
                self._fail(tr("Sollposition {}, gemessen {}. Sitzung gesperrt.").format(goal, after[:2]))
            return self.position()
