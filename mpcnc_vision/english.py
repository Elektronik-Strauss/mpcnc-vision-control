"""English texts. Key: the German text exactly as in the source, with the same placeholders."""

TEXTS = {
    "Max. Abweichung beim Nullen": "Max. deviation when zeroing",
    "So viel dürfen die Abstände der Kreuze vom Einlernen abweichen. 0,3 % sind 1 mm auf 330 mm. Die App "
    "gleicht es im Programm aus. Ein hoher Wert übersieht falsche Kreuze und Schrittverlust.":
        "How much the distances of the crosses may differ from teaching. 0.3 % is 1 mm over 330 mm. The app "
        "corrects the program for it. A high value misses wrong crosses and lost steps.",
    "Ordner für Einstellungen und Platten": "Folder for settings and plates",
    "Ausprobieren ohne Hardware: Kamera und Maschine simuliert":
        "Try it without hardware: camera and machine simulated",
    "Automatischer Durchlauf ohne Hardware (für Tests)": "Automatic run without hardware (for tests)",
    "Das Programm ist schon geöffnet.": "The program is already open.",
    "Programmstart fehlgeschlagen": "Program start failed",
    "Nullpunkt gesetzt": "zero set",
    "Nullpunkt unverändert": "zero unchanged",
    "Linse": "Lens",
    "Innere Ecken pro Reihe": "Inner corners per row",
    "Innere Ecken pro Spalte": "Inner corners per column",
    "Quadratseite in mm, nachgemessen": "Square size in mm, measured",
    "Mindestens 10 Bilder aus verschiedenen Lagen": "At least 10 pictures from different positions",
    "Noch nicht kalibriert.": "Not calibrated yet.",
    "Linse {} × {} · Fit {:.3f} px RMS · Kontrolle {:.3f} px RMS":
        "Lens {} × {} · fit {:.3f} px RMS · check {:.3f} px RMS",
    "Messebene aus CSV-Dateien": "Measuring plane from CSV files",
    "Messabstand in mm": "Measuring distance in mm",
    "Max. Kontrollfehler in mm": "Max. check error in mm",
    "Max. Streuung in mm": "Max. spread in mm",
    "Messdaten wählen": "Choose measurement data",
    "Bilder (*.png *.jpg *.jpeg *.bmp)": "Images (*.png *.jpg *.jpeg *.bmp)",
    "Maschinen-Z ": "Machine Z ",
    "{}{:.3f} mm · Offset Bildmitte {:+.3f} / {:+.3f} mm · Pixel-X {:+.3f}° · {:.5f} mm/px\nKontrolle {:.3f}, "
    "Offset {:.3f}, Wiederholspanne {:.3f} mm":
        "{}{:.3f} mm · offset image centre {:+.3f} / {:+.3f} mm · pixel X {:+.3f}° · {:.5f} mm/px\nCheck "
        "{:.3f}, offset {:.3f}, repeat span {:.3f} mm",
    "CSV-Kopfzeile ungültig: {}": "Invalid CSV header: {}",
    "Spalten: u;v;ziel_x;ziel_y;spindel_x;spindel_y mit entzerrten Pixeln und Maschinenkoordinaten in mm.":
        "Columns: u;v;ziel_x;ziel_y;spindel_x;spindel_y with undistorted pixels and machine coordinates in mm.",
    "Mindestens 6 Messpunkte": "At least 6 measuring points",
    "Mindestens 3 Kontrollpunkte": "At least 3 check points",
    "Mindestens 3 Wiederholungen": "At least 3 repetitions",
    "Berechnen": "Calculate",
    "Kalibrierung": "Calibration",
    "Bitte alle drei Messdateien wählen.": "Please choose all three measurement files.",
    "CSV wählen": "Choose CSV",
    "{}\n\nBetroffene Dateien: {}": "{}\n\nFiles concerned: {}",
    "Die Auflösung passt nicht zur Kalibrierung. Linse neu kalibrieren.":
        "The resolution does not match the calibration. Calibrate the lens again.",
    "Bilddatei kann nicht gelesen werden: {}": "Cannot read image file: {}",
    "PNG-Bild konnte nicht kodiert werden": "PNG image could not be encoded",
    "Zeitüberschreitung bei frischer Bildserie": "Timeout while waiting for fresh pictures",
    "Höhe": "Height",
    "Kamera „{}“ konnte nicht geöffnet werden. Ist sie in einem anderen Programm geöffnet?":
        "Camera “{}” could not be opened. Is it in use by another program?",
    "Kameramessung abgebrochen": "Camera measurement cancelled",
    "Kein Kamerabild erhalten. USB-Kabel prüfen und Kamera neu starten.":
        "No camera picture received. Check the USB cable and restart the camera.",
    "Die Maschine fährt jetzt selbst in X/Y auf der jetzigen Höhe. Weg frei und Spindel aus?":
        "The machine now moves by itself in X/Y at the current height. Path clear and spindle off?",
    "✓ Kamera eingelernt · Kontrolle {:.3f} mm · Wiederholung {:.3f} mm{}":
        "✓ Camera taught · check {:.3f} mm · repeat {:.3f} mm{}",
    "Maschine fährt selbst": "Machine moves by itself",
    "Bitte warten …": "Please wait …",
    "Klickpunkt gesetzt.": "Click position set.",
    "Kein Kreuz erkannt": "No cross found",
    "Platte {} eingelernt.": "Plate {} taught.",
    "Kamera zur Spindel": "Camera to spindle",
    "1  Fräserspitze über ein Kreuz": "1  Tool tip over a cross",
    "2  Kamera über das Kreuz": "2  Camera over the cross",
    "3  Kleine Fahrten um das Kreuz": "3  Small moves around the cross",
    "Zweite Höhe: Z um 5 bis 10 mm verstellen, sonst nichts. Dann wieder „Einlernen“.":
        "Second height: move Z by 5 to 10 mm, nothing else. Then press “Teach” again.",
    " · {} per Klick": " · {} by click",
    " · zwei Höhen": " · two heights",
    "Schließen": "Close",
    "Abgebrochen. Rechts neu verbinden und freigeben, dann von vorn.":
        "Cancelled. Reconnect and unlock on the right, then start again.",
    "Kein Kamerabild": "No camera picture",
    "unten links": "bottom left",
    "oben links": "top left",
    "unten rechts": "bottom right",
    "oben rechts": "top right",
    "Kreuz {} ({}): offen": "Cross {} ({}): open",
    "Kamera ungefähr über Kreuz A ({}) fahren, bis ein grüner Kreis erscheint. Dann „Los“.":
        "Move the camera roughly over cross A ({}) until a green circle appears. Then press “Go”.",
    "Nullpunkt auf Kreuz A": "Zero at cross A",
    "Fertig. Weiter mit „Programm ausrichten“.": "Done. Continue with “Align program”.",
    "Alle Kreuze gefunden. Nullpunkt wählen und speichern. Liegt er woanders, danach unter „Platten“ mit "
    "„Nullpunkt hier“ festlegen.":
        "All crosses found. Choose the zero point and save. If it is elsewhere, set it afterwards under "
        "“Plates” with “Zero here”.",
    "Der Fräser sollte jetzt genau über Kreuz A stehen.": "The tool should now be exactly over cross A.",
    "Fertig. Gilt, solange die Kamera nicht verstellt wird.": "Done. Valid as long as the camera is not moved.",
    "Spitze gemerkt.": "Tip position stored.",
    "Verbindung wurde neu aufgebaut. Spitze noch einmal über das Kreuz setzen.":
        "The connection was restarted. Put the tip over the cross once more.",
    "Erst Z hochfahren, bis das Kreuz scharf ist": "First raise Z until the cross is in focus",
    "Platte mit Kamera einlernen": "Teach plate with camera",
    "Platte nullen": "Zero plate",
    "Kreuz {} ({}): ": "Cross {} ({}): ",
    "Kreuz {} ({}) nicht erkannt. Näher heranfahren oder im Bild auf die Kreuzmitte klicken, dann noch einmal "
    "suchen.":
        "Cross {} ({}) not found. Move closer or click the centre of the cross in the picture, then search "
        "again.",
    " Z danach nicht mehr verstellen.": " Do not change Z afterwards.",
    "Kamera ungefähr über Kreuz {} ({}) fahren, bis ein grüner Kreis erscheint. Dann „{} hier suchen“.{}\n\n"
    "Kein grüner Kreis? Im Bild auf die Kreuzmitte klicken.":
        "Move the camera roughly over cross {} ({}) until a green circle appears. Then press “Find {} "
        "here”.{}\n\nNo green circle? Click the centre of the cross in the picture.",
    "Kreuz {} suchen …": "Searching cross {} …",
    "Platte nullen · {}": "Zero plate · {}",
    "Kreuz {} gefunden.": "Cross {} found.",
    "Speichern": "Save",
    "Von vorn beginnen": "Start over",
    "Kontrolle": "Check",
    "Der Fräser fährt in X/Y über Kreuz A. Weg frei und Spindel aus?":
        "The tool moves in X/Y over cross A. Path clear and spindle off?",
    "Ein Kreuz fest auf den Tisch legen. Die Fräserspitze genau über die Kreuzmitte fahren, knapp darüber.":
        "Fix a cross to the table. Move the tool tip exactly over the centre of the cross, just above it.",
    "Los": "Go",
    "A steht genau im Fadenkreuz": "A is exactly on the crosshair",
    "{} hier suchen": "Find {} here",
    "{} steht genau im Fadenkreuz": "{} is exactly on the crosshair",
    ". Abweichung zum Einlernen: {}. Noch einmal versuchen. Bleibt es so, die Platte neu einlernen.":
        ". Deviation from teaching: {}. Try again. If it stays, teach the plate again.",
    "Nullpunkt wie bisher": "Zero as before",
    "✓ Platte {} genullt\nDrehung {:+.2f}° · Abweichung {:.2f} mm\n":
        "✓ Plate {} zeroed\nRotation {:+.2f}° · deviation {:.2f} mm\n",
    "Fertig": "Done",
    "Kontrolle: Fräser über Kreuz A fahren": "Check: move tool over cross A",
    "Platte fotografieren": "Photograph plate",
    "Nochmal nullen": "Zero again",
    "Abstand {}–{} {:.2f} mm": "Distance {}–{} {:.2f} mm",
    "Kreuz D dazunehmen": "Add cross D",
    "Zweite Höhe dazunehmen (optional)": "Add second height (optional)",
    "Position {} von 11: Kreuz nicht erkannt. Im Bild genau auf die Kreuzmitte klicken.":
        "Position {} of 11: cross not found. Click exactly on the centre of the cross in the picture.",
    "Z hochfahren, bis das Kreuz im Bild scharf ist. Dann die Kamera ungefähr über das Kreuz fahren, bis ein "
    "grüner Kreis erscheint, und „Einlernen“ drücken.\n\nKein grüner Kreis? Im Bild auf die Kreuzmitte klicken.":
        "Raise Z until the cross is in focus. Then move the camera roughly over the cross until a green circle "
        "appears and press “Teach”.\n\nNo green circle? Click the centre of the cross in the picture.",
    "Ohne D weiter": "Continue without D",
    "Referenzabstände": "Reference distances",
    "Restfehler": "Residual error",
    "Spitze steht über der Kreuzmitte": "Tip is over the centre of the cross",
    "Abbrechen und von vorn": "Cancel and start over",
    "Kreuz steht genau im Fadenkreuz": "Cross is exactly on the crosshair",
    "Einlernen": "Teach",
    "Spitze nochmal setzen": "Set tip again",
    "Steuerung": "Controller",
    "Nicht endlicher Befehlsparameter": "Command parameter is not finite",
    "Ordner der Originaldatei nicht beschreibbar ({}). Datei liegt deshalb im App-Ordner.":
        "The folder of the original file is not writable ({}). The file is therefore in the app folder.",
    "Programmverdrehung konnte nicht bestätigt werden": "The rotation of the program could not be verified",
    "Fahrt nicht rechtzeitig beendet": "The move did not finish in time",
    "Sitzung gesperrt. Neu verbinden.": "Session locked. Reconnect.",
    "Erst einen erfolgreichen Lesetest durchführen": "Complete a successful read test first",
    "Sollposition {}, gemessen {}. Sitzung gesperrt.": "Target position {}, measured {}. Session locked.",
    "Schreib- und Fahrfreigabe fehlt": "Motion is not unlocked",
    "Ungültige Tipprichtung": "Invalid jog direction",
    "Tippschritt ungültig (höchstens {:g} mm)": "Invalid jog step (at most {:g} mm)",
    "Vorschub außerhalb der freigegebenen Grenzen": "Feed outside the permitted limits",
    "Kein Programm geladen": "No program loaded",
    "Langsamer Vorschub darf nicht größer sein als der schnelle":
        "The slow feed must not be higher than the fast one",
    "Maschine nicht im Stillstand ({})": "Machine is not standing still ({})",
    "Position instabil. Messung oder Fahrt abgebrochen.": "Position unstable. Measurement or move cancelled.",
    "Fahrt unterbrochen ({})": "Move interrupted ({})",
    "Einzelfahrten nur vor dem Ausrichten": "Single moves only before aligning",
    "Ziel liegt außerhalb des freigegebenen Fahrbereichs": "Target is outside the permitted travel range",
    "Rand des freigegebenen Fahrbereichs erreicht": "Edge of the permitted travel range reached",
    "Kamerafahrten nur vor dem Ausrichten": "Camera moves only before aligning",
    "Ungültiges Fahrziel oder Vorschub": "Invalid target or feed",
    "Fahrweg unplausibel lang": "Implausibly long move",
    "Keine Achsen zum Setzen angegeben": "No axes given to set",
    "Keine Achsen zum Nullen angegeben": "No axes given to zero",
    "Erst X, Y und Z nullen": "Zero X, Y and Z first",
    "CNC-Programm nicht verwendbar: {}": "CNC program not usable: {}",
    "Programm hat sich seit der Prüfung geändert": "The program has changed since it was checked",
    "Antastwert {} außerhalb {:g} bis {:g}": "Probing value {} outside {:g} to {:g}",
    "Antasten nur vor dem Ausrichten (Maschinenkoordinaten)": "Probing only before aligning (machine coordinates)",
    "Sensor meldet schon Kontakt. Fräser hochfahren oder Einstellung Öffner/Schließer prüfen.":
        "The probe already reports contact. Raise the tool or check the setting normally open/closed.",
    "Position nach dem Antasten ({:.3f}) passt nicht zur Kontaktstelle ({:.3f})":
        "Position after probing ({:.3f}) does not match the contact point ({:.3f})",
    "Sensor löst nach dem Freifahren nicht. Sensor klemmt oder ist falsch eingestellt.":
        "The probe does not release after backing off. It is stuck or set up wrongly.",
    "Zwei Antastungen weichen {:.3f} mm ab. Sensor oder Fräser prüfen.":
        "Two probings differ by {:.3f} mm. Check probe or tool.",
    "Nullpunkt {} wurde von der Steuerung nicht übernommen": "The controller did not accept the zero for {}",
    "Koordinaten erwartet, erhalten: {!r}": "Coordinates expected, received: {!r}",
    "Ungültige Koordinaten": "Invalid coordinates",
    "Statusmeldung erwartet, erhalten: {!r}": "Status report expected, received: {!r}",
    "Statusmeldung ohne Position. Einstellung $10=1 prüfen.": "Status report without position. Check setting $10=1.",
    "Zeitüberschreitung: GRBL antwortet nicht": "Timeout: GRBL does not answer",
    "GRBL meldet {}. Ursache beheben, dann neu verbinden und neu nullen.":
        "GRBL reports {}. Fix the cause, then reconnect and zero again.",
    "GRBL-Koordinatensysteme nicht lesbar ($#)": "GRBL coordinate systems not readable ($#)",
    "Endschalter {} liefert Störimpulse. Kabel verdrillen und 100 nF zwischen Signal und GND direkt am Shield.":
        "End switch {} gives glitches. Twist the cable and put 100 nF between signal and GND right at the "
        "shield.",
    "GRBL wurde neu gestartet. Maschinenposition ist verloren. Neu verbinden.":
        "GRBL was restarted. The machine position is lost. Reconnect.",
    "Zeitüberschreitung: keine Statusmeldung": "Timeout: no status report",
    "Werkstückversatz hat sich außerhalb der App geändert ({})": "The work offset was changed outside the app ({})",
    "Steuerung nicht erkannt. Erwartet wird GRBL 1.1, grblHAL oder FluidNC, gemeldet: {}":
        "Controller not recognised. Expected GRBL 1.1, grblHAL or FluidNC, reported: {}",
    "Millimeter": "millimetres",
    "absolute Koordinaten": "absolute coordinates",
    "G92-Verschiebung aktiv. Mit G92.1 aufheben und neu verbinden.":
        "G92 offset active. Cancel it with G92.1 and reconnect.",
    "GRBL steht im Vorschub-Halt (Hold), der Rest einer angehaltenen Fahrt ist noch gespeichert. In keinem "
    "anderen Programm „Fortsetzen“ drücken. USB kurz abziehen und neu verbinden. Danach neu nullen.":
        "GRBL is in feed hold, the rest of a stopped move is still stored. Do not press “Resume” in any other "
        "program. Unplug USB briefly and reconnect. Then zero again.",
    "GRBL ist im Zustand {}, erwartet Idle": "GRBL is in state {}, expected Idle",
    "Antasten ohne Kontakt beendet. Sensor prüfen.": "Probing ended without contact. Check the probe.",
    "Verbindung unterbrochen: {}": "Connection interrupted: {}",
    "GRBL ist nicht auf {} ({}) gestellt: {}": "GRBL is not set to {} ({}): {}",
    "GRBL lehnt „{}“ ab: {}": "GRBL rejects “{}”: {}",
    "Sensor meldete schon vor dem Antasten Kontakt (GRBL ALARM:4). Fräser frei? Öffner/Schließer-Einstellung "
    "$6 prüfen. Danach neu verbinden.":
        "The probe reported contact before probing (GRBL ALARM:4). Tool free? Check the normally open/closed "
        "setting $6. Then reconnect.",
    "Sensor nicht erreicht (GRBL ALARM:5). Fräser stand nicht über dem Sensor oder zu hoch. Fräser prüfen, neu "
    "verbinden.":
        "Probe not reached (GRBL ALARM:5). The tool was not over the probe or too high. Check the tool, "
        "reconnect.",
    "GRBL meldet {} beim Antasten. Ursache beheben, dann neu verbinden.":
        "GRBL reports {} while probing. Fix the cause, then reconnect.",
    "GRBL wurde beim Antasten neu gestartet. Neu verbinden.": "GRBL was restarted while probing. Reconnect.",
    "Antasten abgebrochen (STOPP). Neu verbinden und neu nullen.":
        "Probing cancelled (STOP). Reconnect and zero again.",
    "Antasten dauert zu lange. Abgebrochen.": "Probing takes too long. Cancelled.",
    "G-Code ohne Zahl": "G-code without number",
    "Zahl nicht lesbar": "Number not readable",
    "Steuerung ist gesperrt (Alarm)": "Controller is locked (alarm)",
    "Zeile zu lang": "Line too long",
    "Fahrt außerhalb des Fahrbereichs": "Move outside the travel range",
    "Befehl wird nicht unterstützt": "Command not supported",
    "Vorschub fehlt": "Feed is missing",
    "Bogen passt nicht zum Endpunkt": "Arc does not match its end point",
    "Steuerung meldet {}. Die Position ist nicht mehr sicher.":
        "Controller reports {}. The position is no longer reliable.",
    "Die Steuerung ist mitten im Programm neu gestartet (Strom, USB oder Störung). Die Position ist verloren.":
        "The controller restarted in the middle of the program (power, USB or interference). The position is "
        "lost.",
    "Position hat sich beim Abbrechen geändert. Neu nullen.": "The position changed while stopping. Zero again.",
    "Alarm in der Steuerung. Die Position ist nicht mehr sicher.":
        "Alarm in the controller. The position is no longer reliable.",
    "STOPP gedrückt. Sitzung gesperrt, neu verbinden und neu nullen.":
        "STOP pressed. Session locked, reconnect and zero again.",
    "Programm abgebrochen. Position und Nullpunkt sind erhalten.": "Program cancelled. Position and zero are kept.",
    "Anhalten wurde nicht bestätigt. Not-Aus prüfen, neu verbinden und neu nullen.":
        "Stopping was not confirmed. Check the emergency stop, reconnect and zero again.",
    "Steuerung hat den Reset nicht bestätigt. Neu verbinden und neu nullen.":
        "The controller did not confirm the reset. Reconnect and zero again.",
    "Keine Antwort nach dem Reset. Neu verbinden und neu nullen.":
        "No answer after the reset. Reconnect and zero again.",
    "Steuerung antwortet nicht mehr. Verbindung prüfen. Die Position ist nicht mehr sicher.":
        "The controller no longer answers. Check the connection. The position is no longer reliable.",
    "Unerwartete Antwort der Steuerung": "Unexpected answer from the controller",
    "Zeile {} „{}“": "Line {} “{}”",
    "Steuerung lehnt {} ab: {}. Programm angehalten, Position und Nullpunkt sind erhalten.":
        "The controller rejects {}: {}. Program stopped, position and zero are kept.",
    "Programm fertig": "Program finished",
    "Programmende passt nicht: Steuerung steht {:.2f} mm neben dem letzten Programmpunkt. Neu nullen.":
        "Wrong end of program: the controller is {:.2f} mm away from the last program point. Zero again.",
    "Marlin antwortet nicht. Anschluss und Baudrate prüfen (üblich: 115200 oder 250000).":
        "Marlin does not answer. Check port and baud rate (usually 115200 or 250000).",
    "Marlin meldet keine Position (M114)": "Marlin reports no position (M114)",
    "STOPP wirkt beim Antasten verzögert (Firmware ohne EMERGENCY_PARSER). Not-Aus bereithalten.":
        "STOP acts with a delay while probing (firmware without EMERGENCY_PARSER). Keep the emergency stop at "
        "hand.",
    "Diese Marlin-Firmware kann nicht antasten (G38_PROBE_TARGET einschalten).":
        "This Marlin firmware cannot probe (enable G38_PROBE_TARGET).",
    "Marlin kann nur den Vorschub ändern": "Marlin can only change the feed",
    "Übertragung dauernd gestört. USB-Kabel prüfen.": "Transmission keeps failing. Check the USB cable.",
    "STOPP gedrückt. Neu verbinden und neu nullen.": "STOP pressed. Reconnect and zero again.",
    "Marlin wurde neu gestartet. Maschinenposition ist verloren. Neu verbinden.":
        "Marlin was restarted. The machine position is lost. Reconnect.",
    "Marlin meldet beim Befehl „{}“: {}": "Marlin reports for the command “{}”: {}",
    "Marlin fährt erst nach einer Referenzfahrt (G28). In der Firmware NO_MOTION_BEFORE_HOMING abschalten oder "
    "vorher referenzieren.":
        "Marlin only moves after homing (G28). Disable NO_MOTION_BEFORE_HOMING in the firmware or home first.",
    "Marlin erwartet, gemeldet: {}": "Marlin expected, reported: {}",
    "Nullpunkt {} wurde von Marlin nicht übernommen": "Marlin did not accept the zero for {}",
    "Zeitüberschreitung: Marlin antwortet nicht": "Timeout: Marlin does not answer",
    "Übertragung gestört: Zeilennummern passen nicht mehr. Neu verbinden.":
        "Transmission disturbed: line numbers no longer match. Reconnect.",
    "Marlin kennt den Befehl „{}“ nicht. Programm angehalten.":
        "Marlin does not know the command “{}”. Program stopped.",
    "Netzwerkverbindung wurde getrennt": "The network connection was closed",
    "Kreuz A": "Cross A",
    "Kreuzmitte springt zwischen den Einzelbildern um bis zu {:.2f} px (erlaubt {:.2f} px). Kamerahalter "
    "festziehen, flackerfreies Licht verwenden oder die „Ruhezeit nach dem Fahren“ erhöhen.":
        "The centre of the cross jumps by up to {:.2f} px between pictures ({:.2f} px allowed). Tighten the "
        "camera mount, use flicker-free light or increase “Settling time after a move”.",
    " Bilder zur Kontrolle: {}": " Pictures for checking: {}",
    "Kamera einlernen": "Teach camera",
    "Bild zu unscharf (Schärfe {:.0f}, nötig {:.0f}). Z verstellen oder das Objektiv scharf drehen.":
        "Picture out of focus (sharpness {:.0f}, needed {:.0f}). Move Z or focus the lens.",
    "nicht erkannt": "not found",
    " Kontrast nur {:.0f} Graustufen.": " Contrast only {:.0f} grey levels.",
    "{} nur in {} von {} Bildern erkannt ({}).{} Das Kreuz muss ganz im Bild sein: dunkle Linien auf hellem, "
    "mattem Grund, ohne Schatten und Spiegelung.":
        "{} found in only {} of {} pictures ({}).{} The whole cross must be in the picture: dark lines on a "
        "light, matt surface, without shadows and reflections.",
    " (Start über Kreuz A)": " (start over cross A)",
    "Kamera einlernen: Das Kreuz bewegt sich im Bild nicht mit der Fräse. Ist die Kamera fest am "
    "Werkzeugträger und steht Kreuz A im Bild (nicht ein Fleck am Kameragehäuse)?":
        "Teach camera: the cross does not move with the machine in the picture. Is the camera fixed to the "
        "tool head, and is cross A in the picture (not a spot on the camera housing)?",
    "Kamera einlernen: Position {} von {} …": "Teach camera: position {} of {} …",
    " (Position {} von {})": " (position {} of {})",
    "Kameraauflösung passt nicht zur Linsenkalibrierung. Linse neu einlernen.":
        "The camera resolution does not match the lens calibration. Calibrate the lens again.",
    "Linsenmodell passt nicht ({:.2f} / {:.2f} px). Fokus, Licht und festen Sitz der Kamera prüfen.":
        "The lens model does not fit ({:.2f} / {:.2f} px). Check focus, light and the camera mount.",
    "{}. Kamerahalter auf festen Sitz, Platte auf Verrutschen und die Achsen auf Spiel prüfen, dann erneut "
    "starten.":
        "{}. Check the camera mount, whether the plate slipped and the axes for play, then start again.",
    " (Probefahrt {})": " (test move {})",
    "Kamera „{}“ nicht gefunden. USB-Kabel prüfen oder oben eine andere Kamera wählen.":
        "Camera “{}” not found. Check the USB cable or choose another camera at the top.",
    "Der Endschalter-Alarm der Steuerung ist an. $21=0 einstellen und neu verbinden.":
        "The limit alarm of the controller is on. Set $21=0 and reconnect.",
    "Erst rechts „Fahren freigeben“ drücken": "Press “Unlock motion” on the right first",
    "Endschalter erst einlernen": "Teach the end switches first",
    "Endschalter {} bleibt gedrückt. Klemmt er, oder ist es ein Öffner? Dann $5 umstellen.":
        "End switch {} stays pressed. Is it stuck, or normally closed? Then change $5.",
    "Endschalter {} schaltet ungenau ({:.2f} mm Unterschied). Sitzt er fest?":
        "End switch {} is inaccurate ({:.2f} mm difference). Is it tight?",
    "Endschalter {} auf {:.0f} mm nicht gefunden. Angeschlossen, verschoben, oder sind viele Schritte verloren?":
        "End switch {} not found within {:.0f} mm. Connected, moved, or many steps lost?",
    "Endschalter {} beim langsamen Antasten nicht wiedergefunden.":
        "End switch {} not found again during slow probing.",
    "Erst X und Y nullen, dann die Endschalter einlernen": "Zero X and Y first, then teach the end switches",
    "X und Y sind nicht genullt": "X and Y are not zeroed",
    "Programme senden": "Send programs",
    "Programme direkt aus der App fräsen: Start, Pause, Übersteuern. Aus, wenn du dafür ein anderes Programm "
    "benutzt.":
        "Mill programs directly from the app: start, pause, override. Switch off if you use another program "
        "for that.",
    "Tastplatte": "Touch plate",
    "Z0 mit einer Tastplatte antasten.": "Probe Z0 with a touch plate.",
    "Starttaster": "Start button",
    "Ein Taster am Endschalter-Eingang startet das Programm und setzt es fort.":
        "A push button on the limit switch input starts the program and resumes it.",
    "Endschalter als Bezug": "End switches as reference",
    "Endschalter für X und Y neben dem Werkstück: findet Schrittverluste und holt X0/Y0 nach einem Neustart "
    "zurück.":
        "End switches for X and Y next to the workpiece: detect lost steps and bring X0/Y0 back after a "
        "restart.",
    "Viertes Kreuz D": "Fourth cross D",
    "Misst auch Streckung und Schiefe der Platte und rechnet sie ins Programm ein.":
        "Also measures stretch and skew of the plate and corrects the program for it.",
    "Höhe messen": "Measure height",
    "Oberfläche an mehreren Punkten von Hand antasten und Neigung prüfen.":
        "Probe the surface by hand at several points and check the tilt.",
    "Höhe ausgleichen": "Follow surface",
    "Tastet ein Raster ab, das Programm folgt dann der Oberfläche. Für Gravuren, Platinen und krumme Platten.":
        "Probes a grid, the program then follows the surface. For engraving, circuit boards and warped plates.",
    "Expertenfunktionen": "Expert functions",
    "Einzelschritte, Kalibrierung aus Dateien, Einstellungen als Text.":
        "Single steps, calibration from files, settings as text.",
    "Koordinatensystem ändern": "change coordinate system",
    "Bogenebene XZ": "arc plane XZ",
    "Bogenebene YZ": "arc plane YZ",
    "Referenzposition": "reference position",
    "Werkzeuglänge": "tool length",
    "Maschinenkoordinaten": "machine coordinates",
    "Koordinatensystem": "coordinate system",
    "Koordinatenverschiebung": "coordinate offset",
    "inkrementelle Bogenmitten": "incremental arc centres",
    "Zeile {}: nicht lesbar: {!r}": "Line {}: not readable: {!r}",
    "CNC-Programmdatei nicht gefunden": "CNC program file not found",
    "Programm enthält keine XYZ-Bewegung": "The program contains no XYZ move",
    "R-Bogen ohne gültigen Mittelpunkt": "R arc without valid centre",
    "Programm verwendet G91 (inkrementell). Verzerrungsausgleich nur mit G90-Programmen.":
        "The program uses G91 (incremental). Distortion correction only works with G90 programs.",
    "Zeile {}: Achswerte ohne Bewegungsart": "Line {}: axis values without motion mode",
    "Programm verwendet G91 (inkrementell). Höhenausgleich nur mit G90-Programmen.":
        "The program uses G91 (incremental). Following the surface only works with G90 programs.",
    "Antastfahrt im Programm wird nicht unterstützt": "Probing moves in the program are not supported",
    "Bogen ohne bekannten Startpunkt": "Arc without known start point",
    "Zeile {}: {} ({}) wird nicht unterstützt": "Line {}: {} ({}) is not supported",
    "Zeile {}: XY-Startpunkt unbekannt (X und Y vorher setzen)":
        "Line {}: XY start point unknown (set X and Y before)",
    "Bogenwerte ohne G2/G3": "Arc values without G2/G3",
    "Standard + k3": "Standard + k3",
    "Weitwinkel": "Wide angle",
    "oben Mitte": "top centre",
    "links Mitte": "left centre",
    "Mitte": "centre",
    "rechts Mitte": "right centre",
    "unten Mitte": "bottom centre",
    "nach dem Ausgleich": "after the correction",
    "Verzerrungsausgleich mit Kreuz D: Streckung {:+.3f} % / {:+.3f} %, Schiefe {:+.3f}°, Restfehler {:.3f} mm":
        "Distortion correction with cross D: stretch {:+.3f} % / {:+.3f} %, skew {:+.3f}°, residual {:.3f} mm",
    "nach dem Verzerrungsausgleich (Gegenprobe mit D)": "after the distortion correction (cross-check with D)",
    "Endliche Punktliste mit {} Koordinaten pro Zeile erforderlich":
        "Finite list of points with {} coordinates per line required",
    "Projektionspunkt liegt außerhalb der gültigen Ebene": "Projected point is outside the valid plane",
    "Kalibrierpunkte müssen eine Fläche abdecken": "Calibration points must cover an area",
    "Bild ": "Picture ",
    "Bilder ": "Pictures ",
    "Mindestens {} Schachbrettbilder und gültige Rasterdaten erforderlich":
        "At least {} chessboard pictures and valid grid data required",
    "Schachbrett nur in {} von {} Bildern erkannt ({} ohne Brett). Prüfen, ob „{} × {} innere Ecken“ zum "
    "gedruckten Brett passt (Ecken zählen, an denen sich vier Felder berühren), das ganze Brett im Bild liegt "
    "und es scharf ist.":
        "Chessboard found in only {} of {} pictures ({} without board). Check that “{} × {} inner corners” "
        "matches the printed board (count the corners where four squares meet), that the whole board is in the "
        "picture and in focus.",
    "Linsenmodell nicht bestimmbar. Neu aufnehmen: Brett ganz im Bild, scharf, in Mitte, Ecken und Rändern und "
    "einige Male schräg.":
        "Lens model cannot be determined. Take new pictures: whole board in the picture, in focus, in the "
        "centre, corners and edges and a few times tilted.",
    "Linsenprüfung nicht bestanden: Bildfehler {:.2f} px (erlaubt {:.1f} px). Auffällig: {}. Typische "
    "Ursachen: Brett beim Übernehmen bewegt, Papier an dieser Stelle nicht eben oder Autofokus hat "
    "nachgestellt. Brett ruhig hinlegen und diese Bilder neu aufnehmen.":
        "Lens check failed: image error {:.2f} px ({:.1f} px allowed). Suspicious: {}. Typical causes: board "
        "moved while taking the picture, paper not flat there, or autofocus readjusted. Keep the board still "
        "and take these pictures again.",
    " Noch kein Brett {}: {}.": " No board yet {}: {}.",
    "Mindestens 6 Fit-, 3 Kontroll- und 3 Offset-/Wiederholmessungen erforderlich":
        "At least 6 fit, 3 check and 3 offset/repeat measurements required",
    "XY-Prüfgrenzen müssen > 0 und ≤ 0,1 mm sein": "XY limits must be > 0 and ≤ 0.1 mm",
    "Homographie konnte nicht bestimmt werden": "Homography could not be determined",
    "Kontrollpunkte müssen innerhalb der Kalibrierfläche liegen": "Check points must be inside the calibrated area",
    "Kontrollpunkte müssen andere Bildpositionen als die Fit-Punkte verwenden":
        "Check points must use other image positions than the fit points",
    "Offsetprüfung benötigt denselben, unabhängig mit der Spindel vermessenen Referenzpunkt":
        "The offset check needs the same reference point, measured independently with the spindle",
    "Kalibrierprüfung fehlgeschlagen (Fit {:.3f}, Kontrolle {:.3f}, Offset {:.3f}, Wiederholung {:.3f} mm)":
        "Calibration check failed (fit {:.3f}, check {:.3f}, offset {:.3f}, repeat {:.3f} mm)",
    "Ungültige Messhöhe bzw. Abstandstoleranz": "Invalid measuring height or distance tolerance",
    "Für diesen Kameraabstand liegt keine geprüfte Kalibrierebene vor":
        "There is no checked calibration plane for this camera distance",
    "Marker liegt außerhalb der kalibrierten Bildfläche": "Marker is outside the calibrated image area",
    "Schiefe der Maschine ausgeglichen: {:+.3f}° gegenüber dem Einlernen, Streckung {:+.3f} % / {:+.3f} % "
    "(ohne Ausgleich bis {:.2f} mm daneben)":
        "Machine skew corrected: {:+.3f}° compared with teaching, stretch {:+.3f} % / {:+.3f} % (up to {:.2f} "
        "mm off without correction)",
    "Drei Referenzen A, B, C (optional D) erforderlich, gleich viele gemessen wie eingelernt":
        "Three references A, B, C (optionally D) required, as many measured as taught",
    "Referenzdreieck entartet": "Reference triangle is degenerate",
    "Referenzorientierung gespiegelt oder vertauscht": "Reference orientation mirrored or swapped",
    "Restfehler {} außerhalb der Toleranz: Kreuz {} {:.3f} mm ({}, erlaubt {:g} mm)":
        "Residual error {} outside the tolerance: cross {} {:.3f} mm ({}, {:g} mm allowed)",
    "Platte ist um {:+.1f}° verdreht, erlaubt sind {:g}° (Platten › Erweiterte Angaben). Platte gerader "
    "hinlegen oder den Wert erhöhen.":
        "The plate is rotated by {:+.1f}°, {:g}° allowed (Plates › Tolerances). Put it straighter or raise the "
        "value.",
    "Platte liegt zu weit verdreht oder verschoben (Toleranzen unter „Platten“)":
        "The plate is rotated or shifted too far (tolerances under “Plates”)",
    "Referenzabstände außerhalb der Toleranz ({:.3f} mm)": "Reference distances outside the tolerance ({:.3f} mm)",
    "Für den Verzerrungsausgleich sind vier Kreuze A, B, C, D nötig":
        "The distortion correction needs four crosses A, B, C, D",
    "Referenzabstände außerhalb der Toleranz ({:.3f} mm, {}–{})":
        "Reference distances outside the tolerance ({:.3f} mm, {}–{})",
    "Platte wirkt um {:+.2f}° schief, erlaubt sind {:g}°. Richtiges Kreuz D? Kreuze neu einlernen oder "
    "Maschine auf Rechtwinkligkeit prüfen.":
        "The plate seems skewed by {:+.2f}°, {:g}° allowed. Right cross D? Teach the crosses again or check "
        "the machine for squareness.",
    "Ausgleich der Schiefe braucht genau A, B und C": "Correcting the skew needs exactly A, B and C",
    "Referenzabstände außerhalb der Toleranz: X und Y stehen {:+.2f}° anders zueinander als beim Einlernen, "
    "ausgeglichen werden höchstens {:g}°. Maschine neu rechtwinklig stellen":
        "Reference distances outside the tolerance: X and Y are {:+.2f}° different to each other than when "
        "taught, at most {:g}° is corrected. Square the machine",
    "Markerabstände weichen {:.2f} mm vom Etikett ab. Wurde mit 100 % gedruckt? Kontrollmaß nachmessen.":
        "Marker distances differ by {:.2f} mm from the label. Printed at 100 %? Measure the scale bar.",
    "Etikett erscheint gespiegelt. Marker-Reihenfolge prüfen.": "The label appears mirrored. Check the marker order.",
    "Die Bilder haben unterschiedliche Auflösungen": "The pictures have different resolutions",
    "Linsenprüfung nicht bestanden: Bildfehler {:.2f} px (erlaubt {:.1f} px) in fast allen Bildern. Das liegt "
    "meist nicht an einzelnen Bildern, sondern an: 1. Papier nicht ganz eben (vollflächig auf eine feste, "
    "ebene Platte kleben, keine Wellen oder Blasen). 2. Autofokus der Kamera aktiv (Einstellungen → „Alle "
    "Kamerawerte als Text bearbeiten“: autofocus auf 0 setzen). 3. Brett oder Maschine beim Übernehmen nicht "
    "still. Danach alle Bilder neu aufnehmen.":
        "Lens check failed: image error {:.2f} px ({:.1f} px allowed) in almost all pictures. Usually the "
        "cause is not single pictures but: 1. Paper not flat (glue it fully to a firm, flat board, no waves or "
        "bubbles). 2. Camera autofocus active (Settings → “Edit as text”: set autofocus to 0). 3. Board or "
        "machine not still while taking pictures. Then take all pictures again.",
    "Zu viele fast gleiche Bilder ({}). Das Brett für jedes Bild deutlich verschieben oder ankippen":
        "Too many almost identical pictures ({}). Move or tilt the board clearly for every picture",
    " Weitere Bilder mit dem Brett in den Ecken und an den Rändern aufnehmen und 3–4 Bilder schräg angekippt "
    "(etwa 20–30°).":
        " Take more pictures with the board in the corners and at the edges, and 3–4 pictures tilted (about "
        "20–30°).",
    " {} passen schlecht zu den übrigen.": " {} fit badly to the others.",
    ", vor allem nach {}": ", above all to the {}",
    "in den Bereichen": "in the areas",
    "Linsenprüfung nicht bestanden: Gegenprobe {:.2f} px (erlaubt {:.1f} px). Die Bilder decken das Kamerabild "
    "nicht gut genug ab.":
        "Lens check failed: cross-check {:.2f} px ({:.1f} px allowed). The pictures do not cover the camera "
        "image well enough.",
    "Mindestens {} Zentrierungen aus verschiedenen Richtungen erforderlich":
        "At least {} centrings from different directions required",
    "Zentrierungen streuen {:.3f} mm (Grenze {:.3f} mm). Spitze sorgfältiger auf die Kreuzmitte setzen und "
    "wiederholen.":
        "Centrings spread by {:.3f} mm (limit {:.3f} mm). Place the tip more carefully on the centre of the "
        "cross and repeat.",
    "Mindestens {} Messpunkte und {} Kontrollpunkte erforderlich":
        "At least {} measuring points and {} check points required",
    "Alle Kamerapunkte müssen auf derselben Maschinen-Z-Höhe erfasst werden (Abweichung {:.3f} mm)":
        "All camera points must be taken at the same machine Z height (deviation {:.3f} mm)",
    "{} von mindestens {} Bildern übernommen.": "{} of at least {} pictures taken.",
    "PNG konnte nicht gespeichert werden: {}": "PNG could not be saved: {}",
    "Linse kalibrieren": "Calibrate lens",
    "Schachbrett speichern": "Save chessboard",
    "Schachbrett.png": "Chessboard.png",
    " Noch kein Brett: {}.": " No board yet: {}.",
    "\nNoch kein Brett in diesen Bildbereichen: {}.": "\nNo board yet in these image areas: {}.",
    "Kamera zur Spindel mit Einrichtmarker": "Camera to spindle with setup marker",
    "Marker mit Kreuz": "Marker with cross",
    "Marker-Nummer": "Marker number",
    "Kalibriermarker speichern": "Save calibration marker",
    "Kalibriermarker-{:03d}.png": "Calibration-marker-{:03d}.png",
    "Neu beginnen": "Start over",
    "Alle erfassten Punkte dieser Kalibrierung verwerfen?": "Discard all recorded points of this calibration?",
    " · Streuung {:.3f} mm": " · spread {:.3f} mm",
    "A. Messpunkte: {}/{} · Bildbereiche abgedeckt: {}/9\nB. Kontrollpunkte: {}/{}\nC. Zentrierungen: {}/{}{}":
        "A. Measuring points: {}/{} · image areas covered: {}/9\nB. Check points: {}/{}\nC. Centrings: {}/{}{}",
    "Schachbrett auf eine ebene Platte kleben und mindestens {} Bilder aufnehmen: Mitte, Ecken, Ränder, einige "
    "davon schräg. Vor jedem Bild muss alles stillstehen. Fokus nicht verstellen.":
        "Glue the chessboard to a flat board and take at least {} pictures: centre, corners, edges, some of "
        "them tilted. Everything must be still for each picture. Do not change the focus.",
    "Schachbrett als Bild speichern": "Save chessboard as image",
    "Bild übernehmen": "Take picture",
    "Letztes Bild verwerfen": "Discard last picture",
    "Berechnen und speichern": "Calculate and save",
    "Schachbrett gespeichert. Mit 100 % drucken und ein Quadrat nachmessen.":
        "Chessboard saved. Print at 100 % and measure one square.",
    "Kein aktuelles Kamerabild": "No current camera picture",
    "Eckenanzahl geändert · bisherige Bilder verworfen.": "Number of corners changed · previous pictures discarded.",
    "\nAlle neun Bildbereiche abgedeckt.": "\nAll nine image areas covered.",
    "\nNicht verwendet (passten nicht): Bild {}.": "\nNot used (did not fit): picture {}.",
    "Linse kalibriert": "Lens calibrated",
    "Gespeichert. Genauigkeit {:.2f} px aus {} Bildern.{}\nJetzt „Kamera zur Spindel“ wiederholen.":
        "Saved. Accuracy {:.2f} px from {} pictures.{}\nNow repeat “Camera to spindle”.",
    "Einrichtmarker fest auf den Tisch kleben, Kamera auf Arbeitshöhe stellen. Z danach nur für C ändern.\n\n"
    "A. Marker nacheinander in alle neun Bildbereiche bringen, mindestens {} Punkte.\nB. {} weitere Stellen "
    "innerhalb dieser Fläche.\nC. Fräserspitze genau auf die Kreuzmitte, {}× aus verschiedenen Richtungen.":
        "Glue the setup marker firmly to the table, put the camera at working height. Change Z afterwards only "
        "for C.\n\nA. Move the marker into all nine image areas one after the other, at least {} points.\nB. "
        "{} more places inside this area.\nC. Tool tip exactly on the centre of the cross, {}× from different "
        "directions.",
    "Marker als PNG": "Marker as PNG",
    "Alles neu beginnen": "Start all over",
    "A. Messpunkt erfassen": "A. Record measuring point",
    "B. Kontrollpunkt erfassen": "B. Record check point",
    "C. Spitze steht über Kreuzmitte": "C. Tip is over the centre of the cross",
    "Marker gespeichert. 30 bis 40 mm breit drucken.": "Marker saved. Print it 30 to 40 mm wide.",
    "Zuerst die Linse kalibrieren": "Calibrate the lens first",
    "Punkt erfasst · u={:.1f} v={:.1f} px · Maschine {:.3f} / {:.3f} / {:.3f}":
        "Point recorded · u={:.1f} v={:.1f} px · machine {:.3f} / {:.3f} / {:.3f}",
    "Zentrierung erfasst · {:.3f} / {:.3f}": "Centring recorded · {:.3f} / {:.3f}",
    "Kalibrierung gespeichert": "Calibration saved",
    "Kontrollfehler {:.3f} mm. Zum Einmessen die Kamera auf Z {:.3f} fahren.":
        "Check error {:.3f} mm. Move the camera to Z {:.3f} for measuring.",
    "Schachbrett nicht erkannt. Es muss mit etwas Rand ganz im Bild liegen und {} × {} innere Ecken haben.":
        "Chessboard not found. It must be completely in the picture with some margin and have {} × {} inner "
        "corners.",
    "um {:.1f} px ": "by {:.1f} px",
    "Bild nicht übernommen: Das Brett hat sich {}bewegt. Ablegen und noch einmal.":
        "Picture not taken: the board moved {}. Put it down and try again.",
    "Mindestens {} Bilder aufnehmen (jetzt {}).": "Take at least {} pictures (now {}).",
    "Letzten {}-Punkt löschen": "Delete last {} point",
    "PNG konnte nicht erzeugt werden": "PNG could not be created",
    "Diese Bildstelle ist schon erfasst. Maschine weiter verfahren.":
        "This place in the image is already recorded. Move the machine on.",
    "Bild nicht übernommen: fast gleiche Lage wie Bild {}.":
        "Picture not taken: almost the same position as picture {}.",
    ", dann erneut „Berechnen und speichern“.": ", then “Calculate and save” again.",
    ". Bild scharf? Marker ganz im Bild und nicht am Rand?":
        ". Picture in focus? Marker completely in the picture and not at the edge?",
    "\n\nDie genannten Bilder sind entfernt. Jetzt {} Bilder": "\n\nThe pictures named are removed. Now {} pictures",
    "Marker {} nicht sicher erkannt": "Marker {} not reliably recognised",
    ", noch mindestens {} aufnehmen": ", take at least {} more",
    " (sichtbar: {})": " (visible: {})",
    "Doppelte XY-Messposition": "Duplicate XY measuring position",
    "Messpunktanzahl passt nicht zum Messmodus": "Number of measuring points does not match the mode",
    "Mindestens drei nicht kollineare Messpunkte erforderlich":
        "At least three measuring points not on one line required",
    "Nullpunkt liegt außerhalb der vermessenen Fläche": "The zero is outside the measured area",
    "Raster muss vollständig kartesisch sein": "The grid must be complete and rectangular",
    "Platte nullen, dann jeden Punkt antasten und die Z-Höhe der Oberfläche eintragen.":
        "Zero the plate, then probe every point and enter the Z height of the surface.",
    "Einzelpunkt: nur am Nullpunkt. Ebene und Raster: Punkte aus den Plattendaten.":
        "Single point: only at the zero. Plane and grid: points from the plate data.",
    "2  Auswerten": "2  Evaluate",
    "Spindel aus, Werte geprüft": "Spindle off, values checked",
    "innerhalb der Toleranzen": "within the tolerances",
    "außerhalb der Toleranzen": "outside the tolerances",
    "{} · Neigung {:.2f}° · Spanne {:.2f} mm · Abweichung {:.2f} mm · Oberfläche am Nullpunkt Z {:.3f}":
        "{} · tilt {:.2f}° · span {:.2f} mm · deviation {:.2f} mm · surface at the zero Z {:.3f}",
    "1  Messpunkte holen": "1  Get measuring points",
    "Maschine X in mm": "Machine X in mm",
    "Maschine Y in mm": "Machine Y in mm",
    "Oberfläche Z in mm": "Surface Z in mm",
    "Zuerst Messpunkte holen": "Get measuring points first",
    "Messpunkte holen, Werte eintragen und den Haken setzen":
        "Get the measuring points, enter the values and tick the box",
    "Demo-Werte": "Demo values",
    "Für diese Platte sind keine Messpunkte hinterlegt (Platten, Mehr, Als Text bearbeiten: height_positions)":
        "No measuring points are stored for this plate (Plates, More, Edit as text: height_positions)",
    "Tempo Steuerkreuz": "Jog speed",
    "Tempo bei Kamerafahrten": "Speed of camera moves",
    "So schnell fährt die Maschine beim Nullen und Kalibrieren.":
        "How fast the machine moves while zeroing and calibrating.",
    "Antastweg": "Probing distance",
    "So weit fährt Z beim Antasten höchstens nach unten.": "How far down Z moves at most while probing.",
    "Antasttempo": "Probing speed",
    "Antasttempo beim zweiten Mal": "Probing speed, second touch",
    "Rasterabstand": "Grid spacing",
    "Abstand der Punkte beim Abtasten der Oberfläche.": "Distance between the points when probing the surface.",
    "Fahrhöhe beim Abtasten": "Travel height while probing",
    "So hoch über der Tastfläche fährt der Fräser von Punkt zu Punkt.":
        "How high above the probing surface the tool moves from point to point.",
    "Größte Höhenabweichung": "Largest height deviation",
    "Liegt ein Punkt weiter neben Z0, bricht das Abtasten ab.": "Probing stops if a point is further away from Z0.",
    "Höhe bei „Nullpunkt prüfen“": "Height for “Check zero”",
    "So hoch über Z0 hält der Fräser an.": "The tool stops this high above Z0.",
    "Enter halten zum Starten": "Hold Enter to start",
    "Toleranz Endschalter": "End switch tolerance",
    "Weicht der Endschalter stärker ab, gilt das als Schrittverlust.":
        "If the end switch differs by more, it counts as lost steps.",
    "Antwortzeit": "Response time",
    "So lange wartet die App auf eine Antwort der Steuerung.":
        "How long the app waits for an answer from the controller.",
    "Max. Fahrzeit": "Max. move time",
    "Längste erlaubte Dauer einer Fahrt.": "Longest permitted duration of a move.",
    "Einmessung gültig": "Zeroing valid for",
    "Danach muss die Platte neu genullt werden.": "After that the plate must be zeroed again.",
    "Nullpunkt": "Zero",
    "Einmal je Platte. Kreuz A unten links, B oben links, C unten rechts. Bleibt gespeichert.":
        "Once per plate. Cross A bottom left, B top left, C bottom right. Stays stored.",
    "Oder Fräserspitze auf das Kreuz fahren:": "Or move the tool tip onto the cross:",
    "Angaben": "Details",
    "Nummer": "Number",
    "QR-Code-Nummer": "QR code number",
    "CNC-Programm": "CNC program",
    "Toleranzen und Fahrbereich": "Tolerances and travel range",
    "Fahrbereich begrenzen": "Limit the travel range",
    "Sichere Z-Höhe": "Safe Z height",
    "Max. Vorschub": "Max. feed",
    "Randabstand": "Margin",
    "Platte „{}“ gespeichert": "Plate “{}” saved",
    "Neue Platte": "New plate",
    "Nummer der Platte, z. B. P-0001": "Number of the plate, e.g. P-0001",
    "Name, z. B. Frontplatte": "Name, e.g. front panel",
    "Platte {} angelegt. Jetzt „Mit Kamera einlernen“ drücken.": "Plate {} created. Now press “Teach with camera”.",
    "Spindel wird von Hand eingeschaltet": "Spindle is switched on by hand",
    "Vor dem Start daran erinnern": "Remind me before the start",
    "Ausgerichtetes Programm neben die Originaldatei legen": "Put the aligned program next to the original file",
    "Sonst liegt es nur im Datenordner der App.": "Otherwise it is only in the data folder of the app.",
    "Funktionen": "Functions",
    "Was du nicht brauchst, blendet die App aus.": "The app hides what you do not need.",
    "Kamera": "Camera",
    "Die Kamera selbst wählst du oben rechts.": "Choose the camera itself at the top right.",
    "Auflösung": "Resolution",
    "Bilder pro Sekunde": "Pictures per second",
    "Treiber": "Driver",
    "Bilder pro Messung": "Pictures per measurement",
    "Mindest-Schärfe": "Minimum sharpness",
    "Höhentoleranz": "Height tolerance",
    "Ruhezeit nach dem Fahren": "Settling time after a move",
    "Bild spiegeln (links ↔ rechts)": "Mirror image (left ↔ right)",
    "Bild drehen": "Rotate image",
    "Sparmodus für langsame Rechner": "Power saving for slow computers",
    "Weniger Bilder pro Sekunde, vor allem während ein Programm läuft. Die Messung bleibt gleich genau.":
        "Fewer pictures per second, above all while a program runs. Measurements stay just as accurate.",
    "Ändert nur die Anzeige und wirkt sofort.": "Only changes the display, at once.",
    "Kameras zur Auswahl": "Cameras to choose from",
    "Keine Platte gewählt": "No plate selected",
    "Mit Kamera einlernen": "Teach with camera",
    "Nullpunkt hier": "Zero here",
    "Datei wählen …": "Choose file …",
    "Abstandstoleranz": "Distance tolerance",
    "Restfehler je Kreuz": "Residual error per cross",
    "Max. Drehung": "Max. rotation",
    "Max. Verschiebung": "Max. shift",
    "Nennhöhe Oberfläche": "Nominal surface height",
    "Max. Höhenabweichung": "Max. height deviation",
    "Max. Höhenspanne": "Max. height span",
    "Max. Ebenenabweichung": "Max. plane deviation",
    "Max. Neigung": "Max. tilt",
    "Änderungen speichern": "Save changes",
    "Mehr …": "More …",
    "noch keine Datei": "no file yet",
    "{:+.2f} / {:+.2f} mm von A": "{:+.2f} / {:+.2f} mm from A",
    "Name eintragen": "Enter a name",
    "Diese Nummer gibt es schon": "This number already exists",
    "Platte {}": "Plate {}",
    "Auf welcher Seite der Maschine sitzt der Endschalter?": "On which side of the machine is the end switch?",
    "Endschalter {}": "End switch {}",
    "0° (wie geliefert)": "0° (as delivered)",
    "90° rechts herum": "90° clockwise",
    "90° links herum": "90° counter-clockwise",
    "Gerade nicht möglich, die Maschine arbeitet.": "Not possible right now, the machine is busy.",
    "Die gerade gewählte Kamera kann nicht ausgeblendet werden. Erst oben eine andere wählen.":
        "The selected camera cannot be hidden. Choose another one at the top first.",
    "Die Kamera fährt die Platte ab. Das Foto liegt danach hinter dieser Zeichnung und hinter der Vorschau im "
    "Sender.":
        "The camera travels over the plate. The photo then appears behind this drawing and behind the preview "
        "in the sender.",
    "Kreuz {} hier": "Cross {} here",
    "Fräserspitze auf X0/Y0 deines CAM-Programms fahren, dann drücken.":
        "Move the tool tip to X0/Y0 of your CAM program, then press.",
    "Toleranzen": "Tolerances",
    "Fahrbereich": "Travel range",
    "gemerkt X {:.2f} / Y {:.2f}": "stored X {:.2f} / Y {:.2f}",
    "links (X−)": "left (X−)",
    "vorn (Y−)": "front (Y−)",
    "rechts (X+)": "right (X+)",
    "hinten (Y+)": "back (Y+)",
    "noch nicht eingelernt": "not taught yet",
    "Kreuze drucken (PDF)": "Print crosses (PDF)",
    "Kreuz D entfernen": "Remove cross D",
    "QR-Etikett drucken (PDF)": "Print QR label (PDF)",
    "QR-Marker als Bild speichern": "Save QR markers as images",
    "Mit QR-Etikett einlernen": "Teach with QR label",
    "Platte löschen": "Delete plate",
    "Als Text bearbeiten": "Edit as text",
    "✓ {:.2f} mm von A": "✓ {:.2f} mm from A",
    " · gerade gewählt": " · selected",
    "Spitze": "tip",
    "Etikett": "label",
    "✓ mit {}": "✓ with {}",
    "In eigenes Fenster herausziehen, zum Beispiel auf einen zweiten Bildschirm":
        "Pull out into its own window, for example onto a second screen",
    "{}: eigenes Fenster": "{}: own window",
    "Zurückholen": "Bring back",
    "Kreuz A liegt am Ende {:.2f} mm neben der ersten Messung (erlaubt {:g} mm). Die Platte liegt fest, also "
    "hat die Maschine unterwegs Schritte verloren oder sich gesetzt. Bitte noch einmal starten. Kommt es "
    "wieder: Riemen, Madenschrauben und Motorstrom prüfen.":
        "Cross A is {:.2f} mm off the first measurement at the end ({:g} mm allowed). The plate is fixed, so "
        "the machine lost steps or settled on the way. Please start again. If it happens again: check belts, "
        "grub screws and motor current.",
    "Fahre Kamera zu Kreuz {} …": "Moving camera to cross {} …",
    "Kontrolle: fahre zurück zu Kreuz A und messe es noch einmal …":
        "Check: going back to cross A and measuring it again …",
    "Kreuze A, B, C liegen fast auf einer Linie. Richtige Kreuze angefahren?":
        "Crosses A, B, C are almost on one line. Right crosses?",
    "Reihenfolge stimmt nicht: A unten links, B oben links, C unten rechts.":
        "Wrong order: A bottom left, B top left, C bottom right.",
    "Kamera einlernen: fahre die Kamera genau über das Kreuz …":
        "Teach camera: moving the camera exactly over the cross …",
    "Die Fahrt wäre {:.0f} mm von der Stellung über dem ersten Kreuz entfernt, für diese Platte sind höchstens "
    "{:.0f} mm vorgesehen. Abgebrochen.":
        "The move would be {:.0f} mm away from the position over the first cross, at most {:.0f} mm is "
        "intended for this plate. Cancelled.",
    " (Kreuz {})": " (cross {})",
    "Kreuz {}": "Cross {}",
    "Kreuz {}: Kamera zentrieren …": "Cross {}: centring camera …",
    "Kreuz {} lässt sich nicht zentrieren. Sitzt die Kamera fest, und passt die Kalibrierung „Kamera zur "
    "Spindel“ zu dieser Kamera?":
        "Cross {} cannot be centred. Is the camera tight, and does the calibration “Camera to spindle” belong "
        "to this camera?",
    "Kreuz {}: Höhe prüfen …": "Cross {}: checking height …",
    "Der Bildmaßstab weicht {:+.0f} % von der Kalibrierung ab. Ist das Bild scharf und steht die Kamera "
    "ungefähr auf Arbeitshöhe?":
        "The image scale differs by {:+.0f} % from the calibration. Is the picture in focus and the camera "
        "roughly at working height?",
    "Kamera ungefähr über Kreuz {} fahren und „{} hier suchen“ drücken.":
        "Move the camera roughly over cross {} and press “Find {} here”.",
    "Kreuz A nicht nachgemessen (von Hand eingestellt).": "Cross A not measured again (set by hand).",
    "Kreuz D muss oben rechts liegen, gegenüber von A und mindestens 10 mm von den anderen Kreuzen entfernt.":
        "Cross D must be at the top right, opposite A and at least 10 mm away from the other crosses.",
    "Zuerst die Startposition erfassen": "Record the start position first",
    "Das Kreuz liegt zu weit von der Bildmitte entfernt. Kamera mit den Pfeilen näher über das Kreuz fahren "
    "und erneut starten.":
        "The cross is too far from the image centre. Move the camera closer over the cross with the arrows and "
        "start again.",
    "Zu wenige Messpositionen": "Too few measuring positions",
    "Kamera einlernen nicht genau genug (Fit {:.3f}, Kontrolle {:.3f}, Wiederholung {:.3f} mm, erlaubt {:.1f} "
    "mm; größte Abweichung an Position {}). Sitzt die Kamera fest und liegt das Kreuz unverrückbar? Späne vom "
    "Kreuz wischen, beim Klicken genau die Kreuzmitte treffen und erneut starten.":
        "Teaching the camera was not accurate enough (fit {:.3f}, check {:.3f}, repeat {:.3f} mm, {:.1f} mm "
        "allowed; largest deviation at position {}). Is the camera tight and the cross fixed? Wipe chips off "
        "the cross, click exactly on its centre and start again.",
    "Z hat sich seit Kreuz A verändert ({:.2f} → {:.2f} mm). Alle Kreuze auf derselben Höhe messen.":
        "Z has changed since cross A ({:.2f} → {:.2f} mm). Measure all crosses at the same height.",
    "Kreuz {} nicht sicher erkannt. Kamera ungefähr über Kreuz {} fahren und im Livebild auf die Kreuzmitte "
    "klicken, dann „{} hier suchen“. Oder Kreuz {} genau ins Fadenkreuz fahren und „{} steht genau im "
    "Fadenkreuz“.\n\nDetails: {}":
        "Cross {} not reliably found. Move the camera roughly over cross {} and click its centre in the live "
        "image, then “Find {} here”. Or move cross {} exactly onto the crosshair and press “{} is exactly on "
        "the crosshair”.\n\nDetails: {}",
    "Kreuz {} liegt zu weit am Bildrand. Kamera näher heranfahren und „{} hier suchen“ drücken.":
        "Cross {} is too close to the image edge. Move the camera closer and press “Find {} here”.",
    "Kamerahöhe {:+.1f} mm, ausgeglichen.": "Camera height {:+.1f} mm, compensated.",
    "Kontrolle nicht möglich: Kreuz A wurde am Ende nicht wiedergefunden. Bitte noch einmal von vorn.":
        "Check not possible: cross A was not found again at the end. Please start over.",
    "Das Kreuz": "The cross",
    "Position {} von {}: Kreuz nicht sicher erkannt. Bitte im Livebild genau auf die Kreuzmitte klicken, dann "
    "geht es weiter.\n\nDetails: {}":
        "Position {} of {}: cross not reliably found. Please click exactly on its centre in the live image, "
        "then it goes on.\n\nDetails: {}",
    "An der angeklickten Stelle wurde kein Kreuz {} erkannt. Genauer auf die Kreuzmitte klicken oder Kreuz {} "
    "mit dem Steuerkreuz genau ins Fadenkreuz fahren und „{} steht genau im Fadenkreuz“ drücken.":
        "No cross {} was found where you clicked. Click more exactly on the centre, or move cross {} exactly "
        "onto the crosshair with the arrows and press “{} is exactly on the crosshair”.",
    "Kamerahöhe {:+.1f} mm, ausgeglichen. Bei schräger Kamera kann der Nullpunkt um {:.2f} mm je Grad "
    "abweichen. Genauer: Z anpassen oder bei „Kamera zur Spindel“ eine zweite Höhe dazunehmen.":
        "Camera height {:+.1f} mm, compensated. With a tilted camera the zero can be off by {:.2f} mm per "
        "degree. More accurate: adjust Z or add a second height under “Camera to spindle”.",
    "Kreuz nicht sicher erkannt. Im Livebild genau auf die Kreuzmitte klicken, oder das Kreuz mit dem "
    "Steuerkreuz genau ins Fadenkreuz fahren und „Kreuz steht genau im Fadenkreuz“ drücken.\n\nDetails: {}":
        "Cross not reliably found. Click exactly on its centre in the live image, or move the cross exactly "
        "onto the crosshair and press “Cross is exactly on the crosshair”.\n\nDetails: {}",
    "Seite 2: Schachbrett ohne Blasen auf eine ebene, feste Platte kleben. Damit wird unter „Kalibrieren“ die "
    "Linse vermessen.\nSeite 3: Einrichtmarker ausschneiden und auf den Maschinentisch kleben. Damit wird die "
    "Lage der Kamera neben der Spindel vermessen.":
        "Page 2: glue the chessboard without bubbles to a flat, firm board. It is used to measure the lens "
        "under “Calibrate”.\nPage 3: cut out the setup marker and glue it to the machine table. It is used to "
        "measure where the camera sits next to the spindle.",
    "MPCNC Vision Control · Druckvorlagen": "MPCNC Vision Control · print templates",
    "Kontrollmaß {:.0f} mm · muss beim Nachmessen genau {:.0f} mm sein":
        "Scale bar {:.0f} mm · must measure exactly {:.0f} mm",
    "Etikett zu klein für {:.0f}-mm-Marker. Mindestens {:.0f} × {:.0f} mm oder kleinere Marker.":
        "Label too small for {:.0f} mm markers. At least {:.0f} × {:.0f} mm or smaller markers.",
    "Etikett passt nicht auf A4 (höchstens {:.0f} × 215 mm)": "Label does not fit on A4 (at most {:.0f} × 215 mm)",
    "Schachbrett passt nicht auf A4. Quadrat kleiner wählen.":
        "Chessboard does not fit on A4. Choose smaller squares.",
    "Seite 1 von {}": "Page 1 of {}",
    "Drucken": "Printing",
    "Mit „100 %“ bzw. „Tatsächliche Größe“ auf mattes Papier drucken, nicht „An Seite anpassen“. Danach das "
    "Kontrollmaß unten nachmessen.":
        "Print at “100 %” or “actual size” on matt paper, not “fit to page”. Then measure the scale bar below.",
    "Verwenden": "Using",
    "\nSeite 4: Etikett für „{}“ ausschneiden und flach auf die Platte kleben. Alle drei Marker müssen "
    "sichtbar bleiben.":
        "\nPage 4: cut out the label for “{}” and glue it flat onto the plate. All three markers must stay "
        "visible.",
    "Schachbrett · Linsenkalibrierung": "Chessboard · lens calibration",
    "Seite 2 von {} · {} × {} innere Ecken · Quadrat {:.1f} mm":
        "Page 2 of {} · {} × {} inner corners · square {:.1f} mm",
    "Auf eine ebene Platte kleben, ein Quadrat nachmessen und das Maß in der App eintragen.":
        "Glue to a flat board, measure one square and enter the size in the app.",
    "Einrichtmarker · Kamera zur Spindel einmessen": "Setup marker · measure camera to spindle",
    "Seite 3 von {} · ID {}": "Page 3 of {} · ID {}",
    "Fest auf den Maschinentisch kleben. Die Fräserspitze kommt später genau auf die Mitte des feinen Kreuzes "
    "unter dem Quadrat.":
        "Glue firmly to the machine table. The tool tip later goes exactly on the centre of the fine cross "
        "below the square.",
    "Einrichtmarker · ID {}": "Setup marker · ID {}",
    "A4 · Drucken mit 100 % bzw. „Tatsächliche Größe“, NICHT „An Seite anpassen“":
        "A4 · print at 100 % or “actual size”, NOT “fit to page”",
    "Das größte Brett nehmen, das mit etwas Rand ganz ins Kamerabild passt. Ausschneiden und ohne Blasen auf "
    "eine feste, ebene Platte kleben. Ein Quadrat nachmessen und das Maß in der App eintragen.":
        "Take the largest board that fits completely into the camera image with some margin. Cut it out and "
        "glue it without bubbles to a firm, flat board. Measure one square and enter the size in the app.",
    "Plattenkreuze A, B, C und D": "Plate crosses A, B, C and D",
    "Ausschneiden und flach auf die Platte kleben: A unten links, B oben links, C unten rechts, D (optional) "
    "oben rechts. Möglichst nahe an die Ecken der Platte. Die Lage muss nicht genau sein, die App misst sie.":
        "Cut out and glue flat onto the plate: A bottom left, B top left, C bottom right, D (optional) top "
        "right. As close to the corners of the plate as possible. The position need not be exact, the app "
        "measures it.",
    "Drei verschiedene Marker und ein eigener Einrichtmarker nötig":
        "Three different markers and a separate setup marker needed",
    "Werkstück-Etikett · {}": "Workpiece label · {}",
    "Seite 4 von 4 · {:.0f} × {:.0f} mm · Marker A {}, B {}, C {}":
        "Page 4 of 4 · {:.0f} × {:.0f} mm · markers A {}, B {}, C {}",
    "An der Außenlinie ausschneiden und flach auf die Platte kleben.":
        "Cut along the outer line and glue flat onto the plate.",
    "MPCNC Vision · A {} · B {} · C {}\nNullpunkt: ↙ untere linke Ecke dieses Etiketts":
        "MPCNC Vision · A {} · B {} · C {}\nZero: ↙ bottom left corner of this label",
    "{} × {} innere Ecken · Quadrat {:g} mm · Brett {:g} × {:g} mm":
        "{} × {} inner corners · square {:g} mm · board {:g} × {:g} mm",
    "Schachbretter passen nicht auf eine A4-Seite": "Chessboards do not fit on an A4 page",
    "Fahrbereich benötigt XYZ-Grenzen": "Travel range needs XYZ limits",
    "Fahrgrenzen müssen endlich sein": "Travel limits must be finite",
    "Ungültiger Fahrbereich, Sicherheitsabstand oder Z-Rückzug": "Invalid travel range, safety margin or Z retract",
    "Genau eine Achse pro Fahrt erforderlich": "Exactly one axis per move required",
    "Abwärtsfahrten erfolgen bedienergeführt mit den Tipptasten":
        "Downward moves are done by the operator with the jog keys",
    "Vor XY-Fahrt zuerst auf sichere Z-Höhe zurückziehen": "Retract to the safe Z height before moving in XY",
    "Ungültiger Kollisionsbereich": "Invalid collision area",
    "Fahrt liegt außerhalb der freigegebenen XYZ-Grenzen": "Move is outside the permitted XYZ limits",
    "Fahrt schneidet einen Kollisionsbereich": "Move crosses a collision area",
    "Unbekannter Fehler": "Unknown error",
    "Steuerung verbinden": "Connect the controller",
    "Fahren freigeben": "Unlock motion",
    "Programm wählen": "Choose a program",
    "{} noch nicht genullt": "{} not zeroed yet",
    "Programm fährt zuerst in X/Y, die Spitze steht aber tief. Erst Z hochfahren.":
        "The program moves in X/Y first, but the tip is low. Raise Z first.",
    "Diese Datei wurde nicht mit der jetzigen Nullung ausgerichtet.":
        "This file was not aligned with the current zero.",
    "Programm fährt nie unter Z0, es würde nur in der Luft fräsen.":
        "The program never goes below Z0, it would only mill air.",
    "Programm enthält keine Befehle": "The program contains no commands",
    "Werkzeugwechsel (M6) nur mit G90": "Tool change (M6) only with G90",
    "Werkzeugwechsel (M6), während der Fräser im Material steht":
        "Tool change (M6) while the tool is in the material",
    "Zeile {}: {}": "Line {}: {}",
    "Vorschub F fehlt": "Feed F is missing",
    "Es läuft schon ein Programm": "A program is already running",
    "Kein Werkzeugwechsel offen": "No tool change pending",
    "Werkzeugwechsel": "Tool change",
    "Programm verlässt den Fahrbereich in {}": "The program leaves the travel range in {}",
    "Werkzeugwechsel (M6) und Fahrt in einer Zeile": "Tool change (M6) and move in one line",
    "{}{} wird nicht unterstützt": "{}{} is not supported",
    "{} wird nicht unterstützt": "{} is not supported",
    "G-Code (*.nc *.gcode *.gc *.g *.ngc *.tap *.cnc *.txt);;Alle Dateien (*)":
        "G-code (*.nc *.gcode *.gc *.g *.ngc *.tap *.cnc *.txt);;All files (*)",
    "Eingang {}: {}": "Input {}: {}",
    "Verstanden": "Understood",
    "Programm": "Program",
    "Z antasten": "Probe Z",
    "Setzt Z0 mit der Tastplatte auf die Werkstückoberfläche.":
        "Sets Z0 to the workpiece surface with the touch plate.",
    "Nullpunkt prüfen": "Check zero",
    "Fährt knapp über den Nullpunkt, damit du siehst, ob er noch stimmt.":
        "Moves just above the zero so you can see whether it is still right.",
    "Steht die Spitze genau über dem Nullpunkt?": "Is the tip exactly over the zero?",
    "Tastet die Oberfläche in einem Raster ab. Beim Fräsen folgt Z ihr. Vorher X, Y und Z nullen. Gilt bis zum "
    "nächsten Nullen.":
        "Probes the surface in a grid. Z follows it while milling. Zero X, Y and Z before. Valid until the "
        "next zeroing.",
    "Raster abtasten": "Probe grid",
    "An jedem Punkt warten": "Wait at every point",
    "Für eine lose Tastplatte: Du legst sie an jedem Punkt unter den Fräser und drückst „Weiter“ oder den "
    "Starttaster. Ohne Haken muss die ganze Oberfläche leiten oder ein Taster am Fräser sitzen.":
        "For a loose touch plate: you put it under the tool at every point and press “Continue” or the start "
        "button. Without the tick the whole surface must be conductive, or a probe must be fitted to the tool.",
    "Weiter, Tastplatte liegt": "Continue, touch plate is in place",
    "Endschalter": "End switches",
    "Fräser auf X0/Y0 stellen, Schalter mit 1–2 mm Luft neben den Schlitten schrauben, dann einlernen.":
        "Put the tool at X0/Y0, screw the switches down with 1–2 mm of air next to the carriage, then teach.",
    "Prüfen": "Check",
    "Nach jedem Programm prüfen": "Check after every program",
    "Fährt nach dem Programm zu den Endschaltern und warnt bei Schrittverlust.":
        "Moves to the end switches after the program and warns about lost steps.",
    "Vorschau": "Preview",
    "START  (Enter halten)": "START  (hold Enter)",
    "PAUSE  (Leertaste)": "PAUSE  (space)",
    "ABBRECHEN  (2× Esc)": "CANCEL  (2× Esc)",
    "Übersteuern": "Override",
    "Startet das gewählte Programm und setzt es nach einer Pause fort. Kurz drücken, beim Loslassen geht es "
    "los. Nur solange diese Seite offen ist.":
        "Starts the selected program and resumes it after a pause. Press briefly, it starts on release. Only "
        "while this page is open.",
    "Aktiv am Endschalter-Eingang": "Active on the limit switch input",
    "X nur, wenn dort kein Endschalter angeschlossen ist.": "X only if no end switch is connected there.",
    "Programm laden": "Load program",
    "Der Nullpunkt stimmt nicht mehr. X, Y und Z neu nullen.": "The zero is no longer right. Zero X, Y and Z again.",
    "Oberfläche abtasten: {}": "Probing surface: {}",
    "Endschalter eingelernt: X {:+.2f} / Y {:+.2f} mm.": "End switches taught: X {:+.2f} / Y {:+.2f} mm.",
    "Endschalter vergessen.": "End switches forgotten.",
    "nicht verbunden": "not connected",
    "Eingänge: {}": "Inputs: {}",
    "Programm läuft: {}": "Program running: {}",
    "⚠ Gesperrt: Der Endschalter-Alarm der Steuerung ist an ($21=1).":
        "⚠ Locked: the limit alarm of the controller is on ($21=1).",
    "⚠ Gesperrt: Am X-Eingang sitzt der Endschalter. Taster an Z anschließen.":
        "⚠ Locked: the end switch is on the X input. Connect the button to Z.",
    "\n{:.0f} % · Zeile {} von {} · {} gelaufen, noch ca. {}":
        "\n{:.0f} % · line {} of {} · {} elapsed, about {} left",
    "Kein Programm gewählt": "No program selected",
    "Andere Datei …": "Other file …",
    "Passt": "Fits",
    "Passt nicht": "Does not fit",
    "Vorschub  (+ / −)": "Feed  (+ / −)",
    "Eilgang": "Rapid",
    "Spindel": "Spindle",
    "Ein Programm läuft. Erst abbrechen oder das Ende abwarten.":
        "A program is running. Cancel it or wait for the end.",
    "Mit dieser Steuerung nicht möglich": "Not possible with this controller",
    "Beim Werkzeugwechsel nur Z nullen. Das Programm geht mit demselben X/Y weiter.":
        "Only zero Z during a tool change. The program goes on with the same X/Y.",
    "Steht über X0/Y0. Spitze anschauen.": "Standing over X0/Y0. Look at the tip.",
    "Nullpunkt passt.": "The zero fits.",
    "Die Oberfläche wird gerade abgetastet": "The surface is being probed",
    "Erst das Programm zu Ende fräsen oder abbrechen": "Finish or cancel the program first",
    "Oberfläche abgetastet: {:+.2f} bis {:+.2f} mm. Das Programm folgt ihr jetzt.":
        "Surface probed: {:+.2f} to {:+.2f} mm. The program now follows it.",
    "Wird abgetastet …": "Probing …",
    "\nTastplatte unter den Fräser legen, dann „Weiter“.": "\nPut the touch plate under the tool, then “Continue”.",
    "✓ {} Punkte, {:+.2f} bis {:+.2f} mm": "✓ {} points, {:+.2f} to {:+.2f} mm",
    "Noch nicht abgetastet": "Not probed yet",
    "Erst X und Y nullen": "Zero X and Y first",
    "Endschalter einlernen": "Teach end switches",
    "Steht der Fräser über X0/Y0, und sind beide Schalter neben dem Schlitten festgeschraubt?\n\nDie Maschine "
    "fährt langsam bis zu {:g} mm {} und {}. Weg frei und Spindel aus?":
        "Is the tool over X0/Y0, and are both switches screwed down next to the carriage?\n\nThe machine moves "
        "slowly up to {:g} mm {} and {}. Path clear and spindle off?",
    " {} sitzt zu nah. Besser 1–2 mm wegschieben und neu einlernen.":
        " {} is too close. Better move it 1–2 mm away and teach again.",
    "Zur Probe erst Endschalter {} einmal von Hand drücken": "First press end switch {} once by hand as a test",
    "X0/Y0 zurückholen": "Restore X0/Y0",
    "Die Maschine fährt auf der jetzigen Höhe {} und {}, bis die Schalter klicken (je höchstens {:g} mm).\n\n"
    "Fräser oben, Weg frei, Spindel aus? Schalter und Platte seit dem Einlernen nicht bewegt?":
        "The machine moves at the current height {} and {} until the switches click (at most {:g} mm each).\n\n"
        "Tool up, path clear, spindle off? Switches and plate not moved since teaching?",
    "{}Endschalter geprüft, kein Schrittverlust ({}).": "{}End switches checked, no lost steps ({}).",
    "Endschalter werden angefahren …": "Moving to the end switches …",
    "Oben „Verstanden“ drücken": "Press “Understood” at the top",
    "Endschalter werden angefahren": "Moving to the end switches",
    "Oberfläche wird abgetastet": "The surface is being probed",
    "Das Höhenraster ist kleiner als das Programm. Neu abtasten oder Raster vergessen.":
        "The probed grid is smaller than the program. Probe again or forget the grid.",
    "Links antworten: Passt der Nullpunkt?": "Answer on the left: does the zero fit?",
    "Das Programm fährt in {} {:.1f} mm über den Endschalter hinaus.":
        "In {} the program goes {:.1f} mm beyond the end switch.",
    "Hinweis bestätigt. Noch einmal START drücken, um loszufahren.": "Confirmed. Press START once more to begin.",
    "{} Vor dem nächsten Start neu nullen.": "{} Zero again before the next start.",
    "WEITER  (Enter halten)": "CONTINUE  (hold Enter)",
    "Z0 = Werkstückoberfläche. Tastplatte und Klemme wegnehmen.":
        "Z0 = workpiece surface. Remove touch plate and clamp.",
    "Klemme am Fräser, Spannmittel aus dem Weg, Spindel aus?":
        "Clamp on the tool, workholding out of the way, spindle off?",
    "X0/Y0 zurückgeholt.": "X0/Y0 restored.",
    "Endschalter-Prüfung fehlgeschlagen: {} Danach „X0/Y0 zurückholen“.":
        "End switch check failed: {} Then “Restore X0/Y0”.",
    "Schrittverlust: {}. Letztes Teil prüfen, dann „X0/Y0 zurückholen“ und Z neu nullen.":
        "Lost steps: {}. Check the last part, then “Restore X0/Y0” and zero Z again.",
    "Geprüft {}: passt ({})": "Checked {}: fits ({})",
    "Fährt zu den Endschaltern und prüft …": "Moving to the end switches to check …",
    "Eingelernt: X {:+.2f} / Y {:+.2f} mm neben X0/Y0": "Taught: X {:+.2f} / Y {:+.2f} mm next to X0/Y0",
    "Noch nicht eingelernt": "Not taught yet",
    "Position wird gelesen …": "Reading position …",
    "Maschine ist nicht bereit ({})": "Machine is not ready ({})",
    "Eine Anfrage ist noch aktiv.": "A request is still active.",
    "Start nicht möglich: ": "Cannot start: ",
    "gedrückt": "pressed",
    "in Ruhe": "released",
    "Wird abgebrochen …": "Cancelling …",
    "WERKZEUGWECHSEL · {} einsetzen\nFräser frei fahren, wechseln, Z an derselben Stelle wie vorher nullen, "
    "Tastplatte weg.":
        "TOOL CHANGE · insert {}\nMove the tool clear, change it, zero Z at the same place as before, remove "
        "the touch plate.",
    "Übernommen. Zum Starten Enter noch einmal halten.": "Accepted. Hold Enter once more to start.",
    "Enter halten …": "Hold Enter …",
    "Raster vergessen": "Forget grid",
    "Vergessen": "Forget",
    "Wirkt nur, wenn die Steuerung die Drehzahl regelt.": "Only works if the controller controls the speed.",
    "{} Punkte ({} × {}) über dem Programm. Die Maschine fährt {:g} mm über Z0 von Punkt zu Punkt und tastet "
    "jeden an.\n\n":
        "{} points ({} × {}) over the program. The machine moves {:g} mm above Z0 from point to point and "
        "probes each one.\n\n",
    "X/Y wurde neu genullt.": "X/Y was zeroed again.",
    "nach rechts": "to the right",
    "nach links": "to the left",
    "nach hinten": "to the back",
    "nach vorn": "to the front",
    " Jetzt Z nullen.": " Now zero Z.",
    "Endschalter wurden nicht geprüft.": "The end switches were not checked.",
    "Bitte zuerst am PC bestätigen: ": "Please confirm at the computer first: ",
    "Fertig in {}. Bereit für das nächste Teil.": "Finished in {}. Ready for the next part.",
    "PAUSE · Enter halten = weiter, Esc = abbrechen": "PAUSED · hold Enter = continue, Esc = cancel",
    "LÄUFT": "RUNNING",
    "Du legst die Tastplatte an jedem Punkt unter den Fräser. ":
        "You put the touch plate under the tool at every point. ",
    "Die Oberfläche leitet und ist angeklemmt, oder ein Taster sitzt am Fräser. ":
        "The surface is conductive and clipped on, or a probe is fitted to the tool. ",
    "Nullpunkt wurde außerhalb der App geändert.": "The zero was changed outside the app.",
    "Noch nicht startbereit:\n• ": "Not ready to start:\n• ",
    " · {} Werkzeuge": " · {} tools",
    "\nBeginnt mit {}": "\nStarts with {}",
    "Fertig in {}. ": "Finished in {}. ",
    "nächstes Werkzeug": "next tool",
    " WEITER: fährt hoch, über die letzte Stelle und fräst weiter.":
        " CONTINUE: goes up, over the last place and mills on.",
    "\nSTART drücken zum Bestätigen, noch einmal zum Losfahren.": "\nPress START to confirm, once more to begin.",
    "BEREIT · {}\nDauer ca. {}{}{}": "READY · {}\nTakes about {}{}{}",
    "\nBereit. ": "\nReady. ",
    "Bitte prüfen:\n• ": "Please check:\n• ",
    " · Spindel einschalten, dann starten.": " · Switch the spindle on, then start.",
    "Spindel einschalten, dann": "Switch the spindle on, then",
    "Auch Grbl_ESP32, µCNC, GRBL-Mega und andere Steuerungen mit GRBL 1.1.":
        "Also Grbl_ESP32, µCNC, GRBL-Mega and other controllers with GRBL 1.1.",
    "3D-Drucker-Steuerungen mit Marlin 1.1.9 oder 2.x.": "3D printer controllers with Marlin 1.1.9 or 2.x.",
    "USB-Anschluss oder Netzwerkadresse, z. B. 192.168.0.20:23": "USB port or network address, e.g. 192.168.0.20:23",
    "Suchen": "Search",
    "GRBL 115200, Marlin meist 115200 oder 250000. Im Netzwerk ohne Bedeutung.":
        "GRBL 115200, Marlin usually 115200 or 250000. Not used over the network.",
    "Die App darf die Maschine bewegen": "The app may move the machine",
    "Anschluss": "Port",
    "Baudrate": "Baud rate",
    "Einrichtung": "Setup",
    "Womit steuerst du deine Maschine?": "What controls your machine?",
    "Was möchtest du benutzen?": "What do you want to use?",
    "Alles lässt sich später unter „Einstellungen“ ändern.": "Everything can be changed later under “Settings”.",
    "QR-Etikett drucken": "Print QR label",
    "optional, z. B. Frontplatte": "optional, e.g. front panel",
    "Breite in mm": "Width in mm",
    "Höhe in mm": "Height in mm",
    "Markergröße in mm": "Marker size in mm",
    "Etikett speichern": "Save label",
    "Etikett-{}.pdf": "Label-{}.pdf",
    "Etikett gespeichert und Platte „{}“ angelegt. Mit 100 % drucken.":
        "Label saved and plate “{}” created. Print at 100 %.",
    "Legt die Platte an und erzeugt ein Etikett zum Aufkleben, an dem die App sie erkennt.":
        "Creates the plate and a label to stick on, by which the app recognises it.",
    "PDF speichern": "Save PDF",
    "Nummer eintragen": "Enter a number",
    "Antasttempo langsam": "Slow probing speed",
    "Kameratempo": "Camera speed",
    "Höhe beim Prüfen": "Height for checking",
    "Enter halten": "Hold Enter",
    "Eilgang X/Y": "Rapid X/Y",
    "Eilgang Z": "Rapid Z",
    "Unbekannte Einstellung: {}": "Unknown setting: {}",
    "Unbekannte Steuerung": "Unknown controller",
    "Ungültige Baudrate": "Invalid baud rate",
    "Langsames Antasten darf nicht schneller sein als das erste":
        "Slow probing must not be faster than the first touch",
    "Seite der Endschalter muss -1 oder 1 sein": "Side of the end switches must be -1 or 1",
    "Tastplattendicke: 0 bis 50 mm erlaubt": "Touch plate thickness: 0 to 50 mm allowed",
    "Unbekannte Kameraeinstellung: {}": "Unknown camera setting: {}",
    "Kameraname muss Text oder null sein": "Camera name must be text or null",
    "device_position benötigt eine Ganzzahl ≥ 0": "device_position needs a whole number ≥ 0",
    "Ungültiger Kameraindex, Auflösung oder Serienlänge": "Invalid camera index, resolution or number of pictures",
    "Unbekanntes Kamerabackend": "Unknown camera backend",
    "hidden benötigt eine Liste von Kameranamen": "hidden needs a list of camera names",
    "display_rotation muss 0, 90, 180 oder 270 sein": "display_rotation must be 0, 90, 180 or 270",
    "Nummer und Name eintragen": "Enter number and name",
    "Gültige Abmessungen sowie drei unterschiedliche ArUco-IDs erforderlich":
        "Valid dimensions and three different ArUco IDs required",
    "Referenzen A, B, C (optional D) müssen ein gültiges Dreieck bilden":
        "References A, B, C (optionally D) must form a valid triangle",
    "Kreuz D liegt zu nah an A, B oder C": "Cross D is too close to A, B or C",
    "Nennhöhe muss endlich sein": "Nominal height must be finite",
    "{} muss true oder false sein": "{} must be true or false",
    "{}: {:g} bis {:g} erlaubt": "{}: {:g} to {:g} allowed",
    "Kameraeinstellung {} benötigt eine Ganzzahl": "Camera setting {} needs a whole number",
    "Ungültige Kameraeinstellung {}": "Invalid camera setting {}",
    "Toleranzen müssen positiv und endlich sein": "Tolerances must be positive and finite",
    "Das Programm fräst nichts": "The program does not mill anything",
    "Höhenraster unvollständig": "Height grid incomplete",
    "Punkt {} von {}": "Point {} of {}",
    "Punkt {} liegt {:+.2f} mm neben Z0, erlaubt sind {:g} mm. Tastplatte und Klemme prüfen.":
        "Point {} is {:+.2f} mm off Z0, {:g} mm allowed. Check touch plate and clamp.",
    "Demo-Platte": "Demo plate",
    "Verbindung ausstehend": "Connection pending",
    "Getrennt": "Disconnected",
    "Liegt die Platte in Normallage, Kamera auf Arbeitshöhe?":
        "Is the plate in its normal position and the camera at working height?",
    "Programm geprüft: X {:.1f} … {:.1f}, Y {:.1f} … {:.1f}, Z {:.2f} … {:.2f} mm.":
        "Program checked: X {:.1f} … {:.1f}, Y {:.1f} … {:.1f}, Z {:.2f} … {:.2f} mm.",
    "vor {:.1f} h": "{:.1f} h ago",
    "Kamera für Livebild und Messung": "Camera for live image and measuring",
    "Kameras suchen": "Search cameras",
    "STOPP": "STOP",
    "Platten": "Plates",
    "Einstellungen": "Settings",
    "Maschine": "Machine",
    "Verbinden": "Connect",
    "Fräsen": "Mill",
    "Platte": "Plate",
    "Welche Platte liegt auf der Maschine? Mit QR-Etikett wird sie beim Nullen erkannt.":
        "Which plate is on the machine? With a QR label it is recognised while zeroing.",
    "Kamera ungefähr über Kreuz A fahren. Den Rest misst die App selbst.":
        "Move the camera roughly over cross A. The app measures the rest itself.",
    "Platte am QR-Code erkennen": "Recognise plate by QR code",
    "Tastplatte auf das Werkstück legen, Klemme an den Fräser, Fräser darüber fahren. Nach jedem "
    "Werkzeugwechsel wiederholen.":
        "Put the touch plate on the workpiece, the clamp on the tool, the tool above it. Repeat after every "
        "tool change.",
    "Programm ausrichten": "Align program",
    "Schreibt das Programm passend zur Lage der Platte und setzt den Nullpunkt. Die Originaldatei bleibt "
    "unverändert.":
        "Writes the program to match the position of the plate and sets the zero. The original file stays "
        "unchanged.",
    "Z0 aus „Höhe messen“": "Z0 from “Measure height”",
    "Statt der Tastplatte die Werte der Seite „Höhe messen“ verwenden":
        "Use the values of the page “Measure height” instead of the touch plate",
    "Zum Nullpunkt": "Go to zero",
    "Fährt die Spindel in X/Y über den Nullpunkt, Z bleibt.": "Moves the spindle over the zero in X/Y, Z stays.",
    "Livebild": "Live image",
    "Programm einblenden": "Show program",
    "Zeichnet das Fräsprogramm dorthin, wo es fräsen wird. Nach „Platte nullen“ oder wenn X und Y genullt sind.":
        "Draws the program where it will mill. After “Zero plate”, or when X and Y are zeroed.",
    "Kalibrieren": "Calibrate",
    "Einmalig. Wiederholen, wenn Kamera, Halter, Fokus oder Auflösung geändert wurden.":
        "Once. Repeat after changing camera, mount, focus or resolution.",
    "Misst, wo die Kamera neben der Spindel sitzt. Dauert etwa zwei Minuten. Du brauchst nur ein Kreuz auf dem "
    "Tisch.":
        "Measures where the camera sits next to the spindle. Takes about two minutes. You only need one cross "
        "on the table.",
    "Linse (optional)": "Lens (optional)",
    "Gleicht die Verzerrung der Linse mit einem gedruckten Schachbrett aus. Danach „Kamera zur Spindel“ "
    "wiederholen.":
        "Corrects lens distortion with a printed chessboard. Then repeat “Camera to spindle”.",
    "Messwerte anzeigen": "Show measured values",
    "Diagnose": "Diagnostics",
    "Bereit. Rechts „Verbinden“ drücken.": "Ready. Press “Connect” on the right.",
    "Kamera wählen": "Choose camera",
    "Welche Kamera sitzt an der Maschine?": "Which camera is on the machine?",
    "Kamera „{}“ gewählt und gespeichert.": "Camera “{}” selected and saved.",
    "Verbunden mit {} {} an {}.": "Connected to {} {} at {}.",
    "Getrennt. Nach dem nächsten Verbinden neu nullen.": "Disconnected. Zero again after the next connection.",
    "Fahren gesperrt. Lesen bleibt möglich.": "Motion locked. Reading stays possible.",
    "STOPP: angehalten und gesperrt. Zum Weiterarbeiten neu verbinden und neu nullen.":
        "STOP: stopped and locked. Reconnect and zero again to go on.",
    "Hauptaufnahme": "Main fixture",
    "Platte {} genullt · Winkel {:+.3f}° · Restfehler {:.3f} mm{}. Weiter: Programm ausrichten.":
        "Plate {} zeroed · angle {:+.3f}° · residual {:.3f} mm{}. Next: align program.",
    "Referenzen einlernen": "Teach references",
    " Achtung: Es reicht links oder unten über den Nullpunkt hinaus.":
        " Caution: it extends beyond the zero to the left or bottom.",
    " Achtung: Es geht nie unter Z0.": " Caution: it never goes below Z0.",
    "gerade eben": "just now",
    "vor {} min": "{} min ago",
    "Erst Platte nullen und ein Programm ausrichten.": "First zero a plate and align a program.",
    "Platte neu nullen.": "Zero the plate again.",
    "Die gemerkte Nullung gilt für Platte {}.": "The remembered zeroing belongs to plate {}.",
    "Die Platte wurde geändert. Platte neu nullen.": "The plate was changed. Zero the plate again.",
    "Weiter auf der Seite „Sender“.": "Continue on the page “Sender”.",
    "Jetzt diese Datei in deinem Sender laden.": "Now load this file in your sender.",
    "Z bleibt unverändert.": "Z stays unchanged.",
    "Tastplattendicke": "Touch plate thickness",
    "Dicke der Tastplatte in mm:": "Thickness of the touch plate in mm:",
    "Antastung verworfen.": "Probing discarded.",
    "Vorschub": "Feed",
    "Vorschub in mm/min": "Feed in mm/min",
    "Werte bearbeiten und speichern": "Edit values and save",
    "Werkstückträger": "Workpiece carrier",
    "Kreuz D entfernt.": "Cross D removed.",
    "CNC-Programm (G-Code) zuordnen": "Assign CNC program (G-code)",
    "Platte „{}“ löschen?": "Delete plate “{}”?",
    "Ordner für PNG-Marker auswählen": "Choose folder for PNG markers",
    "Kamerabild speichern": "Save camera picture",
    "Referenzblatt speichern": "Save reference sheet",
    "MPCNC-Referenzblatt.pdf": "MPCNC-reference-sheet.pdf",
    "Referenzblatt gespeichert · Einrichtmarker {}. Mit 100 % drucken.":
        "Reference sheet saved · setup marker {}. Print at 100 %.",
    "Plattenkreuze speichern": "Save plate crosses",
    "Plattenkreuze-A-B-C-D.pdf": "Plate-crosses-A-B-C-D.pdf",
    "Plattenkreuze gespeichert: {}. Mit 100 % drucken.": "Plate crosses saved: {}. Print at 100 %.",
    "Schachbrett-A4.pdf": "Chessboard-A4.pdf",
    "Schachbrett gespeichert. Mit 100 % drucken.": "Chessboard saved. Print at 100 %.",
    "Kalibrierung gespeichert.": "Calibration saved.",
    "Nächste Antwort fehlschlagen lassen": "Let the next answer fail",
    "Verbunden, noch gesperrt": "Connected, still locked",
    "DEMO · Kamera und Maschine simuliert": "DEMO · camera and machine simulated",
    "Aufnahme": "Fixture",
    "Ausrichten": "Align",
    "Weiteres Programm …": "Another program …",
    "Starten": "Start",
    "Schachbrett drucken (PDF)": "Print chessboard (PDF)",
    "Experte …": "Expert …",
    "✓ erledigt · Kontrolle {:.3f} mm": "✓ done · check {:.3f} mm",
    "noch offen": "still open",
    "nicht gemacht": "not done",
    "Ordner öffnen": "Open folder",
    "Protokoll laden": "Load log",
    "Bitte warten, die Maschine ist noch beschäftigt.": "Please wait, the machine is still busy.",
    "Aktion abgebrochen": "Action cancelled",
    "Bitte Kamera wählen …": "Please choose a camera …",
    "{} Kamera(s) gefunden.": "{} camera(s) found.",
    "Kamera „{}“ erkannt und gestartet.": "Camera “{}” found and started.",
    "Keine Kamera gefunden. Kamera anschließen und „Kameras suchen“ drücken.":
        "No camera found. Connect a camera and press “Search cameras”.",
    "Alle gefundenen Kameras sind unter Einstellungen ausgeblendet.": "All cameras found are hidden in the settings.",
    "Kamera gewechselt": "Camera changed",
    "Die Kalibrierung gehört zur anderen Kamera. Bitte neu kalibrieren.":
        "The calibration belongs to the other camera. Please calibrate again.",
    "Erst „Verbinden“ drücken": "Press “Connect” first",
    "Erst „Fahren freigeben“ drücken": "Press “Unlock motion” first",
    " Steuerung wurde neu gestartet, bitte neu nullen.": " The controller was restarted, please zero again.",
    "Fährt … loslassen zum Anhalten": "Moving … release to stop",
    "Angehalten": "Stopped",
    "Bitte neu verbinden": "Please reconnect",
    "Unter „Einstellungen“ ist das Bewegen der Maschine ausgeschaltet":
        "Moving the machine is switched off under “Settings”",
    "STOPP: Programm wird abgebrochen. Im Zweifel Not-Aus.":
        "STOP: cancelling the program. If in doubt, use the emergency stop.",
    "Platte wählen oder unter „Platten“ anlegen": "Choose a plate or create one under “Plates”",
    "Neue Platte unter „Platten“ anlegen": "Create a new plate under “Plates”",
    "Platte noch nicht genullt": "Plate not zeroed yet",
    " (gesperrt)": " (locked)",
    "{}\nΔX {:+.3f} mm · ΔY {:+.3f} mm\nΔZ {} · Winkel {:+.3f}°\nRestfehler {:.3f} mm · Abstandsfehler {:.3f} "
    "mm":
        "{}\nΔX {:+.3f} mm · ΔY {:+.3f} mm\nΔZ {} · angle {:+.3f}°\nResidual {:.3f} mm · distance error {:.3f} "
        "mm",
    "Erst „Platte nullen“": "“Zero plate” first",
    "Die Nullung ist zu alt. Platte neu nullen.": "The zeroing is too old. Zero the plate again.",
    "Zuerst unter „Kalibrieren“ die „Kamera zur Spindel“ einmessen":
        "First measure “Camera to spindle” under “Calibrate”",
    "Platte fotografieren: Bild {} von {}": "Photographing plate: picture {} of {}",
    "Unter „Platten“ ein Programm wählen": "Choose a program under “Plates”",
    "Erste XY-Programmposition {:.3f} / {:.3f} mm. Programm geprüft und geladen.":
        "First XY position of the program {:.3f} / {:.3f} mm. Program checked and loaded.",
    "Zuerst das Programm laden": "Load the program first",
    "Werkstückkoordinaten aktiv. Jetzt Korrektur anwenden.": "Work coordinates active. Now apply the correction.",
    "Zuerst Werkstückkoordinaten vorbereiten": "Prepare work coordinates first",
    "Erst auf der Seite „Höhe messen“ messen": "First measure on the page “Measure height”",
    "Höhenmessung außerhalb der Grenzen": "Height measurement outside the limits",
    "Nullung von {} gilt noch · {:+.2f}° · zuletzt {}": "Zeroing from {} still valid · {:+.2f}° · last {}",
    "Gemerkte Nullung vergessen.": "Remembered zeroing forgotten.",
    "Weiteres Programm (Originaldatei aus dem CAM)": "Another program (original file from the CAM)",
    "Das ist schon eine ausgerichtete Datei. Bitte die ungedrehte CAM-Datei wählen.":
        "This file is already aligned. Please choose the unrotated CAM file.",
    "Ausgerichtet: {}": "Aligned: {}",
    "\n{} Werkzeug gewechselt? Dann Z neu nullen.": "\n{} Tool changed? Then zero Z again.",
    "Spindel steht über dem Werkstücknullpunkt.": "Spindle is over the workpiece zero.",
    "✓ Spindel steht über X0/Y0": "✓ Spindle is over X0/Y0",
    "Jetzt „Platte nullen“ öffnen?": "Open “Zero plate” now?",
    "{} ist schon eine ausgerichtete Datei. Unter „Platten“ die ungedrehte CAM-Datei wählen.":
        "{} is already aligned. Choose the unrotated CAM file under “Plates”.",
    "Z0 aus „Höhe messen“.": "Z0 from “Measure height”.",
    "Z0 kommt von der Tastplatte.": "Z0 comes from the touch plate.",
    "✓ Angetastet. Z0 wird beim Ausrichten gesetzt.": "✓ Probed. Z0 is set when aligning.",
    "Noch nicht angetastet. Z bleibt sonst unverändert.": "Not probed yet. Otherwise Z stays unchanged.",
    "Tastplattendicke {:.3f} mm gespeichert.": "Touch plate thickness {:.3f} mm saved.",
    "Tastplatte testen": "Test touch plate",
    "Nach „Ja“ innerhalb von 15 Sekunden die Klemme kurz an die Tastplatte halten. Die Maschine bewegt sich "
    "nicht.":
        "After “Yes”, hold the clamp briefly against the touch plate within 15 seconds. The machine does not "
        "move.",
    "Kein Signal von der Tastplatte. Kabel an Probe-Eingang und GND prüfen.":
        "No signal from the touch plate. Check the cable to the probe input and GND.",
    "Tastplatte funktioniert.": "The touch plate works.",
    "Angetastet. Tastplatte und Klemme wegnehmen.": "Probed. Remove touch plate and clamp.",
    "Unter „Platten“ zuerst einen Fahrbereich eintragen": "First enter a travel range under “Plates”",
    "Einzelachs-Fahrt": "Single axis move",
    "Maschinen-{} in mm": "Machine {} in mm",
    "Im Demo-Modus nicht möglich": "Not possible in demo mode",
    "Kreuz {} einlernen": "Teach cross {}",
    "Steht die Fräserspitze genau auf der Mitte von Kreuz {}?": "Is the tool tip exactly on the centre of cross {}?",
    "Kreuze A, B und C gespeichert. Jetzt noch den Nullpunkt.": "Crosses A, B and C saved. Now the zero.",
    "Erst A, B und C einlernen oder die Platte nullen": "First teach A, B and C or zero the plate",
    "Kreuz D einlernen": "Teach cross D",
    "Steht die Fräserspitze genau auf der Mitte von Kreuz D (oben rechts)?":
        "Is the tool tip exactly on the centre of cross D (top right)?",
    "Kreuz D gespeichert. Gilt ab dem nächsten Nullen.": "Cross D saved. Valid from the next zeroing.",
    "Diese Platte hat kein Kreuz D": "This plate has no cross D",
    "Kreuz D dieser Platte entfernen?": "Remove cross D of this plate?",
    "Zuerst die Platte einlernen": "Teach the plate first",
    "Zuerst die Platte nullen, dann die Fräserspitze auf den Nullpunkt fahren":
        "First zero the plate, then move the tool tip to the zero",
    "Nullpunkt einlernen": "Teach zero",
    "Steht die Fräserspitze genau auf dem Nullpunkt deines CAM-Programms?":
        "Is the tool tip exactly on the zero of your CAM program?",
    "Nullpunkt gespeichert. Platte neu nullen, damit er gilt.":
        "Zero saved. Zero the plate again for it to take effect.",
    " Die Nullung gilt weiter.": " The zeroing stays valid.",
    "Programm zugeordnet. {}": "Program assigned. {}",
    "Marker gespeichert.": "Markers saved.",
    "Kein aktuelles Kamerabild vorhanden": "No current camera picture available",
    "Dafür muss erst die Linse kalibriert sein": "The lens must be calibrated first",
    "Kamerabild gespeichert": "Camera picture saved",
    "Die Kalibrierung gehört zur Kamera „{}“. Diese Kamera wählen oder neu kalibrieren.":
        "The calibration belongs to camera “{}”. Choose that camera or calibrate again.",
    "Kreuz A dieser Platte zuerst mit der Fräserspitze einlernen":
        "First teach cross A of this plate with the tool tip",
    "Kamera mit Kreuz A einlernen": "Teach camera with cross A",
    "Steht Kreuz A ungefähr in der Bildmitte, und wurde die Steuerung seit dem Einlernen von A nicht neu "
    "gestartet? Die Maschine fährt etwa 30 kurze Wege um das Kreuz. Weg frei und Spindel aus?":
        "Is cross A roughly in the image centre, and has the controller not been restarted since A was taught? "
        "The machine makes about 30 short moves around the cross. Path clear and spindle off?",
    "Kamera eingelernt · Linse {:.2f} px · Kontrolle {:.3f} mm · Wiederholung {:.3f} mm":
        "Camera taught · lens {:.2f} px · check {:.3f} mm · repeat {:.3f} mm",
    "Markerpixel": "Marker pixels",
    "Maschinen-Z {:.4f} mm · Marker {}\n\n{}\n\nIn Zwischenablage kopiert. Ziel-X/Y unabhängig ergänzen.":
        "Machine Z {:.4f} mm · markers {}\n\n{}\n\nCopied to the clipboard. Add the target X/Y independently.",
    "Fehlerinjektion nur im Simulator": "Failures only in the simulator",
    "\n\nTreiberfehler: {}": "\n\nDriver error: {}",
    "Verbunden": "Connected",
    "Verbunden, gesperrt": "Connected, locked",
    "Angehalten, neu verbinden": "Stopped, reconnect",
    "Werkstückkoordinaten": "Work coordinates",
    "Trennen": "Disconnect",
    "Fahren sperren": "Lock motion",
    "● Programm läuft": "● Program running",
    "Maschine wird angehalten. Danach noch einmal schließen.": "Stopping the machine. Then close once more.",
    "Position neu lesen": "Read position again",
    "Z auf sichere Höhe": "Z to safe height",
    "Maschinen-X anfahren …": "Go to machine X …",
    "Maschinen-Y anfahren …": "Go to machine Y …",
    "Mit QR-Etikett einmessen": "Measure with QR label",
    "Nullung verwerfen": "Discard zeroing",
    "Bildkoordinate u={:.2f} px, v={:.2f} px": "Image coordinate u={:.2f} px, v={:.2f} px",
    "✓ erledigt · {:.2f} px": "✓ done · {:.2f} px",
    "{} · nicht angeschlossen": "{} · not connected",
    "Marlin an {}": "Marlin at {}",
    "GRBL an {}": "GRBL at {}",
    "{} mm gefahren": "{} mm moved",
    "Bitte warten, die Maschine ist noch beschäftigt": "Please wait, the machine is still busy",
    "XYZ gelesen": "XYZ read",
    "Spindel aus, Not-Aus erreichbar, Arbeitsraum frei?":
        "Spindle off, emergency stop within reach, work area clear?",
    "Fahren freigegeben.": "Motion unlocked.",
    "Programm: {}": "Program: {}",
    "Noch kein Programm. Unter „Platten“ eine Datei wählen.": "No program yet. Choose a file under “Plates”.",
    "\n{}: Streckung {:+.3f} % / {:+.3f} % · Schiefe {:+.3f}°": "\n{}: stretch {:+.3f} % / {:+.3f} % · skew {:+.3f}°",
    "Kamerasimulation startet noch": "The camera simulation is still starting",
    "Die Platte liegt außerhalb des freigegebenen Fahrbereichs": "The plate is outside the permitted travel range",
    "Foto der Platte gespeichert.": "Photo of the plate saved.",
    "{} ist noch nicht eingelernt (Seite „Platten“).": "{} is not taught yet (page “Plates”).",
    "Zuerst Linse und „Kamera zur Spindel“ kalibrieren": "First calibrate lens and “Camera to spindle”",
    "Messhöhe": "Measuring height",
    "Tatsächlicher Kameraabstand zur Markerebene [mm]": "Actual distance of the camera to the marker plane [mm]",
    "Diese Platte mit der jetzigen Kamera neu einlernen": "Teach this plate again with the current camera",
    "{} erkannt. Marker {} ins Bild fahren und noch einmal einmessen.":
        "{} recognised. Move marker {} into the picture and measure again.",
    "Referenzen A/B/C eingelernt · Markerqualität {:.2f}": "References A/B/C taught · marker quality {:.2f}",
    "Vermessung geprüft · Markerqualität {:.2f}": "Measurement checked · marker quality {:.2f}",
    "CNC-Programm laden": "Load CNC program",
    "CNC-Datei prüfen und laden?\n{}": "Check and load CNC file?\n{}",
    "Auf Werkstückkoordinaten umschalten? Platte und Maschine bis zum Anwenden nicht mehr bewegen.":
        "Switch to work coordinates? Do not move plate and machine until applying.",
    "Korrektur anwenden": "Apply correction",
    "Ausgerichtetes Programm schreiben und Nullpunkt setzen?": "Write the aligned program and set the zero?",
    "Weiteres Programm, gleiche Nullung": "Another program, same zeroing",
    "✓ Ausgerichtet, Nullpunkt unverändert\n{}": "✓ Aligned, zero unchanged\n{}",
    "Zum Nullpunkt fahren": "Go to zero",
    "Die Spindel fährt in X/Y auf der jetzigen Höhe zum Nullpunkt. Weg frei?":
        "The spindle moves in X/Y to the zero at the current height. Path clear?",
    "Gemerkte Nullung verwenden?": "Use remembered zeroing?",
    "{} mit der Nullung von {} ausrichten? Bei „Nein“ wird die Platte neu genullt.":
        "Align {} with the zeroing from {}? With “No” the plate is zeroed again.",
    "{} ausrichten und Nullpunkt setzen?{}\n{}\n\nDanach fährt die Spindel auf der jetzigen Höhe zum "
    "Nullpunkt. Weg frei und Spindel aus?":
        "Align {} and set the zero?{}\n{}\n\nThen the spindle moves to the zero at the current height. Path "
        "clear and spindle off?",
    "Die Tastplatte meldet Kontakt, ohne berührt zu sein. Klemme lösen, Kabel prüfen oder den Eingang in der "
    "Firmware umkehren (GRBL: $6).":
        "The touch plate reports contact without being touched. Remove the clamp, check the cable or invert "
        "the input in the firmware (GRBL: $6).",
    "Der Kontakt bleibt bestehen. Klemme lösen.": "The contact stays closed. Remove the clamp.",
    "Tastplatte ({:g} mm) liegt auf dem Werkstück, Klemme am Fräser, Fräser höchstens {:g} mm darüber? Spindel "
    "aus?\n\nZ fährt langsam nach unten.":
        "Touch plate ({:g} mm) on the workpiece, clamp on the tool, tool at most {:g} mm above it? Spindle "
        "off?\n\nZ moves down slowly.",
    "Kamerabild: {}° gedreht": "Camera picture: rotated {}°",
    "Einzelfahrt freigeben": "Release single move",
    "{} auf {:.3f} mm mit {:g} mm/min? Weg frei, Spindel aus?":
        "{} to {:.3f} mm at {:g} mm/min? Path clear, spindle off?",
    "Achse {} rückgelesen": "Axis {} read back",
    "Diese QR-Code-Nummer hat schon eine andere Platte": "Another plate already has this QR code number",
    "Kreuz {} gemerkt: X {:.3f} / Y {:.3f}. Noch: {}": "Cross {} stored: X {:.3f} / Y {:.3f}. Still: {}",
    "Kreuze liegen auf einer Linie": "The crosses are on one line",
    "Kreuz D ersetzen": "Replace cross D",
    "Vorhandenes Kreuz D ersetzen?": "Replace the existing cross D?",
    "Neu kalibrieren": "Calibrate again",
    "Danach muss auch „Kamera zur Spindel“ neu gemacht werden. Fortfahren?":
        "Then “Camera to spindle” must be repeated too. Continue?",
    "Kein gültiger Marker im Bild": "No valid marker in the picture",
    "nur lesen": "read only",
    "Dicke der Tastplatte …": "Thickness of the touch plate …",
    "Antastung verwerfen": "Discard probing",
    "Weiteres Programm, gleiche Nullung …": "Another program, same zeroing …",
    "Gemerkte Nullung vergessen": "Forget remembered zeroing",
    "Einzelschritt: Programm laden und prüfen": "Single step: load and check program",
    "Einzelschritt: Werkstückkoordinaten": "Single step: work coordinates",
    "Einzelschritt: Korrektur anwenden": "Single step: apply correction",
    "Kamera mit gelerntem Kreuz A einer Platte": "Camera with taught cross A of a plate",
    "Einrichtmarker drucken (PDF)": "Print setup marker (PDF)",
    "Linse aus Bilddateien berechnen": "Calculate lens from image files",
    "Markerpixel messen": "Measure marker pixels",
    "Entzerrtes Bild speichern": "Save undistorted picture",
    "Kamerawerte anzeigen": "Show camera values",
    "Rohbild speichern": "Save raw picture",
    "Keine Kamera gewählt. Oben rechts auswählen.": "No camera selected. Choose one at the top right.",
    "Anschluss unter „Einstellungen“ wählen.": "Choose the port under “Settings”.",
    "{} lässt sich nicht öffnen. Ist noch ein anderes Programm mit der Steuerung verbunden?\n\n{}":
        "{} cannot be opened. Is another program connected to the controller?\n\n{}",
    " {} Stellen lagen außerhalb des Fahrbereichs.": " {} places were outside the travel range.",
    "Falsche Kamerahöhe. Z auf {:.3f} mm fahren (jetzt {:.3f} mm).":
        "Wrong camera height. Move Z to {:.3f} mm (now {:.3f} mm).",
    "Die Platte hat sich bewegt. Bitte von vorn beginnen.": "The plate has moved. Please start over.",
    "Werkstücknullpunkt": "Workpiece zero",
    "Wo liegt der Werkstücknullpunkt?": "Where is the workpiece zero?",
    "\n\nNur wenn seitdem Platte und Nullpunkt unverändert sind. Die Maschine fährt nicht.":
        "\n\nOnly if plate and zero have not changed since. The machine does not move.",
    ", gespiegelt": ", mirrored",
    "Marker-{}-{:03d}.png": "Marker-{}-{:03d}.png",
    "Warte auf Kamerabild …": "Waiting for camera picture …",
    "Fehler auslösen": "Cause an error",
    "Keine Steuerung am USB gefunden. ": "No controller found on USB. ",
    "Mehrere Anschlüsse gefunden: {}. ": "Several ports found: {}. ",
    "Untere linke Ecke des Etiketts (X {:.3f} / Y {:.3f})": "Bottom left corner of the label (X {:.3f} / Y {:.3f})",
    "Später mit der Spindel einlernen (eigene Schaltfläche)": "Later with the spindle (separate button)",
    "Maschinen-X/Y selbst eintragen": "Enter machine X/Y myself",
    "{} mit der Nullung von {} ausrichten?": "Align {} with the zeroing from {}?",
    "✓ Ausgerichtet, Nullpunkt gesetzt": "✓ Aligned, zero set",
    "{} × {} px · Schärfe {:.0f}": "{} × {} px · sharpness {:.0f}",
    "Mit Kreuz D": "With cross D",
    "Maschine ausgeglichen": "Machine corrected",
    "Maschinen-X [mm]": "Machine X [mm]",
    "Maschinen-Y [mm]": "Machine Y [mm]",
    ", Spindel steht über X0/Y0": ", spindle is over X0/Y0",
    "kein dunkles Objekt im Suchbereich": "no dark object in the search area",
    "ArUco-ID muss zwischen 0 und 999 liegen": "ArUco ID must be between 0 and 999",
    "Marker fehlt in zu vielen Einzelbildern oder ist beschädigt":
        "The marker is missing in too many pictures or damaged",
    "Markerposition schwankt zu stark": "The marker position fluctuates too much",
    "Streuung der Markerposition zu hoch": "Spread of the marker position too high",
    "Suchbereich liegt außerhalb des Bildes": "The search area is outside the picture",
    "kein Kreuz im Suchbereich": "no cross in the search area",
    "dunkle Flecken gefunden, aber keiner hat die Form eines Kreuzes":
        "dark spots found, but none has the shape of a cross",
    "Ungültige Bilddrehung {}": "Invalid image rotation {}",
    "Z [mm] · {:.3f} bis {:.3f}": "Z [mm] · {:.3f} to {:.3f}",
    "Klicken = ein Schritt, halten = fahren. Auch mit den Pfeiltasten, Z mit Bild auf/ab.":
        "Click = one step, hold = travel. Also with the arrow keys, Z with Page Up/Down.",
    "Höhenkarte · noch keine Messwerte": "Height map · no values yet",
    "Schritt {:g} mm": "Step {:g} mm",
    "Kein bekanntes QR-Etikett erkannt": "No known QR label recognised",
    "Kamera steht nicht auf der kalibrierten Höhe Z {:.3f} mm (aktuell {:.3f} mm)":
        "The camera is not at the calibrated height Z {:.3f} mm (now {:.3f} mm)",
    "Die Einmessung ist zu alt. Platte neu nullen.": "The measurement is too old. Zero the plate again.",
    "Höhenmessung außerhalb der Toleranz": "Height measurement outside the tolerance",
    "Mehrere Platten im Bild. Platte von Hand wählen.": "Several plates in the picture. Choose the plate by hand.",
    "Diese Einmessung wurde schon verwendet. Platte neu nullen.":
        "This measurement was already used. Zero the plate again.",
    "Kreuzmessung": "Cross measurement",
    "offen": "open",
    "optional": "optional",
    "automatisch": "automatic",
    "neu": "new",
    "eingelernt": "taught",
    "nichts": "nothing",
    " und ": " and ",
    "frei": "free",
    "ausstehend": "pending",
    "getrennt": "disconnected",
    "gesperrt": "locked",
    "freigegeben": "unlocked",
    "keiner": "none",
    "stark ": "a lot",
    "bei": "at",
    "{} genullt": "{} zeroed",
    "Einzelpunkt": "Single point",
    "Ebene": "Plane",
    "Raster": "Grid",
    "Gilt ab dem nächsten Start.": "Counts from the next start.",
    "Platte wirkt um {:+.2f} % gestreckt, erlaubt sind {:g} %. Richtige Platte und richtiges Kreuz D? Die "
    "Grenze steht unter „Einstellungen“, „Max. Abweichung beim Nullen“.":
        "The plate seems stretched by {:+.2f} %, {:g} % allowed. Right plate and right cross D? The limit is "
        "under “Settings”, “Max. deviation when zeroing”.",
    "Referenzabstände außerhalb der Toleranz: {} ist {:+.2f} % länger oder kürzer als beim Einlernen, erlaubt "
    "sind {:g} %. Das ist keine Schiefe, sondern falsches Kreuz, falsche Platte oder Schrittverlust. Die "
    "Grenze steht unter „Einstellungen“, „Max. Abweichung beim Nullen“":
        "Reference distances outside the tolerance: {} is {:+.2f} % longer or shorter than when taught, {:g} % "
        "allowed. That is not skew but a wrong cross, a wrong plate or lost steps. The limit is under "
        "“Settings”, “Max. deviation when zeroing”",
    "Änderung übernommen": "Change saved",
    "Markierung": "Mark",
    "eigene Markierung": "own mark",
    "gedruckte Kreuze": "printed crosses",
    "Anlernen": "Teach",
    "Woran die Kamera Platten erkennt: gedruckte Kreuze oder eine eigene Markierung, die du ihr einmal zeigst.":
        "What the camera finds plates by: printed crosses or a mark of your own that you show it once.",
    "16 mm ist so groß wie ein Kreuz. Erkennt die Kamera den Code nicht, größer drucken.":
        "16 mm is as large as a cross. If the camera cannot read the code, print it larger.",
    "angelernte Markierung nicht gefunden": "taught mark not found",
    "Die Markierung liegt zu nah am Bildrand. Kamera näher darüber fahren.":
        "The mark is too close to the edge of the picture. Move the camera closer above it.",
    "Die Markierung ist im Bild zu klein. Näher heranfahren oder eine größere nehmen.":
        "The mark is too small in the picture. Move closer or use a larger one.",
    "Hier ist zu wenig zu erkennen. Die Markierung braucht deutliche helle und dunkle Stellen.":
        "There is too little to see here. The mark needs clearly bright and dark areas.",
    "Die Markierung ist nicht eindeutig. Sie darf nicht nur aus einer Linie oder einem gleichmäßigen Muster "
    "bestehen.":
        "The mark is ambiguous. It must not be just a line or an even pattern.",
    "Markierung nicht erkannt": "Mark not found",
    "Markierung erkannt": "Mark found",
    "Kreuz erkannt": "Cross found",
    " · näher zur Mitte fahren": " · move closer to the centre",
    "Eigene Markierung anlernen": "Teach your own mark",
    "Größe des Kreises": "Size of the circle",
    "Kamera auf Arbeitshöhe über die Markierung fahren. Dann ihre Mitte im Bild anklicken und den Kreis so "
    "groß stellen, dass sie knapp hineinpasst.":
        "Move the camera above the mark at working height. Then click its centre in the picture and set the "
        "circle so that the mark just fits in.",
    "Gut geeignet sind Kreuze, Kreise und Zielscheiben mit deutlichem Kontrast. Danach gilt nur noch diese "
    "Markierung: Platten damit neu einlernen.":
        "Crosses, circles and targets with clear contrast work well. Only this mark counts afterwards: teach "
        "plates again with it.",
    "Übernehmen": "Apply",
    "Wieder gedruckte Kreuze": "Back to printed crosses",
    "Erst die Mitte der Markierung im Bild anklicken.": "Click the centre of the mark in the picture first.",
    "Die App findet diese Markierung nicht sicher wieder. Größe ändern oder eine andere nehmen.":
        "The app does not find this mark again reliably. Change the size or use another one.",
    "Zur Kontrolle hin und her fahren: Der grüne Kreis muss auf der Markierung bleiben.":
        "Move back and forth to check: the green circle must stay on the mark.",
    "Angelernt. Die Mitte ist genau bestimmt.": "Taught. The centre is determined exactly.",
    "Angelernt. Die Form ist nicht symmetrisch, deshalb gilt genau der Punkt, den du angeklickt hast.":
        "Taught. The shape is not symmetric, so exactly the point you clicked counts.",
    "Noch einmal": "Again",
    "\n\nDie App startet die Kamera von selbst wieder, sobald sie da ist. Danach noch einmal starten.":
        "\n\nThe app restarts the camera by itself as soon as it is back. Then start again.",
    "✓ Nr. {}": "✓ No. {}",
    "QR-Code: {}": "QR code: {}",
    "QR-Code": "QR code",
    "QR-Codes": "QR codes",
    "Der QR-Code von „{}“ fehlt an seiner Stelle. Liegt die richtige Platte auf der Maschine?":
        "The QR code of “{}” is not at its place. Is the right plate on the machine?",
    "Noch einmal prüfen": "Check again",
    "Ohne QR-Code weiter": "Continue without QR code",
    "Kamera ungefähr über den QR-Code fahren, bis er ganz im Bild ist. Z nicht verstellen.":
        "Move the camera roughly above the QR code until all of it is in the picture. Do not change Z.",
    "QR-Code hier": "QR code here",
    "Zurück": "Back",
    "Verbindung wurde neu aufgebaut. Bitte von vorn beginnen.": "The connection was made again. Please start over.",
    "Kein QR-Code erkannt. Er muss ganz im Bild und scharf sein.":
        "No QR code recognised. All of it must be in the picture and in focus.",
    "QR-Code prüfen …": "Checking the QR code …",
    "An der gemerkten Stelle ist QR-Code Nr. {} nicht zu sehen{}.":
        "QR code no. {} is not visible at its stored place{}.",
    ", sondern Nr. {}": ", but no. {}",
    "QR-Code: Es liegt „{}“ auf der Maschine, nicht „{}“. Platte umgestellt.\n":
        "QR code: “{}” is on the machine, not “{}”. Switched to that plate.\n",
    "QR-Code dazunehmen": "Add QR code",
    "QR-Code neu einlesen": "Read QR code again",
    "Nr. {}, wird beim Nullen geprüft": "No. {}, checked while zeroing",
    "QR-Codes drucken (PDF)": "Print QR codes (PDF)",
    "QR-Code entfernen": "Remove QR code",
    "QR-Codes für Platten": "QR codes for plates",
    "Einen Code mit seinem weißen Rand ausschneiden und flach auf die Platte kleben, am besten bei allen "
    "Platten an dieselbe Stelle. Jeden Code nur einmal verwenden. Danach in der App beim Einlernen oder nach "
    "dem Nullen „QR-Code dazunehmen“.":
        "Cut out a code with its white border and stick it flat on the plate, best at the same place on all "
        "plates. Use each code only once. Then choose “Add QR code” in the app while teaching or after zeroing.",
    "Nr. {}": "No. {}",
    "QR-Codes passen nicht auf eine A4-Seite": "QR codes do not fit on an A4 page",
    "QR-Code Nr. {} klebt schon auf „{}“. Jede Platte braucht eine eigene Nummer.":
        "QR code no. {} is already on “{}”. Each plate needs its own number.",
    "QR-Code Nr. {} gemerkt. Er wird beim Nullen geprüft.": "QR code no. {} stored. It is checked while zeroing.",
    "Für diese Platte ist kein QR-Code eingelernt.": "No QR code is taught for this plate.",
    "QR-Code entfernt. Die Platte geht jetzt ohne.": "QR code removed. The plate now works without.",
    "QR-Codes speichern": "Save QR codes",
    "QR-Codes.pdf": "QR-codes.pdf",
    "QR-Codes gespeichert. Ausdrucken, einen ausschneiden und auf die Platte kleben.":
        "QR codes saved. Print them, cut one out and stick it on the plate.",
    "Ein QR-Code auf der Platte zeigt beim Nullen, ob die richtige aufliegt. Ohne geht es genauso.":
        "A QR code on the plate shows while zeroing whether the right one is on the machine. It works just as "
        "well without.",
    "Pause im Programm": "Pause in the program",
    "Parken": "Park",
    "Parkposition": "Parking position",
    "Hier wartet der Fräser nach dem Programm, bei Werkzeugwechsel und bei M0. Z fährt vorher auf die höchste "
    "Höhe des Programms. Die Stelle zählt ab X0/Y0.":
        "The cutter waits here after the program, at tool changes and at M0. Z first rises to the highest "
        "height of the program. The place counts from X0/Y0.",
    "Hier parken": "Park here",
    "Parkposition eingeben": "Enter parking position",
    "Parken wie im Programm": "Park as in the program",
    "Parkt bei X {:g} / Y {:g}": "Parks at X {:g} / Y {:g}",
    "Parkt wie im Programm": "Parks as in the program",
    "Erst den Werkzeugwechsel oder die Pause beenden.": "First finish the tool change or the pause.",
    "Die Parkposition ist zu weit vom Nullpunkt weg.": "The parking position is too far from the zero point.",
    "Parkposition gespeichert.": "Parking position saved.",
    "Parkt wieder wie im Programm.": "Parks as in the program again.",
    "{} in mm, gezählt ab dem Nullpunkt": "{} in mm, counted from the zero point",
    "Fräser steht auf der Parkposition.": "The cutter is at the parking position.",
    "PAUSE IM PROGRAMM · Weiter mit Enter halten.\nDer Fräser fährt hoch, über die letzte Stelle und fräst "
    "weiter.":
        "PAUSE IN THE PROGRAM · Hold Enter to continue.\nThe cutter rises, moves above the last place and "
        "continues.",
    "Programm nicht fortgesetzt.": "Program not continued.",
    "Abbrechen": "Cancel",
    "Angehalten. Verbindung und Position bleiben erhalten, du kannst neu starten.":
        "Halted. Connection and position are kept, you can start again.",
    "Anhalten": "Halt",
    "Beendet nur den laufenden Vorgang (auch mit Esc). Verbindung und Nullpunkt bleiben. Ein Programm macht "
    "Pause.":
        "Ends only the current operation (Esc works too). Connection and zero point stay. A program pauses.",
    "Der Fräser steht jetzt {:.1f} mm über Z0.": "The cutter is now {:.1f} mm above Z0.",
    "Die App weiß nicht, wie hoch der Fräser steht, weil Z nicht genullt ist. Bitte nachsehen.":
        "The app does not know the height of the cutter because Z is not zeroed. Please have a look.",
    "Die Maschine fährt gleich selbst über {:.0f} × {:.0f} mm und auch ein Stück neben die Platte. "
    "Kamerahalter und Fräser müssen überall über Klemmen, Schrauben und Werkstück hinwegkommen.":
        "The machine is about to drive over {:.0f} × {:.0f} mm by itself, also a little beside the plate. "
        "Camera holder and cutter must clear all clamps, screws and the workpiece.",
    "Fotografieren": "Take photo",
    "Nur so weit, wie Z oben noch Platz hat und das Bild scharf bleibt.":
        "Only as far as Z has room at the top and the picture stays sharp.",
    "Z vorher hochfahren um": "First raise Z by",
    "Spindel aus, Weg frei? Sofort anhalten: roter Knopf im Steuerkreuz oder Esc.":
        "Spindle off, path clear? To halt at once: red button in the steering cross or Esc.",
    "Programm angehalten. Auf der Seite „Sender“ weiter oder abbrechen.":
        "Program halted. Continue or end it on the page \"Sender\".",
    "Wird angehalten …": "Halting …",
    "Hält die Maschine an und sperrt die Verbindung, danach neu verbinden und nullen. Nur den Vorgang beenden: "
    "„Anhalten“ im Steuerkreuz. Ersetzt nicht den Not-Aus.":
        "Stops the machine and locks the connection; then connect and zero again. To end only the operation: "
        "\"Halt\" in the steering cross. Does not replace the emergency stop.",
}
