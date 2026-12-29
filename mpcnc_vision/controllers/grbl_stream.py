"""Sends a program to GRBL with character counting: its 128 byte receive buffer is kept filled, never
overrun, so short segments do not stutter."""
from collections import deque
import logging
import math
import time

from .base import LinkError
from .grbl import GREETING, parse_report
from ..i18n import tr

LOG = logging.getLogger("sender")

RX_BUFFER = 127           # the ring buffer holds 128 bytes, one stays free
STATUS_EVERY = 0.15       # s
PREPARE = "G17 G21 G90 G94 G54"   # known state before and after every program
HOLD, RESUME, RESET = b"!", b"~", b"\x18"
ERRORS = {
    "1": tr("G-Code ohne Zahl"), "2": tr("Zahl nicht lesbar"), "9": tr("Steuerung ist gesperrt (Alarm)"),
    "11": tr("Zeile zu lang"), "15": tr("Fahrt außerhalb des Fahrbereichs"), "20": tr("Befehl wird nicht unterstützt"),
    "22": tr("Vorschub fehlt"), "33": tr("Bogen passt nicht zum Endpunkt"),
}


class GrblStream:
    def __init__(self, client, sender):
        self.client, self.sender = client, sender
        self.stopping = False

    # called from the window
    def pause(self):
        self._realtime(HOLD)

    def resume(self):
        self._realtime(RESUME)

    def stop(self):
        """Hold at once, then run() clears the buffers of the controller."""
        self.stopping = True
        self._realtime(HOLD)

    def _realtime(self, data):
        LOG.info("TX Echtzeit %r", data)
        self.client.transport.write(data)

    # sender thread
    def _receive(self, timeout):
        """One line from the controller. Status reports are stored, alarms and restarts end the run."""
        client, sender = self.client, self.sender
        line = client.transport.readline(timeout)
        if not line:
            return None
        self.heard = time.monotonic()
        if line.startswith("<"):
            report = client.complete(parse_report(line, client.wco))
            if sender.report is None or report["state"] != sender.report["state"]:
                LOG.info("Zustand %s bei %s", report["state"], report["machine"])
            sender.report = report
            self.reports += 1
            sender._watch_button(report)       # goes on after a pause
            if report["state"] == "Alarm":
                raise LinkError(tr("Alarm in der Steuerung. Die Position ist nicht mehr sicher."))
            return line
        if line != "ok":
            LOG.info("RX %r", line)
        if line.startswith("ALARM"):
            raise LinkError(tr("Steuerung meldet {}. Die Position ist nicht mehr sicher.").format(line))
        if GREETING.match(line) and not self.expect_reset:
            raise LinkError(tr("Die Steuerung ist mitten im Programm neu gestartet (Strom, USB oder Störung). Die "
                               "Position ist verloren."))
        return line

    def run(self):
        client, sender = self.client, self.sender
        job, transport = sender.job, client.transport
        head = [PREPARE, *sender.lead]
        tail = ["M5", "M9", PREPARE] if sender.change else [PREPARE]
        lines = [*head, *job.lines[sender.first:sender.last], *tail]
        ahead = len(head) - 1 - sender.first      # program line n is lines[n + ahead], counted from 1
        pending = deque()
        used = index = 0
        self.reports, self.expect_reset, self.heard = 0, False, time.monotonic()
        asked = 0.0
        idle_since = None
        total = job.total_seconds or 1.0
        elapsed = sum(job.seconds[:sender.first])
        while True:
            if client.abort.is_set():
                raise LinkError(tr("STOPP gedrückt. Sitzung gesperrt, neu verbinden und neu nullen."))
            if self.stopping:
                self._halt()
                return "stopped", tr("Programm abgebrochen. Position und Nullpunkt sind erhalten."), False
            while index < len(lines) and used + len(lines[index]) + 1 <= RX_BUFFER:
                data = lines[index].encode("ascii") + b"\n"
                transport.write(data)
                pending.append((len(data), index))
                used += len(data)
                index += 1
                sender.sent = min(max(index - 1 - ahead, sender.first), sender.last)
            now = time.monotonic()
            if now - asked >= STATUS_EVERY:
                transport.write(b"?")
                asked = now
            line = self._receive(0.02)
            if line is None:
                if time.monotonic() - self.heard > client.timeout + 1.0:
                    raise LinkError(tr("Steuerung antwortet nicht mehr. Verbindung prüfen. Die Position ist nicht "
                                       "mehr sicher."))
                continue
            if line == "ok" or line.startswith("error"):
                if not pending:
                    raise LinkError(tr("Unerwartete Antwort der Steuerung"))
                size, number = pending.popleft()
                used -= size
                line_number = number - ahead
                own = sender.first < line_number <= sender.last
                if line != "ok":
                    code = line.partition(":")[2]
                    where = tr("Zeile {} „{}“").format(job.numbers[line_number - 1], lines[number]) if own else f"„{lines[number]}“"
                    self.stopping = True
                    self._halt()
                    return "failed", (tr("Steuerung lehnt {} ab: {}. Programm angehalten, Position und Nullpunkt "
                                         "sind erhalten.").format(where, ERRORS.get(code, line))), False
                if own:
                    sender.done = line_number
                    elapsed += job.seconds[line_number - 1]
                    sender.fraction = min(1.0, elapsed / total)
                idle_since = None
            elif line.startswith("<") and index == len(lines) and not pending:
                if self.sender.report["state"] != "Idle":
                    idle_since = None
                    continue
                now = time.monotonic()
                idle_since = idle_since or now
                off = math.dist(self.sender.report["work"], sender.goal)
                if off <= 0.05 and now - idle_since >= STATUS_EVERY:
                    sender.fraction = min(1.0, elapsed / total) if sender.change else 1.0
                    return "done", tr("Programm fertig"), False
                if now - idle_since > 1.0:
                    return "failed", (tr("Programmende passt nicht: Steuerung steht {:.2f} mm neben dem letzten "
                                         "Programmpunkt. Neu nullen.").format(off)), True

    def _halt(self):
        """Feed hold, wait for standstill, soft reset. GRBL keeps the position when it stands."""
        client, transport = self.client, self.client.transport
        deadline = time.monotonic() + 15
        asked = held = 0.0
        while True:
            now = time.monotonic()
            if client.abort.is_set() or now > deadline:
                raise LinkError(tr("Anhalten wurde nicht bestätigt. Not-Aus prüfen, neu verbinden und neu nullen."))
            if now - held >= 0.5:
                transport.write(HOLD)
                held = now
            if now - asked >= 0.1:
                transport.write(b"?")
                asked = now
            line = self._receive(0.02)
            if line and line.startswith("<"):
                state, sub = self.sender.report["state"], self.sender.report["sub"]
                if state == "Idle" or (state in ("Hold", "Door") and sub == 0):
                    break
        before = self.sender.report["machine"]
        self.expect_reset = True
        LOG.info("TX Soft-Reset nach Stillstand")
        transport.write(RESET)
        deadline = time.monotonic() + 3
        while True:
            line = self._receive(0.05)
            if line and GREETING.match(line):
                break
            if time.monotonic() > deadline:
                raise LinkError(tr("Steuerung hat den Reset nicht bestätigt. Neu verbinden und neu nullen."))
        while transport.readline(0.05) is not None:
            pass
        self.expect_reset = False
        count, deadline = self.reports, time.monotonic() + 3
        transport.write(b"?")
        while self.reports == count:
            self._receive(0.05)
            if time.monotonic() > deadline:
                raise LinkError(tr("Keine Antwort nach dem Reset. Neu verbinden und neu nullen."))
        if self.sender.report["state"] != "Idle" or math.dist(before, self.sender.report["machine"]) > 0.02:
            raise LinkError(tr("Position hat sich beim Abbrechen geändert. Neu nullen."))
