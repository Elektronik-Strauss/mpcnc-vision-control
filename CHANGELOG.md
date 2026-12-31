# Änderungen

## 0.22.2

- **Fahren von Hand ruckelt nicht mehr:** Die Kreuzsuche im Kamerafenster hielt die Bedienung auf langsamen Rechnern bis zu
  einer Sekunde auf. Sie läuft jetzt im Hintergrund, Tasten und Loslassen wirken sofort.
- Schnelles Tippen verliert keine Schritte mehr. Halten während eines Schritts fährt los, sobald er fertig ist.

## 0.22.1

- **Anhalten:** Der rote Knopf in der Mitte des Steuerkreuzes (oder Esc) beendet sofort, was gerade fährt: Platte nullen,
  Fotografieren, Kalibrieren, Antasten, Endschalter, Parken und jede andere Fahrt. Verbindung, Position und Nullpunkt
  bleiben, du kannst gleich neu starten. Ein Programm macht Pause.
- Vor dem Fotografieren der Platte zeigt die App, wie hoch der Fräser steht, und kann Z vorher hochfahren.
- Geht das Kamerabild beim Nullen verloren, lässt sich der Vorgang neu starten, sobald es wieder da ist.
- Abfragen haben deutsche Knöpfe: Ja, Nein, Abbrechen.
- **QR-Code je Platte, wenn du willst:** Code aufkleben, beim Einlernen oder nach dem Nullen einmal anfahren. Beim nächsten
  Nullen prüft die App an dieser Stelle, ob die richtige Platte aufliegt. Platten ohne Code gehen wie bisher.
- **Parkposition:** Der Fräser wartet nach dem Programm, beim Werkzeugwechsel und bei M0 dort, wo du willst. Der
  Nullpunkt des Programms bleibt.
- Bogen mit einzelnen QR-Codes zum Ausschneiden, so groß wie die Kreuze.

## 0.22.0

- Kurze Bestätigung beim Speichern, verschwindet von selbst.
- **Eigene Markierungen:** andere Kreuze, Kreise oder Zielscheiben im Kamerabild anklicken und anlernen (Seite Kalibrieren).
- QR-Etiketten: Code nur noch so groß wie das Kreuz (16 mm), bis 10 mm möglich. Alte Etiketten gelten weiter.
- Fertiges Programm für Raspberry Pi 4 und 5, noch nicht auf einem echten Gerät getestet.
- Anleitung auf Englisch.

## 0.21.2

- Der grüne Kreis bleibt beim Nullen und Kalibrieren auf dem Kreuz, auch während die Maschine fährt.
- Neue Einstellung „Max. Abweichung beim Nullen“, bisher fest 0,3 %.

## 0.21.1

Erste öffentliche Version mit fertigen Programmen.

- Läuft auch mit Python 3.11 und 3.12.

## 0.21.0

- **Werkzeugwechsel:** Die App fräst alles mit einem Fräser, hält bei M6 an und macht nach dem Nullen von Z weiter.
- **Höhe ausgleichen:** tastet die Oberfläche in einem Raster ab, das Programm folgt ihr. In den Einstellungen einschalten.
- **Programm im Livebild:** zeigt vor dem Fräsen, wo es liegt.
- **Foto der Platte:** Die Kamera fährt die Platte ab, das Bild liegt hinter Plattenansicht und Vorschau.
- **Eigene Fenster:** Maschine, Livebild, Vorschau und andere Bereiche herausziehen, auch auf einen zweiten Bildschirm.
- **Englische Oberfläche:** Der Installer fragt nach der Sprache, ändern geht in den Einstellungen.
- Hilfetexte sehen überall gleich aus und öffnen sich auch beim Klick auf das Fragezeichen.
- Sparmodus für langsame Rechner.
- Grbl_ESP32 wird erkannt. Programme in Zoll werden umgerechnet.
- Druckvorlagen liegen im Ordner `docs/vorlagen`.
- Für Windows gibt es nur noch die Setup-Datei.

## 0.20.0

- Steuerungen: GRBL 1.1, grblHAL, FluidNC und Marlin, über USB und Netzwerk.
- Funktionen einzeln ein- und ausschaltbar, Einrichtung beim ersten Start.
- Kurze Beschriftungen, Zusatzinfos als Tooltip.
- Endschalter auf beiden Seiten möglich, Toleranz und Tempo einstellbar.
- Fertige Programme für Windows, Linux und macOS.
- Einstellungen älterer Versionen (bis 0.18) werden übernommen, die alten Dateien bleiben unverändert.
