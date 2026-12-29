# Steuerungen

## GRBL 1.1, grblHAL, FluidNC

- Ebenso Grbl_ESP32 (1.3a), µCNC und GRBL-Mega. Sie sprechen dasselbe Protokoll, sind aber noch nicht ausprobiert.
- USB: Anschluss leer lassen, wenn nur eine Steuerung angeschlossen ist. Baudrate meist 115200.
- Netzwerk: als Anschluss `192.168.0.20:23` oder `tcp://fluidnc.local` eintragen.
- Erwartet werden G21, G90 und G54 nach dem Einschalten und keine aktive G92-Verschiebung.
- Referenzfahrt ist nicht nötig. Nach jedem Neustart der Steuerung neu nullen.

## Marlin

- Baudrate 115200 oder 250000. Netzwerk wie oben, zum Beispiel über ESP3D.
- Die App nummeriert die Zeilen und wiederholt gestörte. Bögen schickt sie als kurze Geraden.
- STOPP während eines Programms bricht hart ab (M410), danach ist der Nullpunkt weg. Pause hält erst nach etwa zwei
  Sekunden Fahrt an.
- Mit `EMERGENCY_PARSER` in der Firmware wirkt STOPP auch beim Antasten sofort.
- Zum Antasten braucht Marlin `G38_PROBE_TARGET`, zum Nullen `G92`.
- Starttaster, Endschalter als Bezug und Übersteuern von Eilgang und Spindel gibt es hier nicht.

## Eine Steuerung ergänzen

Neue Steuerungen erben von `Controller` in `mpcnc_vision/controllers/base.py`. Vorlagen sind `grbl.py` und `marlin.py`,
jeweils mit einem Simulator für die Tests.
