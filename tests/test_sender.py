"""Running programs from the app, against the GRBL simulator."""
import time

import pytest

from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.sender import RX_BUFFER, Sender, SenderJob, StartButton, aligned_files, display_name, start_problems, start_warnings

HEAD = "G21 G90\nM3 S24000\nG0 Z5\nG0 X0 Y0\nG1 Z-1 F600\n"


def program(tmp_path, body=None, name="teil.nc", count=120):
    path = tmp_path / name
    body = body if body is not None else "".join(f"G1 X{i % 7} Y{i % 5} F1500\n" for i in range(1, count))
    path.write_text(HEAD + body + "G0 Z5\nG0 X0 Y0\nM5\nM30\n")
    return path


@pytest.fixture
def rig():
    senders = []

    def make(speedup=400.0, **kwargs):
        simulator = GrblSimulator(**kwargs)
        simulator.speedup = speedup
        client = Grbl(simulator, "sim", timeout=0.3)
        client.connect()
        client.arm()
        sender = Sender()
        sender.client = client
        senders.append(sender)
        return client, simulator, sender

    yield make
    for sender in senders:
        sender.client.stop()
        sender.close()


def result(sender, timeout=8):
    return sender.events.get(timeout=timeout)


def wait(condition, timeout=5):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "Zeit abgelaufen"
        time.sleep(0.005)


def test_runs_to_the_end_and_is_ready_again(rig, tmp_path):
    client, simulator, sender = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    job = SenderJob(program(tmp_path))
    for _ in range(3):                       # quick start: again and again without anything in between
        assert start_problems(client, job) == []
        sender.start(client, job)
        assert result(sender) == ("done", "Programm fertig", False)
        assert sender.fraction == 1.0 and not client.running
    assert simulator.max_used <= RX_BUFFER
    assert simulator.max_used > 90           # really keeps the buffer filled
    sent = [c for c in simulator.commands if c.startswith("G1X")]
    assert len(sent) == 3 * 119
    assert client.position() == pytest.approx((100, 100, 40))


def test_pause_resume_and_overrides(rig, tmp_path):
    client, simulator, sender = rig(speedup=5.0)
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    sender.start(client, SenderJob(program(tmp_path, count=60)))
    wait(lambda: sender.done > 5)
    sender.pause()
    wait(lambda: sender.paused)
    place = dict(simulator.machine)
    time.sleep(0.2)
    assert simulator.machine == place and sender.running
    sender.override("feed", 10)
    sender.override("rapid", 50)
    wait(lambda: sender.report["overrides"] == (110, 50, 100))
    simulator.speedup = 400
    sender.resume()
    assert result(sender)[0] == "done"


def test_stop_keeps_position_and_session(rig, tmp_path):
    client, simulator, sender = rig(speedup=5.0)
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    job = SenderJob(program(tmp_path))
    sender.start(client, job)
    wait(lambda: sender.done > 10)
    sender.stop()
    kind, _, lost = result(sender)
    assert (kind, lost) == ("stopped", False)
    assert "RESET" in simulator.commands and not simulator.blocks and simulator.state == "Idle"
    assert client.armed and client.zeroed == set("XYZ") and not client.abort.is_set()
    client.jog("Z", 5, 300)                  # the operator can go on at once
    simulator.speedup = 400
    sender.start(client, job)
    assert result(sender)[0] == "done"


@pytest.mark.parametrize("failure, words", [("alarm", "ALARM:1"), ("restart", "neu gestartet"),
                                            ("silent", "antwortet nicht")])
def test_position_loss_blocks_the_next_start(rig, tmp_path, failure, words):
    client, simulator, sender = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    job = SenderJob(program(tmp_path))
    simulator.fail_at = (30, failure)
    sender.start(client, job)
    kind, text, lost = result(sender)
    assert kind == "failed" and lost and words in text
    assert client.abort.is_set() and client.zeroed == set()
    assert start_problems(client, job)


def test_refused_line_stops_but_keeps_zero(rig, tmp_path):
    client, simulator, sender = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    simulator.fail_at = (30, "error")
    sender.start(client, SenderJob(program(tmp_path)))
    kind, text, lost = result(sender)
    assert kind == "failed" and not lost and "Zeile 29" in text and "nicht unterstützt" in text
    assert client.zeroed == set("XYZ") and simulator.state == "Idle"


def test_wrong_end_position_is_reported(rig, tmp_path):
    client, simulator, sender = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    path = tmp_path / "ende.nc"
    path.write_text(HEAD + "G1 X10 F900\n")
    simulator.fail_at = (7, "lost")
    sender.start(client, SenderJob(path))
    kind, text, lost = result(sender)
    assert kind == "failed" and lost and "10.00 mm" in text


def test_hard_stop_locks_the_session(rig, tmp_path):
    client, simulator, sender = rig(speedup=5.0)
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    sender.start(client, SenderJob(program(tmp_path)))
    wait(lambda: sender.done > 5)
    client.stop()
    kind, _, lost = result(sender)
    assert kind == "failed" and lost and simulator.commands[-1] == "!" and simulator.state == "Hold:0"


def report(active, state="Idle", x=0.0):
    return {"pins": {"Y", "Z"} | ({"X"} if active else set()), "state": state, "sub": 0, "machine": (x, 0.0, 0.0)}


def feed(button, *levels, **kwargs):
    return [button.update(report(level, **kwargs)) for level in levels].count(True)


@pytest.mark.parametrize("rest", (False, True))      # normally open / normally closed
def test_start_button_press_and_release(rest):
    button = StartButton("X")
    assert feed(button, *[rest] * 5) == 0
    assert feed(button, not rest, rest) == 0                      # one report only: a spike
    assert feed(button, not rest, not rest, not rest) == 0        # still held
    assert feed(button, rest, rest) == 1


def test_start_button_ignores_switch_reached_while_moving():
    button = StartButton("X")
    feed(button, *[False] * 5)
    assert feed(button, False, False, True, state="Jog", x=3.0) == 0
    assert feed(button, *[True] * 6, x=5.0) == 0
    assert feed(button, True, False, state="Jog", x=4.0) == 0
    assert feed(button, *[False] * 6) == 0


def test_start_button_ignores_lasting_change(monkeypatch):
    now = [0.0]
    monkeypatch.setattr("mpcnc_vision.sender.time.monotonic", lambda: now[0])
    button = StartButton("X")
    feed(button, *[False] * 5)
    for _ in range(40):
        now[0] += 0.1
        assert not button.update(report(True))
    assert feed(button, *[False] * 6) == 0


def test_start_button_against_simulator(rig):
    client, simulator, sender = rig()
    assert client.settings[21] == 0
    sender.watch = True
    time.sleep(0.7)
    simulator.start_button = True
    time.sleep(0.4)
    assert sender.events.empty()
    simulator.start_button = False
    assert result(sender, 2) == ("button",)
    time.sleep(0.4)
    assert sender.events.empty()


def test_x_switch_does_not_act_as_start_button(rig):
    client, simulator, sender = rig()
    assert client.version == "1.1h"
    simulator.button_pin = "X"
    sender.watch = True
    time.sleep(0.7)
    simulator.start_button = True
    time.sleep(0.4)
    simulator.start_button = False
    time.sleep(0.4)
    assert sender.events.empty()


def test_zero_unknown_after_restart(rig, tmp_path):
    client, _, _ = rig(reset_on_open=True)
    job = SenderJob(program(tmp_path))
    assert any("nicht genullt" in text for text in start_problems(client, job))
    client.zero_axes({"X": 0, "Y": 0})
    assert start_problems(client, job) == ["Z noch nicht genullt"]
    client.zero_axes({"Z": 0})
    assert start_problems(client, job) == []


def test_check_zero_lifts_first(rig):
    client, simulator, _ = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    client.jog("X", 20, 600)
    client.check_zero(5.0, 600, 300)
    assert simulator.machine == {"X": 100, "Y": 100, "Z": 40}
    moves = [c for c in simulator.commands if c.startswith(("$J", "G53"))]
    assert "Z" in moves[-2] and "X" in moves[-1]


@pytest.mark.parametrize("line, words", [
    ("M6 T2", "Werkzeugwechsel"), ("G64", "G64"), ("M7", "M7"), ("G38.2 Z-5", "Antastfahrt|G38.2"),
    ("G2 X10 Y0 I3 J0", "Bogen"), ("G93", "G93")])
def test_unsuitable_programs_are_refused_before_the_start(tmp_path, line, words):
    with pytest.raises(ValueError, match=words):
        SenderJob(program(tmp_path, body=line + "\n"))


def test_missing_feed_is_refused(tmp_path):
    path = tmp_path / "f.nc"
    path.write_text("G90\nG0 X0 Y0 Z5\nG1 Z-1\n")
    with pytest.raises(ValueError, match="Zeile 3: Vorschub"):
        SenderJob(path)


def test_nothing_after_program_end_is_sent(tmp_path):
    path = tmp_path / "ende.nc"
    path.write_text("G90 (kommentar)\nG0 X0 Y0 Z5\nM30\nG0 X50\n")
    job = SenderJob(path)
    assert job.lines == ["G90", "G0X0Y0Z5", "M30"]


def test_changed_file_and_warnings(rig, tmp_path):
    client, _, _ = rig()
    path = program(tmp_path, name="teil-ausgerichtet-20261227-111434.nc")
    job = SenderJob(path)
    assert not job.changed()
    path.write_text(path.read_text() + "\n")
    assert job.changed()
    assert start_warnings(client, job, None, True) == []
    assert "jetzigen Nullung" in start_warnings(client, job, None, False)[0]
    assert aligned_files([tmp_path, tmp_path / "fehlt"]) == [path]
    assert display_name(path) == "teil · 27.12. 11:14"
