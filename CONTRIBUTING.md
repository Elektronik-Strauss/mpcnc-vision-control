# Mitmachen

## Fehler melden

Unter [Issues](../../issues) mit Steuerung, Betriebssystem und dem Protokoll von der Seite „Diagnose“. Das Protokoll
enthält Dateipfade, also vorher kurz durchsehen.

## Aus dem Quelltext starten

```
git clone https://github.com/Elektronik-Strauss/mpcnc-vision-control
cd mpcnc-vision-control
python -m venv .venv
.venv\Scripts\activate          # Linux und macOS: source .venv/bin/activate
pip install -e .[dev]
mpcnc-vision --demo
```

Tests, ohne Hardware: `python -m pytest -n auto`

## Fertiges Programm bauen

Jedes System baut nur für sich selbst.

```
pip install .[build]
pyinstaller packaging/mpcnc-vision.spec
```

Das Ergebnis liegt in `dist`. Der Windows-Installer entsteht danach mit
[Inno Setup](https://jrsoftware.org/isinfo.php): `iscc /DVersion=0.22.2 packaging\windows.iss`

**Vor jedem Build** die [Wunschliste](ROADMAP.md) durchgehen: Was passt noch mit hinein? Erledigtes dort streichen und
in `CHANGELOG.md` eintragen.

**Release:** Version in `mpcnc_vision/__init__.py`, `CHANGELOG.md` und den Text in `docs/release.md` anpassen. Dann unter
Actions „Programme bauen“ mit Haken bei „Release-Entwurf anlegen“ starten und den Entwurf unter Releases veröffentlichen.

## Regeln für Änderungen

- Texte der Oberfläche kurz und auf Deutsch, umschlossen mit `tr("…")`. Die englische Fassung steht in
  `mpcnc_vision/english.py`, ein Test meldet fehlende. Zusatzinfos in den Tooltip, und nur, was man wirklich braucht.
- Was die Maschine bewegt, braucht einen Test mit dem Simulator. Bei Zweifeln anhalten statt raten.
- Sonderwünsche für eine einzelne Maschine als abschaltbare Funktion (`mpcnc_vision/features.py`).
- Mit deinem Beitrag stellst du ihn unter die [MIT-Lizenz](LICENSE).

## Aufbau

| Ordner | Inhalt |
|---|---|
| `mpcnc_vision/controllers` | Steuerungen und ihre Simulatoren |
| `mpcnc_vision/geometry.py`, `vision.py`, `gcode.py` | Rechnen, Bilderkennung, Programme (ohne Oberfläche) |
| `mpcnc_vision/ui.py`, `*_ui.py`, `pages.py` | Oberfläche |
| `packaging` | Fertige Programme, Installer und Druckvorlagen (`python packaging/vorlagen.py`) |
