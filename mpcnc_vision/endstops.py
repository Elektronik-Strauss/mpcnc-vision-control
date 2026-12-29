"""X/Y end switches as a movable reference. No Qt.

The operator slides the switches next to the carriage while the tool stands over X0/Y0. ``teach`` measures
where they trip relative to the work zero, so they never have to sit exactly on 0/0. From then on
``check`` finds steps lost since then, and ``restore`` brings back X0/Y0 after a restart of the controller.

The switches are ordinary inputs here (Pn:X, Pn:Y in the status report). Homing ($H) is not used: it needs a
Z switch or another firmware and would raise an alarm whenever a switch is touched ($21).
``client.switch_side`` says for each axis whether the switch sits on the minus (-1) or the plus side (1).
"""
import logging
import math

from .i18n import tr

AXES = ("X", "Y")
REPEAT = 0.1           # mm, two slow touches must agree
TEACH_REACH = 30.0     # mm searched when teaching
RESTORE_REACH = 800.0  # mm searched when the position is unknown
CHECK_REACH = 30.0     # mm searched beyond the expected place
SLOW_ZONE = 5.0        # mm before the expected place where the fast travel ends
PULL_OFF = 2.0         # mm between switch and parking place: released
FAST, SEARCH, FINE = 800.0, 300.0, 50.0   # mm/min, upper limits
BRAKE = {FAST: 1.0, SEARCH: 0.4, FINE: 0.1}   # mm the carriage may need to stop once the switch trips
LOG = logging.getLogger("endstops")


class SwitchError(ValueError):
    """The switches could not be read reliably. The session stays usable."""


def ready(client, taught=False):
    if client.settings.get(21):
        raise SwitchError(tr("Der Endschalter-Alarm der Steuerung ist an. $21=0 einstellen und neu verbinden."))
    if not client.armed:
        raise SwitchError(tr("Erst rechts „Fahren freigeben“ drücken"))
    if taught and set(client.switches) != set(AXES):
        raise SwitchError(tr("Endschalter erst einlernen"))


def speed(client, axis, limit):
    """Feed for travel towards a switch: slow enough to stop in time with the acceleration set in GRBL."""
    acceleration = client.settings.get(120 + AXES.index(axis)) or 10.0
    return max(20.0, round(min(limit, 60 * math.sqrt(2 * acceleration * BRAKE[limit])), 1))


def _free(client, axis):
    """Leave a pressed switch and go 1 mm further."""
    away = -client.switch_side[axis]
    if client.seek(axis, away, 6.0, SEARCH, pressed=False) is None:
        raise SwitchError(tr("Endschalter {} bleibt gedrückt. Klemmt er, oder ist es ein Öffner? Dann $5 umstellen.").format(
                             axis))
    client.jog_step({axis: float(away)}, SEARCH)


def _touch(client, axis, reach, expected=None):
    """Machine position where the switch trips. Ends PULL_OFF beside the released switch."""
    index, side = AXES.index(axis), client.switch_side[axis]
    here = client.report()
    if axis in here["pins"]:
        _free(client, axis)
    else:
        if expected is not None:
            # Watched all the way: after lost steps the real carriage may be much closer to the switch.
            way = (expected - here["machine"][index]) * side - SLOW_ZONE
            if way > 0:
                found = client.seek(axis, side, way, speed(client, axis, FAST))
            else:
                found = None
            reach = max((expected - client.report()["machine"][index]) * side, 0.0) + CHECK_REACH
        else:
            found = None
        if found is None and client.seek(axis, side, reach, speed(client, axis, SEARCH)) is None:
            raise SwitchError(tr("Endschalter {} auf {:.0f} mm nicht gefunden. Angeschlossen, verschoben, oder "
                                 "sind viele Schritte verloren?").format(axis, reach))
        _free(client, axis)
    places = []
    for _ in range(2):
        place = client.seek(axis, side, 6.0, speed(client, axis, FINE))
        if place is None:
            raise SwitchError(tr("Endschalter {} beim langsamen Antasten nicht wiedergefunden.").format(axis))
        places.append(place[index])
        _free(client, axis)
    if abs(places[0] - places[1]) > REPEAT:
        raise SwitchError(tr("Endschalter {} schaltet ungenau ({:.2f} mm Unterschied). Sitzt er fest?").format(
                             axis, abs(places[0] - places[1])))
    middle = sum(places) / 2
    rest = middle - side * PULL_OFF - client.report()["machine"][index]
    if -side * rest > 0.01:
        client.jog_step({axis: rest}, SEARCH)
    LOG.info("Endschalter %s bei Maschine %.3f (%.3f / %.3f)", axis, middle, *places)
    return middle


def _rise(client, height):
    """Z up to at least ``height`` above Z0, if Z0 is known. Never down."""
    if "Z" in client.zeroed:
        rise = height - client.report()["work"][2]
        if rise > 0.01:
            client.jog_step({"Z": rise}, 400.0)


def teach(client, height):
    """Measure the switches next to the head. Returns their work coordinates {"X": …, "Y": …}."""
    ready(client)
    with client.lock:
        if not set(AXES) <= client.zeroed:
            raise SwitchError(tr("Erst X und Y nullen, dann die Endschalter einlernen"))
        _rise(client, height)
        found = {axis: _touch(client, axis, TEACH_REACH) for axis in AXES}
        client.switches = {axis: found[axis] - client.wco[i] for i, axis in enumerate(AXES)}
        LOG.info("Endschalter eingelernt: %s", client.switches)
        return dict(client.switches)


def check(client, height):
    """Touch both switches again. Returns how far they are from the taught place {"X": …, "Y": …}."""
    ready(client, taught=True)
    with client.lock:
        if not set(AXES) <= client.zeroed:
            raise SwitchError(tr("X und Y sind nicht genullt"))
        _rise(client, height)
        result = {}
        for index, axis in enumerate(AXES):
            expected = client.wco[index] + client.switches[axis]
            result[axis] = _touch(client, axis, CHECK_REACH, expected) - expected
        LOG.info("Endschalter geprüft: Abweichung %s", result)
        return result


def restore(client):
    """Position unknown (restart, alarm, lost steps): find both switches and set X0/Y0 from them."""
    ready(client, taught=True)
    with client.lock:
        taught = dict(client.switches)
        found = {axis: _touch(client, axis, RESTORE_REACH) for axis in AXES}
        machine = client.report()["machine"]
        client.zero_axes({axis: machine[i] - found[axis] + taught[axis] for i, axis in enumerate(AXES)})
        client.switches = taught          # zero_axes forgets them, here they are what the zero comes from
        LOG.info("X0/Y0 aus den Endschaltern gesetzt")
        return client.position()


def lost(deviation, tolerance=0.3):
    """A stepper that slips loses whole groups of steps, usually clearly more than the tolerance."""
    return any(abs(value) > tolerance for value in deviation.values())


def crossing(client, summary, allowed=1.0):
    """Axes in which the program runs more than ``allowed`` mm past the point where the switch trips."""
    result = {}
    for axis, place in client.switches.items():
        depth = place - summary[f"MIN {axis}"] if client.switch_side[axis] < 0 else summary[f"MAX {axis}"] - place
        if depth > allowed:
            result[axis] = depth
    return result
