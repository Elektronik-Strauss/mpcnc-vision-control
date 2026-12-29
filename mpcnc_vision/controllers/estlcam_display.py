"""Estlcam (Windows): reads the X/Y/Z position display of the Estlcam window.

Estlcam 11.244, 11.245 and 13 do not contain the documented REMOTE message interface. The
position display is an ordinary text field next to the labels "X", "Y" and "Z" and can be read
with WM_GETTEXT. This link therefore only reads. Driving and zeroing is done by
the operator in Estlcam, guided by the app (see attended.py).
"""
import logging
import math
import re
import time

from .attended import Attended
from .base import AXES, LinkError

LOG = logging.getLogger("estlcam")
NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+)")


def parse_display(text):
    value = text.strip().replace("\u2212", "-").replace(" ", "").removesuffix("mm")
    if not NUMBER.fullmatch(value):
        raise LinkError(f"Keine Position in der Estlcam-Anzeige ({text!r}). Ist die Fräse verbunden?")
    result = float(value.replace(",", "."))
    if not math.isfinite(result):
        raise LinkError("Ungültige Positionsanzeige")
    return result


def locate(children):
    """Map X/Y/Z to the text field right of the matching label.

    children: (handle, text, (left, top, right, bottom)) in screen coordinates.
    """
    fields = {}
    for axis in AXES:
        labels = [c for c in children if c[1].strip().rstrip(":").upper() == axis]
        best = None
        for _, _, (left, top, right, bottom) in labels:
            middle = (top + bottom) / 2
            for handle, text, (l2, t2, r2, b2) in children:
                if not NUMBER.fullmatch(text.strip().replace(" ", "")) and text.strip() not in ("...", "…", ""):
                    continue
                if l2 < right - 4 or not t2 - 4 <= middle <= b2 + 4 or r2 - l2 < 15:
                    continue
                distance = l2 - right
                if distance > 400:
                    continue
                if best is None or distance < best[0]:
                    best = (distance, handle)
        if best is None:
            raise LinkError(f"Positionsfeld {axis} im Estlcam-Fenster nicht gefunden")
        fields[axis] = best[1]
    if len(set(fields.values())) != len(AXES):
        raise LinkError("Positionsfelder im Estlcam-Fenster nicht eindeutig")
    return fields


def process_info(handle):
    """(exe name, elevated) of the window's process. elevated is None when unknown."""
    import ctypes
    from ctypes import wintypes
    import win32process

    _, pid = win32process.GetWindowThreadProcessId(handle)
    kernel, advapi = ctypes.windll.kernel32, ctypes.windll.advapi32
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                  ctypes.POINTER(wintypes.DWORD))
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    advapi.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    advapi.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                           ctypes.POINTER(wintypes.DWORD))
    process = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return "?", None
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(1024)
        name = buffer.value.rsplit("\\", 1)[-1] if kernel.QueryFullProcessImageNameW(
            process, 0, buffer, ctypes.byref(size)) else "?"
        token = wintypes.HANDLE()
        if not advapi.OpenProcessToken(process, 0x0008, ctypes.byref(token)):  # TOKEN_QUERY
            return name, None
        try:
            elevation, length = wintypes.DWORD(), wintypes.DWORD()
            ok = advapi.GetTokenInformation(token, 20, ctypes.byref(elevation), 4, ctypes.byref(length))
            return name, bool(elevation.value) if ok else None
        finally:
            kernel.CloseHandle(token)
    finally:
        kernel.CloseHandle(process)


def self_elevated():
    import ctypes
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return None


def estlcam_windows(pattern=r"(?i)estlcam", everything=False):
    """Visible top-level windows as (handle, title, exe, elevated).

    A window matches when its title matches the pattern or its process is Estlcam, because the CNC
    control window does not necessarily carry "Estlcam" in its title.
    """
    import win32gui

    matcher = re.compile(pattern)
    windows = []

    def collect(handle, _):
        title = win32gui.GetWindowText(handle)
        if not win32gui.IsWindowVisible(handle):
            return True
        try:
            exe, elevated = process_info(handle)
        except Exception:
            exe, elevated = "?", None
        # Estlcam 13 clears its window title after start, so untitled windows of Estlcam count too.
        if not title.strip() and "estlcam" not in exe.lower():
            return True
        if everything or matcher.search(title) or "estlcam" in exe.lower():
            windows.append((handle, title, exe, elevated))
        return True

    win32gui.EnumWindows(collect, None)
    return windows


class Win32FieldReader:
    """Reads the position fields of one Estlcam top-level window."""

    def __init__(self, target):
        import win32process

        self.target = target
        self.identity = win32process.GetWindowThreadProcessId(target)
        self.fields = None

    @staticmethod
    def text(handle):
        import ctypes
        from ctypes import wintypes

        user = ctypes.windll.user32
        user.SendMessageTimeoutW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                                             wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t))
        user.SendMessageTimeoutW.restype = ctypes.c_size_t
        length = ctypes.c_size_t()
        if not user.SendMessageTimeoutW(handle, 0x000E, 0, 0, 0x0002, 500, ctypes.byref(length)):  # WM_GETTEXTLENGTH
            raise LinkError("Estlcam reagiert nicht (Anzeige nicht lesbar)")
        size = min(int(length.value), 256) + 1
        buffer = ctypes.create_unicode_buffer(size)
        copied = ctypes.c_size_t()
        if not user.SendMessageTimeoutW(handle, 0x000D, size, ctypes.cast(buffer, ctypes.c_void_p).value,
                                        0x0002, 500, ctypes.byref(copied)):  # WM_GETTEXT
            raise LinkError("Estlcam reagiert nicht (Anzeige nicht lesbar)")
        return buffer.value

    def children(self):
        import win32gui

        found = []

        def collect(handle, _):
            if win32gui.IsWindowVisible(handle):
                try:
                    found.append((handle, self.text(handle), win32gui.GetWindowRect(handle)))
                except LinkError:
                    pass
            return True

        win32gui.EnumChildWindows(self.target, collect, None)
        return found

    def check(self):
        import win32gui
        import win32process

        if not win32gui.IsWindow(self.target) or win32process.GetWindowThreadProcessId(self.target) != self.identity:
            raise LinkError("Estlcam-Fenster geschlossen oder gewechselt. Neu verbinden.")

    def read(self):
        import win32gui

        self.check()
        if self.fields is None or not all(win32gui.IsWindow(h) for h in self.fields.values()):
            self.fields = locate(self.children())
            LOG.info("Positionsfelder gefunden: %s", self.fields)
        return {axis: self.text(handle) for axis, handle in self.fields.items()}

    def close(self):
        self.fields = None


class EstlcamDisplay(Attended):
    """Positions come from the display, driving and zeroing is done by the operator in Estlcam."""
    firmware = "Estlcam"
    live_position = True

    def read_display(self):
        with self.lock:
            self._guard()
            try:
                texts = self.transport.read()
                result = tuple(parse_display(texts[axis]) for axis in AXES)
            except Exception:
                LOG.exception("Estlcam-Anzeige nicht lesbar, Sitzung gesperrt")
                self.stop()
                raise
            self.shown = self.last = result
            return result

    def arrived(self, target):
        shown = self.read_display()
        return all(abs(shown[AXES.index(axis)] - value) <= 0.03 for axis, value in target.items())

    def zeroed_at(self, target):
        """Estlcam shows 0 for the axes once the operator has zeroed them."""
        shown = self.read_display()
        if any(abs(shown[AXES.index(axis)]) > 0.03 for axis in target if axis != "Z"):
            raise ValueError("Estlcam zeigt noch nicht X0/Y0. Dort nullen und noch einmal ausrichten.")
        self.wco = tuple(offset + target.get(axis, 0.0) for axis, offset in zip(AXES, self.wco))

    def stable_position(self, tolerance=0.01):
        with self.lock:
            first = self.position()
            time.sleep(0.10)
            second = self.position()
            if math.dist(first, second) > tolerance:
                raise LinkError("Maschine bewegt sich noch. Stillstand abwarten.")
            return second

    def expect_position(self, expected, tolerance=0.03):
        current = self.stable_position()
        if math.dist(current, expected) > max(tolerance, 0.03):
            raise LinkError(f"Maschine hat sich während der Aufnahme bewegt (vorher {expected}, jetzt {current}).")
        return current


def probe_windows(windows, make_reader=Win32FieldReader):
    """Return (client, position, title) of the first window whose position display is readable."""
    failures = []
    for handle, title, _, _ in windows:
        client = EstlcamDisplay(make_reader(handle), title or "(ohne Titel)")
        try:
            return client, client.connect(), client.title
        except LinkError as error:
            LOG.info("Fenster %s · %s: %s", handle, title or "(ohne Titel)", error)
            failures.append(f"{title or '(ohne Titel)'}: {error}")
            client.close()
    raise LinkError("Keine Estlcam-Positionsanzeige gefunden (" + "; ".join(failures) + "). In Estlcam die "
                    "Steuerung mit der X/Y/Z-Anzeige öffnen und die Fräse verbinden.")
