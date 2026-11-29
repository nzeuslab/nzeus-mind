"""
LIFX lights over the local network ("LAN protocol"): no account, no cloud, nothing to set up.
Each light listens on UDP port 56700 for small binary messages. Every message starts with the same
36-byte header (little-endian), then its own fields:

    size u16 | protocol 1024 + addressable + tagged u16 | source u32
    target (the light's MAC, or zeros = everyone) 8 bytes | 6 reserved | flags u8 | sequence u8
    8 reserved | message type u16 | 2 reserved

Types used here: GetService 2 -> StateService 3 (finding lights), Light Get 101 -> Light State 107
(name and on/off), Light SetPower 117, Light SetColor 102.

    lights = LifxLights.find()     # None if there are none
"""
import colorsys
import os
import socket
import struct
import time

from nzeus_mind.govee import _local_ips

PORT = 56700
GET_SERVICE, STATE_SERVICE = 2, 3
LIGHT_GET, LIGHT_STATE, SET_COLOR, SET_POWER = 101, 107, 102, 117
SOURCE = int.from_bytes(os.urandom(4), "little") | 1      # our id: lights answer straight back to us


def message(kind, payload=b"", target=b"\0" * 8, sequence=0):
    """One LIFX message: the 36-byte header, then the payload."""
    tagged = 1 if target == b"\0" * 8 else 0               # tagged = "every light, not one"
    protocol = 1024 | (1 << 12) | (tagged << 13)
    header = struct.pack("<HHI", 36 + len(payload), protocol, SOURCE)
    header += struct.pack("<8s6sBB", target, b"\0" * 6, 0, sequence)
    header += struct.pack("<QHH", 0, kind, 0)
    return header + payload


def parse(data):
    """(message type, the light's MAC (8 bytes), payload) or None if it isn't a LIFX message."""
    if len(data) < 36:
        return None
    return struct.unpack_from("<H", data, 32)[0], data[8:16], data[36:]


def _exchange(targets, msg, want, wait, port, bind_ips):
    """Send msg to each address, collect replies of type `want`. Returns {ip: (mac, payload)}."""
    got, socks = {}, []
    for ip in bind_ips if bind_ips is not None else (_local_ips() or [""]):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            s.bind((ip, 0))
            for t in targets:
                s.sendto(msg, (t, port))
        except OSError:
            s.close()
            continue
        s.settimeout(0.05)
        socks.append(s)
    end = time.time() + wait
    while socks and time.time() < end:
        for s in socks:
            try:
                data, (ip, _) = s.recvfrom(1024)
            except OSError:                 # timeout, or Windows' "port unreachable"
                continue
            m = parse(data)
            if m and m[0] == want:
                got[ip] = (m[1], m[2])
    for s in socks:
        s.close()
    return got


class LifxLights:
    brand = "LIFX"

    def __init__(self, ips, port=PORT, bind_ips=None):
        self.ips = ips                      # {name: ip}
        self.port, self.bind_ips = port, bind_ips

    @classmethod
    def find(cls, wait=1.5, target="255.255.255.255", port=PORT, bind_ips=None):
        found = _exchange([target], message(GET_SERVICE), STATE_SERVICE, wait, port, bind_ips)
        if not found:
            return None
        lights = cls({ip: ip for ip in found}, port, bind_ips)
        names = {}
        for ip, (on, label) in lights._states(0.5).items():
            names[label or f"light {ip.rsplit('.', 1)[-1]}"] = ip
        for ip in found:                    # a light that didn't say its name: use its address
            if ip not in names.values():
                names[f"light {ip.rsplit('.', 1)[-1]}"] = ip
        lights.ips = dict(sorted(names.items()))
        return lights

    def _states(self, wait):
        """{ip: (on?, its name)} for the lights that answered."""
        got = _exchange(list(self.ips.values()), message(LIGHT_GET), LIGHT_STATE, wait, self.port, self.bind_ips)
        out = {}
        for ip, (_, payload) in got.items():
            if len(payload) >= 44:
                power = struct.unpack_from("<H", payload, 10)[0]
                label = payload[12:44].split(b"\0")[0].decode("utf-8", "replace").strip()
                out[ip] = (power > 0, label)
        return out

    def status(self, wait=0.4):
        states = self._states(wait)
        return {name: states[ip][0] for name, ip in self.ips.items() if ip in states}

    def _send(self, names, msg):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            for name in names:
                try:
                    s.sendto(msg, (self.ips[name], self.port))
                except OSError:
                    pass

    def power(self, on, names=None):
        self._send(self.ips if names is None else names,
                   message(SET_POWER, struct.pack("<HI", 65535 if on else 0, 300)))

    def color(self, r, g, b, names=None):
        """A LIFX light keeps its own on/off, so a colour never switches one on."""
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        payload = struct.pack("<BHHHHI", 0, int(h * 65535), int(s * 65535), int(v * 65535), 3500, 500)
        self._send(self.ips if names is None else names, message(SET_COLOR, payload))
