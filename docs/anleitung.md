# Anleitung

[English](manual.en.md)

## 1. Kamera

- USB-Kamera fest am Werkzeugkopf befestigen, Blick senkrecht nach unten. Der Drehwinkel ist egal.
- Autofokus ausschalten, wenn die Kamera das zulässt. Halter und Fokus danach nicht mehr verstellen.
- Kamera oben rechts in der App wählen.

## 2. Kalibrieren (einmalig)

**Kamera zur Spindel** misst, wo die Kamera neben dem Fräser sitzt.

1. Ein Kreuz drucken ([Vorlage](vorlagen/de/Plattenkreuze-A-B-C-D.pdf)) und auf den Tisch kleben.
2. Fräserspitze genau über die Kreuzmitte fahren.
3. Z hochfahren, bis das Kreuz scharf ist, und die Kamera ungefähr darüber stellen.
4. „Einlernen“ drücken. Die Maschine fährt elf Positionen um das Kreuz.

**Linse** ist nur nötig, wenn das Bild sichtbar verzerrt ist. Danach „Kamera zur Spindel“ wiederholen.

Neu kalibrieren, wenn Kamera, Halter, Fokus oder Auflösung geändert wurden.

**Markierung:** Statt der gedruckten Kreuze kannst du eine eigene Markierung nehmen, zum Beispiel ein anderes Kreuz, einen
Kreis oder eine Zielscheibe.

1. Auf Arbeitshöhe über die Markierung fahren, „Anlernen“.
2. Ihre Mitte im Bild anklicken, den Kreis knapp um die Markierung stellen, „Übernehmen“.
3. Hin und her fahren: Der grüne Kreis muss auf ihr bleiben.

Danach gilt nur noch diese Markierung, Platten damit neu einlernen. Immer auf derselben Höhe arbeiten. Zurück geht es mit
„Wieder gedruckte Kreuze“.

## 3. Platte einlernen (einmal je Platte)

Eine Platte ist das, worauf das Werkstück liegt, oder das Werkstück selbst.

1. Seite **Platten**, „Neue Platte“.
2. Drei Kreuze möglichst weit außen aufkleben: A unten links, B oben links, C unten rechts.
3. „Mit Kamera einlernen“.
4. Liegt der Nullpunkt deines CAM-Programms nicht auf Kreuz A: Fräser dorthin fahren, „Nullpunkt hier“.
5. Mit „Datei wählen“ das G-Code-Programm zuordnen.

„Platte fotografieren“ fährt die Platte ab. Vorher muss der Fräser höher stehen als alle Klemmen und Schrauben. Das Foto liegt danach hinter der Zeichnung und hinter der Vorschau im Sender.

Die Platte so einlernen, wie die Maschine genau arbeitet. Diese Messung ist später der Maßstab.

### QR-Code auf der Platte (wenn du willst)

Damit merkt die App, wenn die falsche Platte aufliegt. Unter **Einstellungen** „QR-Codes“ einschalten, dann:

1. **Platten**, „Mehr“, „QR-Codes drucken (PDF)“. Einen Code ausschneiden und aufkleben, am besten immer an dieselbe Stelle.
2. Beim Einlernen nach den Kreuzen, oder bei einer schon eingelernten Platte nach dem Nullen: „QR-Code dazunehmen“.
3. Kamera über den Code fahren, „QR-Code hier“. Die App liest die Nummer und merkt sich die Stelle.

Beim Nullen fährt die Kamera nach Kreuz A dorthin. Klebt dort der Code einer anderen eingelernten Platte, stellt die App
auf diese um und sagt es. Fehlt der Code, hält sie an und fragt. Platten ohne Code wählst du wie bisher von Hand aus.

## 4. Fräsen

1. **Platte nullen:** Kamera ungefähr über Kreuz A fahren, „Los“. Den Rest misst die App.
2. **Z antasten:** Tastplatte auf das Werkstück, Klemme an den Fräser.
3. **Ausrichten:** Die App schreibt `…-ausgerichtet-….nc` und setzt den Nullpunkt.
4. Seite **Sender**: Spindel einschalten, Enter halten.

Im Livebild siehst du nach dem Nullen, wo das Programm fräsen wird. Mit „Programm einblenden“ schaltest du das ab.

Ein weiteres Programm auf derselben Platte: „Weiteres Programm …“, ohne neu zu nullen.

| Taste | Wirkung |
|---|---|
| Enter halten | Start, nach Pause weiter (Seite Sender) |
| Leertaste | Pause |
| Esc | Fahrt anhalten. Im Programm: Pause, noch einmal: Abbruch |
| + und − | Vorschub 10 % schneller oder langsamer |
| Pfeiltasten, Bild auf/ab | X, Y und Z fahren |

Fährst du ohne Kamera, geht der Sender auch allein: „Andere Datei …“, mit „X = 0“, „Y = 0“, „Z = 0“ nullen, starten.

### Parkposition

Normalerweise endet ein Programm bei X0/Y0. Soll der Fräser woanders warten: auf der Seite **Sender** X und Y nullen, den
Fräser an die gewünschte Stelle fahren und unter „Nullpunkt“ im Menü „…“ „Hier parken“ wählen.

Dort wartet er nach dem Programm, beim Werkzeugwechsel und bei M0. Vorher fährt Z auf die höchste Höhe des Programms. Auf
dem Weg dorthin dürfen keine Spannmittel höher stehen. Die Stelle zählt ab X0/Y0, wandert also mit der Platte mit.

### Werkzeugwechsel

Steht im Programm ein M6, fräst die App alles mit dem ersten Fräser und hält dann an:

1. Fräser frei fahren und wechseln. X und Y nicht neu nullen.
2. Z an derselben Stelle nullen wie vorher, Tastplatte wegnehmen.
3. Enter halten. Die Maschine fährt hoch, über die letzte Stelle und fräst weiter.

### Höhe ausgleichen

Für Gravuren, Platinen und krumme Platten. Unter **Einstellungen** einschalten, dann auf der Seite **Sender**:

1. X, Y und Z nullen.
2. „Raster abtasten“. Die Maschine tastet Punkte über dem Programm ab.
3. Starten. Z folgt der Oberfläche.

Mit einer losen Tastplatte „An jedem Punkt warten“ ankreuzen und sie an jedem Punkt unter den Fräser legen. Ohne den
Haken muss die ganze Oberfläche leiten, etwa eine Platine, oder ein Taster am Fräser sitzen.

### Eigene Fenster

Mit ⧉ ziehst du Bereiche wie Maschine, Livebild oder Vorschau als Fenster heraus, zum Beispiel auf einen zweiten
Bildschirm. Schließen holt sie zurück.

## Was ein Programm erfüllen muss

- Textdatei mit G-Code: `.nc`, `.gcode`, `.gc`, `.g`, `.ngc`, `.tap`, `.cnc` oder `.txt`. Kein DXF, SVG oder STL.
- 3 Achsen, Nullpunkt G54, absolute Koordinaten (G90). Millimeter (G21), Zoll (G20) wird umgerechnet.
- Nullpunkt im CAM dort, wo du ihn beim Einlernen der Platte festlegst. Z0 ist die Oberfläche des Werkstücks.
- Nicht erlaubt: G28, G30, G53, G92, G55 bis G59, Bohrzyklen (G81 bis G89), Unterprogramme.
- Am einfachsten im CAM den Postprozessor **GRBL** wählen. In Fusion dazu „Safe Retracts“ auf „Clearance Height“ stellen.
- Mehrere Werkzeuge: M6 mit Werkzeugnummer. Steht der Name als Kommentar dabei, zeigt ihn die App an.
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
| QR-Codes | prüft beim Nullen, ob die richtige Platte aufliegt |
| Höhe messen | Neigung der Oberfläche von Hand prüfen |
| Höhe ausgleichen | tastet ein Raster ab, das Programm folgt der Oberfläche |
| Expertenfunktionen | Einzelschritte, Einstellungen als Text |

Starttaster und Endschalter gehen nur mit GRBL, grblHAL und FluidNC.

Ebenfalls in den Einstellungen: die Sprache und der „Sparmodus für langsame Rechner“.

## Wenn etwas nicht klappt

| Problem | Lösung |
|---|---|
| Anschluss lässt sich nicht öffnen | Anderes Programm trennen, das mit der Steuerung verbunden ist. Linux: Gruppe `dialout`. |
| Kreuz wird nicht erkannt | Schärfe, Schatten und Spiegelung prüfen. Mattes Papier. Im Bild auf die Kreuzmitte klicken. |
| „Kreuzmitte springt“ | Kamerahalter festziehen, „Ruhezeit nach dem Fahren“ erhöhen. |
| Bild ruckelt | „Sparmodus für langsame Rechner“ einschalten, kleinere Auflösung wählen. |
| Nullung wird abgelehnt | Richtige Platte? Kreuze sauber? Noch einmal nullen, sonst neu einlernen. |
| Nullpunkt nach Neustart falsch | Immer neu nullen: Die Steuerung kennt ihre Position dann nicht mehr. |

Mehr verrät die Seite **Diagnose**. Dort liegt auch der Ordner mit Einstellungen und Protokoll:

- Windows: `%LOCALAPPDATA%\MPCNC-Vision-Control`
- Linux: `~/.local/share/MPCNC-Vision-Control`
- macOS: `~/Library/Application Support/MPCNC-Vision-Control`
