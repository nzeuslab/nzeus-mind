"""
Smart lights: every light the app can reach, whatever the brand, behind one switch.

  found by themselves on your Wi-Fi:  Govee (turn on LAN Control in the Govee app), WiZ, LIFX
  after one setup step:               Philips Hue (press the bridge's button, then Pair),
                                      Home Assistant (address + token; this also covers Matter lights)

Each brand module has the same shape: .brand, .ips {name: address}, status(), power(on, names),
color(r, g, b, names). Lights you untick in the app are kept in the settings as "skip".

    lights = SmartLights(load_settings()["lights"])
    lights.found          -> [("WiZ", "bulb 1A2B"), ("Hue", "Desk"), ...]
    lights.toggle()       -> any on = all off, all off = all on
"""
import threading

from nzeus_mind.govee import GoveeLights
from nzeus_mind.home_assistant import HomeAssistantLights
from nzeus_mind.hue import HueLights
from nzeus_mind.lifx import LifxLights
from nzeus_mind.wiz import WizLights

BRANDS = "Govee, WiZ, LIFX, Hue, Home Assistant (+ Matter)"


def key(brand, name):
    return f"{brand}: {name}"


def _all(jobs):
    """Run each job in its own thread (a slow brand must not hold up the others) and wait for them."""
    threads = [threading.Thread(target=j, daemon=True) for j in jobs]
    for t in threads:
        t.start()
    for t in threads:
        t.join(8)


def default_finders(settings):
    """How to look for each brand, from the lights settings. {brand: function returning lights or None}."""
    finders = {"Govee": GoveeLights.find, "WiZ": WizLights.find, "LIFX": LifxLights.find}
    hue = settings.get("hue") or {}
    if hue.get("ip") and hue.get("key"):
        finders["Hue"] = lambda: HueLights.connect(hue["ip"], hue["key"])
    ha = settings.get("home_assistant") or {}
    if ha.get("url") and ha.get("token"):
        finders["Home Assistant"] = lambda: HomeAssistantLights.connect(ha["url"], ha["token"])
    return finders


class SmartLights:
    def __init__(self, settings=None, finders=None):
        settings = settings or {}
        self.skip = set(settings.get("skip", []))
        self.problems = {}                 # brand -> why it couldn't connect (shown in the app)
        found = {}

        def look(brand, finder):
            try:
                lights = finder()
            except Exception as e:         # one brand failing must never stop the others
                self.problems[brand] = str(e)
                return
            if lights is not None and lights.ips:
                found[brand] = lights

        finders = finders if finders is not None else default_finders(settings)
        _all([lambda b=b, f=f: look(b, f) for b, f in finders.items()])
        self.brands = [found[b] for b in finders if b in found]      # in a fixed order
        self.on = None                     # what we did last, if no light answers

    @property
    def found(self):
        return [(b.brand, name) for b in self.brands for name in b.ips]

    def used(self, brand, name):
        return key(brand, name) not in self.skip

    @property
    def count(self):
        """How many lights the app drives (found and not unticked)."""
        return sum(self.used(b, n) for b, n in self.found)

    def _names(self, b):
        return [n for n in b.ips if self.used(b.brand, n)]

    def status(self):
        """{"Brand: name": on?} for the lights in use that answered."""
        out = {}

        def ask(b):
            for name, on in b.status().items():
                if self.used(b.brand, name):
                    out[key(b.brand, name)] = on
        _all([lambda b=b: ask(b) for b in self.brands])
        return out

    def power(self, on):
        _all([lambda b=b: b.power(on, self._names(b)) for b in self.brands if self._names(b)])
        self.on = on

    def color(self, r, g, b_):
        _all([lambda b=b: b.color(r, g, b_, self._names(b)) for b in self.brands if self._names(b)])

    def toggle(self):
        """Any light on -> all off. All off -> all on. Returns the new state."""
        states = self.status()
        any_on = any(states.values()) if states else bool(self.on)
        self.power(not any_on)
        return not any_on


if __name__ == "__main__":
    # quick check: python -m nzeus_mind.lights  -> lists every light it can reach
    from nzeus_mind.paths import load_settings
    lights = SmartLights(load_settings().get("lights", {}))
    for brand, name in lights.found:
        print(f"{brand:15} {name}")
    for brand, why in lights.problems.items():
        print(f"{brand:15} problem: {why}")
    print(f"{len(lights.found)} found")
