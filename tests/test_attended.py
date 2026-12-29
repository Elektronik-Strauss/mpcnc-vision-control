"""Other controllers: the operator types positions and drives, the app only asks."""
import pytest

from mpcnc_vision.controllers.attended import Attended


class Operator:
    """Does what the app asks for and keeps the display of an imaginary controller."""

    def __init__(self, *shown):
        self.shown = dict(zip("XYZ", shown))
        self.asked = []
        self.refuse = False

    def __call__(self, request):
        self.asked.append(request["kind"])
        if self.refuse:
            return None
        if request["kind"] == "position":
            return tuple(self.shown.values())
        self.shown.update(request["target"] if request["kind"] != "zero_z" else {})
        if request["kind"] == "zero":
            self.shown.update({axis: 0.0 for axis in request["target"]})
        if request["kind"] == "zero_z":
            self.shown["Z"] -= request["target"]["Z"]
        return True


def session():
    client, operator = Attended(), Operator(10.0, 20.0, 5.0)
    client.operator = operator
    assert client.connect() == (10, 20, 5)
    client.arm()
    return client, operator


def test_position_is_asked_once_per_operation():
    client, operator = session()
    client.stable_position(), client.expect_position((10, 20, 5))
    assert operator.asked == ["position"]
    operator.shown["X"] = 50.0
    client.begin_operation()
    assert client.stable_position()[0] == 50 and operator.asked == ["position"] * 2


def test_moves_are_rounded_to_what_can_be_typed():
    client, operator = session()
    assert client.move_xy((12.3456, 7.891), 400) == pytest.approx((12.35, 7.89, 5))
    assert client.move_xy((12.35, 7.89), 400) and operator.asked.count("move") == 1


def test_zero_moves_the_display_but_not_the_machine_frame():
    client, operator = session()
    client.prepare_relative()
    # the present point shall become X4 Y-6 Z3: zero lies at 6/26, Z at 2
    assert client.set_work_position((10, 20, 5), {"X": 4, "Y": -6, "Z": 3}) == pytest.approx((0, 0, 3))
    assert operator.shown == pytest.approx({"X": 0, "Y": 0, "Z": 3}) and client.zeroed == set("XYZ")
    client.begin_operation()
    assert client.leave_relative() == pytest.approx((6, 26, 5))
    assert client.move_to_work_xy((0, 0), 400) == pytest.approx((6, 26, 5)) and "move" not in operator.asked


def test_cancel_keeps_the_session_and_nothing_moves_by_itself():
    client, operator = session()
    operator.refuse = True
    with pytest.raises(ValueError, match="Abgebrochen"):
        client.move_xy((50, 50), 400)
    assert not client.abort.is_set()
    with pytest.raises(ValueError, match="selbst"):
        client.move_machine("X", 1, None, 100)
    assert not client.can("jog") and not client.can("stream")
