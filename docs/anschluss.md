# Taster, Endschalter und Tastplatte anschließen

**Immer ohne Strom verdrahten.** Alle Kontakte sind Schließer zwischen Eingang und GND, mit der Einstellung `$5=0` und
`$6=0`. Verdrillte Kabel und 100 nF direkt an der Steuerung halten Störungen fern.

## Tastplatte

Platte an den Probe-Eingang (Arduino mit CNC-Shield: A5), Klemme an GND. Vor dem ersten Antasten prüft die App den
Kontakt, ohne zu fahren. Von Hand: „Tastplatte testen“.

## Starttaster

Der Taster kommt an den Endschalter-Eingang Z.

> **⚠ Arduino Uno mit CNC-Shield V3.0 und GRBL 1.1:** Nicht an die Stifte Z+ oder Z− anschließen. Dort liegt D11, bei
> GRBL 1.1 mit Drehzahlsteuerung der Spindel-Ausgang. Ein Taster nach GND schließt ihn kurz. Der Z-Eingang liegt auf
> D12, beim Shield V3.0 am Stift **SpnEn**. Andere Shields können anders belegt sein, im Zweifel mit dem
> Durchgangsprüfer nachmessen.

- `$21=0` einstellen, sonst löst der Taster einen Alarm aus.
- Kurz drücken, beim Loslassen startet das Programm. Er wirkt nur, wenn die Seite „Sender“ offen ist und „BEREIT“ oder
  „PAUSE“ zeigt. Dauerkontakt und Kabelbruch starten nichts.
- **Der Kopf fährt dann sofort los.** Den Taster so setzen, dass ihn niemand aus Versehen drückt.

## Endschalter als Bezug

Zwei Schalter neben dem Schlitten, an den Eingängen X und Y. Sie sind ein Messpunkt, kein Schutz gegen Überfahren.

1. `$21=0` einstellen. Unter **Einstellungen** wählen, auf welcher Seite die Schalter sitzen.
2. Platte nullen und Programm ausrichten. Der Kopf steht danach über X0/Y0.
3. Schalter mit 1 bis 2 mm Luft neben den Schlitten schrauben.
4. Seite „Sender“, Endschalter, „Einlernen“.

Danach prüft die App nach jedem Programm auf Schrittverlust. Nach einem Neustart holt „X0/Y0 zurückholen“ den Nullpunkt
zurück. Beides gilt, solange Schalter und Platte nicht bewegt werden. Z danach immer neu nullen.
