"""Controllers the app cannot move itself: the operator drives, the app says where to and calculates.

``operator(request)`` is set by the window. It shows the request to the operator, is called from the worker
thread and returns None when the operator cancels. Requests (``kind``):

* "position": which X/Y/Z does the controller show? Returns the three numbers.
* "move": drive to ``target`` ({"X": .., "Y": ..}, as shown by the controller), then confirm.
* "zero": drive to ``target`` and set these axes to zero there, then confirm.
"""
import logging
import math

from .base import AXES, Controller, LinkError

LOG = logging.getLogger("attended")
STEP = 2     # decimals an operator can type and a controller shows


class Attended(Controller):
    """Any other controller (Mach3, LinuxCNC, UCCNC, …): positions are typed in."""
    CAN = frozenset({"move", "zero"})
    firmware = "Andere Steuerung"
    attended = True
    live_position = False

    def __init__(self, transport=None, title="Andere Steuerung", **kwargs):
        super().__init__(transport, title, **kwargs)
        self.operator = None
        self.shown = None         # what the controller shows now, None = ask again
        self.last = (0.0, 0.0, 0.0)

    def close(self):
        self.stop()
        if self.transport is not None:
            self.transport.close()

    def halt_now(self):
        """The app never moves these machines."""

    cancel_jog_now = halt_now

    # -- operator --------------------------------------------------------------------------------
    def _ask(self, **request):
        self._guard()
        answer = self.operator(request) if self.operator else None
        self._guard()
        if answer is None:
            raise ValueError("Abgebrochen")
        return answer

    def begin_operation(self):
        self.shown = None

    def read_display(self):
        """The numbers on the controller's display."""
        if self.shown is None:
            values = self._ask(kind="position", last=self.last)
            self.shown = tuple(float(value) for value in values)
            if len(self.shown) != 3 or not all(map(math.isfinite, self.shown)):
                raise ValueError("Position unvollständig")
            self.last = self.shown
        return self.shown

    def arrived(self, target):
        """Called after the operator has confirmed. True when the machine stands there."""
        self.shown = self.last = tuple(target.get(axis, value) for axis, value in zip(AXES, self.read_display()))
        return True

    # -- controller interface ----------------------------------------------------------------------
    def connect(self):
        self.shown = None
        self.wco = (0.0, 0.0, 0.0)
        self.read_display()
        self.checked = True
        return self.position()

    def status(self):
        self._guard()
        return "Idle", tuple(value + offset for value, offset in zip(self.read_display(), self.wco))

    def arm(self):
        if not self.checked or self.abort.is_set():
            raise LinkError("Erst verbinden")
        self.armed = True

    def _drive(self, kind, target, **extra):
        target = {axis: round(value, STEP) for axis, value in target.items()}
        note = ""
        while True:
            self._ask(kind=kind, target=target, note=note, **extra)
            if self.arrived(target):
                return
            shown = self.read_display()
            note = "Die Anzeige steht noch auf " + " ".join(
                f"{axis} {shown[AXES.index(axis)]:.2f}" for axis in target) + "."

    def move_xy(self, target, feed, limits=None):
        with self.lock:
            if self.relative:
                raise ValueError("Kamerafahrten nur vor dem Ausrichten")
            if not self.armed:
                raise LinkError("Schreib- und Fahrfreigabe fehlt")
            current = self.stable_position()
            goal = (float(target[0]), float(target[1]), current[2])
            if not all(math.isfinite(value) for value in goal) or math.dist(current, goal) > 1500:
                raise ValueError("Ungültiges Fahrziel")
            if not self._inside(goal, limits):
                raise ValueError("Ziel liegt außerhalb des freigegebenen Fahrbereichs")
            shown = [value - offset for value, offset in zip(goal, self.wco)]
            now = self.read_display()
            if math.dist(shown[:2], now[:2]) > 0.006:
                self._drive("move", dict(zip("XY", shown)))
            return self.stable_position()

    def set_work_position(self, expected_before, values):
        """The operator drives to the place that becomes zero and zeroes the axes there."""
        with self.lock:
            if not self.armed:
                raise LinkError("Schreib- und Fahrfreigabe fehlt")
            if not values:
                raise ValueError("Keine Achsen zum Setzen angegeben")
            shown = self.read_display()
            target = {axis: shown[AXES.index(axis)] - value for axis, value in values.items()}
            sideways = {axis: value for axis, value in target.items() if axis != "Z"}
            if sideways:
                self._drive("zero", sideways)
                self.zeroed_at(sideways)
            if "Z" in target:
                self._ask(kind="zero_z", target={"Z": round(target["Z"], STEP)}, note="")
                self.zeroed_at({"Z": round(target["Z"], STEP)})
            self.zeroed |= set(values)
            return self.position()

    def zeroed_at(self, target):
        """The display now counts from ``target``."""
        shown = self.last
        self.wco = tuple(offset + round(target.get(axis, 0.0), STEP) for axis, offset in zip(AXES, self.wco))
        self.shown = self.last = tuple(0.0 if axis in target and axis != "Z" else value - target.get(axis, 0.0)
                                       for axis, value in zip(AXES, shown))

    def move_to_work_xy(self, target, feed):
        with self.lock:
            shown = self.read_display()
            if math.dist(shown[:2], target) > 0.006:
                self._drive("move", dict(zip("XY", (float(value) for value in target))))
            return self.position()

    def move_machine(self, axis, target, limits, feed):
        raise ValueError("Diese Steuerung bewegst du selbst")

    jog = jog_step = jog_start = probe_z = zero_axes = check_zero = move_machine
