"""German is the key of every text, english.py holds the translation."""
import ast
from pathlib import Path
import re
import subprocess
import sys

import pytest

from mpcnc_vision import i18n
from mpcnc_vision.english import TEXTS
from mpcnc_vision.store import DEFAULT_CAMERA, DEFAULT_LINK, load_settings, save_language, save_settings

SOURCES = [path for path in Path(i18n.__file__).parent.rglob("*.py") if path.name != "english.py"]


def used():
    found = {}
    for path in SOURCES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr":
                assert isinstance(node.args[0], ast.Constant), f"{path.name}:{node.lineno} is no plain text"
                found[node.args[0].value] = f"{path.name}:{node.lineno}"
    return found


def test_every_text_is_translated_and_none_is_left_over():
    texts = used()
    assert {text: place for text, place in texts.items() if text not in TEXTS} == {}
    assert sorted(set(TEXTS) - set(texts)) == []


def test_placeholders_are_the_same_in_the_same_order():
    fields = re.compile(r"\{[^{}]*\}")
    assert [text for text, english in TEXTS.items() if fields.findall(text) != fields.findall(english)] == []


def test_edges_that_join_texts_are_kept():
    for text, english in TEXTS.items():
        if text != "stark " and not text.startswith("um {"):
            assert (text[0] == " ", text[-1] == " ") == (english[0] == " ", english[-1] == " "), text


@pytest.mark.parametrize("stored, wanted", [("de", "de"), ("en", "en"), ("xx", "en"), (None, "en")])
def test_language_from_the_settings_wins(tmp_path, monkeypatch, stored, wanted):
    monkeypatch.delenv("MPCNC_LANGUAGE")
    monkeypatch.setattr(i18n, "of_system", lambda: "en")
    if stored:
        save_language(tmp_path, stored)
    try:
        i18n.setup(tmp_path)
        assert i18n.language == wanted
        assert i18n.tr("Platten") == ("Platten" if wanted == "de" else "Plates")
    finally:
        i18n.use("de")


def test_language_from_the_installer(tmp_path, monkeypatch):
    monkeypatch.delenv("MPCNC_LANGUAGE")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "app.exe"))
    assert i18n.installed() is None
    (tmp_path / "install.ini").write_text("[setup]\nlanguage=de\n")
    assert i18n.installed() == "de"


def test_saving_settings_keeps_the_language(tmp_path):
    save_language(tmp_path, "en")
    _, _, features, first = load_settings(tmp_path)
    assert first and not features["labels"]           # only a language is not yet an installation
    save_settings(tmp_path, DEFAULT_CAMERA, DEFAULT_LINK, features)
    assert i18n.chosen(tmp_path) == "en" and not load_settings(tmp_path)[3]


def test_english_program_runs(tmp_path):
    import os
    result = subprocess.run([sys.executable, "-m", "mpcnc_vision", "--smoke", "--data-dir", str(tmp_path)],
                            env=os.environ | {"MPCNC_LANGUAGE": "en"}, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
