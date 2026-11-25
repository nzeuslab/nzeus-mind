"""
Govee lights over the local network (Govee "LAN API"): fast, no cloud, no API key.

Each light listens for small JSON messages on UDP port 4003:
    {"msg": {"cmd": "turn", "data": {"value": 1}}}     -> on   (0 = off)
    {"msg": {"cmd": "devStatus", "data": {}}}           -> the light answers on port 4002

The list of lights and their IP addresses is read from the NZEUS Stream Deck plugin,
so lights added there work here too.

    lights = GoveeLights()
    lights.toggle()          # any light on -> all off; all off -> all on
"""
import json
import os
import socket
import time
from pathlib import Path

PLUGIN_BIN = Path(os.environ.get("APPDATA", "")) / "Elgato/StreamDeck/Plugins/com.nzeus.monitor.sdPlugin/bin"
CMD_PORT = 4003
REPLY_PORT = 4002


class GoveeLights:
    def __init__(self, include_extras=True):
        lights = json.loads((PLUGIN_BIN / "lights.json").read_text())
        ips = json.loads((PLUGIN_BIN / "lan-devices.json").read_text())
        chosen = lights["group"] + (lights.get("extras", []) if include_extras else [])
        # name -> IP address, only for lights the plugin has found on the network
        self.ips = {d["name"]: ips[d["id"].upper()] for d in chosen if d["id"].upper() in ips}
        self.on = None           # last known state, used if the lights don't answer
        self.local_ip = self._local_ip()

    def _local_ip(self):
        """This PC's address on the lights' network. We must send from it, or Windows may
        push the messages out of another network card (e.g. WSL's) and the lights never hear them."""
        net = next(iter(self.ips.values())).rsplit(".", 1)[0] + "."      # e.g. "192.168.1."
        for addr in socket.gethostbyname_ex(socket.gethostname())[2]:
            if addr.startswith(net):
                return addr
        return ""                # not found: let Windows choose

    def _socket(self, port=0):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # The Stream Deck plugin also listens on 4002, so share the port instead of failing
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

    def power(self, on):
        """Turn every light on (True) or off (False)."""
        with self._socket() as sock:
            for ip in self.ips.values():
                self._send(sock, ip, "turn", {"value": 1 if on else 0})
        self.on = on

    def toggle(self):
        """Any light on -> all off. All off -> all on. Returns the new state."""
        states = self.status()
        if states:
            any_on = any(states.values())
        else:
            any_on = bool(self.on)   # no answers: use what we did last time
        self.power(not any_on)
        return not any_on
