"""
Home Assistant: one connection for almost any light it knows, including Matter lights (Home Assistant
is a Matter controller; Windows apps can't talk Matter themselves). Uses its local web API with a
"long-lived access token" (in Home Assistant: your profile > Security > Long-lived access tokens).

    lights = HomeAssistantLights.connect("http://homeassistant.local:8123", token)   # raises if it can't
"""
import json
import urllib.error
import urllib.request

from nzeus_mind.lang import t

DEFAULT_URL = "http://homeassistant.local:8123"


class HomeAssistantLights:
    brand = "Home Assistant"

    def __init__(self, url, token):
        self.url, self.token = url.rstrip("/"), token
        self.ids = {}                       # {name: entity id, e.g. "light.kitchen"}

    def _call(self, method, path, body=None, timeout=4.0):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data=data, method=method,
                                     headers={"Authorization": f"Bearer {self.token}",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"null")

    def _lights(self):
        """Every light Home Assistant has: [state dicts]."""
        return [s for s in self._call("GET", "/api/states") if s.get("entity_id", "").startswith("light.")]

    @classmethod
    def connect(cls, url, token):
        """Check the address and token, and list the lights. Raises with a plain reason if it can't."""
        ha = cls(url, token)
        try:
            states = ha._lights()
        except urllib.error.HTTPError as e:
            raise RuntimeError(t("Home Assistant said the token is wrong") if e.code == 401 else
                               t("Home Assistant answered with error {code}", code=e.code)) from None
        except (OSError, ValueError):
            raise RuntimeError(t("couldn't reach Home Assistant at {url}", url=url)) from None
        for s in states:
            name = s.get("attributes", {}).get("friendly_name") or s["entity_id"]
            ha.ids[name if name not in ha.ids else s["entity_id"]] = s["entity_id"]
        ha.ids = dict(sorted(ha.ids.items()))
        ha.ips = ha.ids
        return ha

    def status(self, wait=None):
        try:
            on = {s["entity_id"]: s.get("state") == "on" for s in self._lights()}
        except (OSError, ValueError):
            return {}
        return {name: on[eid] for name, eid in self.ids.items() if eid in on}

    def _service(self, service, names, extra=None):
        ids = [self.ids[n] for n in (self.ids if names is None else names)]
        if ids:
            try:
                self._call("POST", f"/api/services/light/{service}", {"entity_id": ids, **(extra or {})})
            except (OSError, ValueError):
                pass

    def power(self, on, names=None):
        self._service("turn_on" if on else "turn_off", names)

    def color(self, r, g, b, names=None):
        """turn_on with a colour would switch a light on, so only colour the ones that are on."""
        on = [n for n, state in self.status().items() if state and (names is None or n in names)]
        self._service("turn_on", on, {"rgb_color": [int(r), int(g), int(b)]})
