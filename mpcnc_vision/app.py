"""Program start: mpcnc-vision, python -m mpcnc_vision or the packaged program."""
import argparse
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
import time

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import __version__, i18n
from .i18n import tr
from .paths import data_dir


def main():
    # The language has to be known before the other modules are imported.
    first = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    first.add_argument("--data-dir", type=Path, default=data_dir())
    i18n.setup(first.parse_known_args()[0].data_dir)
    from .theme import apply_light_theme
    from .ui import MainWindow

    parser = argparse.ArgumentParser(description="MPCNC Vision Control")
    parser.add_argument("--data-dir", type=Path, default=data_dir(), help=tr("Ordner für Einstellungen und Platten"))
    parser.add_argument("--demo", action="store_true",
                        help=tr("Ausprobieren ohne Hardware: Kamera und Maschine simuliert"))
    parser.add_argument("--smoke", action="store_true", help=tr("Automatischer Durchlauf ohne Hardware (für Tests)"))
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()
    args.data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s",
                        handlers=[RotatingFileHandler(args.data_dir / "vision.log", maxBytes=1_000_000,
                                                      backupCount=4, encoding="utf-8")])
    app = QApplication(sys.argv[:1])
    app.setApplicationName("MPCNC Vision Control")
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "icon.png")))
    apply_light_theme(app)
    if not i18n.translate_qt(app):
        logging.warning("Deutsche Texte für Ja, Nein und Abbrechen fehlen")
        if args.smoke:
            return 4
    instance = QLockFile(str(args.data_dir / "instance.lock"))
    instance.setStaleLockTime(0)
    if not instance.tryLock(0):
        if not args.smoke:
            QMessageBox.warning(None, "MPCNC Vision Control", tr("Das Programm ist schon geöffnet."))
        return 2
    try:
        window = MainWindow(args.data_dir, demo=args.demo, smoke=args.smoke)
    except Exception as error:
        logging.exception("Programmstart fehlgeschlagen")
        if not args.smoke:
            QMessageBox.critical(None, tr("Programmstart fehlgeschlagen"), str(error))
        return 2
    window.show()
    if args.smoke:
        start = time.monotonic()
        timer = QTimer()
        timer.setInterval(110)
        stage = 0

        def check():
            nonlocal stage
            if time.monotonic() - start > 20 or window.link.abort.is_set():
                print("GUI-Simulation fehlgeschlagen:", window.footer.text(), flush=True)
                app.exit(3)
            elif window.job is None and window.camera.plane is not None:
                if stage == 0:
                    window.guard(lambda: window.collect(False))
                elif stage == 1 and window.measurement is not None:
                    window.guard(window.release_motion)
                elif stage == 2 and window.link.armed:
                    window.height.prepare()
                    window.height.demo_values()
                    window.height.evaluate()
                    window.use_z.setChecked(True)
                    window.guard(window.load_program)
                elif stage == 3 and window.baseline is not None:
                    window.guard(window.prepare_work)
                elif stage == 4 and window.mode == "REL":
                    window.guard(window.apply)
                elif stage == 5 and tr("Nullpunkt gesetzt") in window.summary.text() and window.reuse is not None:
                    window.guard(lambda: window.realign(window.carrier().program))
                elif stage == 6 and tr("Nullpunkt unverändert") in window.summary.text():
                    print("GUI-Simulation erfolgreich: A/B/C, Höhenwert, Programm, REL, XYZ, Drehung und "
                          "weiteres Programm mit gemerkter Nullung.", flush=True)
                    app.exit(0)
                else:
                    print("GUI-Simulation fehlgeschlagen:", window.footer.text(), flush=True)
                    app.exit(3)
                stage += 1

        timer.timeout.connect(check)
        timer.start()
    code = app.exec()
    if args.smoke:
        window.camera.close()
    return code


if __name__ == "__main__":
    sys.exit(main())

