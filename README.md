# MPCNC Vision Control

🇩🇪 Deutsch · [🇬🇧 English](README.en.md)

Eine Kamera an der Fräse findet dein Werkstück. Die App misst, wie es liegt, dreht das G-Code-Programm passend dazu,
setzt den Nullpunkt und fräst auf Wunsch gleich los. Gebaut für die MPCNC, geeignet für viele andere Hobbyfräsen.

![Seite Fräsen: das Programm liegt im Livebild auf der Platte](docs/bilder/fraesen.png)

> **⚠ Sicherheit:** Die App bewegt eine Maschine. Ein Not-Aus, der den Strom trennt, ist Pflicht. STOPP in der App
> ersetzt ihn nicht. Nie unbeaufsichtigt fräsen. Benutzung auf eigene Gefahr, ohne Gewähr, siehe [Lizenz](LICENSE).

> **🤖 Vibe-gecodet:** Diese Software ist komplett mit [Claude Code](https://claude.com/claude-code) entstanden. Die
> Ideen und die Versuche an der Fräse kommen von einem Menschen, der Code von der KI.

## Was sie kann

- **Platte nullen:** drei aufgeklebte Kreuze, die Kamera fährt sie selbst ab. Schief aufgespannt ist egal.
- **Programm ausrichten:** schreibt eine gedrehte Kopie, das Original bleibt unverändert.
- **Sehen, wo gefräst wird:** Das Programm liegt im Livebild und auf einem Foto deiner Platte.
- **Fräsen:** eigener Sender mit Pause, Übersteuern, Nullpunkt-Prüfung und Werkzeugwechsel.
- **Z antasten** mit einer Tastplatte.
- **Auf Wunsch:** Oberfläche abtasten und die Höhe ausgleichen, Starttaster, Endschalter gegen Schrittverlust,
  Ausgleich von Streckung und Schiefe, QR-Codes. Was du nicht brauchst, schaltest du aus.
- **Mehrere Bildschirme:** Bereiche wie Maschine oder Livebild mit ⧉ als eigenes Fenster herausziehen.
- **Deutsch und Englisch.**

## Was getestet ist

| | Stand |
|---|---|
| Windows mit GRBL 1.1 | Frühere Versionen im Einsatz auf einer MPCNC |
| Neu in 0.21: Werkzeugwechsel, Höhe ausgleichen, Programm im Livebild, Plattenfoto | nur mit Simulator, **an der Maschine zuerst ohne Fräser ausprobieren** |
| grblHAL, FluidNC, Marlin 1.1.9 und 2.x | nur mit Simulator |
| Grbl_ESP32, µCNC, GRBL-Mega | sprechen dasselbe Protokoll, nicht getestet |
| Linux und macOS | GitHub baut und startet die App automatisch, **auf echten Rechnern noch nicht getestet** |

Läuft es bei dir oder klemmt etwas? [Schreib es hier](../../issues). Einzelheiten: [Steuerungen](docs/steuerungen.md).

## Installieren

Fertige Programme liegen unter [Releases](../../releases). Du brauchst nur die eine Datei für dein System:

| System | Datei | Hinweis |
|---|---|---|
| Windows 10/11, 64 Bit | `…-Windows-Setup.exe` | Herunterladen, starten, Sprache wählen. |
| Linux (ab Ubuntu 22.04) | `…-Linux-x86_64.tar.gz` | Entpacken, `MPCNC-Vision-Control` starten. USB-Zugriff: `sudo usermod -aG dialout $USER`, dann neu anmelden. |
| Raspberry Pi 4 oder 5, Raspberry Pi OS „Trixie“ 64 Bit | `…-RaspberryPi-Linux-ARM64.tar.gz` | Wie Linux. Neu und **auf einem echten Raspberry noch nicht getestet**. |
| macOS ab 15 | `…-macOS-….zip` | Beim ersten Mal: Systemeinstellungen, Datenschutz & Sicherheit, Dennoch öffnen. |

**Windows warnt: „Der Computer wurde durch Windows geschützt“.** Klicke auf „Weitere Informationen“, dann auf „Trotzdem
ausführen“. Die Warnung kommt bei jedem neuen Programm, das nicht signiert ist und das Windows noch nicht kennt. Lade
die Datei nur von hier. Die Prüfsummen stehen beim Release in `SHA256SUMS.txt`.

**Mit Python** (ab 3.11) auf jedem System:

```
pip install git+https://github.com/Elektronik-Strauss/mpcnc-vision-control
mpcnc-vision
```

**Ausprobieren ohne Maschine:** `mpcnc-vision --demo`

### Läuft das auf einem alten Rechner?

Wahrscheinlich ja, wenn er ein 64-Bit-Windows 10 hat. Die App braucht etwa 200 MB Arbeitsspeicher und keine
Grafikkarte. Am meisten rechnet er am Kamerabild. Wenn es ruckelt: unter **Einstellungen** „Sparmodus für langsame
Rechner“ einschalten und eine kleinere Auflösung wählen. Auf einem wirklich alten Rechner ist das noch nicht
ausprobiert.

### Welcher Raspberry Pi reicht?

Eine Schätzung, noch nicht auf einem echten Raspberry gemessen:

| Modell | Einschätzung |
|---|---|
| Pi 5 mit 4 GB oder mehr | Empfehlung |
| Pi 4 mit 4 GB | sollte reichen, mit „Sparmodus für langsame Rechner“ und 1280 × 720 |
| Pi 3, Zero und ältere | nicht empfohlen, zu langsam und zu wenig Arbeitsspeicher |

Du brauchst das 64-Bit-System „Trixie“ (seit Oktober 2025), auf älteren startet das fertige Programm nicht.

## Loslegen

Du brauchst eine USB-Kamera fest am Werkzeugkopf und eine Steuerung.

1. App starten, Steuerung und Funktionen wählen.
2. **Kalibrieren:** „Kamera zur Spindel“, einmalig, zwei Minuten.
3. **Platten:** Kreuze drucken und aufkleben, „Mit Kamera einlernen“, Programm zuordnen.
4. **Fräsen:** Platte nullen, Z antasten, Programm ausrichten, starten.

Ausführlich: [Anleitung](docs/anleitung.md) · [Taster, Endschalter und Tastplatte anschließen](docs/anschluss.md)

![Seite Sender mit Vorschau auf dem Foto der Platte](docs/bilder/sender.png)

### Druckvorlagen

Mit 100 % drucken, nicht „An Seite anpassen“, und das Kontrollmaß nachmessen.

- [Kreuze A, B, C und D](docs/vorlagen/de/Plattenkreuze-A-B-C-D.pdf) für die Platte und zum Kalibrieren
- [Schachbrett](docs/vorlagen/de/Schachbrett-A4.pdf) für die Linse, nur bei sichtbar verzerrtem Bild

QR-Codes für die Platten druckt die App selbst, weil jede Platte ihre eigene Nummer bekommt.

Andere Kreuze, Kreise oder Zielscheiben gehen auch: unter **Kalibrieren**, „Markierung“, einmal anlernen.

### Welche Fräsdateien gehen?

G-Code als Textdatei: `.nc`, `.gcode`, `.gc`, `.g`, `.ngc`, `.tap`, `.cnc` oder `.txt`. Das kann fast jedes CAM-Programm
ausgeben, zum Beispiel Estlcam, Fusion oder FreeCAD. Wähle dort den Postprozessor **GRBL** und absolute Koordinaten.
Zeichnungen und Modelle (DXF, SVG, STL) müssen zuerst durch ein CAM-Programm.
[Genaue Anforderungen](docs/anleitung.md#was-ein-programm-erfüllen-muss)

## Mitmachen

Was geplant ist, steht in der [Wunschliste](ROADMAP.md). Fehler, Wünsche und Verbesserungen sind willkommen, siehe
[CONTRIBUTING.md](CONTRIBUTING.md).

[MIT-Lizenz](LICENSE): benutzen, ändern und weitergeben erlaubt, auch gewerblich.
[Verwendete Software](THIRD-PARTY.md)
