"""Line-level Marlin 2 simulator for tests: numbered lines, resend requests, a 16 block planner, M400."""
import math
import re
import time
from collections import deque

WORD = re.compile(r"([A-Z])([+-]?\d*\.?\d+)")


class MarlinSimulator:
    title = "Marlin-Simulator"

    def __init__(self, *, emergency_parser=True, g38=True):
        self.machine = {"X": 100.0, "Y": 100.0, "Z": 35.0}     # real place in the frame of the switch-on
        self.offset = {"X": 0.0, "Y": 0.0, "Z": 0.0}           # G92
        self.planned = dict(self.machine)
        self.emergency_parser, self.g38 = emergency_parser, g38
        self.spindle = True
        self.speedup = 1.0
        self.blocks = deque()        # [target, seconds left, seconds total, start]
        self.waiting = deque()       # lines not yet executed (BUFSIZE)
        self.out = deque(["start", "Marlin 2.1.2.5", "echo:SD init fail"])
        self.commands = []
        self.expected = 1
        self.garble = set()          # line numbers that arrive broken once
        self.feed = 100
        self.sensor_z = None
        self.probe_rate = None       # mm per second while probing, None = done at once
        self.probe_goal = None
        self.pressed = set()         # inputs as M119 names them: "x_min", "z_probe"
        self.dwell = 0.0
        self.last = time.monotonic()
        self.closed = self.silent = False
        self.fail_at = None          # (number of moves, "restart" | "silent" | "kill")
        self.moves = 0

    def close(self):
        self.closed = True

    def write(self, data):
        if self.closed:
            raise OSError("Port geschlossen")
        for raw in data.decode("ascii").split("\n"):
            if raw.strip():
                self._line(raw.strip())
        self._advance()

    def _line(self, raw):
        if self.silent:
            return
        if raw == "M410" and self.emergency_parser:
            self.commands.append(raw)
            self._quickstop()
            if self.probe_goal is not None:
                self.probe_goal = None
                self.out.extend(["Error:Failed to reach target", "ok"])
            self.out.append("ok")
            return
        match = re.fullmatch(r"N(-?\d+) (.*)\*(\d+)", raw)
        if match:
            number, text = int(match.group(1)), match.group(2)
            value = 0
            for byte in raw.rpartition("*")[0].encode():
                value ^= byte
            if number in self.garble or value != int(match.group(3)) or number != self.expected:
                self.garble.discard(number)
                self.out.extend([f"Error:checksum mismatch, Last Line: {self.expected - 1}",
                                 f"Resend: {self.expected}", "ok"])
                return
            self.expected += 1
        else:
            text = raw
        self.waiting.append(text)

    def readline(self, timeout):
        deadline = time.monotonic() + timeout
        while True:
            self._advance()
            if self.out:
                return self.out.popleft()
            if time.monotonic() >= deadline or not (self.blocks or self.waiting or self.dwell):
                if not (self.blocks or self.waiting or self.dwell or self.probe_goal is not None):
                    time.sleep(min(timeout, 0.002))
                return None
            time.sleep(0.0005)

    def _advance(self):
        now = time.monotonic()
        spare, self.last = (now - self.last) * self.speedup, now
        if self.probe_goal is not None:
            self.machine["Z"] -= spare * self.probe_rate
            if self.machine["Z"] > max(self.probe_goal, -math.inf if self.sensor_z is None else self.sensor_z):
                return
            goal, self.probe_goal = self.probe_goal, None
            self._probe_end(goal)
        while self.blocks and spare > 0:
            block = self.blocks[0]
            step = min(block[1], spare * self.feed / 100)
            block[1] -= step
            spare -= step * 100 / self.feed
            ratio = 1.0 if block[1] <= 1e-9 else 1 - block[1] / block[2]
            for axis in "XYZ":
                self.machine[axis] = block[3][axis] + (block[0][axis] - block[3][axis]) * ratio
            if ratio == 1.0:
                self.blocks.popleft()
        while self.waiting and not self.silent:
            text = self.waiting[0]
            code = text.split()[0]
            if code in ("M400", "G4", "G38.2") and self.blocks:
                return
            if code in ("G0", "G1") and len(self.blocks) >= 15:
                return
            self.waiting.popleft()
            self._execute(code, text)

    def _probe_end(self, target):
        hit = self.sensor_z is not None and target <= self.sensor_z
        self.machine["Z"] = self.sensor_z if hit else target
        self.planned = dict(self.machine)
        if not hit:
            self.out.append("Error:Failed to reach target")
        self.out.append("ok")

    def _quickstop(self):
        self._advance()
        self.blocks.clear()
        self.waiting.clear()
        self.planned = dict(self.machine)

    def _execute(self, code, text):
        self.commands.append(text)
        words = {l: float(v) for l, v in WORD.findall(text)}
        if code == "M110":
            self.expected = 1
        elif code == "M115":
            self.out.append("FIRMWARE_NAME:Marlin 2.1.2.5 (Jan  1 2025 12:00:00) SOURCE_CODE_URL:github.com/"
                            "MarlinFirmware/Marlin PROTOCOL_VERSION:1.0 MACHINE_TYPE:MPCNC EXTRUDER_COUNT:1")
            self.out.extend([f"Cap:EMERGENCY_PARSER:{int(self.emergency_parser)}", "Cap:ARCS:1"])
        elif code == "M114":
            place = [self.planned[a] - self.offset[a] for a in "XYZ"]
            self.out.append("X:{:.2f} Y:{:.2f} Z:{:.2f} E:0.00 Count X:0 Y:0 Z:0".format(*place))
        elif code == "M119":
            self.out.append("Reporting endstop status")
            touching = self.sensor_z is not None and self.machine["Z"] <= self.sensor_z + 1e-6
            for name in ("x_min", "y_min", "z_min", "z_probe"):
                on = name in self.pressed or (name == "z_probe" and touching)
                self.out.append(f"{name}: {'TRIGGERED' if on else 'open'}")
        elif code == "G92":
            for axis in "XYZ":
                if axis in words:
                    self.offset[axis] = self.planned[axis] - words[axis]
        elif code in ("G0", "G1"):
            self.moves += 1
            if self.fail_at and self.moves == self.fail_at[0]:
                kind, self.fail_at = self.fail_at[1], None
                if kind == "silent":
                    self.silent = True
                    return
                if kind == "kill":
                    self.out.append("Error:Printer halted. kill() called!")
                    return
                if kind == "restart":
                    self.out.extend(["start", "Marlin 2.1.2.5"])
                    self.offset = {"X": 0.0, "Y": 0.0, "Z": 0.0}
                    self.blocks.clear()
                    return
            target = {a: words[a] + self.offset[a] if a in words else self.planned[a] for a in "XYZ"}
            distance = math.dist(target.values(), self.planned.values())
            if distance > 1e-9:
                seconds = distance / words["F"] * 60
                self.blocks.append([target, seconds, seconds, dict(self.planned)])
                self.planned = target
        elif code == "G38.2":
            if not self.g38:
                self.out.append(f'echo:Unknown command: "{text}"')
            else:
                target = words["Z"] + self.offset["Z"]
                if self.probe_rate:
                    self.probe_goal = target
                    return
                self._probe_end(target)
                return
        elif code == "M220":
            self.feed = words["S"]
        elif code == "M410":
            self._quickstop()
        elif code in ("M3", "M4", "M5") and not self.spindle:
            self.out.append(f'echo:Unknown command: "{text}"')
        elif code not in ("G21", "G90", "M400", "M3", "M4", "M5", "M8", "M9", "G4"):
            self.out.append(f'echo:Unknown command: "{text}"')
        self.out.append("ok")
