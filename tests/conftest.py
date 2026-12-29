"""One QApplication for all tests: a QGuiApplication from an earlier test would make windows crash."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session", autouse=True)
def application():
    widgets = pytest.importorskip("PySide6.QtWidgets")
    yield widgets.QApplication.instance() or widgets.QApplication([])
