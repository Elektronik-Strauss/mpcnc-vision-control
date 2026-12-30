"""GRBL 1.1 and compatible firmwares (grblHAL, FluidNC, Grbl_ESP32, µCNC) over USB serial or network.

Read-back is the rule: every motion and every offset change is confirmed from the status report before the
call returns. Machine coordinates are MPos. Without homing MPos is zero wherever the controller was powered
on or reset, so the app never relies on stored machine positions.
"""
import logging
import math
import re
import time

from .base import AXES, Cancelled, Controller, LinkError, argument
from ..i18n import tr

LOG = logging.getLogger("grbl")
STATUS = re.compile(r"^<([A-Za-z]+)(?::\d+)?\|(.*)>$")
GREETING = re.compile(r"^Grbl", re.I)      # "Grbl 1.1h [...", "GrblHAL 1.1f [...", "Grbl 4.0 [FluidNC ..."
VECTOR = re.compile(r"^[+-]?\d+(?:\.\d+)?(?:,[+-]?\d+(?:\.\d+)?){2,}$")
OFFSET = re.compile(r"^\[(G5[4-9]|G28|G30|G92|TLO|PRB):([^\]]*)\]$")
PROBE = re.compile(r"^\[PRB:([^:\]]*):([01])\]$")
OVERRIDES = {
    "feed": {0: b"\x90", 10: b"\x91", -10: b"\x92", 1: b"\x93", -1: b"\x94"},
    "rapid": {100: b"\x95", 50: b"\x96", 25: b"\x97"},
    "spindle": {0: b"\x99", 10: b"\x9a", -10: b"\x9b", 1: b"\x9c", -1: b"\x9d"},
}
FEED_HOLD, STATUS_QUERY, JOG_CANCEL, SOFT_RESET = b"!", b"?", b"\x85", b"\x18"


def pins(line):
    """Input pins from a status report, e.g. {'P'} while the probe is triggered."""
    match = STATUS.fullmatch(line.strip())
    if not match:
        return set()
    fields = dict(part.split(":", 1) for part in match.group(2).split("|") if ":" in part)
    return set(fields.get("Pn", ""))


def vector(text):
    if not VECTOR.fullmatch(text):
        raise LinkError(tr("Koordinaten erwartet, erhalten: {!r}").format(text))
    values = tuple(float(value) for value in text.split(",")[:3])
    if not all(math.isfinite(value) for value in values):
        raise LinkError(tr("Ungültige Koordinaten"))
    return values


def parse_status(line, offset=None):
    """(state, machine position, WCO or None). Reports with WPos ($10=0) need the known ``offset``."""
    match = STATUS.fullmatch(line.strip())
    if not match:
        raise LinkError(tr("Statusmeldung erwartet, erhalten: {!r}").format(line))
    fields = dict(part.split(":", 1) for part in match.group(2).split("|") if ":" in part)
    wco = vector(fields["WCO"]) if "WCO" in fields else None
    if "MPos" in fields:
        machine = vector(fields["MPos"])
    elif "WPos" in fields and (wco or offset):
        machine = tuple(w + o for w, o in zip(vector(fields["WPos"]), wco or offset))
    else:
        raise LinkError(tr("Statusmeldung ohne Position. Einstellung $10=1 prüfen."))
    return match.group(1), machine, wco


def parse_report(line, offset=None):
    """All fields the sender page shows from one status report. work is None until WCO is known."""
    match = STATUS.fullmatch(line.strip())
    if not match:
        raise LinkError(tr("Statusmeldung erwartet, erhalten: {!r}").format(line))
    fields = dict(part.split(":", 1) for part in match.group(2).split("|") if ":" in part)
    state, machine, wco = parse_status(line, offset)
    sub = re.match(r"^<[A-Za-z]+:(\d+)", line.strip())
    report = {"state": state, "sub": int(sub.group(1)) if sub else 0, "machine": machine, "wco": wco,
              "pins": set(fields.get("Pn", "")), "overrides": None, "feed": None, "time": time.monotonic()}
    if "Ov" in fields:
        report["overrides"] = tuple(int(value) for value in fields["Ov"].split(",")[:3])
    speed = fields.get("FS", fields.get("F"))
    if speed:
        report["feed"] = float(speed.split(",")[0])
    return report


def firmware_version(info):
    """(name, version) from the answer to $I, None when it is not a supported firmware."""
    match = re.search(r"\[VER:([^\]]*)\]", info)
    text = match.group(1) if match else ""
    if "FluidNC" in text:
        number = re.search(r"FluidNC\s+v?([\w.]+)", text)
        return "FluidNC", number.group(1) if number else "?"
    number = re.match(r"(1\.[13][a-z]?)(?:[.:]|$)", text)       # 1.3a: Grbl_ESP32, same protocol
    if not number:
        return None
    return ("grblHAL" if re.search(r"FIRMWARE:\s*grblHAL", info, re.I) else
            "Grbl_ESP32" if number.group(1).startswith("1.3") else "GRBL"), number.group(1)


class Grbl(Controller):
    CAN = frozenset({"move", "jog", "zero", "probe", "stream", "inputs", "switches", "feed", "rapid", "spindle"})
    firmware = "GRBL"

    def send_move(self, targets, feed):
        """As a jog, because only a jog can be cancelled (0x85) with a proper stop and nothing left behind."""
        self._write("$J=G53 G90 G21 " + " ".join(f"{a}{argument(v)}" for a, v in targets.items())
                    + f" F{argument(feed)}")

    def send_jog(self, delta, feed):
        words = "".join(f"{axis}{argument(value)}" for axis, value in delta.items())
        self._write(f"$J=G91 G21 {words} F{argument(feed)}")

    def send_zero(self, values):
        self._write("G10 L20 P1 " + "".join(f"{axis}{argument(values[axis])}" for axis in AXES if axis in values))
        self._offsets()

    def send_probe(self, work_z, feed, deadline):
        return self._probe_line(f"G38.2 Z{argument(work_z)} F{argument(feed)}", deadline)

    def halt_now(self):
        self.transport.write(FEED_HOLD)

    def cancel_jog_now(self):
        self.transport.write(JOG_CANCEL)
        LOG.info("TX Jog-Abbruch")

    def make_stream(self, sender):
        from .grbl_stream import GrblStream
        return GrblStream(self, sender)

    def override(self, kind, step):
        data = OVERRIDES[kind][step]
        LOG.info("TX Echtzeit %r", data)
        self.transport.write(data)

    def _read(self, timeout, quiet=False):
        line = self.transport.readline(timeout)
        if line is None:
            self._fail(tr("Zeitüberschreitung: GRBL antwortet nicht"))
        if line and not (quiet and line.startswith("<")):
            LOG.info("RX %r", line)
        if line.startswith("ALARM"):
            self._fail(tr("GRBL meldet {}. Ursache beheben, dann neu verbinden und neu nullen.").format(line))
        if GREETING.match(line):
            self.reset_seen = True
            if self.checked:
                self._fail(tr("GRBL wurde neu gestartet. Maschinenposition ist verloren. Neu verbinden."))
        return line

    def _command(self, line, timeout=None):
        """Send one line and return its data lines. Never resends."""
        with self.lock:
            self._guard()
            LOG.info("TX %s", line)
            try:
                self.transport.write(line.encode("ascii") + b"\n")
                data = []
                while True:
                    reply = self._read(timeout or self.timeout)
                    if reply == "ok":
                        return data
                    if reply.startswith("error"):
                        self._fail(tr("GRBL lehnt „{}“ ab: {}").format(line, reply))
                    if reply and not reply.startswith("<"):
                        data.append(reply)
            except LinkError:
                raise
            except Exception as error:
                LOG.exception("GRBL-Sitzung gesperrt")
                self.stop()
                raise LinkError(tr("Verbindung unterbrochen: {}").format(error)) from error

    def status(self):
        with self.lock:
            self._guard()
            try:
                self.transport.write(STATUS_QUERY)
                deadline = time.monotonic() + self.timeout
                while time.monotonic() < deadline:
                    line = self._read(self.timeout)
                    if line.startswith("<"):
                        state, machine, wco = parse_status(line, self.wco)
                        self.pins = pins(line)
                        if wco is not None and math.dist(wco, self.wco) > 0.001:
                            self._fail(tr("Werkstückversatz hat sich außerhalb der App geändert ({})").format(wco))
                        return state, machine
                self._fail(tr("Zeitüberschreitung: keine Statusmeldung"))
            except LinkError:
                raise
            except Exception as error:
                LOG.exception("GRBL-Sitzung gesperrt")
                self.stop()
                raise LinkError(tr("Verbindung unterbrochen: {}").format(error)) from error

    def poll(self):
        """One status report for the live display, without logging it. None while the link is busy."""
        if not self.lock.acquire(blocking=False):
            return None
        try:
            if self.abort.is_set() or not self.checked:
                return None
            return self.report()
        finally:
            self.lock.release()

    def report(self):
        """One full status report, not logged (used many times per second while seeking a switch)."""
        with self.lock:
            self._guard()
            try:
                self.transport.write(STATUS_QUERY)
                while True:
                    line = self._read(self.timeout, quiet=True)
                    if line.startswith("<"):
                        break
            except LinkError:
                raise
            except Exception as error:
                LOG.exception("GRBL-Sitzung gesperrt")
                self.stop()
                raise LinkError(tr("Verbindung unterbrochen: {}").format(error)) from error
            report = parse_report(line, self.wco)
            self.pins = report["pins"]
            if report["wco"] is not None and math.dist(report["wco"], self.wco) > 0.001:
                self._fail(tr("Werkstückversatz hat sich außerhalb der App geändert ({})").format(report['wco']))
            return self.complete(report)

    def complete(self, report):
        """Add work position and the last known overrides (GRBL sends WCO and Ov only now and then)."""
        if report["overrides"]:
            self.overrides = report["overrides"]
        report["overrides"] = self.overrides
        report["work"] = tuple(m - o for m, o in zip(report["machine"], self.wco))
        return report

    def _settings(self):
        """GRBL settings ($$) as {number: value}. Only read, the app never changes them."""
        found = (re.fullmatch(r"\$(\d+)=([+-]?[\d.]+).*", line.strip()) for line in self._command("$$"))
        return {int(match.group(1)): float(match.group(2)) for match in found if match}

    def _offsets(self):
        offsets = {}
        for line in self._command("$#"):
            match = OFFSET.fullmatch(line)
            if match and match.group(1) in ("G54", "G92"):
                offsets[match.group(1)] = vector(match.group(2))
            elif match and match.group(1) == "TLO":
                offsets["TLO"] = float(match.group(2).split(",")[0])
        if "G54" not in offsets or "G92" not in offsets:
            self._fail(tr("GRBL-Koordinatensysteme nicht lesbar ($#)"))
        wco = [a + b for a, b in zip(offsets["G54"], offsets["G92"])]
        wco[2] += offsets.get("TLO", 0.0)
        self.wco = tuple(wco)
        return offsets

    def connect(self):
        with self.lock:
            self._guard()
            if not self._greeting() and hasattr(self.transport, "wake"):
                self.transport.write(b"?")
                if self.transport.readline(1.0) is None:
                    self.transport.wake()
                    self._greeting()
            info = " ".join(self._command("$I"))
            found = firmware_version(info)
            if not found:
                self._fail(tr("Steuerung nicht erkannt. Erwartet wird GRBL 1.1, grblHAL oder FluidNC, gemeldet: {}").format(
                              info or tr("nichts")))
            self.firmware, self.version = found
            modal = " ".join(self._command("$G"))
            for code, meaning in (("G21", tr("Millimeter")), ("G90", tr("absolute Koordinaten")), ("G54", "G54")):
                if not re.search(rf"\b{code}\b", modal):
                    self._fail(tr("GRBL ist nicht auf {} ({}) gestellt: {}").format(meaning, code, modal))
            offsets = self._offsets()
            if any(abs(value) > 0.0005 for value in offsets["G92"]):
                self._fail(tr("G92-Verschiebung aktiv. Mit G92.1 aufheben und neu verbinden."))
            state, _ = self.status()
            if state == "Hold":
                self._fail(tr("GRBL steht im Vorschub-Halt (Hold), der Rest einer angehaltenen Fahrt ist noch "
                              "gespeichert. In keinem anderen Programm „Fortsetzen“ drücken. USB kurz abziehen und "
                              "neu verbinden. Danach neu nullen."))
            if state not in ("Idle",):
                self._fail(tr("GRBL ist im Zustand {}, erwartet Idle").format(state))
            self.settings = self._settings()
            self.checked = True
            # After a restart the machine position is 0/0/0 wherever the head stands, but G54 is still the
            # old one from the EEPROM: the work zero is then wrong until it is set again.
            self.zeroed = set() if self.reset_seen else set(AXES)
            return self.position()

    def _greeting(self):
        """Wait for the greeting, which only comes after a reset. False when nothing at all arrives."""
        deadline = time.monotonic() + 2.5
        heard = False
        while time.monotonic() < deadline:
            line = self.transport.readline(max(0.0, deadline - time.monotonic()))
            if line is None:
                break
            heard = True
            if GREETING.match(line):
                self.reset_seen = True
                LOG.warning("GRBL-Neustart beim Verbinden: %s", line)
                break
        return heard

    def seek(self, axis, direction, distance, feed, pressed=True):
        """Jog until the limit input of ``axis`` is pressed (or released). Machine position at that moment, or
        None after ``distance`` mm. Position and inputs come from the same status report.

        A pulse picked up by the cable is no switch: after stopping, the input must still have the new level."""
        with self.lock:
            index = AXES.index(axis)
            goal = self.report()["machine"][index] + direction * distance
            for _ in range(4):
                self.check_cancel()
                report = self.report()
                if report["state"] != "Idle":
                    self._fail(tr("Maschine nicht im Stillstand ({})").format(report['state']))
                way = (goal - report["machine"][index]) * direction
                hit = report["machine"] if (axis in report["pins"]) == pressed else None
                if hit is None and way < 0.005:
                    return None
                if hit is None:
                    deadline = time.monotonic() + self._motion_timeout(way, feed)
                    self.moving = True
                    try:
                        self._write(f"$J=G91 G21 {axis}{argument(direction * way)} F{argument(feed)}")
                        while True:
                            cancelled = self.cancel.is_set() and not self.abort.is_set()
                            if cancelled:
                                self.cancel_jog_now()
                            report = self.report()
                            if cancelled and report["state"] == "Idle":
                                raise Cancelled()
                            if hit is None and (axis in report["pins"]) == pressed:
                                hit = report["machine"]
                                self.transport.write(JOG_CANCEL)
                            if report["state"] == "Idle":
                                break
                            if report["state"] != "Jog":
                                self._fail(tr("Fahrt unterbrochen ({})").format(report['state']))
                            if time.monotonic() > deadline:
                                self._fail(tr("Fahrt nicht rechtzeitig beendet"))
                    finally:
                        self.moving = False
                    if hit is None:
                        return None
                time.sleep(0.03)
                if (axis in self.report()["pins"]) == pressed:
                    return hit
                LOG.warning("Störimpuls am Endschalter-Eingang %s", axis)
            raise ValueError(tr("Endschalter {} liefert Störimpulse. Kabel verdrillen und 100 nF zwischen Signal "
                                "und GND direkt am Shield.").format(axis))

    def _leave_probe(self):
        """End a running G38.2: feed hold, wait for standstill, soft reset. GRBL keeps the position when it
        stands; a move that is only held would go on later. Then compare the position."""
        transport, before = self.transport, None
        deadline = time.monotonic() + 10
        held = asked = 0.0
        while before is None:
            now = time.monotonic()
            if self.abort.is_set() or now > deadline:
                self._fail(tr("Anhalten wurde nicht bestätigt. Not-Aus prüfen, neu verbinden und neu nullen."))
            if now - held >= 0.5:
                transport.write(FEED_HOLD)
                held = now
            if now - asked >= 0.1:
                transport.write(STATUS_QUERY)
                asked = now
            line = transport.readline(0.02)
            if line and line.startswith("ALARM"):
                self._fail(tr("GRBL meldet {} beim Antasten. Ursache beheben, dann neu verbinden.").format(line))
            if line and line.startswith("<"):
                report = parse_report(line, self.wco)
                if report["state"] == "Idle" or (report["state"] == "Hold" and report["sub"] == 0):
                    before = report["machine"]
        LOG.info("TX Soft-Reset nach Stillstand")
        transport.write(SOFT_RESET)
        deadline = time.monotonic() + 3
        while not GREETING.match(transport.readline(0.05) or ""):
            if time.monotonic() > deadline:
                self._fail(tr("Steuerung hat den Reset nicht bestätigt. Neu verbinden und neu nullen."))
        while transport.readline(0.05) is not None:
            pass
        state, after = self.status()
        if state != "Idle" or math.dist(before, after) > 0.02:
            self._fail(tr("Position hat sich beim Abbrechen geändert. Neu nullen."))

    def _probe_line(self, line, deadline):
        """Send one G38.2 line and wait for [PRB:...] and ok. STOPP (abort) ends the wait at once,
        "Anhalten" (cancel) stops the machine and keeps the session."""
        with self.lock:
            self._guard()
            LOG.info("TX %s", line)
            result = None
            try:
                self.transport.write(line.encode("ascii") + b"\n")
                while True:
                    if self.cancel.is_set() and not self.abort.is_set():
                        self._leave_probe()
                        raise Cancelled()
                    reply = self.transport.readline(0.05)
                    if reply is None:
                        if self.abort.is_set():
                            raise LinkError(tr("Antasten abgebrochen (STOPP). Neu verbinden und neu nullen."))
                        if time.monotonic() > deadline:
                            self._fail(tr("Antasten dauert zu lange. Abgebrochen."))
                        continue
                    if reply:
                        LOG.info("RX %r", reply)
                    if reply.startswith("ALARM:4"):
                        self._fail(tr("Sensor meldete schon vor dem Antasten Kontakt (GRBL ALARM:4). Fräser frei? "
                                      "Öffner/Schließer-Einstellung $6 prüfen. Danach neu verbinden."))
                    if reply.startswith("ALARM:5"):
                        self._fail(tr("Sensor nicht erreicht (GRBL ALARM:5). Fräser stand nicht über dem Sensor "
                                      "oder zu hoch. Fräser prüfen, neu verbinden."))
                    if reply.startswith("ALARM"):
                        self._fail(tr("GRBL meldet {} beim Antasten. Ursache beheben, dann neu verbinden.").format(
                                      reply))
                    if GREETING.match(reply):
                        self._fail(tr("GRBL wurde beim Antasten neu gestartet. Neu verbinden."))
                    if reply.startswith("error"):
                        self._fail(tr("GRBL lehnt „{}“ ab: {}").format(line, reply))
                    match = PROBE.fullmatch(reply)
                    if match:
                        result = (vector(match.group(1)), match.group(2) == "1")
                    if reply == "ok":
                        break
            except (LinkError, Cancelled):
                raise
            except Exception as error:
                LOG.exception("GRBL-Sitzung gesperrt")
                self.stop()
                raise LinkError(tr("Verbindung unterbrochen: {}").format(error)) from error
            if result is None:
                # Some builds send [PRB] only on request.
                for data in self._command("$#"):
                    match = PROBE.fullmatch(data)
                    if match:
                        result = (vector(match.group(1)), match.group(2) == "1")
            if result is None or not result[1]:
                self._fail(tr("Antasten ohne Kontakt beendet. Sensor prüfen."))
            return result[0]
