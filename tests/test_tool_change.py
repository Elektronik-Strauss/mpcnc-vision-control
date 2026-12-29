"""Tool changes in the program, height correction, inches: the program side and the way through the senders."""
import math

import pytest

from mpcnc_vision.gcode import Program
from mpcnc_vision.sender import SenderJob, start_problems

from test_marlin import connected
from test_sender import result, rig  # noqa: F401

TWO_TOOLS = """G21 G90
T1 M6 (Schruppfräser 6 mm)
M3 S20000
G0 Z5
G0 X0 Y0
G1 Z-1 F600
G1 X20 Y0
G0 Z5
M5
(Gravierstichel)
T2 M6 (Gravierstichel)
X5 Y5
G1 Z-0.5 F300
X30
G0 Z5
G0 X0 Y0
M30
"""


def write(tmp_path, text, name="zwei.nc"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_first_tool_is_only_named_and_change_is_found(tmp_path):
    job = SenderJob(write(tmp_path, TWO_TOOLS))
    assert job.tool == "T1 · Schruppfräser 6 mm"
    change, = job.changes
    assert change.tool == "T2 · Gravierstichel" and change.place == (20, 0, 5)
    assert not any("M6" in line or "T2" in line for line in job.lines)
    assert job.lines[change.index] == "G0X5Y5"            # the motion is named again
    assert job.resume_lines(change, (3, 4, 30)) == ["F600", "S20000", "G0X20.0000Y0.0000", "G0Z5.0000"]
    assert job.resume_lines(change, (3, 4, 1))[0] == "G0Z5.0000"


def test_pause_after_new_tool_number_is_a_tool_change(tmp_path):
    job = SenderJob(write(tmp_path, TWO_TOOLS.replace("T2 M6 (Gravierstichel)", "T2\nM0")))
    assert len(job.changes) == 1 and "M0" not in job.lines


def test_running_spindle_is_switched_on_again(tmp_path):
    job = SenderJob(write(tmp_path, TWO_TOOLS.replace("M5\n", "")))
    assert "M3S20000" in job.changes[0].restore


@pytest.mark.parametrize("old, new, words", [("G0 Z5\nM5", "G1 Z-1\nM5", "im Material"),
                                             ("T2 M6", "G91\nT2 M6", "G90"), ("T2 M6", "T2 M6 X3 Y3", "Fahrt")])
def test_unsafe_tool_changes_are_refused(tmp_path, old, new, words):
    with pytest.raises(ValueError, match=words):
        SenderJob(write(tmp_path, TWO_TOOLS.replace(old, new)))


def run_two_tools(client, simulator, sender, job):
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    sender.start(client, job)
    assert result(sender) == ("change", "Werkzeugwechsel: T2 · Gravierstichel", False)
    assert sender.waiting() is job.changes[0]
    assert start_problems(client, job) == ["Z noch nicht genullt"]
    assert client.position() == pytest.approx((120, 100, 40), abs=.02)      # work 20/0/5
    client.jog_step({"X": 7, "Y": -3}, 600)          # the operator moves freely
    client.zero_axes({"Z": 25})                      # the next tool is 20 mm longer
    simulator.commands.clear()
    sender.start(client, job, resume=True)
    assert result(sender)[0] == "done" and sender.waiting() is None and sender.fraction == 1.0
    assert client.position() == pytest.approx((100, 100, 20), abs=.02)


def test_tool_change_with_grbl(rig, tmp_path):  # noqa: F811
    client, simulator, sender = rig()
    run_two_tools(client, simulator, sender, SenderJob(write(tmp_path, TWO_TOOLS)))
    moves = [c for c in simulator.commands if c.startswith("G0")]
    assert moves[:3] == ["G0X20.0000Y0.0000", "G0Z5.0000", "G0X5Y5"]     # over the place first, then down


def test_tool_change_with_marlin(rig, tmp_path):  # noqa: F811
    _, _, sender = rig()
    client, simulator = connected()
    sender.client = client
    run_two_tools(client, simulator, sender, SenderJob(write(tmp_path, TWO_TOOLS)))


def test_new_xy_zero_ends_the_waiting_program(rig, tmp_path):  # noqa: F811
    client, _, sender = rig()
    job = SenderJob(write(tmp_path, TWO_TOOLS))
    client.zero_axes({"X": 0, "Y": 0, "Z": 0})
    sender.start(client, job)
    assert result(sender)[0] == "change"
    client.zero_axes({"X": 0, "Z": 0})
    assert sender.waiting() is None
    with pytest.raises(ValueError, match="Werkzeugwechsel"):
        sender.start(client, job, resume=True)


def test_inch_program_becomes_millimetres(tmp_path):
    program = Program(write(tmp_path, "%\nO1000\nG90 G20 G17\nG0 X1 Y0\nG43 Z1 H1\nG1 Z-.1 F10\nG2 X2 Y0 I.5 J0\n"))
    assert program.points[0] == (25.4, 0, 25.4)
    assert program.summary()["MAX X"] == pytest.approx(50.8)
    assert "F254.0000" in program.lines[5] and "G21" in program.lines[2]


def test_umlauts_in_the_windows_encoding(tmp_path):
    path = tmp_path / "alt.nc"
    path.write_bytes("G90 (Fräser für Tür)\nG0 X0 Y0 Z5\nG1 Z-1 F100\n".encode("cp1252"))
    assert SenderJob(path).lines[0] == "G90"


def test_leveled_program_follows_the_surface(tmp_path):
    path = write(tmp_path, "G90\nG0 Z5\nG0 X0 Y0\nG1 Z-1 F600\nG1 X40\nG2 X0 Y0 I-20 J0\nG0 Z5\nM30\n")

    def surface(x, y):
        return 0.01 * x - 0.02 * y

    job = SenderJob(path, surface=surface)
    cuts = [(x, y, z) for _, rapid, x, y, z in job.path_points if not rapid]
    assert len(cuts) > 40
    assert all(z == pytest.approx(-1 + surface(x, y), abs=1e-3) for x, y, z in cuts[1:])
    assert max(math.dist(a[:2], b[:2]) for a, b in zip(cuts, cuts[1:])) <= 5.001
    assert job.numbers[-1] == 8 and max(job.numbers) == 8          # messages name the line of the file


def test_tool_change_survives_alignment_and_leveling(tmp_path):
    program = Program(write(tmp_path, TWO_TOOLS)).rotated(10, tmp_path / "gedreht.nc")
    job = SenderJob(program.path, surface=lambda x, y: 0.1)
    assert job.changes[0].tool == "T2 · Gravierstichel"
    assert job.changes[0].place[2] == pytest.approx(5.1)


