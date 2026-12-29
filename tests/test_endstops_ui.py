"""End switches on the sender page: teach, check after the program, bring X0/Y0 back."""
from PySide6.QtWidgets import QMessageBox
import pytest

from test_sender_ui import confirm_and_start, spin, window, zero  # noqa: F401


@pytest.fixture
def taught(window):  # noqa: F811
    window.link.transport.switches = {"X": 98.5, "Y": 98.8}
    zero(window)
    page = window.sender_page
    page.teach_switches()
    spin(lambda: window.job is None and not page.touching, 25)
    page.refresh()
    assert page.switch_config["offset"]["X"] == pytest.approx(-1.5, abs=0.05) and not page.alert
    return window


def test_program_then_check_then_loss_then_zero_back(taught):
    page, simulator = taught.sender_page, taught.link.transport
    confirm_and_start(page)
    spin(lambda: page.touching, 15)
    page.refresh()
    assert any("angefahren" in text for text in page.problems()[0])       # no start while travelling
    spin(lambda: not page.touching, 25)
    assert "kein Schrittverlust" in taught.footer.text() and not page.alert
    page.refresh()
    assert page.state.text().startswith("BEREIT")

    simulator.lost["X"] = 0.8
    page.check_switches()
    spin(lambda: bool(page.alert), 25)
    assert "Schrittverlust" in page.alert and not taught.link.zeroed
    page.clear_alert()
    page.refresh()
    assert page.switch_go.text().startswith("X0/Y0")
    page.switch_seen.clear()
    with pytest.raises(ValueError, match="von Hand"):
        page.use_switches()
    page.switch_seen |= {"X", "Y"}
    page.use_switches()
    spin(lambda: not page.touching, 25)
    assert taught.link.zeroed == {"X", "Y"}
    assert taught.link.wco[0] + 0.8 == pytest.approx(100, abs=0.05)


def test_stored_for_next_connection_and_dropped_after_new_zero(taught):
    page, client = taught.sender_page, taught.link
    offset = dict(client.switches)
    page.switch_client, client.switches = None, {}              # as after connecting again
    page.sync_switches()
    assert client.switches == offset
    zero(taught)
    page.sync_switches()
    assert page.switch_config["offset"] is None and not client.switches
    page.refresh()
    assert not page.switch_go.isEnabled() and "neu genullt" in page.switch_state.text()


def test_program_past_the_switch_warns(taught):
    page = taught.sender_page
    taught.link.switches["X"] = 3.0
    page.refresh()
    assert any("über den Endschalter" in text for text in page.problems()[1])
