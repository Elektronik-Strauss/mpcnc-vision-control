"""Marlin against its simulator: protocol, moves, zero, probing and programs."""
import time

import pytest

from mpcnc_vision.controllers.base import LinkError
from mpcnc_vision.controllers.marlin import Marlin, translate
from mpcnc_vision.controllers.marlin_sim import MarlinSimulator
from mpcnc_vision.sender import Sender, SenderJob, start_problems

HEAD = "G21 G90\nM3 S24000\nG0 Z5\nG0 X0 Y0\nG1 Z-1 F600\n"


def connected(speedup=200.0, arm=True, **kwargs):
    simulator = MarlinSimulator(**kwargs)
    simulator.speedup = speedup
    client = Marlin(simulator, "sim", timeout=0.5)
    client.time_scale = 1 / speedup
    client.connect()
    if arm:
        client.arm()
    return client, simulator


def write(tmp_path, body, head=HEAD):
    path = tmp_path / "teil.nc"
    path.write_text(head + body + "G0 Z5\nG0 X0 Y0\nM5\nM30\n")
    return path


@pytest.fixture
def sending():
    senders = []

    def make(client):
        sender = Sender()
        sender.client = client
        senders.append(sender)
        return sender

    yield make
    for sender in senders:
        sender.client.stop()
        sender.close()


def wait(condition, timeout=5):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "Zeit abgelaufen"
        time.sleep(0.005)


def test_connects_reads_version_and_never_trusts_an_old_zero():
    client, _ = connected()
    assert client.version == "2.1.2.5" and client.reset_seen and client.zeroed == set()
    assert client.position() == (100, 100, 35) and client.note == ""
    assert "EMERGENCY_PARSER" in connected(emergency_parser=False)[0].note


def test_garbled_line_is_repeated_and_executed_once():
    client, simulator = connected()
    simulator.garble = {client.number + 3}
    client.jog("X", 10, 3000)
    assert simulator.machine["X"] == pytest.approx(110)
    moves = [line for line in simulator.commands if line.startswith("G1")]
    assert len(moves) == len(set(moves)) == 2 and not simulator.garble


def test_moves_zero_and_work_position():
    client, simulator = connected()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    assert client.wco == (100, 100, 35) and client.zeroed == set("XYZ")
    client.jog_step({"X": 20, "Y": 10}, 3000)
    client.check_zero(5, 3000, 600)
    assert simulator.machine == pytest.approx({"X": 100, "Y": 100, "Z": 40})
    assert client.move_xy((90, 80), 3000) == pytest.approx((90, 80, 40))
    client.prepare_relative()
    assert client.position() == pytest.approx((-10, -20, 5))


def test_nothing_moves_without_release():
    client, simulator = connected(arm=False)
    for action in (lambda: client.jog("X", 1, 600), lambda: client.zero_axes({"X": 0})):
        with pytest.raises(LinkError, match="freigabe"):
            action()
    assert not any(line.startswith(("G1", "G92")) for line in simulator.commands)


def test_held_jog_stops_after_release():
    client, simulator = connected(speedup=1.0)
    client.jog_start({"X": 1}, 1200)
    for _ in range(3):
        time.sleep(client.JOG_TICK)
        assert client.jog_continue()
    client.cancel_jog_now()
    place = client.jog_stop()
    assert place[0] == pytest.approx(simulator.machine["X"], abs=0.01) and 110 < place[0] < 130


def test_stop_during_a_move_halts_and_locks():
    client, simulator = connected(speedup=1.0)
    import threading
    threading.Timer(0.3, client.stop).start()
    with pytest.raises(LinkError):
        client.jog("X", 50, 1200)
    assert "M410" in simulator.commands and simulator.machine["X"] < 115 and client.abort.is_set()


def test_probe():
    client, simulator = connected()
    simulator.sensor_z = 12.0
    assert client.probe_z(30, 100, 20) == pytest.approx(12.0)
    assert simulator.machine["Z"] == pytest.approx(35)
    client, simulator = connected()
    with pytest.raises(LinkError, match="reach target"):
        client.probe_z(5, 100, 20)
    client, simulator = connected(g38=False)
    with pytest.raises(LinkError, match="G38_PROBE_TARGET"):
        client.probe_z(5, 100, 20)


def test_translation(tmp_path):
    job = SenderJob(write(tmp_path, "X10 F900\nG4 P0.5\nG91\nX5\nG90\nM0\nG2 X25 Y0 I5 J0\n"))
    steps = list(translate(job, 2400, 480))
    lines = [step.text for step in steps]
    assert lines[:3] == ["M3 S24000", "G0 Z5 F480", "G0 X0 Y0 F2400"]
    assert "G4 S0.5" in lines and "G1 X15 F900" in lines
    assert not any(line.startswith(("G2", "G91", "M30", "M0")) for line in lines)
    assert sum(step.pause for step in steps) == 1
    arc = [step for step in steps if job.lines[step.index].startswith("G2")]
    assert len(arc) > 10 and arc[-1].end == pytest.approx((25, 0, -1))
    assert max(step.seconds for step in steps) <= 1.0001


def test_program_runs_to_the_end_twice(sending, tmp_path):
    client, simulator = connected()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    sender = sending(client)
    job = SenderJob(write(tmp_path, "".join(f"G1 X{i % 7} Y{i % 5} F1500\n" for i in range(1, 120))))
    for _ in range(2):
        assert start_problems(client, job) == []
        sender.start(client, job)
        assert sender.events.get(timeout=10) == ("done", "Programm fertig", False)
        assert sender.fraction == 1.0
    assert client.position() == pytest.approx((100, 100, 40))
    assert simulator.commands[-3:-1] != [] and "M30" not in simulator.commands


def test_unknown_spindle_command_is_skipped(sending, tmp_path):
    client, simulator = connected()
    simulator.spindle = False
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    sender = sending(client)
    sender.start(client, SenderJob(write(tmp_path, "X5\n")))
    assert sender.events.get(timeout=10)[0] == "done"


def test_pause_override_resume_and_stop_keep_the_position(sending, tmp_path):
    client, simulator = connected(speedup=10.0)
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    sender = sending(client)
    job = SenderJob(write(tmp_path, "".join(f"G1 X{50 * (i % 2)} F1500\n" for i in range(1, 60))))
    sender.start(client, job)
    wait(lambda: sender.done > 6)
    sender.pause()
    wait(lambda: sender.paused)
    place = dict(simulator.machine)
    time.sleep(0.2)
    assert simulator.machine == place and not simulator.blocks
    sender.override("feed", 10)
    sender.resume()
    wait(lambda: simulator.feed == 110)
    sender.stop()
    assert sender.events.get(timeout=10)[::2] == ("stopped", False)
    assert client.zeroed == set("XYZ") and client.armed and "M410" not in simulator.commands
    assert client.position() == pytest.approx(tuple(simulator.machine.values()), abs=0.01)


@pytest.mark.parametrize("failure, words", [("restart", "neu gestartet"), ("kill", "halted"),
                                            ("silent", "antwortet nicht")])
def test_failures_lose_the_position(sending, tmp_path, monkeypatch, failure, words):
    client, simulator = connected()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    exchange = client.exchange
    monkeypatch.setattr(client, "exchange", lambda line, timeout=None, quiet=False: exchange(line, 1.0, quiet))
    simulator.fail_at = (12, failure)
    sender = sending(client)
    sender.start(client, SenderJob(write(tmp_path, "".join(f"X{i}\n" for i in range(30)))))
    kind, text, lost = sender.events.get(timeout=10)
    assert kind == "failed" and lost and words in text and client.zeroed == set()


def test_start_button_on_an_end_stop_input(sending):
    client, simulator = connected()
    sender = sending(client)
    sender.watch = True
    time.sleep(0.6)
    simulator.pressed = {"z_min"}
    time.sleep(0.4)
    simulator.pressed = set()
    assert sender.events.get(timeout=2) == ("button",)
