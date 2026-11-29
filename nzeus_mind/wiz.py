"""
WiZ lights (Philips WiZ and the many brands built on WiZ) over the local network: no account, no cloud,
nothing to set up. Each bulb listens for small JSON messages on UDP port 38899 and answers the sender:

    {"method": "registration", ...}               -> every bulb on the network answers (used to find them)
    {"method": "getPilot", "params": {}}          -> {"result": {"state": true, "r": 255, ...}}
    {"method": "setState", "params": {"state": true}}               on / off
    {"method": "setPilot", "params": {"r": 255, "g": 0, "b": 0}}    colour

    lights = WizLights.find()      # None if there are none
"""
import json
import socket
import time

from nzeus_mind.govee import _local_ips

PORT = 38899
# the message the WiZ app itself sends to find bulbs; they answer even though nothing gets registered
FIND = {"method": "registration", "params": {"phoneMac": "AAAAAAAAAAAA", "register": False,
                                             "phoneIp": "1.2.3.4", "id": "1"}}


def _ask(targets, msg, wait, port=PORT, bind_ips=None):
    """Send msg to each target address, collect answers for `wait` s. Returns {ip: answer}.
    One socket per network card, so a broadcast goes out of every card (Windows may pick the wrong one)."""
    answers = {}
    socks = []
    for ip in bind_ips if bind_ips is not None else (_local_ips() or [""]):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            s.bind((ip, 0))
            for t in targets:
                s.sendto(json.dumps(msg).encode(), (t, port))
        except OSError:
            s.close()                      # this card can't reach the network: skip it
            continue
        s.settimeout(0.05)
        socks.append(s)
    end = time.time() + wait
    while socks and time.time() < end:
        for s in socks:
            try:
                data, (ip, _) = s.recvfrom(2048)
                answers[ip] = json.loads(data)
            except (socket.timeout, ValueError):
                pass
            except OSError:
                pass                       # Windows reports "port unreachable" this way: ignore it
    for s in socks:
        s.close()
    return answers


class WizLights:
    brand = "WiZ"

    def __init__(self, ips, port=PORT, bind_ips=None):
        self.ips = ips                     # {name: ip}
        self.port, self.bind_ips = port, bind_ips

    @classmethod
    def find(cls, wait=1.5, target="255.255.255.255", port=PORT, bind_ips=None):
        found = _ask([target], FIND, wait, port, bind_ips)
        ips = {}
        for ip, answer in sorted(found.items()):
            mac = str(answer.get("result", {}).get("mac", ip))
            ips[f"bulb {mac[-4:].upper()}"] = ip
        return cls(ips, port, bind_ips) if ips else None

    def status(self, wait=0.4):
        """{name: on?} for the lights that answered."""
        found = _ask(list(self.ips.values()), {"method": "getPilot", "params": {}}, wait, self.port, self.bind_ips)
        return {name: bool(found[ip].get("result", {}).get("state")) for name, ip in self.ips.items() if ip in found}

    def _send(self, names, msg):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            for name in names:
                try:
                    s.sendto(json.dumps(msg).encode(), (self.ips[name], self.port))
                except OSError:
                    pass

    def power(self, on, names=None):
        self._send(self.ips if names is None else names, {"method": "setState", "params": {"state": bool(on)}})

    def color(self, r, g, b, names=None):
        """Colour the lights that are on (a WiZ bulb would switch itself on for a colour, so ask first)."""
        on = [n for n, state in self.status(0.25).items() if state and (names is None or n in names)]
        self._send(on, {"method": "setPilot", "params": {"r": int(r), "g": int(g), "b": int(b)}})
