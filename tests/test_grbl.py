from pathlib import Path
import math

import pytest

from mpcnc_vision.controllers.base import LinkError
from mpcnc_vision.gcode import Program, ProgramError
from mpcnc_vision.controllers.grbl import Grbl, parse_status
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.safety import Limits

DEMO = Path(__file__).resolve().parents[1] / "mpcnc_vision" / "assets" / "demo.nc"
LIMITS = Limits((0, 0, 0), (200, 200, 80), 40, 350, (((150, 90, 0), (170, 110, 50)),), .5)


def session(tmp_path=None, **kwargs):
    simulator = GrblSimulator(**kwargs)
    client = Grbl(simulator, simulator.title, timeout=.08, output_dir=tmp_path)
    return client, simulator


def test_connect_is_read_only():
    client, simulator = session()
    assert client.connect() == (100, 100, 35)
    assert client.version == "1.1h" and not client.reset_seen
    assert simulator.commands == ["$I", "$G", "$#", "$$"]
    with pytest.raises(LinkError, match="Fahrfreigabe"):
        client.load_program(DEMO)


def test_reset_on_open_is_reported():
    client, _ = session(reset_on_open=True)
    client.connect()
    assert client.reset_seen


def test_active_g92_refused():
    client, simulator = session()
    simulator.g92["X"] = 5
    with pytest.raises(LinkError, match="G92"):
        client.connect()


@pytest.mark.parametrize("failure", ["timeout", "disconnect", "invalid"])
def test_failed_command_disarms_and_never_resends(failure, tmp_path):
    client, simulator = session(tmp_path)
    client.connect()
    client.arm()
    simulator.failure = failure
    with pytest.raises(LinkError):
        client.set_work_position(client.position(), {"X": 1})
    assert not client.armed and client.abort.is_set()
    previous = list(simulator.commands)
    with pytest.raises(LinkError, match="gesperrt"):
        client.position()
    assert simulator.commands == previous


def test_verified_motion_and_guards():
    client, simulator = session()
    client.connect()
    client.arm()
    for axis, target in (("X", 110), ("Z", 20), ("Z", 90)):
        with pytest.raises(ValueError):
            client.move_machine(axis, target, LIMITS, 100)
    assert not any(command.startswith("G53") for command in simulator.commands)
    assert client.move_machine("Z", 40, LIMITS, 100) == (100, 100, 40)
    with pytest.raises(ValueError, match="Kollisions"):
        client.move_machine("X", 180, LIMITS, 100)
    assert client.move_machine("Y", 130, LIMITS, 100) == (100, 130, 40)


def test_ok_alone_does_not_verify_motion(monkeypatch):
    client, simulator = session()
    client.connect()
    client.arm()
    monkeypatch.setattr(simulator, "pending", None, raising=False)
    original = simulator._execute

    def swallow(line):
        if line.startswith("$J=G53"):
            simulator.out.append("ok")  # acknowledged, but nothing moves
        else:
            original(line)

    monkeypatch.setattr(simulator, "_execute", swallow)
    with pytest.raises(LinkError, match="Sollposition"):
        client.move_machine("Z", 40, LIMITS, 100)
    assert client.abort.is_set()


def test_alarm_during_motion_sends_feed_hold():
    client, simulator = session()
    client.connect()
    client.arm()
    original = simulator._status

    def alarm():
        if simulator.pending:
            simulator.state, simulator.pending = "Alarm", None
        original()

    simulator._status = alarm
    simulator.commands.clear()
    with pytest.raises(LinkError):
        client.move_machine("Z", 40, LIMITS, 100)
    assert "!" in simulator.commands


def test_external_offset_change_locks_session():
    client, simulator = session()
    client.connect()
    simulator.g54["X"] = 3
    with pytest.raises(LinkError, match="außerhalb"):
        client.position()


def test_program_rotation_and_work_offset(tmp_path):
    path = tmp_path / "Fräsung 1.nc"
    path.write_bytes(DEMO.read_bytes())
    client, simulator = session(tmp_path / "out")
    client.connect()
    client.arm()
    baseline = client.load_program(path)
    assert baseline["X1"] == 35
    result = client.rotate_program(90, baseline)
    assert result["X1"] == pytest.approx(18)
    assert result["Y1"] == pytest.approx(-35)
    assert client.output.path.parent == tmp_path  # next to the original
    absolute, relative = client.prepare_relative()
    assert absolute == relative
    assert client.set_work_position(relative, {"X": 17, "Y": 6}) == pytest.approx((17, 6, 35))
    assert simulator.g54 == pytest.approx({"X": 83, "Y": 94, "Z": 0})
    assert tuple(simulator.machine.values()) == absolute


def test_status_parsing():
    assert parse_status("<Idle|MPos:1.000,-2.500,3.000|FS:0,0|WCO:0.000,0.000,0.000>") == (
        "Idle", (1, -2.5, 3), (0, 0, 0))
    assert parse_status("<Hold:0|MPos:0.000,0.000,0.000|FS:0,0>")[0] == "Hold"
    for invalid in ("ok", "<Idle|WPos:0,0,0>", "<Idle|MPos:nan,0,0>"):
        with pytest.raises(LinkError):
            parse_status(invalid)


def rotate(program, degrees, tmp_path):
    return program.rotated(degrees, tmp_path / "out.nc")


def test_gcode_rotation_keeps_geometry(tmp_path):
    source = tmp_path / "teil.nc"
    source.write_text("G21 G90 (Kontur)\nG0 X10 Y0 Z5\nG1 Z-1 F300\nG1 X20\n"
                      "G2 X30 Y10 I0 J10\nG91\nG1 X0 Y5\nG90\nG0 Z5\nM30\n", encoding="utf-8")
    program = Program(source)
    turned = rotate(program, 90, tmp_path)
    for a, b in zip(program.points, turned.points):
        assert (b[0], b[1], b[2]) == pytest.approx((-a[1], a[0], a[2]), abs=1e-4)
    text = (tmp_path / "out.nc").read_text()
    assert "I-10.0000J0.0000" in text
    lengths = lambda pts: [math.dist(p, q) for p, q in zip(pts, pts[1:])]
    assert lengths(turned.points) == pytest.approx(lengths(program.points), abs=1e-3)


@pytest.mark.parametrize("line", ["G53 G0 X0", "G92 X0", "G28", "G10 L20 P1 X0", "G55", "G18"])
def test_gcode_refuses_unsafe_codes(line, tmp_path):
    source = tmp_path / "x.nc"
    source.write_text(f"G0 X1 Y1 Z1\n{line}\n", encoding="utf-8")
    with pytest.raises(ProgramError):
        Program(source)


def test_gcode_requires_known_xy_start(tmp_path):
    source = tmp_path / "x.nc"
    source.write_text("G0 X5\nG0 Y5 Z1\n", encoding="utf-8")
    with pytest.raises(ProgramError, match="Startpunkt"):
        Program(source)


def test_jog_reads_back_and_respects_area():
    client, simulator = session()
    client.connect()
    with pytest.raises(LinkError, match="Fahrfreigabe"):
        client.jog("X", 1, 500)
    client.arm()
    assert client.jog("X", -2.5, 300, LIMITS) == pytest.approx((97.5, 100, 35))
    assert client.jog("Z", -10, 300, LIMITS) == pytest.approx((97.5, 100, 25))
    with pytest.raises(ValueError, match="außerhalb"):
        client.jog("Y", 100, 300, LIMITS)
    with pytest.raises(ValueError):
        client.jog("Y", 500, 500)


def test_diagonal_step_and_continuous_jog():
    client, simulator = session()
    client.connect()
    client.arm()
    assert client.jog_step({"X": 1, "Y": 1}, 300, LIMITS) == pytest.approx((101, 101, 35))
    client.jog_start({"X": 1}, 300, LIMITS)
    assert simulator.commands[-1].startswith("$J=G91 G21 X5.00000")  # one second ahead at 300 mm/min
    count = len(simulator.commands)
    assert client.jog_continue() and len(simulator.commands) == count  # still enough queued
    client.jog_plan["until"] -= 0.25                                   # a quarter of a second later
    assert client.jog_continue()
    length = float(simulator.commands[-1].split("X")[1].split()[0])
    assert simulator.commands[-1].startswith("$J=G91 G21 X") and 1.25 <= length < 1.6
    position = client.jog_stop()
    assert "JOGCANCEL" in simulator.commands
    assert position[1:] == pytest.approx((101, 35))
    assert not client.jog_continue()  # released: nothing more is sent


def test_held_jog_keeps_going_past_100_mm_and_stops_at_the_area_edge():
    """Before, one $J of 100 mm was sent and the machine stopped after 100 mm while held."""
    client, simulator = session()
    client.connect()
    client.arm()
    client.jog_start({"Y": -1}, 3000, None)          # no area: only the keep-alive limits the travel
    for _ in range(40):
        client.jog_plan["until"] -= 0.25
        assert client.jog_continue()
    queued = sum(-float(c.split("Y")[1].split()[0]) for c in simulator.commands if c.startswith("$J=G91 G21 Y"))
    assert queued > 100
    client.jog_stop()
    client.jog_start({"X": 1}, 350, LIMITS)
    sent = 0
    while client.jog_continue():
        client.jog_plan["until"] -= 0.25
        sent += 1
        assert sent < 400
    total = sum(float(c.split("X")[1].split()[0]) for c in simulator.commands if c.startswith("$J=G91 G21 X"))
    start = client.position()[0]
    assert start + total <= 200 - 0.5 + 1e-6           # never beyond the area minus margin
    client.jog_stop()


def probing_session():
    client, simulator = session()
    client.connect()
    client.arm()
    simulator.sensor_z = 20.0  # touch plate top, machine Z (start at 35)
    return client, simulator


def test_probe_finds_plate_twice_and_returns_to_start():
    client, simulator = probing_session()
    assert not client.probe_triggered()
    z = client.probe_z(travel=30, feed=100, slow_feed=20)
    assert z == pytest.approx(20.0)
    assert client.position()[2] == pytest.approx(35.0)
    probes = [c for c in simulator.commands if c.startswith("G38.2")]
    assert len(probes) == 2 and "F100" in probes[0] and "F20" in probes[1]
    assert not any("G91" in c and not c.startswith("$J") for c in simulator.commands)


def test_probe_without_contact_alarm_locks_session():
    client, simulator = probing_session()
    simulator.sensor_z = None
    with pytest.raises(LinkError, match="ALARM:5"):
        client.probe_z(travel=10)
    assert client.abort.is_set() and not client.armed


def test_probe_refused_when_pin_already_active():
    client, simulator = probing_session()
    simulator.sensor_pressed = True
    assert client.probe_triggered()
    with pytest.raises(ValueError, match="Kontakt"):
        client.probe_z()
    assert not any(c.startswith("G38.2") for c in simulator.commands)


@pytest.mark.parametrize("kwargs", [{"travel": 100}, {"feed": 1000}, {"slow_feed": 80}, {"feed": 10, "slow_feed": 20}])
def test_probe_rejects_unsafe_values(kwargs):
    client, simulator = probing_session()
    with pytest.raises(ValueError):
        client.probe_z(**kwargs)
    assert not any(c.startswith("G38.2") for c in simulator.commands)


def test_probe_needs_release():
    client, simulator = probing_session()
    client.armed = False
    with pytest.raises(LinkError, match="Fahrfreigabe"):
        client.probe_z()


def test_aligned_file_next_to_original(tmp_path):
    source_dir = tmp_path / "cam"
    source_dir.mkdir()
    program = source_dir / "teil.nc"
    program.write_text(DEMO.read_text())
    client, _ = session(tmp_path / "fallback")
    client.connect()
    client.arm()
    baseline = client.load_program(program)
    client.rotate_program(2.0, baseline)
    assert client.output.path.parent == source_dir
    assert client.output.path.name.startswith("teil-ausgerichtet-") and client.output_note == ""


def test_aligned_file_falls_back_when_folder_not_writable(tmp_path, monkeypatch):
    client, _ = session(tmp_path / "fallback")
    client.connect()
    client.arm()
    baseline = client.load_program(DEMO)
    from mpcnc_vision import gcode
    original = gcode.Program.rotated

    def rotated(self, angle, target):
        if target.parent == DEMO.parent:
            raise PermissionError("schreibgeschützt")
        return original(self, angle, target)

    monkeypatch.setattr(gcode.Program, "rotated", rotated)
    client.rotate_program(2.0, baseline)
    assert client.output.path.parent == tmp_path / "fallback" and "nicht beschreibbar" in client.output_note


def test_park_at_work_zero_after_g54(tmp_path):
    client, simulator = session(tmp_path)
    client.connect()
    client.arm()
    start, work = client.prepare_relative()
    client.set_work_position(work, {"X": 120.0, "Y": 40.0})
    assert client.position()[:2] == pytest.approx((120.0, 40.0))
    work = client.move_to_work_xy((0.0, 0.0), 400)
    assert work[:2] == pytest.approx((0.0, 0.0), abs=1e-3)
    assert (simulator.machine["X"], simulator.machine["Y"]) == pytest.approx((start[0] - 120, start[1] - 40))


class SlowSimulator(GrblSimulator):
    """Moves take real time: travel distance / feed, like the machine."""

    def __init__(self, seconds_per_mm, **kwargs):
        super().__init__(**kwargs)
        self.seconds_per_mm = seconds_per_mm
        self.ready_at = None

    def _execute(self, line):
        import time
        before = dict(self.machine)
        super()._execute(line)
        if self.pending:
            distance = math.dist([before[a] for a in "XYZ"],
                                 [self.pending.get(a, before[a]) for a in "XYZ"])
            self.ready_at = time.monotonic() + distance * self.seconds_per_mm

    def _status(self):
        import time
        if self.pending and self.ready_at is not None and time.monotonic() < self.ready_at:
            self.polls = 0
        super()._status()


def test_long_slow_move_is_not_cut_by_move_timeout(tmp_path):
    """A fixed move timeout aborted long parking moves (feed hold + locked session)."""
    simulator = SlowSimulator(0.004)  # 100 mm take 0.4 s
    client = Grbl(simulator, simulator.title, timeout=.08, move_timeout=0.2, output_dir=tmp_path)
    client.connect()
    client.arm()
    # 0.4 s of travel, configured timeout 0.2 s: must wait for the real travel time at this feed.
    client.move_xy((0.0, 100.0), 3000)  # 100 mm: 2 s by the feed, the simulator needs 0.4 s
    assert (simulator.machine["X"], simulator.machine["Y"]) == pytest.approx((0.0, 100.0))
    assert "!" not in simulator.commands


def test_motion_timeout_follows_distance_and_feed():
    client, _ = session()
    client.move_timeout = 30.0
    assert client._motion_timeout(10, 600) == 30.0
    # 330 mm at 400 mm/min take 49.5 s: wait at least that long plus reserve.
    assert client._motion_timeout(330, 400) > 49.5 * 1.4


def test_connect_in_feed_hold_explains_reset():
    client, simulator = session()
    simulator.state = "Hold"
    with pytest.raises(LinkError, match="„Fortsetzen“ drücken"):
        client.connect()


@pytest.mark.parametrize("info, expected", [
    ("[VER:1.1h.20190825:]", ("GRBL", "1.1h")),
    ("[VER:1.3a.20211103:]", ("Grbl_ESP32", "1.3a")),
])
def test_known_firmware(info, expected):
    from mpcnc_vision.controllers.grbl import firmware_version
    assert firmware_version(info) == expected
