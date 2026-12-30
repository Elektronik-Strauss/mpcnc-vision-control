"""Parking place: the cutter waits where the operator wants, the program keeps its zero at X0/Y0."""
import pytest

from mpcnc_vision.sender import SenderJob, start_problems
from mpcnc_vision.safety import Limits

from test_marlin import connected
from test_sender import program, result, rig  # noqa: F401
from test_sender_ui import spin, window  # noqa: F401
from test_tool_change import TWO_TOOLS, write

PARK = (60.0, -25.0)
STOP = "G21 G90\nG0 Z5\nG0 X0 Y0\nG1 Z-1 F600\nG1 X20\nG0 Z4\nM0\nX5 Y5\nG1 Z-1\nX9\nG0 Z8\nG0 X0 Y0\nM30\n"


def test_way_to_zero_is_replaced(tmp_path):
    path = program(tmp_path, body="X10 Y3 F900\n")
    job = SenderJob(path, park=PARK)
    assert job.lines[-4:] == ["G0Z5.0000", "G0X60.0000Y-25.0000", "M5", "M30"]
    assert job.end == (60, -25, 5) and SenderJob(path).end == (0, 0, 5)
    assert len(job.lines) == len(job.blocks) == len(job.numbers) == len(job.seconds)
    assert job.path_points[-1][1:] == (True, 60, -25, 5) and (0, 0) not in [p[2:4] for p in job.path_points[-3:]]
    assert job.summary["MAX X"] == 60 and job.summary["MIN Y"] == -25


@pytest.mark.parametrize("tail", ["", "M30\n", "M5\nG0 Z5 M9\nX0 Y0\nM2\n", "G0 X0 Y0 Z5\n", "G91\nG0 Z6\nG90\nM30\n"])
def test_every_kind_of_ending_rises_first(tmp_path, tail):
    job = SenderJob(write(tmp_path, "G21 G90\nG0 Z5\nG0 X0 Y0\nG1 Z-1 F600\nG1 X20\n" + tail), park=PARK)
    moves = [block for _, block in job.blocks if block is not None]
    assert moves[-1]["end"][:2] == [60, -25] and moves[-2]["end"][2] >= 5 and moves[-2]["end"][:2] == [20, 0]
    assert ("M9" in tail) == any("M9" in line for line in job.lines)


def test_parking_place_outside_the_travel_is_refused(rig, tmp_path):  # noqa: F811
    client, _, _ = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    limits = Limits((0, 0, 0), (150, 150, 80), 45, 500)
    path = program(tmp_path)
    assert start_problems(client, SenderJob(path), limits) == []
    assert start_problems(client, SenderJob(path, park=PARK), limits) == ["Programm verlässt den Fahrbereich in X"]


def run(client, simulator, sender, tmp_path):
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    job = SenderJob(write(tmp_path, TWO_TOOLS), park=PARK)
    sender.start(client, job)
    assert result(sender)[0] == "change"
    assert client.position() == pytest.approx((160, 75, 40), abs=.02)       # parked at work 60/-25/5
    client.jog_step({"X": -7}, 600)
    client.zero_axes({"Z": 5})
    simulator.commands.clear()
    sender.start(client, job, resume=True)
    assert result(sender)[0] == "done"
    assert client.position()[:2] == pytest.approx((160, 75), abs=.02)
    return [c for c in simulator.commands if c.startswith("G0")]


def test_tool_change_and_end_with_grbl(rig, tmp_path):  # noqa: F811
    client, simulator, sender = rig()
    moves = run(client, simulator, sender, tmp_path)
    assert moves[:3] == ["G0X20.0000Y0.0000", "G0Z5.0000", "G0X5Y5"] and "G0X0Y0" not in moves


def test_tool_change_and_end_with_marlin(rig, tmp_path):  # noqa: F811
    _, _, sender = rig()
    client, simulator = connected()
    sender.client = client
    run(client, simulator, sender, tmp_path)


def test_program_stop_parks_and_keeps_z(rig, tmp_path):  # noqa: F811
    client, simulator, sender = rig()
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    job = SenderJob(write(tmp_path, STOP), park=PARK)
    sender.start(client, job)
    assert result(sender) == ("change", "Pause im Programm", False)
    assert client.position()[:2] == pytest.approx((160, 75), abs=.02) and "Z" in client.zeroed
    simulator.commands.clear()
    sender.start(client, job, resume=True)
    assert result(sender)[0] == "done"
    moves = [c for c in simulator.commands if c.startswith("G0")]
    assert moves[:3] == ["G0X20.0000Y0.0000", "G0Z4.0000", "G0X5Y5"]        # up is not needed, it parks at the top
    assert "M0" in SenderJob(write(tmp_path, STOP)).lines                   # without a place: the usual stop


def test_place_is_set_on_the_page(window):  # noqa: F811
    page = window.sender_page
    page.zero("XYZ")
    spin(lambda: window.job is None)
    window.link.jog_step({"X": 30, "Y": 12}, 2000)
    page.park_here()
    spin(lambda: window.job is None)
    assert page.config["park"] == [30, 12] and page.job.end[:2] == (30, 12)
    assert "X 30 / Y 12" in page.park_state.text()
    window.link.jog_step({"X": -10}, 2000)
    page.go_park()
    spin(lambda: window.job is None)
    work = [m - o for m, o in zip(window.link.status()[1], window.link.wco)]
    assert work[:2] == pytest.approx([30, 12], abs=.02) and work[2] >= page.job.end[2]
    page.set_park(None)
    assert page.job.end[:2] == (0, 0) and page.park_go.isHidden()
