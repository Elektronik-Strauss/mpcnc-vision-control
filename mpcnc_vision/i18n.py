"""Texts in German and English. The German text in the source is the key, english.py holds the translation.

``setup`` has to run before the other modules of the app are imported, because some of them translate constants."""
import configparser
import json
import os
from pathlib import Path
import sys

LANGUAGES = {"de": "Deutsch", "en": "English"}
CONFIG = "config.json"
language = "de"
_texts = {}


def tr(text):
    return _texts.get(text, text)


def use(code):
    global language, _texts
    language = code
    if code == "en":
        from .english import TEXTS
        _texts = TEXTS
    else:
        _texts = {}


def chosen(folder):
    """Language picked in the settings, None = never picked."""
    try:
        value = json.loads((Path(folder) / CONFIG).read_text(encoding="utf-8")).get("language")
    except (OSError, ValueError, AttributeError):
        return None
    return value if value in LANGUAGES else None


def installed():
    """Language picked in the Windows installer."""
    if not getattr(sys, "frozen", False):
        return None
    parser = configparser.ConfigParser()
    try:
        parser.read(Path(sys.executable).parent / "install.ini", encoding="utf-8-sig")
        value = parser.get("setup", "language", fallback=None)
    except (OSError, ValueError, configparser.Error):
        return None
    return value if value in LANGUAGES else None


def of_system():
    from PySide6.QtCore import QLocale
    names = QLocale.system().uiLanguages() or [QLocale.system().name()]
    return "de" if names[0].lower().startswith("de") else "en"


def translate_qt(app):
    """Buttons like Yes and No in Qt's own dialogs. English is built in. False = the texts are missing."""
    from PySide6.QtCore import QLibraryInfo, QTranslator
    if language == "en":
        return True
    translator = QTranslator(app)
    found = translator.load(f"qtbase_{language}", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    return found and app.installTranslator(translator)


def setup(folder):
    value = os.environ.get("MPCNC_LANGUAGE")
    use(value if value in LANGUAGES else chosen(folder) or installed() or of_system())
