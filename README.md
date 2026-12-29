# MPCNC Vision Control

Eine Kamera an der Fräse findet dein Werkstück. Die App misst, wie es liegt, dreht das G-Code-Programm passend dazu,
setzt den Nullpunkt und fräst auf Wunsch gleich los. Gebaut für die MPCNC, geeignet für viele andere Hobbyfräsen.

![Seite Fräsen](docs/bilder/fraesen.png)

> **⚠ Sicherheit:** Die App bewegt eine Maschine. Ein Not-Aus, der den Strom trennt, ist Pflicht. STOPP in der App
> ersetzt ihn nicht. Nie unbeaufsichtigt fräsen. Benutzung auf eigene Gefahr, ohne Gewähr, siehe [Lizenz](LICENSE).

## Was sie kann

- **Platte nullen:** drei aufgeklebte Kreuze, die Kamera fährt sie selbst ab. Schief aufgespannt ist egal.
- **Programm ausrichten:** schreibt eine gedrehte Kopie, das Original bleibt unverändert.
- **Fräsen:** eigener Sender mit Pause, Übersteuern und Nullpunkt-Prüfung.
- **Z antasten** mit einer Tastplatte.
- **Auf Wunsch:** Starttaster, Endschalter gegen Schrittverlust, Ausgleich von Streckung und Schiefe, QR-Etiketten,
  Höhenmessung. Was du nicht brauchst, schaltest du aus.

## Steuerungen

| Steuerung | Die App | Stand |
|---|---|---|
| GRBL 1.1 | fährt und fräst | auf einer MPCNC im Einsatz |
| grblHAL, FluidNC | fährt und fräst | nur mit Simulator getestet |
| Marlin 1.1.9 und 2.x | fährt und fräst | nur mit Simulator getestet |
| Estlcam (Windows) | liest die Positionsanzeige, du fährst | nur mit Nachbildung getestet |
| Mach3, LinuxCNC, UCCNC und alle anderen | rechnet, du fährst und tippst die Position ein | nur mit Simulator getestet |

Anschluss über USB, bei GRBL und Marlin auch über das Netzwerk (Telnet). Läuft deine Steuerung oder klemmt etwas?
[Schreib es uns](../../issues). Einzelheiten: [Steuerungen](docs/steuerungen.md).

## Installieren

Fertige Programme liegen unter [Releases](../../releases):

| System | Datei | Hinweis |
|---|---|---|
| Windows 10/11 | `…-Windows-Setup.exe` | Meldet Windows „Der Computer wurde durch Windows geschützt“: Weitere Informationen, Trotzdem ausführen. |
| Linux (ab Ubuntu 22.04) | `…-Linux-x86_64.tar.gz` | Entpacken, `MPCNC-Vision-Control` starten. USB-Zugriff: `sudo usermod -aG dialout $USER`, dann neu anmelden. |
| macOS ab 15 | `…-macOS-….zip` | Beim ersten Mal: Systemeinstellungen, Datenschutz & Sicherheit, Dennoch öffnen. |

Die Warnungen kommen, weil die Programme nicht mit einem bezahlten Zertifikat signiert sind.

**Mit Python** (ab 3.11) auf jedem System:

```
pip install git+https://github.com/Elektronik-Strauss/mpcnc-vision-control
mpcnc-vision
```

**Ausprobieren ohne Maschine:** `mpcnc-vision --demo`

Selbst bauen: siehe [CONTRIBUTING.md](CONTRIBUTING.md).

## Loslegen

Du brauchst eine USB-Kamera fest am Werkzeugkopf und eine Steuerung.

1. App starten, Steuerung und Funktionen wählen.
2. **Kalibrieren:** „Kamera zur Spindel“, einmalig, zwei Minuten.
3. **Platten:** Kreuze drucken und aufkleben, „Mit Kamera einlernen“, Programm zuordnen.
4. **Fräsen:** Platte nullen, Z antasten, Programm ausrichten, starten.

Ausführlich: [Anleitung](docs/anleitung.md) · [Taster, Endschalter und Tastplatte anschließen](docs/anschluss.md)

![Seite Sender](docs/bilder/sender.png)

## Mitmachen

Fehler, Wünsche und Verbesserungen sind willkommen, siehe [CONTRIBUTING.md](CONTRIBUTING.md). Die Oberfläche ist
deutsch.

[MIT-Lizenz](LICENSE): benutzen, ändern und weitergeben erlaubt, auch gewerblich.
[Verwendete Software](THIRD-PARTY.md)
