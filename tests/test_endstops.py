"""Movable X/Y end switches as reference, against the GRBL simulator."""
from types import SimpleNamespace

import pytest

from mpcnc_vision import endstops
from mpcnc_vision.controllers.base import LinkError
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator


def rig(x=98.7, y=99.1, zero=True):
    simulator = GrblSimulator()
    simulator.switches = {"X": x, "Y": y}
    client = Grbl(simulator, "sim", timeout=0.3)
    client.connect()
    client.arm()
    if zero:
        client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    return client, simulator


def test_teach_measures_offset_and_parks_beside_released_switches():
    client, simulator = rig()
    found = endstops.teach(client, 5.0)
    assert found["X"] == pytest.approx(-1.3, abs=0.03) and found["Y"] == pytest.approx(-0.9, abs=0.03)
    assert simulator.machine["X"] == pytest.approx(98.7 + endstops.PULL_OFF, abs=0.05)
    assert simulator.machine["Z"] == pytest.approx(40)          # lifted before travelling
    assert not client.report()["pins"]
    assert client.zeroed == set("XYZ") and client.wco[:2] == (100, 100)     # zero untouched


def test_teach_with_pressed_switch():
    client, _ = rig(x=100.8)
    assert endstops.teach(client, 5.0)["X"] == pytest.approx(0.8, abs=0.03)


@pytest.mark.parametrize("steps", [0.0, 0.64, -0.64, 12.0, -12.0])
def test_check_finds_lost_steps_in_both_directions(steps):
    client, simulator = rig()
    endstops.teach(client, 5.0)
    client.jog_step({"X": 60, "Y": 40}, 1000)
    simulator.lost["X"] = steps
    result = endstops.check(client, 5.0)
    assert result["X"] == pytest.approx(-steps, abs=0.05) and abs(result["Y"]) < 0.05
    assert endstops.lost(result) == bool(steps)
    # after the loss X0/Y0 come back from the switches: the real carriage stands over the real zero again
    client.zeroed.clear()
    endstops.restore(client)
    client.move_to_work_xy((0, 0), 1000)
    assert simulator.machine["X"] + simulator.lost["X"] == pytest.approx(100, abs=0.05)


def test_zero_survives_controller_restart():
    client, simulator = rig()
    taught = endstops.teach(client, 5.0)
    client.jog_step({"X": 80, "Y": 30}, 1000)
    # restart: the controller calls this place 0/0/0, G54 stays in the EEPROM
    real = dict(simulator.machine)
    simulator.machine = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    simulator.switches = {axis: place - real[axis] for axis, place in simulator.switches.items()}
    simulator.out.extend(["Grbl 1.1h ['$' for help]"])
    client = Grbl(simulator, "sim", timeout=0.3)
    client.connect()
    assert client.reset_seen and not client.zeroed
    client.arm()
    client.switches = taught
    with pytest.raises(endstops.SwitchError, match="nicht genullt"):
        endstops.check(client, 5.0)
    endstops.restore(client)
    assert client.zeroed == {"X", "Y"} and client.switches == taught
    client.move_to_work_xy((0, 0), 1000)
    assert simulator.machine["X"] + real["X"] == pytest.approx(100, abs=0.05)
    assert simulator.machine["Y"] + real["Y"] == pytest.approx(100, abs=0.05)
    assert simulator.machine["Z"] == 0                          # Z unknown: never moved


def test_new_zero_forgets_switches_but_z_does_not():
    client, _ = rig()
    endstops.teach(client, 5.0)
    client.zero_axes({"Z": 0})
    assert client.switches
    client.zero_axes({"X": 0})
    assert not client.switches
    with pytest.raises(endstops.SwitchError, match="einlernen"):
        endstops.check(client, 5.0)


def test_missing_stuck_and_noisy_switch_keep_the_session():
    client, _ = rig(x=20)
    with pytest.raises(endstops.SwitchError, match="nicht gefunden"):
        endstops.teach(client, 5.0)
    assert not client.switches and not client.abort.is_set()
    client, _ = rig(x=500)
    with pytest.raises(endstops.SwitchError, match=r"\$5"):
        endstops.teach(client, 5.0)
    client, simulator = rig()
    simulator.glitch = 1
    assert endstops.teach(client, 5.0)["X"] == pytest.approx(-1.3, abs=0.03)
    client, simulator = rig()
    seen = client.report
    client.report = lambda: seen() if not simulator.glitch else seen()
    client.jog_step({"X": 20}, 1000)
    simulator.glitch = 0
    count = {"n": 0}

    def noisy():
        count["n"] += 1
        if count["n"] == 12:
            simulator.glitch = 1
        return seen()
    client.report = noisy
    assert endstops.teach(client, 5.0)["X"] == pytest.approx(-1.3, abs=0.03)


def test_hard_limits_and_stop():
    client, simulator = rig()
    client.settings[21] = 1.0
    with pytest.raises(endstops.SwitchError, match=r"\$21"):
        endstops.teach(client, 5.0)
    client.settings[21] = 0.0
    seen, count = client.report, {"n": 0}

    def stopping():
        count["n"] += 1
        if count["n"] == 15:
            client.stop()
        return seen()
    client.report = stopping
    with pytest.raises(LinkError):
        endstops.teach(client, 5.0)
    assert "!" in simulator.commands


def test_program_into_the_switch():
    summary = {"MIN X": -4.0, "MIN Y": 0.0, "MAX X": 50.0, "MAX Y": 40.0}
    client = SimpleNamespace(switches={"X": -1.3, "Y": -0.9}, switch_side={"X": -1, "Y": -1})
    assert endstops.crossing(client, summary) == {"X": pytest.approx(2.7)}
    client = SimpleNamespace(switches={"X": 45.0, "Y": 60.0}, switch_side={"X": 1, "Y": 1})
    assert endstops.crossing(client, summary) == {"X": pytest.approx(5.0)}


@pytest.mark.parametrize("steps", [0.0, 5.0, -5.0])
def test_switches_on_the_other_side(steps):
    client, simulator = rig(x=102.0, y=101.5)
    client.switch_side = simulator.switch_side = {"X": 1, "Y": 1}
    found = endstops.teach(client, 5.0)
    assert found == {"X": pytest.approx(2.0, abs=0.03), "Y": pytest.approx(1.5, abs=0.03)}
    assert simulator.machine["X"] == pytest.approx(102.0 - endstops.PULL_OFF, abs=0.05)
    client.jog_step({"X": -60, "Y": -40}, 1000)
    simulator.lost["X"] = steps
    assert endstops.check(client, 5.0)["X"] == pytest.approx(-steps, abs=0.05)
    client.zeroed.clear()
    endstops.restore(client)
    client.move_to_work_xy((0, 0), 1000)
    assert simulator.machine["X"] + simulator.lost["X"] == pytest.approx(100, abs=0.05)
