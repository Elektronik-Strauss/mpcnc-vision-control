"""Parts of the app that can be switched on and off (settings page, first start)."""

from .i18n import tr

# key: (title, tooltip, on for a new installation)
FEATURES = {
    "sender": (tr("Programme senden"), tr("Programme direkt aus der App fräsen: Start, Pause, Übersteuern. Aus, wenn "
                                      "du dafür ein anderes Programm benutzt."), True),
    "touch_plate": (tr("Tastplatte"), tr("Z0 mit einer Tastplatte antasten."), True),
    "start_button": (tr("Starttaster"), tr("Ein Taster am Endschalter-Eingang startet das Programm und setzt es fort."), False),
    "end_switches": (tr("Endschalter als Bezug"), tr("Endschalter für X und Y neben dem Werkstück: findet "
                                                 "Schrittverluste und holt X0/Y0 nach einem Neustart zurück."), False),
    "cross_d": (tr("Viertes Kreuz D"), tr("Misst auch Streckung und Schiefe der Platte und rechnet sie ins Programm "
                                      "ein."), False),
    "labels": (tr("QR-Codes"), tr("Ein QR-Code auf der Platte zeigt beim Nullen, ob die richtige aufliegt. Ohne geht es "
                                "genauso."), False),
    "height_map": (tr("Höhe messen"), tr("Oberfläche an mehreren Punkten von Hand antasten und Neigung prüfen."), False),
    "surface": (tr("Höhe ausgleichen"), tr("Tastet ein Raster ab, das Programm folgt dann der Oberfläche. Für "
                                       "Gravuren, Platinen und krumme Platten."), False),
    "expert": (tr("Expertenfunktionen"), tr("Einzelschritte, Kalibrierung aus Dateien, Einstellungen als Text."), False),
}


def feature_settings(stored, existing=False):
    """Complete set of switches. An installation from before the switches existed keeps everything."""
    if stored is None:
        return {key: True if existing else default for key, (_, _, default) in FEATURES.items()}
    return {key: bool(stored.get(key, default)) for key, (_, _, default) in FEATURES.items()}
