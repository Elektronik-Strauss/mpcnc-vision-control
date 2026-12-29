"""A further or changed program with the remembered plate nulling, without nulling again."""
from types import SimpleNamespace

import numpy as np
import pytest

from mpcnc_vision.gcode import Program
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.workflow import is_aligned_output, realign_program
from tests.test_cross_d import ARCS, distort

SECOND = """G21 G90
G0 X0 Y0 Z5
G1 Z-0.5 F300
G1 X25 Y5
G2 X35 Y15 I0 J10
G1 X5 Y30
G0 Z5
"""


def written_by_machine(tmp_path, source, alignment):
    simulator = GrblSimulator()
    client = Grbl(simulator, simulator.title, timeout=.08, output_dir=tmp_path / "app")
    client.connect()
    client.arm()
    baseline = client.load_program(source)
    if alignment.linear is not None:
        client.transform_program(alignment.linear, baseline)
    else:
        client.rotate_program(-alignment.angle, baseline)
    return client.output


@pytest.mark.parametrize("with_d", [False, True])
def test_same_result_as_program_ausrichten(tmp_path, with_d):
    source = tmp_path / "teil2.nc"
    source.write_text(SECOND if not with_d else ARCS)
    _, linear = distort([(0, 0)], 1.7, (0.001, -0.0006), 0.1)
    alignment = SimpleNamespace(angle=1.7, linear=tuple(map(tuple, linear)) if with_d else None)
    expected = written_by_machine(tmp_path, source, alignment)
    output, note = realign_program(source, alignment, tmp_path / "app")
    assert note == "" and output.path.parent == tmp_path and "-ausgerichtet-" in output.path.name
    assert np.asarray(output.points) == pytest.approx(np.asarray(expected.points), abs=1e-6)


def test_aligned_files_are_never_aligned_twice(tmp_path):
    aligned = tmp_path / "teil2-ausgerichtet-20261220-101500.nc"
    aligned.write_text(SECOND)
    assert is_aligned_output(aligned) and not is_aligned_output(tmp_path / "teil2.nc")
    with pytest.raises(ValueError, match="schon eine ausgerichtete Datei"):
        realign_program(aligned, SimpleNamespace(angle=1.0, linear=None), tmp_path)


def test_incremental_program_is_refused_with_d(tmp_path):
    source = tmp_path / "g91.nc"
    source.write_text("G21 G91\nG1 X10 Y0 F300\n")
    linear = ((1.001, 0.0), (0.0, 1.0))
    with pytest.raises(Exception):
        realign_program(source, SimpleNamespace(angle=0.0, linear=linear), tmp_path)
    assert not list(tmp_path.glob("*-ausgerichtet-*"))
