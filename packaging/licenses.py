"""Collects the licence files of everything that ends up in the packaged program: python licenses.py <folder>"""
from importlib import metadata
from pathlib import Path
import shutil
import sys

PARTS = ("PySide6-Essentials", "shiboken6", "opencv-python-headless", "numpy", "pyserial", "pywin32", "pygrabber",
         "comtypes", "cv2-enumerate-cameras", "pyobjc-core", "pyobjc-framework-AVFoundation", "pyobjc-framework-Cocoa",
         "pyinstaller")
ROOT = Path(__file__).resolve().parents[1]


def collect(target):
    target = Path(target)
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name in PARTS:
        try:
            part = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue                                        # not used on this system
        folder = target / f"{name}-{part.version}"
        folder.mkdir()
        for file in part.files or ():
            path = Path(part.locate_file(file))
            if ".dist-info" in str(file) and path.is_file() and any(
                    word in file.name.lower() for word in ("licen", "copying", "notice")):
                shutil.copy(path, folder / file.name)
        if not any(folder.iterdir()):
            info = part.metadata
            (folder / "LICENSE.txt").write_text(
                f"{name} {part.version}\nLicence: {info.get('License-Expression') or info.get('License')}\n"
                f"{info.get('Home-page') or ''}\n", encoding="utf-8")
    python = next((path for path in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE",
                                     Path(sys.base_prefix) / f"lib/python{sys.version_info.major}.{sys.version_info.minor}"
                                     / "LICENSE.txt") if path.is_file()), None)
    if python:
        (target / "Python").mkdir()
        shutil.copy(python, target / "Python" / "LICENSE.txt")
    for file in (ROOT / "packaging" / "texte").glob("*.txt"):
        shutil.copy(file, target)
    shutil.copy(ROOT / "THIRD-PARTY.md", target)
    shutil.copy(ROOT / "LICENSE", target / "MPCNC-Vision-Control-LICENSE.txt")


if __name__ == "__main__":
    collect(sys.argv[1])
