"""Line-level GRBL 1.1h simulator for tests and the --demo mode.

Fixed app commands ($J, G38.2, G10) work as before, advancing with every status poll. Program lines
run in real time (divided by ``speedup``) through a 15 block planner: "ok" comes late when it is full, as
on the real controller, and the receive buffer is counted so that tests notice an overrun."""
import math
import re
import time
from collections import deque


class GrblSimulator:
    title = "GRBL-Simulator"

    def __init__(self, *, reset_on_open=False):
        self.machine = {"X": 100.0, "Y": 100.0, "Z": 35.0}
        self.g54 = {"X": 0.0, "Y": 0.0, "Z": 0.0}
        self.g92 = {"X": 0.0, "Y": 0.0, "Z": 0.0}
        self.state = "Idle"
        self.pending = None
        self.polls = 0
        self.commands = []
        self.failure = None
        self.closed = False
        self.sensor_z = None      # machine Z where the tool touches the sensor (None: nothing below)
        self.sensor_pressed = False
        self.probe_rate = None    # mm per second while probing, None = done at once
        self.probe_goal = None    # machine Z while a slow G38.2 runs
        self.speedup = 1.0
        self.blocks = deque()     # planned moves: [target, seconds left, seconds total, start]
        self.waiting = deque()    # received lines not yet executed (receive buffer)
        self.max_used = 0         # most bytes ever held in the receive buffer
        self.last = time.monotonic()
        self.held = False
        self.modal = {"motion": "G0", "absolute": True, "feed": 0.0}
        self.override = {"feed": 100, "rapid": 100, "spindle": 100}
        self.start_button = False # push button on the limit input ``button_pin`` (Pn:Z)
        self.button_pin = "Z"
        self.settings = {5: 0, 6: 0, 10: 1, 20: 0, 21: 0, 22: 0, 120: 100, 121: 100}
        self.switches = {}        # end switches: {"X": machine position where it trips}
        self.switch_side = {"X": -1, "Y": -1}   # 1 = on the plus side
        self.lost = {"X": 0.0, "Y": 0.0}   # real carriage = reported position + lost
        self.glitch = 0           # number of status reports with a false Pn:X
        self.jog_rate = 0.0       # mm per status report while a jog runs with switches fitted
        self.fail_at = None       # (number of the program line, "alarm" | "error" | "restart" | "silent" | "lost")
        self.received = 0
        self.silent = False
        self.out = deque(["", "Grbl 1.1h ['$' for help]"] if reset_on_open else [])

    def close(self):
        self.closed = True

    def write(self, data):
        if self.closed:
            raise OSError("Port geschlossen")
        text = data.decode("latin-1")
        if self.silent:
            return
        self._advance()
        if len(data) == 1 and self._realtime(data):
            return
        if text == "?":
            self._status()
            return
        if data == b"\x85":
            self.commands.append("JOGCANCEL")
            if self.state == "Jog" and self.pending:
                for axis, target in ({} if self.switches else self.pending).items():  # stop halfway
                    self.machine[axis] += (target - self.machine[axis]) / 2
                self.pending, self.state = None, "Idle"
            return
        if text == "!":
            self.commands.append("!")
            if self.state == "Jog":                            # any hold ends a jog
                self.pending, self.state = None, "Idle"
                return
            if self.probe_goal is not None:
                self.state = "Hold:0"
                return
            if self.state in ("Run", "Idle") or self.blocks:   # GRBL also holds when idle
                self.state, self.held = "Hold:0", True
            return
        line = text.strip()
        self.commands.append(line)
        if self.blocks or self.waiting or self._is_program(line):
            self.waiting.append(line)
            self.max_used = max(self.max_used, sum(len(item) + 1 for item in self.waiting))
            self._advance()
            return
        if self.failure:
            failure, self.failure = self.failure, None
            if failure == "disconnect":
                raise OSError("Simulierte Verbindungsunterbrechung")
            if failure == "invalid":
                self.out.append("error:20")
            return  # timeout: no answer
        self._execute(line)

    def readline(self, timeout):
        self._advance()
        if not self.out and (self.blocks or self.waiting):
            time.sleep(min(timeout, 0.002))
            self._advance()
        return self.out.popleft() if self.out else None

    # -- program lines ---------------------------------------------------------------------------
    APP = re.compile(r"\$|G10 |G38")

    def _is_program(self, line):
        return not self.failure and self.APP.match(line.upper()) is None

    def _realtime(self, data):
        code = data[0]
        if data == b"~":
            self.commands.append("~")
            if self.held:
                self.held = False
                self.state = "Run" if self.blocks else "Idle"
                self.last = time.monotonic()
            return True
        if data == b"\x18":
            self.commands.append("RESET")
            moving = bool(self.blocks) and not self.held
            self.blocks.clear()
            self.waiting.clear()
            moving = moving or self.probe_goal is not None and self.state == "Run"
            self.held, self.pending, self.probe_goal = False, None, None
            if moving:
                self.out.append("ALARM:3")
            self.state = "Alarm" if moving else "Idle"
            self.modal = {"motion": "G0", "absolute": True, "feed": 0.0}
            self.override = {"feed": 100, "rapid": 100, "spindle": 100}
            self.out.extend(["", "Grbl 1.1h ['$' for help]"])
            return True
        for kind, base in (("feed", 0x90), ("spindle", 0x99)):
            if base <= code <= base + 4:
                step = (None, 10, -10, 1, -1)[code - base]
                value = 100 if step is None else self.override[kind] + step
                self.override[kind] = max(10, min(200, value))
                return True
        if 0x95 <= code <= 0x97:
            self.override["rapid"] = (100, 50, 25)[code - 0x95]
            return True
        return False

    def _advance(self):
        """Run planned moves for the time passed and execute waiting lines while the planner has room."""
        now = time.monotonic()
        spare = (now - self.last) * self.speedup
        self.last = now
        if self.probe_goal is not None and self.state == "Run":
            self.machine["Z"] -= spare * self.probe_rate
            if self.sensor_z is not None and self.machine["Z"] <= self.sensor_z or self.machine["Z"] <= self.probe_goal:
                goal, self.probe_goal, self.state = self.probe_goal, None, "Idle"
                self._probe_end(goal)
        while self.blocks and not self.held and spare > 0:
            block = self.blocks[0]
            speed = self.override["rapid" if block[4] else "feed"] / 100
            step = min(block[1], spare * speed)
            block[1] -= step
            spare -= step / speed
            ratio = 1.0 if block[1] <= 1e-9 else 1 - block[1] / block[2]
            for axis in "XYZ":
                self.machine[axis] = block[3][axis] + (block[0][axis] - block[3][axis]) * ratio
            if ratio == 1.0:
                self.blocks.popleft()
                if not self.blocks and self.state == "Run":
                    self.state = "Idle"
        while self.waiting and len(self.blocks) < 15 and not self.silent:
            if self.held and not self.blocks:
                break                          # M0
            self._program_line(self.waiting.popleft())

    def _program_line(self, line):
        self.received += 1
        if self.fail_at and self.fail_at[0] == self.received:
            kind = self.fail_at[1]
            if kind == "error":
                self.out.append("error:20")
                return
            if kind == "alarm":
                self.blocks.clear()
                self.waiting.clear()
                self.state = "Alarm"
                self.out.append("ALARM:1")
                return
            if kind == "restart":
                self.blocks.clear()
                self.waiting.clear()
                self.machine = {"X": 0.0, "Y": 0.0, "Z": 0.0}
                self.state = "Idle"
                self.out.extend(["", "Grbl 1.1h ['$' for help]"])
                return
            if kind == "silent":
                self.silent = True
                return
            if kind == "lost":                 # line swallowed on the wire but acknowledged
                self.out.append("ok")
                return
        words = re.findall(r"([A-Z])([+-]?[\d.]+)", line.upper())
        if "".join(f"{l}{v}" for l, v in words) != line.upper().replace(" ", ""):
            self.out.append("error:20")
            return
        target = dict(self.blocks[-1][0] if self.blocks else self.machine)
        moved = False
        for letter, value in words:
            code = f"{letter}{float(value):g}"
            if code in ("G0", "G1", "G2", "G3"):
                self.modal["motion"] = code
            elif code in ("G90", "G91"):
                self.modal["absolute"] = code == "G90"
            elif letter == "F":
                self.modal["feed"] = float(value)
        for letter, value in words:
            if letter in "XYZ":
                moved = True
                target[letter] = (float(value) + self._wco()[letter] if self.modal["absolute"]
                                  else target[letter] + float(value))
        rapid = self.modal["motion"] == "G0"
        if moved:
            if not rapid and not self.modal["feed"]:
                self.out.append("error:22")
                return
            start = dict(self.blocks[-1][0] if self.blocks else self.machine)
            seconds = max(math.dist(list(start.values()), list(target.values()))
                          / (2400 if rapid else self.modal["feed"]) * 60, 1e-6)
            self.blocks.append([target, seconds, seconds, start, rapid])
            if not self.held:
                self.state = "Run"
        if "M0" in [f"{l}{float(v):g}" for l, v in words]:
            self.held, self.state = True, "Hold:0"
        self.out.append("ok")

    def _wco(self):
        return {axis: self.g54[axis] + self.g92[axis] for axis in "XYZ"}

    def _status(self):
        if self.pending and self.state == "Jog" and self.switches:
            for axis, target in list(self.pending.items()):
                gap = target - self.machine[axis]
                self.machine[axis] += math.copysign(min(abs(gap), self.jog_rate), gap)
            if all(abs(self.machine[a] - t) < 1e-9 for a, t in self.pending.items()):
                self.pending, self.state = None, "Idle"
        elif self.pending and self.state in ("Run", "Jog"):
            self.polls += 1
            if self.polls >= 2:
                self.machine.update(self.pending)
                self.pending, self.state = None, "Idle"
        mpos = ",".join(f"{self.machine[a]:.3f}" for a in "XYZ")
        wco = ",".join(f"{self._wco()[a]:.3f}" for a in "XYZ")
        active = "P" if self.sensor_pressed or (self.sensor_z is not None
                                                and self.machine["Z"] <= self.sensor_z + 1e-6) else ""
        pressed = {axis for axis, place in self.switches.items()
                   if (self.machine[axis] + self.lost[axis] - place) * self.switch_side[axis] >= 0}
        if self.start_button:
            pressed.add(self.button_pin)
        if self.glitch:
            pressed.add("X")
            self.glitch -= 1
        active += "".join(sorted(pressed))
        pins = f"|Pn:{active}" if active else ""
        overrides = "|Ov:" + ",".join(str(self.override[key]) for key in ("feed", "rapid", "spindle"))
        feed = self.modal["feed"] if self.blocks and not self.held else 0
        self.out.append(f"<{self.state}|MPos:{mpos}|FS:{feed:g},0|WCO:{wco}{pins}{overrides}>")

    def _probe_end(self, target):
        if self.sensor_z is None or self.sensor_z < target:
            self.machine["Z"] = target
            self.out.extend(["ALARM:5"])
        else:
            self.machine["Z"] = self.sensor_z
            place = ",".join(f"{self.machine[a]:.3f}" for a in "XYZ")
            self.out.extend([f"[PRB:{place}:1]", "ok"])

    def _execute(self, line):
        upper = line.upper()
        if upper == "$I":
            self.out.extend(["[VER:1.1h.20190825:]", "[OPT:V,15,128]", "ok"])
        elif upper == "$G":
            self.out.extend(["[GC:G0 G54 G17 G21 G90 G94 M5 M9 T0 F0 S0]", "ok"])
        elif upper == "$$":
            self.out.extend([f"${number}={value}" for number, value in self.settings.items()] + ["ok"])
        elif upper == "$#":
            fmt = lambda values: ",".join(f"{values[a]:.3f}" for a in "XYZ")
            self.out.extend([f"[G54:{fmt(self.g54)}]", "[G55:0.000,0.000,0.000]", f"[G92:{fmt(self.g92)}]",
                             "[TLO:0.000]", "[PRB:0.000,0.000,0.000:0]", "ok"])
        elif match := re.fullmatch(r"\$J=G53 G90 G21 ((?:[XYZ][+-]?[\d.]+ ?)+) F[\d.]+", upper):
            self.pending = {axis: float(value) for axis, value in re.findall(r"([XYZ])([+-]?[\d.]+)", match.group(1))}
            self.state, self.polls, self.jog_rate = "Jog", 0, 1e9
            self.out.append("ok")
        elif match := re.fullmatch(r"\$J=G91 G21 ((?:[XYZ][+-]?[\d.]+)+) F([\d.]+)", upper):
            self.pending = {axis: self.machine[axis] + float(value)
                            for axis, value in re.findall(r"([XYZ])([+-]?[\d.]+)", match.group(1))}
            feed = float(match.group(2))
            self.jog_rate = feed / 60 * 0.02 if feed <= 800 else 1e9   # 50 reports per second, long trips at once
            self.state, self.polls = "Jog", 0
            self.out.append("ok")
        elif match := re.fullmatch(r"G38\.2 Z([+-]?[\d.]+) F[\d.]+", upper):
            target = float(match.group(1)) + self._wco()["Z"]
            if self.sensor_z is not None and self.machine["Z"] <= self.sensor_z:
                self.out.append("ALARM:4")
            elif self.probe_rate:
                self.probe_goal, self.state = target, "Run"
            else:
                self._probe_end(target)
        elif match := re.fullmatch(r"G10 L20 P1 ((?:[XYZ][+-]?[\d.]+)+)", upper):
            for axis, value in re.findall(r"([XYZ])([+-]?[\d.]+)", match.group(1)):
                self.g54[axis] = self.machine[axis] - self.g92[axis] - float(value)
            self.out.append("ok")
        else:
            self.out.append("error:20")
