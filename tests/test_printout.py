import pytest

pytest.importorskip("PySide6.QtGui")

WORKPIECE = {"number": "WS-1", "name": "Test", "marker_ids": [0, 1, 2], "width": 150, "height": 110, "code_mm": 25}


def test_print_pack_pdf(tmp_path):
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    from mpcnc_vision.printout import sheet_layout, write_print_pack
    write_print_pack(tmp_path / "ref.pdf")
    write_print_pack(tmp_path / "wp.pdf", WORKPIECE)
    assert (tmp_path / "wp.pdf").read_bytes().startswith(b"%PDF")
    assert (tmp_path / "wp.pdf").stat().st_size > (tmp_path / "ref.pdf").stat().st_size
    with pytest.raises(ValueError):
        write_print_pack(tmp_path / "x.pdf", WORKPIECE | {"marker_ids": [0, 1, 999]})
    with pytest.raises(ValueError, match="zu klein"):
        sheet_layout(70, 70, 25)
