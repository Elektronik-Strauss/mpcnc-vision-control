"""Read-only link over the Estlcam position display (Estlcam 11.244 to 13 have no REMOTE)."""
import pytest

from mpcnc_vision.controllers.estlcam_display import EstlcamDisplay, locate, parse_display, probe_windows
from mpcnc_vision.controllers.base import LinkError


class FakeReader:
    def __init__(self, *values):
        self.values = list(values)
        self.closed = False

    def read(self):
        value = self.values[0] if len(self.values) == 1 else self.values.pop(0)
        if isinstance(value, Exception):
            raise value
        return value

    def close(self):
        self.closed = True


V13 = {"X": "-141.90", "Y": "3.17", "Z": "0.00"}
V11 = {"X": "26,47", "Y": "18,09", "Z": "5,00"}


@pytest.mark.parametrize("texts, expected", [(V13, (-141.9, 3.17, 0.0)), (V11, (26.47, 18.09, 5.0))])
def test_reads_both_decimal_styles(texts, expected):
    client = EstlcamDisplay(FakeReader(texts), "Estlcam")
    assert client.connect() == pytest.approx(expected)
    assert client.checked and not client.armed


@pytest.mark.parametrize("text", ["...", "", "abc", "1e400"])
def test_missing_position_locks_session(text):
    client = EstlcamDisplay(FakeReader({**V13, "Y": text}), "Estlcam")
    with pytest.raises(LinkError):
        client.connect()
    assert client.abort.is_set()
    with pytest.raises(LinkError, match="gesperrt"):
        client.position()


def test_operator_drives_and_the_display_is_checked():
    at = lambda x, y: {"X": str(x), "Y": str(y), "Z": "5"}
    reader = FakeReader(at(0, 0))
    client = EstlcamDisplay(reader, "Estlcam")
    client.connect()
    client.arm()
    asked = []

    def operator(request):
        asked.append(request)
        if request["kind"] == "zero":
            reader.values = [at(0, 0)] if len(asked) > 3 else [at(12.35, -3)]
        elif len(asked) > 1:                    # the first time the operator confirms without driving
            reader.values = [at(10, 20)]
        return True

    client.operator = operator
    assert client.move_xy((10, 20), 400) == (10, 20, 5)
    assert [r["note"] != "" for r in asked] == [False, True]
    with pytest.raises(ValueError, match="noch nicht X0/Y0"):
        client.set_work_position((10, 20, 5), {"X": -2.35, "Y": 23})
    for action in (lambda: client.jog("X", 1, 100), lambda: client.zero_axes({"X": 0})):
        with pytest.raises((ValueError, TypeError)):
            action()


def test_motion_during_capture_is_rejected():
    moving = FakeReader(V13, {**V13, "X": "-140.00"})
    client = EstlcamDisplay(moving, "Estlcam")
    with pytest.raises(LinkError, match="bewegt"):
        client.stable_position()


def test_parse_variants():
    assert parse_display(" \u221212,5 mm") == -12.5
    with pytest.raises(LinkError):
        parse_display("1.234,5")


def test_locate_fields_right_of_labels():
    children = [
        (1, "X", (10, 10, 30, 30)), (2, "Y", (10, 40, 30, 60)), (3, "Z", (10, 70, 30, 90)),
        (11, "-141.90", (40, 10, 140, 30)), (12, "3.17", (40, 40, 140, 60)), (13, "0.00", (40, 70, 140, 90)),
        (20, "X", (300, 10, 330, 30)),             # button without number to the right
        (21, "750", (40, 100, 140, 120)),          # feed field, other row
        (22, "Start", (150, 10, 220, 30)),
    ]
    assert locate(children) == {"X": 11, "Y": 12, "Z": 13}
    with pytest.raises(LinkError, match="Z"):
        locate([c for c in children if c[0] != 13])


def test_probe_skips_windows_without_display():
    readers = {1: FakeReader(LinkError("Positionsfeld X im Estlcam-Fenster nicht gefunden")), 2: FakeReader(V13)}
    client, position, title = probe_windows([(1, "Estlcam 13", "Estlcam13.exe", False),
                                             (2, "", "Estlcam13_CNC.exe", False)], readers.__getitem__)
    assert title == "(ohne Titel)" and position == pytest.approx((-141.9, 3.17, 0))
    assert readers[1].closed
    with pytest.raises(LinkError, match="Keine Estlcam-Positionsanzeige"):
        probe_windows([(1, "Estlcam 13", "x", False)], lambda _: FakeReader({**V13, "X": "..."}))
