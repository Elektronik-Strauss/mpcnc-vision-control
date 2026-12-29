"""Network connection, address formats and controllers that need DTR."""
import socket
import threading

import pytest

from mpcnc_vision.controllers.grbl import Grbl
from mpcnc_vision.controllers.grbl_sim import GrblSimulator
from mpcnc_vision.controllers.transport import SocketTransport, network_address


@pytest.mark.parametrize("text, address", [
    ("192.168.0.20:23", ("192.168.0.20", 23)), ("fluidnc.local:23", ("fluidnc.local", 23)),
    ("tcp://fluidnc.local", ("fluidnc.local", 23)), ("telnet://10.0.0.2:8080/", ("10.0.0.2", 8080)),
    ("[::1]:23", ("::1", 23)), ("COM3", None), ("/dev/ttyUSB0", None), ("/dev/cu.usbmodem1", None), ("", None)])
def test_address(text, address):
    assert network_address(text) == address


def test_lines_over_the_network_without_telnet_options():
    server = socket.create_server(("127.0.0.1", 0))
    received = []

    def serve():
        connection, _ = server.accept()
        with connection:
            connection.sendall(b"\xff\xfb\x01\xff")          # an option, and the first half of another
            received.append(connection.recv(100))
            connection.sendall(b"\xfd\x03<Idle>\r\nok\r\n")

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    transport = SocketTransport("127.0.0.1", server.getsockname()[1])
    assert transport.readline(0.1) is None
    transport.write(b"?")
    assert transport.readline(2) == "<Idle>" and transport.readline(2) == "ok"
    thread.join(2)
    assert received == [b"?"]
    with pytest.raises(OSError):
        transport.readline(1)
    transport.close()
    server.close()


def test_board_that_is_silent_until_woken():
    class NativeUsb(GrblSimulator):
        awake = False

        def write(self, data):
            if self.awake:
                super().write(data)

        def wake(self):
            self.awake = True

    simulator = NativeUsb()
    client = Grbl(simulator, "sim", timeout=0.3)
    client.connect()
    assert simulator.awake and client.checked
