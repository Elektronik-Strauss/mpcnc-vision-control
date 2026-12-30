# Manual

## 1. Camera

- Fix a USB camera to the tool head, looking straight down. Its angle of rotation does not matter.
- Switch off autofocus if the camera allows it. Do not touch the holder or the focus afterwards.
- Choose the camera at the top right of the app.

## 2. Calibrate (once)

**Camera to spindle** measures where the camera sits next to the cutter.

1. Print a cross ([template](vorlagen/en/Plate-crosses-A-B-C-D.pdf)) and stick it to the table.
2. Move the tip of the cutter exactly above the centre of the cross.
3. Raise Z until the cross is in focus and move the camera roughly above it.
4. Press “Teach”. The machine visits eleven positions around the cross.

**Lens** is only needed if the picture is visibly distorted. Repeat “Camera to spindle” afterwards.

Calibrate again after changing the camera, holder, focus or resolution.

**Mark:** Instead of the printed crosses you can use a mark of your own, for example another cross, a circle or a target.

1. Move above the mark at working height, “Teach”.
2. Click its centre in the picture, set the circle closely around the mark, “Apply”.
3. Move back and forth: the green circle must stay on it.

Only this mark counts afterwards, so teach your plates again with it. Always work at the same height. “Back to printed
crosses” undoes it.

## 3. Teach a plate (once per plate)

A plate is what the workpiece lies on, or the workpiece itself.

1. Page **Plates**, “New plate”.
2. Stick on three crosses as far out as possible: A bottom left, B top left, C bottom right.
3. “Teach with camera”.
4. If the zero point of your CAM program is not at cross A: move the cutter there, “Zero here”.
5. Choose the G-code program with “Choose file …”.

“Photograph plate” scans the plate. The cutter must be higher than all clamps and screws first. The photo then lies behind the drawing and behind the preview of the sender.

Teach the plate while the machine is accurate. This measurement is the reference later.

### QR code on the plate (optional)

It tells the app when the wrong plate is on the machine. Switch on “QR codes” under **Settings**, then:

1. **Plates**, “More”, “Print QR codes (PDF)”. Cut out a code and stick it on, best always at the same place.
2. While teaching after the crosses, or after zeroing for a plate taught earlier: “Add QR code”.
3. Move the camera above the code, “QR code here”. The app reads the number and remembers the place.

While zeroing, the camera goes there after cross A. If the code of another taught plate is there, the app switches to that
plate and says so. If the code is missing, it stops and asks. Plates without a code are chosen by hand as before.

## 4. Mill

1. **Zero plate:** move the camera roughly above cross A, “Go”. The app measures the rest.
2. **Probe Z:** touch plate on the workpiece, clamp on the cutter.
3. **Align:** the app writes an aligned copy of the program and sets the zero point.
4. Page **Sender**: switch on the spindle, hold Enter.

After zeroing, the live image shows where the program will mill. “Show program” switches this off.

For another program on the same plate choose “Another program …”, without zeroing again.

| Key | Effect |
|---|---|
| Hold Enter | start, continue after a pause (page Sender) |
| Space | pause |
| Esc | halt the move. In a program: pause, once more: abort |
| + and − | feed 10 % faster or slower |
| Arrow keys, Page Up/Down | move X, Y and Z |

The sender also works without a camera: “Other file …”, zero with “X = 0”, “Y = 0”, “Z = 0”, start.

### Parking position

A program normally ends at X0/Y0. To let the cutter wait somewhere else: zero X and Y on the page **Sender**, move the
cutter to the place you want and choose “Park here” in the menu “…” under “Zero point”.

It waits there after the program, at tool changes and at M0. Z first rises to the highest height of the program. No clamp
on the way may be higher. The place counts from X0/Y0, so it moves along with the plate.

### Tool change

If the program contains an M6, the app mills everything with the first cutter and then stops:

1. Move the cutter clear and change it. Do not zero X and Y again.
2. Zero Z at the same place as before, remove the touch plate.
3. Hold Enter. The machine rises, moves above the last place and continues.

### Follow surface

For engraving, circuit boards and warped plates. Switch it on under **Settings**, then on the page **Sender**:

1. Zero X, Y and Z.
2. “Probe grid”. The machine probes points across the program.
3. Start. Z follows the surface.

With a loose touch plate, tick “Wait at every point” and put it under the cutter at each point. Without the tick the
whole surface must conduct, like a circuit board, or a probe must sit on the cutter.

### Separate windows

⧉ pulls areas such as machine, live image or preview out as windows, for example onto a second screen. Closing them
brings them back.

## What a program must look like

- Text file with G-code: `.nc`, `.gcode`, `.gc`, `.g`, `.ngc`, `.tap`, `.cnc` or `.txt`. No DXF, SVG or STL.
- 3 axes, zero point G54, absolute coordinates (G90). Millimetres (G21), inches (G20) are converted.
- Zero point in the CAM where you set it when teaching the plate. Z0 is the surface of the workpiece.
- Not allowed: G28, G30, G53, G92, G55 to G59, drilling cycles (G81 to G89), subprograms.
- The easiest way is the **GRBL** post-processor in your CAM. In Fusion also set “Safe Retracts” to “Clearance Height”.
- Several tools: M6 with a tool number. If the name follows as a comment, the app shows it.
- With cross D or corrected skew, arcs are split into short straight lines.

## Functions

Switched on and off under **Settings**:

| Function | What for |
|---|---|
| Send programs | page “Sender”. Switch it off if you mill with another program. |
| Touch plate | probe Z0 |
| Start button | start with a button on the machine, handy for series |
| End switches as reference | finds lost steps, restores X0/Y0 after a restart |
| Fourth cross D | corrects stretch and skew of the plate |
| QR codes | checks while zeroing whether the right plate is on the machine |
| Measure height | check the tilt of the surface by hand |
| Follow surface | probes a grid, the program follows the surface |
| Expert functions | single steps, settings as text |

Start button and end switches only work with GRBL, grblHAL and FluidNC.

Also in the settings: the language and “Power saving for slow computers”.

## If something does not work

| Problem | Solution |
|---|---|
| Port cannot be opened | Disconnect the other program that uses the controller. Linux: group `dialout`. |
| Cross is not found | Check focus, shadows and reflections. Matt paper. Click the centre of the cross in the picture. |
| Centre of the cross jumps | Tighten the camera holder, raise “Settling time after a move”. |
| Picture stutters | Switch on “Power saving for slow computers”, choose a lower resolution. |
| Zeroing is refused | Right plate? Clean crosses? Zero once more, otherwise teach again. |
| Wrong zero point after a restart | Always zero again: the controller no longer knows its position. |

The page **Diagnostics** tells you more. It also opens the folder with settings and log:

- Windows: `%LOCALAPPDATA%\MPCNC-Vision-Control`
- Linux: `~/.local/share/MPCNC-Vision-Control`
- macOS: `~/Library/Application Support/MPCNC-Vision-Control`
