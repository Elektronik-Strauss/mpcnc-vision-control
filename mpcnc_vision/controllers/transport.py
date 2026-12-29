"""Line transports: USB serial and network."""
import re
import socket
import threading
import time

from ..i18n import tr

NETWORK = re.compile(r"^(?:(?:tcp|telnet)://)?([\w.-]+|\[[0-9a-fA-F:]+\]):(\d{1,5})/?$")
SCHEME = re.compile(r"^(?:tcp|telnet)://([\w.-]+)/?$")


def network_address(port):
    """(host, port) for "192.168.0.20:23" or "tcp://fluidnc.local", None for a serial port name."""
    text = port.strip()
    match = SCHEME.match(text)
    if match:
        return match.group(1), 23
    match = NETWORK.match(text)
    if match and 0 < int(match.group(2)) < 65536:
        return match.group(1).strip("[]"), int(match.group(2))
    return None


def open_transport(port, baud=115200):
    address = network_address(port)
    return SocketTransport(*address) if address else SerialTransport(port.strip(), baud)


class LineTransport:
    """Bytes in, lines out. Writing is allowed from another thread (STOPP, jog cancel)."""

    def __init__(self):
        self.buffer = b""
        self.write_lock = threading.Lock()

    def _receive(self):
        """New bytes, b"" when none came within a few hundredths of a second."""
        raise NotImplementedError

    def wake(self):
        """Called when the controller stays silent after opening."""

    def readline(self, timeout):
        deadline = time.monotonic() + timeout
        while b"\n" not in self.buffer:
            if time.monotonic() > deadline:
                return None
            self.buffer += self._receive()
        line, _, self.buffer = self.buffer.partition(b"\n")
        return line.decode("ascii", errors="replace").strip()


class SerialTransport(LineTransport):
    """DTR stays low so that opening the port does not reset an Arduino where the USB adapter allows it.
    Whether a reset happened is reported by the greeting."""

    def __init__(self, port, baud=115200):
        import serial  # imported here so tests and the simulator run without pyserial
        super().__init__()
        self.serial = serial.Serial()
        self.serial.port, self.serial.baudrate, self.serial.timeout = port, baud, 0.05
        self.serial.dtr = self.serial.rts = False
        self.serial.open()

    def wake(self):
        """Boards with native USB may stay silent until DTR is set. DTR first: the other order resets an ESP32."""
        self.serial.dtr = True
        self.serial.rts = True

    def write(self, data):
        with self.write_lock:
            self.serial.write(data)
            self.serial.flush()

    def _receive(self):
        return self.serial.read(self.serial.in_waiting or 1)

    def close(self):
        self.serial.close()


class SocketTransport(LineTransport):
    """Raw TCP (telnet port) of FluidNC, grblHAL or a serial bridge such as ser2net or ESP-Link."""

    def __init__(self, host, port, connect_timeout=5.0):
        super().__init__()
        self.socket = socket.create_connection((host, port), timeout=connect_timeout)
        self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.socket.settimeout(0.05)
        self.options = b""

    def write(self, data):
        with self.write_lock:
            self.socket.sendall(data)

    def _receive(self):
        try:
            data = self.socket.recv(4096)
        except (TimeoutError, socket.timeout):
            return b""
        if not data:
            raise OSError(tr("Netzwerkverbindung wurde getrennt"))
        return self._without_options(data)

    def _without_options(self, data):
        """Drop telnet option bytes (IAC command option) that some servers send when connecting."""
        data = self.options + data
        self.options = b""
        out = bytearray()
        index = 0
        while index < len(data):
            if data[index] != 0xFF:
                out.append(data[index])
                index += 1
                continue
            length = 3 if index + 1 < len(data) and 0xFB <= data[index + 1] <= 0xFE else 2
            if index + length > len(data):
                self.options = data[index:]
                break
            index += length
        return bytes(out)

    def close(self):
        self.socket.close()
