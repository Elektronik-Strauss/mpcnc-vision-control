"""Parts of the app that can be switched on and off (settings page, first start)."""

# key: (title, tooltip, on for a new installation)
FEATURES = {
    "sender": ("Programme senden", "Programme direkt aus der App fräsen: Start, Pause, Übersteuern. Aus, wenn du "
               "dafür ein anderes Programm benutzt.", True),
    "touch_plate": ("Tastplatte", "Z0 mit einer Tastplatte antasten.", True),
    "start_button": ("Starttaster", "Ein Taster am Endschalter-Eingang startet das Programm und setzt es fort.", False),
    "end_switches": ("Endschalter als Bezug", "Endschalter für X und Y neben dem Werkstück: findet Schrittverluste und "
                     "holt X0/Y0 nach einem Neustart zurück.", False),
    "cross_d": ("Viertes Kreuz D", "Misst auch Streckung und Schiefe der Platte und rechnet sie ins Programm ein.", False),
    "labels": ("QR-Etiketten", "Platten am gedruckten Etikett erkennen und einmessen.", False),
    "height_map": ("Höhe messen", "Oberfläche an mehreren Punkten von Hand antasten und Neigung prüfen.", False),
    "surface": ("Höhe ausgleichen", "Tastet ein Raster ab, das Programm folgt dann der Oberfläche. Für Gravuren, "
                "Platinen und krumme Platten.", False),
    "expert": ("Expertenfunktionen", "Einzelschritte, Kalibrierung aus Dateien, Einstellungen als Text.", False),
}


def feature_settings(stored, existing=False):
    """Complete set of switches. An installation from before the switches existed keeps everything."""
    if stored is None:
        return {key: True if existing else default for key, (_, _, default) in FEATURES.items()}
    return {key: bool(stored.get(key, default)) for key, (_, _, default) in FEATURES.items()}
