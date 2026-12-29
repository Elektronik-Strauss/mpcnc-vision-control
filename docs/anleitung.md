# Anleitung

## 1. Kamera

- USB-Kamera fest am Werkzeugkopf befestigen, Blick senkrecht nach unten. Der Drehwinkel ist egal.
- Autofokus ausschalten, wenn die Kamera das zulässt. Halter und Fokus danach nicht mehr verstellen.
- Kamera oben rechts in der App wählen.

## 2. Kalibrieren (einmalig)

**Kamera zur Spindel** misst, wo die Kamera neben dem Fräser sitzt.

1. Ein Kreuz drucken („Kreuze drucken“) und auf den Tisch kleben.
2. Fräserspitze genau über die Kreuzmitte fahren.
3. Z hochfahren, bis das Kreuz scharf ist, und die Kamera ungefähr darüber stellen.
4. „Einlernen“ drücken. Die Maschine fährt elf Positionen um das Kreuz.

**Linse** ist nur nötig, wenn das Bild sichtbar verzerrt ist. Danach „Kamera zur Spindel“ wiederholen.

Neu kalibrieren, wenn Kamera, Halter, Fokus oder Auflösung geändert wurden.

## 3. Platte einlernen (einmal je Platte)

Eine Platte ist das, worauf das Werkstück liegt, oder das Werkstück selbst.

1. Seite **Platten**, „Neue Platte“.
2. Drei Kreuze möglichst weit außen aufkleben: A unten links, B oben links, C unten rechts.
3. „Mit Kamera einlernen“.
4. Liegt der Nullpunkt deines CAM-Programms nicht auf Kreuz A: Fräser dorthin fahren, „Nullpunkt hier“.
5. Mit „Datei wählen“ das G-Code-Programm zuordnen.

Die Platte so einlernen, wie die Maschine genau arbeitet. Diese Messung ist später der Maßstab.

## 4. Fräsen

1. **Platte nullen:** Kamera ungefähr über Kreuz A fahren, „Los“. Den Rest misst die App.
2. **Z antasten:** Tastplatte auf das Werkstück, Klemme an den Fräser.
3. **Ausrichten:** Die App schreibt `…-ausgerichtet-….nc` und setzt den Nullpunkt.
4. Seite **Sender**: Spindel einschalten, Enter halten.

Ein weiteres Programm auf derselben Platte: „Weiteres Programm …“, ohne neu zu nullen.

| Taste | Wirkung |
|---|---|
| Enter halten | Start, nach Pause weiter (Seite Sender) |
| Leertaste | Pause |
| Esc | Pause, noch einmal: Abbruch |
| + und − | Vorschub 10 % schneller oder langsamer |
| Pfeiltasten, Bild auf/ab | X, Y und Z fahren |

Fährst du ohne Kamera, geht der Sender auch allein: „Andere Datei …“, mit „X = 0“, „Y = 0“, „Z = 0“ nullen, starten.

## Was ein Programm erfüllen muss

- G-Code für eine 3-Achs-Fräse, in Millimetern (G21), Nullpunkt G54.
- Ein Werkzeug je Datei. Werkzeugwechsel (M6) lehnt die App ab.
- Bei Kreuz D oder ausgeglichener Schiefe werden Bögen in kurze Geraden zerlegt.

## Funktionen

Unter **Einstellungen** ein- und ausschaltbar:

| Funktion | Wofür |
|---|---|
| Programme senden | Seite „Sender“. Ausschalten, wenn du ein anderes Programm zum Fräsen nimmst. |
| Tastplatte | Z0 antasten |
| Starttaster | Start mit einem Taster an der Maschine, praktisch für Serien |
| Endschalter als Bezug | findet Schrittverluste, holt X0/Y0 nach einem Neustart zurück |
| Viertes Kreuz D | gleicht Streckung und Schiefe der Platte aus |
| QR-Etiketten | erkennt Platten am Etikett |
| Höhe messen | Neigung der Oberfläche prüfen |
| Expertenfunktionen | Einzelschritte, Einstellungen als Text |

Starttaster und Endschalter gehen nur mit GRBL, grblHAL und FluidNC.

## Wenn etwas nicht klappt

| Problem | Lösung |
|---|---|
| Anschluss lässt sich nicht öffnen | Anderes Programm trennen, das mit der Steuerung verbunden ist. Linux: Gruppe `dialout`. |
| Kreuz wird nicht erkannt | Schärfe, Schatten und Spiegelung prüfen. Mattes Papier. Im Bild auf die Kreuzmitte klicken. |
| „Kreuzmitte springt“ | Kamerahalter festziehen, „Ruhezeit nach dem Fahren“ erhöhen. |
| Nullung wird abgelehnt | Richtige Platte? Kreuze sauber? Noch einmal nullen, sonst neu einlernen. |
| Nullpunkt nach Neustart falsch | Immer neu nullen: Die Steuerung kennt ihre Position dann nicht mehr. |

Mehr verrät die Seite **Diagnose**. Dort liegt auch der Ordner mit Einstellungen und Protokoll:

- Windows: `%LOCALAPPDATA%\MPCNC-Vision-Control`
- Linux: `~/.local/share/MPCNC-Vision-Control`
- macOS: `~/Library/Application Support/MPCNC-Vision-Control`
