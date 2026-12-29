from dataclasses import replace
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import pytest

from mpcnc_vision.controllers.base import LinkError
from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.geometry import Alignment
from mpcnc_vision.vision import Hit
from mpcnc_vision.workflow import Measurement, apply_correction, identify_groups
import math
import time

DEMO = Path(__file__).resolve().parents[1] / "mpcnc_vision" / "assets" / "demo.nc"


def setup(folder):
    emulator = GrblSimulator()
    client = Grbl(emulator, emulator.title, output_dir=folder / "out", beside_source=False)
    client.connect()
    client.arm()
    baseline = client.load_program(DEMO)
    machine, work = client.prepare_relative()
    alignment = Alignment(3, (2, 4), (88, 96), .01, .01)
    measurement = Measurement(alignment, "Test", "demo", "token1", time.monotonic())
    return client, emulator, baseline, machine, work, measurement


def test_correction_claim_is_one_shot(tmp_path):
    client, emulator, baseline, machine, work, measurement = setup(tmp_path)
    journal = tmp_path / "journal.sqlite"
    result = apply_correction(client, measurement, journal, machine, work, baseline)
    assert result == pytest.approx((12, 4, 35))
    assert client.output is not None
    with pytest.raises(LinkError, match="schon verwendet"):
        apply_correction(client, measurement, journal, machine, result, baseline)
    assert sum(cmd.startswith("G10") for cmd in emulator.commands) == 1


def test_stale_data_never_writes(tmp_path):
    client, emulator, baseline, machine, work, measurement = setup(tmp_path)
    with pytest.raises(ValueError, match="zu alt"):
        apply_correction(client, replace(measurement, created=0), tmp_path / "journal.sqlite",
                         machine, work, baseline, max_age=-1)
    assert client.output is None and not any(cmd.startswith("G10") for cmd in emulator.commands)


def test_partial_write_is_journaled_and_stops(tmp_path, monkeypatch):
    client, emulator, baseline, machine, work, measurement = setup(tmp_path)
    write = emulator.write

    def fail_after_rotation(data):
        if data.startswith(b"G10"):
            raise OSError("Verbindung verloren nach Rotation")
        write(data)

    monkeypatch.setattr(emulator, "write", fail_after_rotation)
    journal = tmp_path / "journal.sqlite"
    with pytest.raises(LinkError, match="Verbindung"):
        apply_correction(client, measurement, journal, machine, work, baseline)
    assert client.abort.is_set()
    with sqlite3.connect(journal) as db:
        assert db.execute("SELECT state FROM changes").fetchone()[0] == "begonnen"
    assert client.output is not None


def test_identification_rejects_mixed_carriers():
    plane = {"matrix": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
             "domain": [[0, 0], [100, 0], [100, 100], [0, 100]]}
    carriers = [SimpleNamespace(id="A", precision=True, marker_ids=[11, 12, 13]),
                SimpleNamespace(id="B", precision=False, marker_ids=[21, 22, 23])]
    hits = {(False, 23): Hit((32, 44), .97)}
    key, matches = identify_groups(carriers, hits, plane, (100, 101))
    assert key == "B" and matches[23].xy == (132, 145)
    hits[True, 11] = Hit((42, 44), .92)
    with pytest.raises(ValueError, match="Mehrere Platten"):
        identify_groups(carriers, hits, plane, (100, 101))



def test_correction_with_grbl_writes_rotated_program(tmp_path):
    emulator = GrblSimulator()
    client = Grbl(emulator, emulator.title, output_dir=tmp_path / "fallback")
    client.connect()
    client.arm()
    program = tmp_path / "demo.nc"
    program.write_bytes(DEMO.read_bytes())
    baseline = client.load_program(program)
    machine, work = client.prepare_relative()
    measurement = Measurement(Alignment(3, (2, 4), (88, 96), .01, .01), "Test", "demo", "token1",
                              time.monotonic())
    result = apply_correction(client, measurement, tmp_path / "journal.sqlite", machine, work, baseline)
    assert result == pytest.approx((12, 4, 35))
    assert client.output.path.parent == tmp_path
    assert sum(command.startswith("G10") for command in emulator.commands) == 1
    first = client.output.points[0]
    assert first[:2] == pytest.approx(
        (35 * math.cos(math.radians(3)) - 18 * math.sin(math.radians(3)),
         35 * math.sin(math.radians(3)) + 18 * math.cos(math.radians(3))), abs=1e-3)
