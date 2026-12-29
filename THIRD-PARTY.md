# Verwendete Software

MPCNC Vision Control selbst steht unter der [MIT-Lizenz](LICENSE). Die fertigen Programme enthalten zusätzlich:

| Software | Lizenz | Quelle |
|---|---|---|
| Qt und PySide6 | LGPL-3.0 (auch GPL oder kommerziell) | https://code.qt.io/cgit/pyside/pyside-setup.git, https://download.qt.io/official_releases/ |
| OpenCV | Apache-2.0 | https://github.com/opencv/opencv-python |
| FFmpeg (in OpenCV enthalten) | LGPL-2.1 | https://ffmpeg.org |
| NumPy | BSD-3-Clause und andere | https://github.com/numpy/numpy |
| pySerial | BSD-3-Clause | https://github.com/pyserial/pyserial |
| Python | PSF-2.0 | https://www.python.org |
| PyInstaller (Startprogramm) | GPL-2.0 mit Ausnahme für gebaute Programme | https://github.com/pyinstaller/pyinstaller |
| pywin32, comtypes, pygrabber (nur Windows) | PSF, MIT, MIT | https://pypi.org |
| cv2-enumerate-cameras, PyObjC (nur macOS) | MIT | https://pypi.org |

Die vollständigen Lizenztexte liegen im fertigen Programm im Ordner `licenses`.

Qt, PySide6 und FFmpeg liegen als einzelne Bibliotheken im Programmordner und dürfen durch eigene Versionen ersetzt
werden. Wie das Programm gebaut wird, steht in [CONTRIBUTING.md](CONTRIBUTING.md).

Alle Produktnamen (GRBL, Marlin, Estlcam, FluidNC, Mach3 und weitere) gehören ihren Inhabern. Dieses Projekt ist mit
ihnen nicht verbunden.
