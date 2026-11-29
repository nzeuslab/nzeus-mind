"""
Smart lights without real lights: a pretend WiZ bulb, LIFX light, Hue Bridge and Home Assistant run on
this PC (127.0.0.1) and answer the same messages the real ones do. Checks finding, pairing, on/off,
toggle, colour (never switching on a light that's off) and unticked lights.

    .venv\\Scripts\\python.exe tests\\test_lights.py
"""
import json
import socket
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nzeus_mind import hue, lifx  # noqa: E402
from nzeus_mind.home_assistant import HomeAssistantLights  # noqa: E402
from nzeus_mind.lifx import LifxLights  # noqa: E402
from nzeus_mind.lights import SmartLights  # noqa: E402
from nzeus_mind.wiz import WizLights  # noqa: E402

FAILS = []


def check(what, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + what, detail)
    if not ok:
        FAILS.append(what)


def udp_server(handle):
    """A pretend light on 127.0.0.1: handle(data) -> reply bytes or None. Returns its port."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))

    def loop():
        while True:
            data, addr = s.recvfrom(2048)
            reply = handle(data)
            if reply:
                s.sendto(reply, addr)
    threading.Thread(target=loop, daemon=True).start()
    return s.getsockname()[1]


# ---------- pretend WiZ bulb ----------
wiz = {"state": True, "got": []}


def wiz_handle(data):
    m = json.loads(data)
    wiz["got"].append(m)
    if m["method"] == "registration":
        return json.dumps({"method": "registration", "result": {"mac": "a8bb50c41a2b", "success": True}}).encode()
    if m["method"] == "getPilot":
        return json.dumps({"method": "getPilot", "result": {"state": wiz["state"], "r": 0}}).encode()
    if m["method"] == "setState":
        wiz["state"] = m["params"]["state"]
    return None


# ---------- pretend LIFX light ----------
lx = {"power": 0, "got": []}
MAC = bytes.fromhex("d073d5010203") + b"\0\0"


def lifx_handle(data):
    kind, _, payload = lifx.parse(data)
    lx["got"].append(kind)
    if kind == lifx.GET_SERVICE:
        return lifx.message(lifx.STATE_SERVICE, struct.pack("<BI", 1, 56700), MAC)
    if kind == lifx.LIGHT_GET:
        label = b"Shelf".ljust(32, b"\0")
        return lifx.message(lifx.LIGHT_STATE, struct.pack("<HHHHhH32sQ", 0, 0, 65535, 3500, 0, lx["power"], label, 0),
                            MAC)
    if kind == lifx.SET_POWER:
        lx["power"] = struct.unpack_from("<H", payload)[0]
    if kind == lifx.SET_COLOR:
        lx["color"] = struct.unpack_from("<BHHHHI", payload)
    return None


# ---------- pretend Hue Bridge + Home Assistant (web) ----------
web = {"button": False, "hue_puts": [], "ha_calls": [],
       "hue_lights": {"1": {"name": "Desk", "state": {"on": False}}},
       "ha": [{"entity_id": "light.kitchen", "state": "on", "attributes": {"friendly_name": "Kitchen"}},
              {"entity_id": "light.porch", "state": "off", "attributes": {"friendly_name": "Porch (Matter)"}},
              {"entity_id": "switch.fan", "state": "on", "attributes": {}}]}


class Web(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"null")

    def do_POST(self):
        if self.path == "/hue/api":                              # pairing
            self.body()
            self.reply([{"success": {"username": "KEY123"}}] if web["button"] else
                       [{"error": {"type": 101, "description": "link button not pressed"}}])
        elif self.path.startswith("/ha/api/services/light/"):
            if self.headers.get("Authorization") != "Bearer TOKEN":
                return self.reply({}, 401)
            b = self.body()
            web["ha_calls"].append((self.path.rsplit("/", 1)[1], b))
            for s in web["ha"]:
                if s["entity_id"] in b["entity_id"]:
                    s["state"] = "off" if self.path.endswith("turn_off") else "on"
            self.reply([])

    def do_GET(self):
        if self.path == "/hue/api/KEY123/lights":
            self.reply(web["hue_lights"])
        elif self.path.startswith("/hue/api/"):
            self.reply([{"error": {"type": 1, "description": "unauthorized user"}}])
        elif self.path == "/ha/api/states":
            if self.headers.get("Authorization") != "Bearer TOKEN":
                return self.reply({"message": "401: Unauthorized"}, 401)
            self.reply(web["ha"])

    def do_PUT(self):
        lid = self.path.split("/")[-2]
        b = self.body()
        web["hue_puts"].append((lid, b))
        if "on" in b:
            web["hue_lights"][lid]["state"]["on"] = b["on"]
        self.reply([{"success": {}}])


def main():
    wiz_port, lifx_port = udp_server(wiz_handle), udp_server(lifx_handle)
    srv = HTTPServer(("127.0.0.1", 0), Web)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    here = ["127.0.0.1"]

    # --- each brand on its own ---
    w = WizLights.find(0.5, "127.0.0.1", wiz_port, here)
    check("WiZ: found by itself", w is not None and list(w.ips) == ["bulb 1A2B"], str(w and w.ips))
    check("WiZ: reads on/off", w.status() == {"bulb 1A2B": True}, str(w.status()))
    x = LifxLights.find(0.5, "127.0.0.1", lifx_port, here)
    check("LIFX: found, with the name the light reports", x is not None and list(x.ips) == ["Shelf"],
          str(x and x.ips))
    check("LIFX: reads off", x.status() == {"Shelf": False}, str(x.status()))
    try:
        hue.pair("127.0.0.1", base=base + "/hue")
        check("Hue: pairing before the button press says so", False)
    except hue.PressButton:
        check("Hue: pairing before the button press says so", True)
    web["button"] = True
    k = hue.pair("127.0.0.1", base=base + "/hue")
    check("Hue: pairing after the button gives a key", k == "KEY123", str(k))
    try:
        hue.HueLights.connect("127.0.0.1", "OLDKEY", base=base + "/hue")
        check("Hue: a forgotten key says pair again", False)
    except RuntimeError as e:
        check("Hue: a forgotten key says pair again", "pair again" in str(e), str(e))
    try:
        HomeAssistantLights.connect(base + "/ha", "WRONG")
        check("Home Assistant: a wrong token says so", False)
    except RuntimeError as e:
        check("Home Assistant: a wrong token says so", "token" in str(e), str(e))
    try:
        HomeAssistantLights.connect("http://127.0.0.1:9", "TOKEN")
        check("Home Assistant: nothing at the address says so", False)
    except RuntimeError as e:
        check("Home Assistant: nothing at the address says so", "couldn't reach" in str(e), str(e))

    # --- all together, the way the app uses them ---
    finders = {"Govee": lambda: None,                                   # none on this pretend network
               "WiZ": lambda: WizLights.find(0.5, "127.0.0.1", wiz_port, here),
               "LIFX": lambda: LifxLights.find(0.5, "127.0.0.1", lifx_port, here),
               "Hue": lambda: hue.HueLights.connect("127.0.0.1", "KEY123", base=base + "/hue"),
               "Home Assistant": lambda: HomeAssistantLights.connect(base + "/ha", "TOKEN")}
    t = time.time()
    s = SmartLights({}, finders)
    took = time.time() - t
    check("all brands found together", s.found == [("WiZ", "bulb 1A2B"), ("LIFX", "Shelf"), ("Hue", "Desk"),
                                                    ("Home Assistant", "Kitchen"),
                                                    ("Home Assistant", "Porch (Matter)")], str(s.found))
    check("brands are searched at the same time (not one after another)", took < 1.5, f"{took:.1f} s")
    check("only lights from Home Assistant (not its switches)", ("Home Assistant", "fan") not in s.found)

    # colour: lights that are off stay off
    wiz["got"].clear()
    web["ha_calls"].clear()
    web["hue_puts"].clear()
    s.color(255, 0, 0)
    time.sleep(0.2)
    check("colour: WiZ bulb that's on gets it",
          any(m["method"] == "setPilot" and m["params"]["r"] == 255 for m in wiz["got"]))
    ha_on = [c for c in web["ha_calls"] if c[0] == "turn_on"]
    check("colour: Home Assistant colours only the light that's on",
          ha_on and ha_on[0][1]["entity_id"] == ["light.kitchen"] and ha_on[0][1]["rgb_color"] == [255, 0, 0],
          str(web["ha_calls"]))
    check("colour: LIFX gets it but stays off", lx.get("color") is not None and lx["power"] == 0)
    check("colour: Hue gets a colour, not 'on'", web["hue_puts"] and "on" not in web["hue_puts"][0][1],
          str(web["hue_puts"]))

    # toggle: something is on -> everything off; then all on
    new = s.toggle()
    time.sleep(0.2)
    check("toggle: some on -> all off", new is False and wiz["state"] is False and lx["power"] == 0 and
          not web["hue_lights"]["1"]["state"]["on"] and all(x["state"] == "off" for x in web["ha"][:2]),
          f"wiz {wiz['state']} lifx {lx['power']} hue {web['hue_lights']['1']['state']} ha {[x['state'] for x in web['ha']]}")
    new = s.toggle()
    time.sleep(0.2)
    check("toggle: all off -> all on", new is True and wiz["state"] is True and lx["power"] == 65535 and
          web["hue_lights"]["1"]["state"]["on"] and all(x["state"] == "on" for x in web["ha"][:2]))

    # an unticked light is left alone
    s2 = SmartLights({"skip": ["Home Assistant: Porch (Matter)"]}, finders)
    check("unticked: still listed, not counted", ("Home Assistant", "Porch (Matter)") in s2.found and
          s2.count == len(s2.found) - 1, f"{s2.count}/{len(s2.found)}")
    web["ha_calls"].clear()
    s2.power(False)
    time.sleep(0.2)
    off = [c for c in web["ha_calls"] if c[0] == "turn_off"]
    check("unticked: power leaves it alone", off and off[0][1]["entity_id"] == ["light.kitchen"], str(off))

    # one brand failing doesn't stop the others
    def broken():
        raise RuntimeError("couldn't reach Home Assistant at http://nowhere")
    s3 = SmartLights({}, {"WiZ": finders["WiZ"], "Home Assistant": broken})
    check("a failing brand doesn't stop the others", s3.found == [("WiZ", "bulb 1A2B")] and
          "Home Assistant" in s3.problems, f"{s3.found} {s3.problems}")
    s4 = SmartLights({}, {"Govee": lambda: None})
    check("no lights at all = an empty list, no crash", s4.found == [] and s4.count == 0)

    print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
