"""
Send live signals to other programs over OSC (Open Sound Control): a simple message format that
TouchDesigner, Unity, Unreal, Max/MSP, Pure Data, Processing, Resolume and many others understand.
The messages go over your own network (UDP), by default to this same PC: 127.0.0.1, port 9000.

What NZEUS Mind sends (10 times a second, while connected):
    /nzeus/bite        float  bite strength (x your resting level; a bite is ~4+)
    /nzeus/click       int    total clicks, sent at each double bite
    /nzeus/relax       float  0-1 relax level (after calibrating)
    /nzeus/heart       float  heart rate in bpm (when the pulse is clear)
    /nzeus/bands       5 floats  share of delta, theta, alpha, beta, gamma (add up to 1)
    /nzeus/head        2 floats  head tilt sideways, forward (g)
    /nzeus/gesture     string    tilt-left / tilt-right / nod / look-up, sent when one happens
    /nzeus/battery     float  battery %

Written by hand (no extra library): an OSC message is the address, a list of types, then the
values, each padded to a multiple of 4 bytes, numbers in "big-endian" byte order.
"""
import socket
import struct

DEFAULT_HOST, DEFAULT_PORT = "127.0.0.1", 9000


def _pad(b):
    """OSC strings end with a zero byte and are padded with zeros to a multiple of 4 bytes."""
    b += b"\0"
    return b + b"\0" * (-len(b) % 4)


def message(address, *values):
    """Build one OSC message, e.g. message('/nzeus/relax', 0.7)."""
    types, data = ",", b""
    for v in values:
        if isinstance(v, bool) or isinstance(v, int):
            types += "i"
            data += struct.pack(">i", int(v))
        elif isinstance(v, float):
            types += "f"
            data += struct.pack(">f", v)
        else:
            types += "s"
            data += _pad(str(v).encode("utf-8"))
    return _pad(address.encode()) + _pad(types.encode()) + data


def parse(packet):
    """Read one OSC message back: (address, [values]). Used by the tests and the 'listen' check."""
    def read_str(i):
        end = packet.index(b"\0", i)
        s = packet[i:end].decode("utf-8")
        return s, end + 1 + (-(end + 1 - i) % 4)
    address, i = read_str(0)
    types, i = read_str(i)
    values = []
    for t in types[1:]:
        if t == "i":
            values.append(struct.unpack(">i", packet[i:i + 4])[0])
            i += 4
        elif t == "f":
            values.append(struct.unpack(">f", packet[i:i + 4])[0])
            i += 4
        elif t == "s":
            s, i = read_str(i)
            values.append(s)
    return address, values


class OscSender:
    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT):
        self.target = (host, int(port))
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.errors = 0
        self.sent = 0                      # messages sent so far (the app shows messages per second)

    def send(self, address, *values):
        """Send one message. Never raises: a program that isn't listening must not stop the app."""
        try:
            self.sock.sendto(message(address, *values), self.target)
            self.sent += 1
        except OSError:
            self.errors += 1

    def close(self):
        self.sock.close()


def listen(port=DEFAULT_PORT, seconds=10):
    """Print what arrives (to check the app is sending):  python -m nzeus_mind.osc"""
    import time
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", port))
    s.settimeout(0.5)
    end = time.time() + seconds
    print(f"Listening on port {port} for {seconds} s...")
    while time.time() < end:
        try:
            print(*parse(s.recv(4096)))
        except socket.timeout:
            pass


if __name__ == "__main__":
    listen()
