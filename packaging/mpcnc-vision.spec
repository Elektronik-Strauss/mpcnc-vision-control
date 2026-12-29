# PyInstaller: pyinstaller packaging/mpcnc-vision.spec
# One folder instead of one file: starts faster, and the Qt libraries stay replaceable (LGPL).
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "packaging"))
from licenses import collect

VERSION = re.search(r'"(.+)"', (ROOT / "mpcnc_vision" / "__init__.py").read_text()).group(1)
ICON = str(ROOT / "mpcnc_vision" / "assets" / "icon.png")
NAME = "MPCNC Vision Control" if sys.platform == "darwin" else "MPCNC-Vision-Control"
collect(ROOT / "build" / "licenses")

analysis = Analysis(
    [str(ROOT / "packaging" / "start.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "mpcnc_vision" / "assets"), "mpcnc_vision/assets"),
           (str(ROOT / "build" / "licenses"), "licenses")],
    excludes=["tkinter", "PIL", "pytest", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtNetwork"],
)
program = EXE(PYZ(analysis.pure), analysis.scripts, exclude_binaries=True, name=NAME, console=False, icon=ICON)
folder = COLLECT(program, analysis.binaries, analysis.datas, name=NAME)
if sys.platform == "darwin":
    app = BUNDLE(folder, name=f"{NAME}.app", icon=ICON, bundle_identifier="io.github.mpcnc-vision-control",
                 version=VERSION, info_plist={
                     "NSCameraUsageDescription": "Die Kamera an der Fräse misst die Lage des Werkstücks.",
                     "NSLocalNetworkUsageDescription": "Für Steuerungen, die über das Netzwerk verbunden sind.",
                     "NSHighResolutionCapable": True, "CFBundleDevelopmentRegion": "de",
                     "CFBundleLocalizations": ["de", "en"]})
