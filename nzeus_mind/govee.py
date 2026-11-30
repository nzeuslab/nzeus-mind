"""
Govee lights over the local network (Govee "LAN API"): fast, no cloud, no API key.
Turn on "LAN Control" for each light in the Govee Home app first.

Each light listens for small JSON messages on UDP port 4003:
    {"msg": {"cmd": "turn", "data": {"value": 1}}}     -> on   (0 = off)
    {"msg": {"cmd": "devStatus", "data": {}}}           -> the light answers on port 4002

Which lights? The first of these that exists is used:
  1. govee_lights.local.json next to the app: {"Desk lamp": "192.168.1.50", ...}   (your own list)
  2. the NZEUS Stream Deck plugin's light list (if that plugin is installed)
  3. otherwise the lights are found automatically: a "scan" message to the LAN API's
     multicast address, and every light with LAN Control on answers with its IP

    lights = GoveeLights()
    lights.toggle()          # any light on -> all off; all off -> all on
"""
import json
import os
import socket
import time
from pathlib import Path

from nzeus_mind.lang import t

LIGHTS_FILE = Path(__file__).resolve().parent.parent / "govee_lights.local.json"
PLUGIN_BIN = Path(os.environ.get("APPDATA", "")) / "Elgato/StreamDeck/Plugins/com.nzeus.monitor.sdPlugin/bin"
SCAN_ADDR = ("239.255.255.250", 4001)   # Govee LAN API: lights listen here for "scan"
CMD_PORT = 4003
REPLY_PORT = 4002


def _local_ips():
    """This PC's IPv4 addresses (one per network card)."""
    return [a for a in socket.gethostbyname_ex(socket.gethostname())[2] if not a.startswith("127.")]


def scan(wait=1.5):
    """Find Govee lights on the network. Returns {name: ip}. Lights need LAN Control turned on."""
    found = {}
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # other Govee apps may listen on 4002 too
    rx.bind(("", REPLY_PORT))
    rx.settimeout(0.1)
    msg = json.dumps({"msg": {"cmd": "scan", "data": {"account_topic": "reserve"}}}).encode()
    with rx:
        # ask on every network card: Windows may otherwise send the scan out of the wrong one (e.g. WSL's)
        for ip in _local_ips():
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tx:
                tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
                tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
                try:
                    tx.sendto(msg, SCAN_ADDR)
                except OSError:
                    pass         # that card can't reach the network: skip it
        end = time.time() + wait
        while time.time() < end:
            try:
                data, _ = rx.recvfrom(2048)
            except socket.timeout:
                continue
            d = json.loads(data).get("msg", {}).get("data", {})
            if d.get("ip"):
                name = f"{d.get('sku', 'Govee')} {d.get('device', '')[-5:]}".strip()
                found[name] = d["ip"]
    return found


def _known_lights(include_extras):
    """Lights from a list on this PC (1 or 2 above), or None if there isn't one."""
    if LIGHTS_FILE.exists():
        return json.loads(LIGHTS_FILE.read_text(encoding="utf-8"))
    if (PLUGIN_BIN / "lights.json").exists():
        lights = json.loads((PLUGIN_BIN / "lights.json").read_text())
        ips = json.loads((PLUGIN_BIN / "lan-devices.json").read_text())
        chosen = lights["group"] + (lights.get("extras", []) if include_extras else [])
        # name -> IP address, only for lights the plugin has found on the network
        return {d["name"]: ips[d["id"].upper()] for d in chosen if d["id"].upper() in ips}
    return None


class GoveeLights:
    brand = "Govee"

    @classmethod
    def find(cls):
        """The Govee lights, or None if there are none (the other brands work the same way)."""
        try:
            return cls()
        except (RuntimeError, OSError, ValueError):
            return None

    def __init__(self, include_extras=True):
        self.ips = _known_lights(include_extras)
        if self.ips is None:
            self.ips = scan()
        if not self.ips:
            raise RuntimeError(t("no Govee lights found (turn on LAN Control in the Govee Home app)"))
        self.on = None           # last known state, used if the lights don't answer
        self.local_ip = self._local_ip()

    def _local_ip(self):
        """This PC's address on the lights' network. We must send from it, or Windows may
        push the messages out of another network card (e.g. WSL's) and the lights never hear them."""
        net = next(iter(self.ips.values())).rsplit(".", 1)[0] + "."      # e.g. "192.168.1."
        for addr in _local_ips():
            if addr.startswith(net):
                return addr
        return ""                # not found: let Windows choose

    def _socket(self, port=0):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Other Govee apps (e.g. a Stream Deck plugin) may also listen on 4002, so share the port instead of failing
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.local_ip, port))
        return sock

    def _send(self, sock, ip, cmd, data):
        msg = json.dumps({"msg": {"cmd": cmd, "data": data}}).encode()
        sock.sendto(msg, (ip, CMD_PORT))

    def status(self, wait=0.4):
        """Ask every light if it's on. Returns {name: True/False} for the ones that answered."""
        by_ip = {ip: name for name, ip in self.ips.items()}
        found = {}
        try:
            sock = self._socket(REPLY_PORT)
        except OSError:
            return found         # port not available: caller falls back to the remembered state
        with sock:
            sock.settimeout(0.05)
            for ip in self.ips.values():
                self._send(sock, ip, "devStatus", {})
            end = time.time() + wait
            while time.time() < end:
                try:
                    data, (ip, _) = sock.recvfrom(2048)
                except socket.timeout:
                    continue
                msg = json.loads(data).get("msg", {})
                if msg.get("cmd") == "devStatus" and ip in by_ip:
                    found[by_ip[ip]] = msg["data"].get("onOff") == 1
        return found

    def power(self, on, names=None):
        """Turn the lights on (True) or off (False): every one, or just the names given."""
        with self._socket() as sock:
            for name in (self.ips if names is None else names):
                self._send(sock, self.ips[name], "turn", {"value": 1 if on else 0})
        self.on = on

    def color(self, r, g, b, names=None):
        """Set the lights to one colour (0-255 each). Lights that are off stay off."""
        rgb = {"r": int(r), "g": int(g), "b": int(b)}
        with self._socket() as sock:
            for name in (self.ips if names is None else names):
                self._send(sock, self.ips[name], "colorwc", {"color": rgb, "colorTemInKelvin": 0})

    def toggle(self):
        """Any light on -> all off. All off -> all on. Returns the new state."""
        states = self.status()
        if states:
            any_on = any(states.values())
        else:
            any_on = bool(self.on)   # no answers: use what we did last time
        self.power(not any_on)
        return not any_on


if __name__ == "__main__":
    # quick check: python -m nzeus_mind.govee  -> lists the lights it can reach
    print(GoveeLights().ips)
