"""
Philips Hue lights, through the Hue Bridge on your network (its local "v1" web API, no cloud needed to
control them). The bridge only obeys apps it knows, so once you press the round button on the bridge
and then Pair, it gives this app a key ("username") that we keep in the settings.

    find_bridges()                     -> ["192.168.1.20"]   (asks Philips' finder, needs internet once)
    pair("192.168.1.20")               -> the key, or raises PressButton if the button wasn't pressed
    HueLights.connect(ip, key)         -> the lights, or None
"""
import colorsys
import json
import urllib.request

from nzeus_mind.lang import t

FINDER = "https://discovery.meethue.com/"


class PressButton(Exception):
    """The bridge said: press my round button first (then pair again within 30 s)."""


def _call(method, url, body=None, timeout=3.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def find_bridges(timeout=4.0):
    """The Hue Bridges on your network, from Philips' finder (the bridge reports its address there)."""
    try:
        return [b["internalipaddress"] for b in _call("GET", FINDER, timeout=timeout) if b.get("internalipaddress")]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def pair(ip, base=None):
    """Ask the bridge for a key. Works only within 30 s after its round button was pressed."""
    answer = _call("POST", f"{base or 'http://' + ip}/api", {"devicetype": "nzeus_mind#pc"})
    for item in answer or []:
        if "success" in item:
            return item["success"]["username"]
        if item.get("error", {}).get("type") == 101:      # 101 = "link button not pressed"
            raise PressButton()
        if "error" in item:
            raise RuntimeError(item["error"].get("description", "the bridge said no"))
    raise RuntimeError("the bridge didn't answer as expected")


class HueLights:
    brand = "Hue"

    def __init__(self, base, lights):
        self.base = base                    # http://<bridge>/api/<key>
        self.ids = lights                   # {name: light id on the bridge}
        self.ips = lights                   # (same name as the other brands use for "the lights")

    @classmethod
    def connect(cls, ip, key, base=None):
        b = f"{base or 'http://' + ip}/api/{key}"
        try:
            got = _call("GET", f"{b}/lights")
        except (OSError, ValueError):
            raise RuntimeError(t("couldn't reach the Hue Bridge at {ip}", ip=ip)) from None
        if not isinstance(got, dict):       # a list = an error, e.g. the key was removed from the bridge
            raise RuntimeError(t("the Hue Bridge doesn't know this app any more: pair again"))
        lights = {}
        for lid, info in got.items():
            name = info.get("name") or f"light {lid}"
            lights[name if name not in lights else f"{name} ({lid})"] = lid
        return cls(b, dict(sorted(lights.items()))) if lights else None

    def status(self, wait=None):
        try:
            got = _call("GET", f"{self.base}/lights")
        except (OSError, ValueError):
            return {}
        return {name: bool(got.get(lid, {}).get("state", {}).get("on")) for name, lid in self.ids.items()
                if lid in got}

    def _put(self, names, state):
        for name in (self.ids if names is None else names):
            try:
                _call("PUT", f"{self.base}/lights/{self.ids[name]}/state", state)
            except (OSError, ValueError):
                pass

    def power(self, on, names=None):
        self._put(names, {"on": bool(on)})

    def color(self, r, g, b, names=None):
        """The bridge ignores a colour for a light that's off, so this never switches one on."""
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        self._put(names, {"hue": int(h * 65535), "sat": int(s * 254), "bri": max(1, int(v * 254))})
