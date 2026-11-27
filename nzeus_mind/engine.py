"""
The NZEUS Mind engine: everything that happens behind the app window.

It runs in its own background thread so the window never freezes:
    connect -> every 0.1 s: read the headset, save the data, run the jaw switch,
               and every 0.5 s the relax meter (+ light colours).
The window only reads the engine's public values (state, strength, relax...) and
calls its methods (connect, calibrate_jaw, ...). Messages for the user go to `log`.
"""
import queue
import threading
import time
import winsound

import nzeus_mind.jaw as jaw_settings
from nzeus_mind.actions import make_action
from nzeus_mind.colors import relax_color
from nzeus_mind.device import JAW_SENSORS, RELAX_SENSORS, Headset, battery_warning, pick_two
from nzeus_mind.device import label as device_label
from nzeus_mind.jaw import JawDetector
from nzeus_mind.recorder import SessionRecorder
from nzeus_mind.relax import RelaxMeter, WINDOW as RELAX_WINDOW

TICK = 0.1                 # seconds between headset reads
RELAX_EVERY = 0.5          # seconds between relax readings
LIGHT_EVERY = 1.0          # seconds between light colour changes
JAW_CAL_SECONDS = 5
RELAX_CAL_SECONDS = 20


class Engine:
    def __init__(self):
        self.log = queue.Queue()          # text messages for the window
        self.state = "disconnected"       # disconnected / connecting / running / calibrating
        self.instruction = ""             # what the user should do right now (during calibration)
        self.headset_name = ""
        self.battery = None

        # Jaw switch
        self.jaw_enabled = True
        self.jaw = None                   # JawDetector once calibrated
        self.strength = 0.0
        self.biting = False
        self.clicks = 0
        self.action = make_action("beep")
        self.last_action = ""

        # Relax meter
        self.relax_enabled = True
        self.relax = None                 # RelaxMeter once calibrated
        self.relax_score = None
        self.relax_rise = None
        self.drive_lights = False
        self._lights = None

        self._hs = None
        self._rec = None
        self._thread = None
        self._stop = threading.Event()
        self._task = None                 # calibration request for the background thread

    # ---------- called by the window ----------

    def say(self, text):
        self.log.put(time.strftime("%H:%M:%S  ") + text)

    def connect(self, headset="muse-athena", address=""):
        if self.state != "disconnected":
            return
        self.state = "connecting"
        self.headset_name = headset
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, args=(headset, address), daemon=True)
        self._thread.start()

    def disconnect(self):
        self._stop.set()

    def set_action(self, spec):
        try:
            self.action = make_action(spec)
            self.say(f"Double bite will now: {self.action.label}")
        except Exception as e:
            self.say(f"Can't use action '{spec}': {e}")

    def set_drive_lights(self, on):
        if on and self._lights is None:
            try:
                from nzeus_mind.govee import GoveeLights
                self._lights = GoveeLights()
            except Exception as e:
                self.say(f"Lights not available: {e}")
                return False
        self.drive_lights = on
        return True

    def calibrate_jaw(self):
        if self.state == "running":
            self._task = "jaw"

    def calibrate_relax(self):
        if self.state == "running":
            self._task = "relax"

    def mark(self, label):
        """User feedback: 'false_click' or 'missed'."""
        if self._rec:
            self._rec.event(label, "user button")
        self.say("Noted: that click was a mistake." if label == "false_click" else "Noted: a double bite was missed.")

    # ---------- background thread ----------

    def _run(self, headset, address=""):
        try:
            self.say(f"Connecting to {device_label(headset)}" + (f" ({address})" if address else "") + " ...")
            hs = Headset(headset, address=address or None)
            hs.connect()
            self._hs = hs
            self.say(f"Sensors: {', '.join(hs.eeg_names)}" + ("" if hs.has_motion else "  (no motion sensor)"))
            self._jaw_ch = pick_two(hs, JAW_SENSORS)
            self._relax_ch = pick_two(hs, RELAX_SENSORS)
            settings = {k: getattr(jaw_settings, k) for k in
                        ["THRESHOLD", "RELEASE", "PEAK_DROP", "REARM", "MIN_BITE", "MAX_BITE",
                         "DOUBLE_WINDOW", "QUIET_BEFORE", "QUIET_AFTER", "LOCKOUT", "LAST"]}
            settings.update(jaw_channels=self._jaw_ch, relax_channels=self._relax_ch)
            self._rec = SessionRecorder("app", hs, settings)
            self._battery_warned = None       # last battery warning said ('low' / 'empty')
            self.state = "running"
            self.say(f"Connected. Recording to {self._rec.folder.name}")
            self.say("Next: press 'Calibrate' on each card.")
            self._loop()
        except Exception as e:
            self.say(f"Connection problem: {e}")
        finally:
            if self._hs:
                self._hs.close()
            if self._rec:
                self._rec.close()
                self.say("Session saved.")
            self._hs = self._rec = None
            self.jaw = self.relax = None
            self.relax_score, self.strength, self.battery = None, 0.0, None
            self.state = "disconnected"
            self.instruction = ""
            self.say("Disconnected.")

    def _read(self):
        """Read new headset data, save it, update the battery (and warn once when it gets low)."""
        new = self._hs.poll()
        self._rec.add_data(new)
        self.battery = self._hs.battery(new)
        warn = battery_warning(self.battery)
        if warn and warn != self._battery_warned:
            self._battery_warned = warn
            if warn == "low":
                self.say(f"Battery low ({self.battery:.0f} %): charge the headset soon.")
            else:
                self.say(f"Battery almost empty ({self.battery:.0f} %): it will switch off any minute. Charge it now.")
            winsound.Beep(660, 150)

    def _wait(self, seconds, collect=None, channels=None, length=1.0, every=TICK):
        """Keep reading for `seconds`; optionally collect windows. Returns the windows."""
        out, end = [], time.time() + seconds
        while time.time() < end and not self._stop.is_set():
            time.sleep(every)
            self._read()
            if collect is not None:
                out.append(self._hs.latest_eeg(channels, length))
            self.instruction = self.instruction.split(" - ")[0] + f" - {int(end - time.time()) + 1} s"
        return out

    def _calibrate_jaw(self):
        self.state = "calibrating"
        self.instruction = "Relax your face and jaw"
        self._rec.event("jaw_cal_start")
        rest = self._wait(JAW_CAL_SECONDS, collect=True, channels=self._jaw_ch, length=1.0)
        if self._stop.is_set():
            return
        det = JawDetector(self._hs.sample_rate)
        det.calibrate(rest)
        self.jaw = det
        self._rec.event("jaw_cal_end", f"rest_level_uV={det.rest_level:.2f}")
        self.say(f"Jaw switch ready (rest level {det.rest_level:.1f} uV). Double bite = {self.action.label}.")
        winsound.Beep(1000, 120)

    def _calibrate_relax(self):
        self.state = "calibrating"
        self.instruction = "Eyes OPEN, look at one spot"
        self._wait(RELAX_WINDOW)                       # make sure a full window exists
        self._rec.event("relax_cal_open")
        open_w = self._wait(RELAX_CAL_SECONDS, collect=True, channels=self._relax_ch,
                            length=RELAX_WINDOW, every=RELAX_EVERY)
        self.instruction = "Eyes CLOSED, relax (2 beeps = open)"
        winsound.Beep(800, 300)
        self._wait(1.0)
        self._rec.event("relax_cal_closed")
        closed_w = self._wait(RELAX_CAL_SECONDS, collect=True, channels=self._relax_ch,
                              length=RELAX_WINDOW, every=RELAX_EVERY)
        winsound.Beep(1000, 150)
        winsound.Beep(1000, 150)
        if self._stop.is_set():
            return
        meter = RelaxMeter(self._hs.sample_rate)
        self.relax_rise = meter.calibrate(open_w, closed_w)
        self.relax = meter
        self._rec.note("relax_calibration", {"low": meter.low, "high": meter.high, "rise_x": self.relax_rise})
        self._rec.event("relax_cal_end", f"rise_x={self.relax_rise:.2f}")
        tip = "" if self.relax_rise >= 1.2 else " (small - check the band sits snugly behind your ears)"
        self.say(f"Relax meter ready: your alpha rises x{self.relax_rise:.1f} with eyes closed{tip}.")

    def _loop(self):
        last_relax = last_light = 0.0
        last_rgb = None
        t0 = time.time()
        while not self._stop.is_set():
            if self._task:
                task, self._task = self._task, None
                (self._calibrate_jaw if task == "jaw" else self._calibrate_relax)()
                self.state, self.instruction = "running", ""
                continue

            time.sleep(TICK)
            self._read()
            now = time.time()

            if self.jaw and self.jaw_enabled:
                self.strength, events = self.jaw.update(self._hs.latest_eeg(self._jaw_ch, 1.0), now - t0)
                self.biting = self.jaw.biting
                self._rec.strength(self.strength, self.biting)
                for e in events:
                    self._rec.event("click" if e == "double" else e, f"strength={self.strength:.2f}")
                if "double" in events:
                    self.clicks += 1
                    threading.Thread(target=self._do_action, daemon=True).start()

            if self.relax and self.relax_enabled and now - last_relax >= RELAX_EVERY:
                last_relax = now
                score = self.relax.update(self._hs.latest_eeg(self._relax_ch, RELAX_WINDOW))
                if score is not None:
                    self.relax_score = score
                    self._rec.event("relax", f"{score:.3f}")
                    rgb = relax_color(score)
                    if self.drive_lights and self._lights and now - last_light >= LIGHT_EVERY and rgb != last_rgb:
                        threading.Thread(target=self._lights.color, args=rgb, daemon=True).start()
                        last_light, last_rgb = now, rgb

    def _do_action(self):
        try:
            result = self.action.run()
        except Exception as e:
            result = f"action failed: {e}"
        self.last_action = result
        if self._rec:
            self._rec.event("action", result)
        self.say(f"CLICK! {result}")
        winsound.Beep(1200, 100)
