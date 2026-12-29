"""Choosing another program and saving the plate keeps this session's plate nulling.

"Datei wählen …", then "Änderungen speichern" discarded the nulling."""
from dataclasses import replace

import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from mpcnc_vision import ui  # noqa: E402
from mpcnc_vision.plate_teach import relative_measurement  # noqa: E402
from mpcnc_vision.workflow import Measurement  # noqa: E402


@pytest.fixture
def window(tmp_path, monkeypatch):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "la"))
    monkeypatch.setattr(ui.MainWindow, "first_steps", lambda self: None)
    w = ui.MainWindow(tmp_path)
    program = tmp_path / "teil.nc"
    program.write_text("G21 G90\nG0 X0 Y0 Z5\nG1 X10 Y0 F300\n")
    carrier = replace(ui.DEMO, id="P-0001", name="Platte 1", program=str(program), calibration_tag="x",
                      references=[[20, 30], [18, 130], [160, 28]])
    w.save_carrier(carrier)
    w.select_carrier("P-0001")
    w.measurement = relative_measurement(w.carrier(), carrier.references, Measurement)
    monkeypatch.setattr(ui.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(program), "")))
    yield w
    if w.camera:
        w.camera.close()


def test_same_or_other_file_and_saving_keep_the_nulling(window):
    kept = window.measurement
    window.assign_program()
    assert window.measurement is kept
    window.carrier_page.name.setText("Platte 1 neu")
    window.carrier_page.save()
    assert window.measurement is kept and window.carrier().name == "Platte 1 neu"


def test_changed_tolerance_or_crosses_discard_it(window):
    window.carrier_page.fields["residual_tol"].setValue(0.2)
    window.carrier_page.save()
    assert window.measurement is None
