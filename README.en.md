# MPCNC Vision Control

[🇩🇪 Deutsch](README.md) · 🇬🇧 English

A camera on your router finds the workpiece. The app measures how it lies, rotates the G-code program to match, sets
the zero and mills it if you like. Built for the MPCNC, suitable for many other hobby CNC machines.

![Mill page: the program is drawn on the plate in the live image](docs/bilder/mill-en.png)

> **⚠ Safety:** This app moves a machine. An emergency stop that cuts the power is a must. STOP in the app does not
> replace it. Never mill unattended. Use at your own risk, no warranty, see the [license](LICENSE).

> **🤖 Vibe-coded:** This software was made entirely with [Claude Code](https://claude.com/claude-code). The ideas and
> the trials on the machine come from a human, the code from the AI.

## What it does

- **Zero plate:** three crosses stuck on, the camera visits them by itself. It does not matter if the plate is crooked.
- **Align program:** writes a rotated copy, the original stays unchanged.
- **See where it will mill:** the program is drawn in the live image and on a photo of your plate.
- **Mill:** built-in sender with pause, override, zero check and tool change.
- **Probe Z** with a touch plate.
- **Optional:** probe the surface and follow it, start button, end switches against lost steps, correction of stretch
  and skew, QR codes. Switch off what you do not need.
- **Several screens:** pull out parts such as the machine or the live image into their own window with ⧉.
- **German and English.**

## What has been tested

| | State |
|---|---|
| Windows with GRBL 1.1 | Earlier versions in use on an MPCNC |
| New in 0.21: tool change, follow surface, program in the live image, photo of the plate | simulator only, **try it without a cutter first** |
| grblHAL, FluidNC, Marlin 1.1.9 and 2.x | simulator only |
| Grbl_ESP32, µCNC, GRBL-Mega | speak the same protocol, not tested |
| Linux and macOS | GitHub builds and starts the app automatically, **not yet tested on real computers** |

Does it work for you, or is something stuck? [Tell us here](../../issues), German or English.

## Install

Ready-made programs are under [Releases](../../releases). You only need the one file for your system:

| System | File | Note |
|---|---|---|
| Windows 10/11, 64 bit | `…-Windows-Setup.exe` | Download, start, choose the language. |
| Linux (Ubuntu 22.04 or later) | `…-Linux-x86_64.tar.gz` | Unpack, start `MPCNC-Vision-Control`. USB access: `sudo usermod -aG dialout $USER`, then log in again. |
| Raspberry Pi 4 or 5, Raspberry Pi OS “Trixie” 64 bit | `…-RaspberryPi-Linux-ARM64.tar.gz` | Same as Linux. New and **not yet tested on a real Raspberry**. |
| macOS 15 or later | `…-macOS-….zip` | First time: System Settings, Privacy & Security, Open Anyway. |

**Windows warns “Windows protected your PC”.** Click “More info”, then “Run anyway”. The warning appears for every new
program that is not signed and that Windows does not know yet. Only download the file from here. The checksums are in
`SHA256SUMS.txt` of the release.

**With Python** (3.11 or later) on any system:

```
pip install git+https://github.com/Elektronik-Strauss/mpcnc-vision-control
mpcnc-vision
```

**Try it without a machine:** `mpcnc-vision --demo`

**Old computer?** It will probably do if it runs 64-bit Windows 10. The app needs about 200 MB of memory and no graphics
card. If it stutters, switch on “Power saving for slow computers” under **Settings** and choose a lower resolution. This
has not been tried on a really old computer yet.

**Which Raspberry Pi?** An estimate, not yet measured on a real one: a Pi 5 with 4 GB or more is recommended. A Pi 4 with
4 GB should do with “Power saving for slow computers” and 1280 × 720. A Pi 3, Zero or older is too slow. You need the
64-bit system “Trixie” (since October 2025), the ready-made program does not start on older ones.

## Getting started

You need a USB camera fixed to the tool head and a controller.

1. Start the app, choose controller and functions.
2. **Calibrate:** “Camera to spindle”, once, two minutes.
3. **Plates:** print the crosses and stick them on (A bottom left, B top left, C bottom right), “Teach with camera”,
   choose the program.
4. **Mill:** zero the plate, probe Z, align the program, start.

Details: [Manual](docs/manual.en.md)

![Sender page with the preview on the photo of the plate](docs/bilder/sender-en.png)

### Print templates

Print at 100 %, not “fit to page”, and measure the scale bar.

- [Crosses A, B, C and D](docs/vorlagen/en/Plate-crosses-A-B-C-D.pdf) for the plate and for calibrating
- [Chessboard](docs/vorlagen/en/Chessboard-A4.pdf) for the lens, only if the image is visibly distorted

The app prints the QR codes itself, because every plate gets its own number.

Other crosses, circles or targets work too: teach them once under **Calibrate**, “Mark”.

### Which files can it mill?

G-code as a text file: `.nc`, `.gcode`, `.gc`, `.g`, `.ngc`, `.tap`, `.cnc` or `.txt`. Almost every CAM program can write
it, for example Estlcam, Fusion or FreeCAD. Choose the **GRBL** post processor and absolute coordinates.

- 3 axes, work offset G54, absolute (G90), millimetres or inches.
- No G28, G53, G92 and no drilling cycles (G81 to G89). Fusion: set “Safe Retracts” to “Clearance Height”.
- Tool changes with M6. After a change you zero Z again, X and Y stay.
- Drawings and models (DXF, SVG, STL) have to go through a CAM program first.

## Contribute

Plans are in the [wish list](ROADMAP.md) (German). Bugs, wishes and improvements are welcome.

[MIT license](LICENSE): use, change and share it, also commercially. [Third-party software](THIRD-PARTY.md)
