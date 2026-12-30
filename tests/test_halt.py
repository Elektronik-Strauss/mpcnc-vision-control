""""Anhalten": every routine that drives ends at once, the session, the position and the zero stay."""
import threading
import time

import pytest
from PySide6.QtCore import Qt

from mpcnc_vision import endstops, surface
from mpcnc_vision.controllers.base import Cancelled, LinkError
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.widgets import PhotoDialog
import test_marlin
from test_plate_codes import CODE, bench, press  # noqa: F401
from test_sender_ui import key, spin, window  # noqa: F401

MOVES = ("$J", "G38", "G1")


def grbl(switches=False):
    simulator = GrblSimulator()
    simulator.settings[21] = 0
    if switches:
        simulator.switches = {"X": 98.0, "Y": 98.5}
    client = Grbl(simulator, "sim", timeout=0.5)
    client.connect()
    client.arm()
    return client, simulator


def marlin():
    client, simulator = test_marlin.connected(speedup=40.0)
    client.JOG_LEAD = 0.5
    return client, simulator


def drives(simulator):
    return [c for c in simulator.commands if c.startswith(MOVES)]


def halt_at(client, simulator, number):
    """Press "Anhalten" right after the ``number``-th command that moves the machine."""
    write, seen = simulator.write, []

    def watched(data):
        write(data)
        text = data.decode("latin-1").partition(" ")[2] if data.startswith(b"N") else data.decode("latin-1")
        if text.startswith(MOVES):
            seen.append(text)
            if len(seen) == number:
                client.halt()

    simulator.write = watched
    return seen


ROUTINES = {
    "step": lambda c: c.jog_step({"X": 30, "Y": -10}, 1500),
    "camera": lambda c: c.move_xy((160, 130), 1500),
    "zero": lambda c: c.check_zero(10, 1500, 600),
    "park": lambda c: c.go_over((50, 20), 10, 1500, 600),
    "probe": lambda c: c.probe_z(20, 300, 60),
    "grid": lambda c: surface.probe(c, [0, 10], [0, 10], thickness=0, height=2, reach=2, travel_feed=1500, feed=300,
                                    slow_feed=60),
}


@pytest.mark.parametrize("make", [grbl, marlin])
@pytest.mark.parametrize("name", list(ROUTINES))
def test_every_routine_stops_and_starts_again(make, name):
    client, simulator = make()
    simulator.probe_rate = 100.0
    simulator.sensor_z = 25.0 if name == "probe" else None
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    if name == "grid":
        simulator.sensor_z = 35.0
        client.jog_step({"Z": 2}, 1500)
    wco, routine = client.wco, ROUTINES[name]
    simulator.commands.clear()
    routine(client)
    count = len(drives(simulator))
    assert count >= 1
    for number in sorted({1, 2, 3, count // 2, count - 1} & set(range(1, count + 1))):
        client.ready_again()
        simulator.write = type(simulator).write.__get__(simulator)
        if name == "probe":
            client.move_xy((100, 100), 3000)
            client.jog_step({"Z": 35 - client.position()[2]}, 1500) if abs(client.position()[2] - 35) > .01 else None
        if name in ("step", "camera", "zero", "park"):
            client.move_xy((120, 90), 3000)
        seen = halt_at(client, simulator, number)
        try:
            routine(client)
        except Cancelled:
            pass
        else:
            assert len(seen) < number                               # shorter way than before: never pressed
            continue
        assert len(seen) == number                                  # not one more move
        place = client.stable_position()                            # stands, and the app knows where
        assert place == pytest.approx(tuple(simulator.machine.values()), abs=.011)
        assert client.armed and client.checked and client.wco == wco and client.zeroed == set("XYZ")
        assert not client.moving
    simulator.write = type(simulator).write.__get__(simulator)
    client.ready_again()
    client.move_xy((100, 100), 3000)
    if client.position()[2] < 37:
        client.jog_step({"Z": 37 - client.position()[2]}, 1500)
    routine(client)                                                 # starts again without connecting


def test_probing_stops_on_the_way_down():
    for client, simulator in (grbl(), marlin()):
        simulator.probe_rate = 5.0 if isinstance(client, Grbl) else 5.0 / 40
        simulator.sensor_z = 10.0
        timer = threading.Timer(0.6, client.halt)
        timer.start()
        with pytest.raises(Cancelled):
            client.probe_z(30, 300, 60)
        assert 28 < simulator.machine["Z"] < 34.5 and client.armed
        client.ready_again()
        client.jog_step({"Z": 5}, 600)


def test_marlin_brakes_after_a_short_rest_only():
    client, simulator = test_marlin.connected(speedup=1.0)
    threading.Timer(0.8, client.halt).start()
    start = time.monotonic()
    with pytest.raises(Cancelled):
        client.jog_step({"X": 90}, 600)                              # would take 9 s
    assert time.monotonic() - start < 2.2 and 105 < simulator.machine["X"] < 118
    assert "M410" not in simulator.commands


def test_end_switches():
    client, simulator = grbl(switches=True)
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    for operation in (endstops.teach, endstops.check):
        for number in (1, 2, 4, 7):
            client.ready_again()
            client.move_xy((100, 100), 3000)
            write = simulator.write
            seen = halt_at(client, simulator, number)
            with pytest.raises(Cancelled):
                operation(client, 5.0)
            simulator.write = write
            assert len(seen) == number and client.armed and simulator.state == "Idle"
        client.ready_again()
        client.move_xy((100, 100), 3000)
        endstops.teach(client, 5.0)


def test_waiting_ends_too():
    client, _ = grbl()
    threading.Timer(0.2, client.halt).start()
    with pytest.raises(Cancelled):
        surface.wait_for(threading.Event(), client)
    client.ready_again()
    threading.Timer(0.2, client.stop).start()
    with pytest.raises(LinkError):
        surface.wait_for(threading.Event(), client)
    client.ready_again()
    assert client.cancel.is_set()                                   # STOPP is not taken back


# -- the button --------------------------------------------------------------------------------------
def test_button_is_red_big_and_always_on(window):  # noqa: F811
    panel = window.side_jog
    assert panel.halt.text() == "Anhalten" and panel.halt.isVisible()
    window.nav.setCurrentRow(0)
    window.submit(lambda: window.link.move_xy((180, 160), 600), lambda _: pytest.fail("ging weiter"))
    window.refresh()
    assert panel.halt.isEnabled() and window.routine_running()
    panel.halt.pressed.emit()
    spin(lambda: window.job is None)
    assert "Angehalten" in window.footer.text() and window.link.armed and not window.link.abort.is_set()
    assert window.tabs.isEnabled()
    window.submit(lambda: window.link.move_xy((120, 110), 600), window.on_position)
    spin(lambda: window.job is None)
    assert window.last_xyz[:2] == pytest.approx((120, 110))
    panel.set_keys(False)
    assert panel.halt.isEnabled() and not panel.keys[0].isEnabled()


def test_escape_and_no_next_step(window):  # noqa: F811
    window.submit(lambda: window.link.move_xy((180, 160), 600), lambda _: None, visible=False)
    key(window, Qt.Key.Key_Escape)
    spin(lambda: window.job is None)
    assert "Angehalten" in window.footer.text()
    done = []
    window.submit(lambda: 1, lambda _: (done.append(1), window.submit(lambda: 2, done.append)), visible=False)
    window.link.halt()                                              # too late for the first step
    spin(lambda: window.job is None)
    assert done == [1] and window.job is None


def test_program_pauses(window):  # noqa: F811
    page = window.sender_page
    window.link.transport.speedup = 1
    page.zero("XYZ")
    spin(lambda: window.job is None)
    page.start_or_resume()
    if not page.sender.running:
        page.start_or_resume()
    spin(lambda: page.sender.running and page.sender.report["state"] == "Run")
    window.side_jog.halt.pressed.emit()
    spin(lambda: page.sender.paused)
    window.refresh()
    assert window.side_jog.halt.isEnabled() and not window.link.abort.is_set()
    page.stop()
    spin(lambda: not page.sender.running)
    assert window.link.armed


def test_nulling_can_be_halted_anywhere(bench):  # noqa: F811
    window, _, start = bench
    simulator = window.link.transport
    for number in (1, 3, 5, 7):
        dialog = start([(120, CODE)])
        seen = halt_at(window.link, simulator, number)
        press(window, dialog, "Los")
        simulator.write = type(simulator).write.__get__(simulator)
        spin(lambda: window.job is None)
        assert len(seen) == number and window.link.armed
        assert "Angehalten" in dialog.message.text() and dialog.plate is None and dialog.waiting == "A"
        start([(120, CODE)])                                        # camera back over cross A
        press(window, dialog, "Los")
        assert dialog.result is not None, dialog.message.text()


def test_camera_measurement_is_halted_and_closing_halts(bench):  # noqa: F811
    window, _, start = bench
    dialog = start([])
    window.camera.config["settle_time"] = 5.0
    began = time.monotonic()
    dialog.find("A")
    threading.Timer(0.3, window.link.halt).start()
    spin(lambda: window.job is None and not dialog.pending)
    assert "Angehalten" in dialog.message.text() and time.monotonic() - began < 2
    dialog.find("A")
    dialog.show()
    dialog.close()
    spin(lambda: window.job is None and not dialog.pending)
    assert "Angehalten" in window.footer.text() and window.link.armed


def test_photo_can_be_halted(window):  # noqa: F811
    import numpy as np
    from mpcnc_vision import ui
    carrier = ui.DEMO
    old, carrier.calibration_tag = carrier.calibration_tag, "kamera"
    try:
        window.set_plate_pose(carrier.id, np.eye(2), np.zeros(2))
        simulator = window.link.transport
        halt_at(window.link, simulator, 2)
        window.photograph_plate()
        moves = len(drives(simulator))
        spin(lambda: window.job is None, 20)
        assert "Angehalten" in window.footer.text() and window.link.armed
        assert len(drives(simulator)) <= moves + 2 and window.plate_photo(carrier) is None
        simulator.write = type(simulator).write.__get__(simulator)
        window.photograph_plate()
        spin(lambda: window.job is None, 40)
        assert window.plate_photo(carrier) is not None
    finally:
        carrier.calibration_tag = old


def test_photo_question_knows_the_height(window):  # noqa: F811
    low = PhotoDialog(window, (300, 200), 2.4)
    assert low.rise.value() == 8 and "2.4 mm" in low.height_note.text()
    assert PhotoDialog(window, (300, 200), 25.0).rise.value() == 0
    unknown = PhotoDialog(window, (300, 200), None)
    assert unknown.rise.value() == 0 and "nicht genullt" in unknown.height_note.text()
