"""Writes the print templates in docs/vorlagen: python packaging/vorlagen.py"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from mpcnc_vision import i18n  # noqa: E402

NAMES = {"de": ("Plattenkreuze-A-B-C-D.pdf", "Schachbrett-A4.pdf"),
         "en": ("Plate-crosses-A-B-C-D.pdf", "Chessboard-A4.pdf")}

app = QApplication([])
from mpcnc_vision.printout import write_chessboards, write_cross_sheet  # noqa: E402

for language, (crosses, chessboard) in NAMES.items():
    i18n.use(language)
    folder = ROOT / "docs" / "vorlagen" / language
    folder.mkdir(parents=True, exist_ok=True)
    write_cross_sheet(folder / crosses)
    write_chessboards(folder / chessboard)
