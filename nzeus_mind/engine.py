"""
The NZEUS Mind engine: everything that happens behind the app window.

It runs in its own background thread so the window never freezes:
    connect -> every 0.1 s: read the headset, save the data, run the jaw switch and head gestures,
               every 0.25 s the brain view, every 0.5 s the relax meter (+ light colours),
               every 1 s the heart rate; and (if turned on) send it all to other apps over OSC.
The window only reads the engine's public values (state, strength, relax...) and
calls its methods (connect, calibrate_jaw, ...). Messages for the user go to `log`.
"""
import json
from pathlib import Path
import queue
from collections import deque
import threading
import time
import winsound

import nzeus_mind.jaw as jaw_settings
from nzeus_mind.actions import describe
from nzeus_mind.brain import BrainView
from nzeus_mind.colors import relax_color
from nzeus_mind.device import EEG_GAP_SECONDS, JAW_SENSORS, RELAX_SENSORS, Headset, battery_warning, pick_two
from nzeus_mind.device import label as device_label
from nzeus_mind.custom_gestures import MotionEvents
from nzeus_mind.gesture_board import GestureBoard
from nzeus_mind.gestures import EyesClosed, HeadGestures
from nzeus_mind.heart import HeartRate
from nzeus_mind.jaw import JawDetector
from nzeus_mind.lang import t
from nzeus_mind.osc import OscSender
from nzeus_mind.recorder import SessionRecorder
from nzeus_mind.relax import RelaxMeter, WINDOW as RELAX_WINDOW

TICK = 0.1                 # seconds between headset reads
RELAX_EVERY = 0.5          # seconds between relax readings
LIGHT_EVERY = 1.0          # seconds between light colour changes
BRAIN_EVERY = 0.25         # seconds between band-bar updates
WAVE_SECONDS = 4.5         # seconds of wave kept for drawing (the window shows 4; the rest covers its delay)
HEART_EVERY = 1.0          # seconds between heart-rate readings
OSC_EVERY = 0.1            # seconds between OSC messages
VIEW_SENSORS = ["TP9", "AF7", "AF8", "TP10"]     # shown in the brain view (Muse); else the first 4
JAW_CAL_SECONDS = 5
BITE_CHECK_S = 10          # after the relax part: this long to do one test bite
RELAX_CAL_SECONDS = 20
MIN_RELAX_RISE = 1.0     # alpha with eyes closed must be at least this many times alpha with eyes open


class Engine:
    def __init__(self, gestures_file=None):
        self.log = queue.Queue()          # text messages for the window
        self.state = "disconnected"       # disconnected / connecting / running / calibrating
        self.instruction = ""             # what the user should do right now (during calibration)
        self.cal_what, self.cal_start, self.cal_total = "", 0.0, 1.0     # for progress bars
        self.headset_name = ""
        self.battery = None

        # Jaw switch
        self.jaw_enabled = True           # (older switch; gestures_enabled now covers the double bite)
        self.jaw = None                   # JawDetector once calibrated
        self.strength = 0.0
        self.biting = False
        self.clicks = 0
        self.bite_check_until = 0.0       # after the relax part: waiting for one test bite until this time
        self.bite_ok_at = 0.0             # when the test bite came (the window shows "calibrated" in green)
        self.bite_missed_at = 0.0         # when the test bite didn't come in time
        self.last_action = ""

        # Relax meter
        self.relax_enabled = True
        self.relax = None                 # RelaxMeter once calibrated
        self._kept = {}                   # headset -> (jaw, relax): calibration kept across disconnects
        self.calibration_file = None      # set by the app: where calibration is saved (tests leave it None)
        self.keyboard_requested = False   # a gesture asked for the hands-free keyboard (the app opens it)
        self.last_error = None            # ("failed" | "lost", message) after a connection went wrong
        self.relax_score = None
        self.relax_rise = None
        self.relax_failed = None          # the rise of the last relax calibration that didn't work (< 1.0)
        self.drive_lights = False
        self.lights = None                # SmartLights once looked for (any brand, see lights.py)
        self.lights_busy = False          # looking for lights right now
        self._light_lock = threading.Lock()   # one colour change at a time (a slow light mustn't pile them up)

        # Brain view
        self.view_names = []              # the sensors shown
        self.bands = None                 # {"delta": share, ...} (adds up to 1)
        self.waves = None                 # (sensors x points) cleaned waves in uV, for drawing
        self.waves_at = None              # when the newest point of the waves was taken (steady clock)
        self.quality = None               # per sensor: steady / busy / noisy / flat

        # Heart rate
        self.has_heart = False
        self.heart = None                 # bpm, or None while the pulse isn't clear
        self.heart_wave = None            # the pulse itself (last 4 s), for drawing
        self.osc_rate = 0.0               # OSC messages per second

        # Gestures: double bite, head gestures, the ones you taught, combos (see gesture_board.py)
        self.board = GestureBoard(gestures_file) if gestures_file else GestureBoard()
        self.has_motion = False
        self.gestures_enabled = True
        self.teaching = False             # while teaching/testing a gesture, nothing is acted on
        self.head = (0.0, 0.0)            # sideways, forward (g)
        self.last_gesture = ("", 0.0)     # (gesture, time)
        self._eyes = EyesClosed()         # the "eyes closed" gesture, from the relax level
        self.fired = deque(maxlen=12)     # (time, gesture, what it did, app in front): cause -> effect, newest last
        self.recent_moves = deque(maxlen=60)   # (time, movement) for teaching your own gestures
        self.motion_rate = 0

        # Send to other apps (OSC)
        self.osc = None                   # OscSender while turned on

        self._hs = None
        self._rec = None
        self._thread = None
        self._stop = threading.Event()
        self._cancel = threading.Event()           # Cancel on the calibration banner
        self._task = None                 # calibration request for the background thread

    # ---------- called by the window ----------

    def say(self, text):
        self.log.put(time.strftime("%H:%M:%S  ") + text)

    def connect(self, headset="muse-athena", address=""):
        if self.state != "disconnected":
            return
        self.state = "connecting"
        self.last_error = None
        self.headset_name = headset
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, args=(headset, address), daemon=True)
        self._thread.start()

    def disconnect(self):
        self._stop.set()

    def kept(self, headset):
        """(bite, relax) calibration kept from an earlier connection of this headset (this run, or saved on
        disk from an earlier one), or (None, None)."""
        if headset not in self._kept:              # read the file once per headset (the window asks often)
            saved = self._load_calibration().get(headset)
            self._kept[headset] = calibration_from_dict(saved) if saved else (None, None)
        return self._kept[headset]

    def _load_calibration(self):
        if not self.calibration_file:
            return {}
        try:
            return json.loads(Path(self.calibration_file).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_calibration(self, headset):
        """Write this headset's bite and relax calibration to disk (the others are left as they are)."""
        if not self.calibration_file or not (self.jaw or self.relax):
            return
        self._kept[headset] = (self.jaw, self.relax)
        data = self._load_calibration()
        data[headset] = calibration_to_dict(self.jaw, self.relax)
        try:
            Path(self.calibration_file).parent.mkdir(parents=True, exist_ok=True)
            Path(self.calibration_file).write_text(json.dumps(data, indent=1), encoding="utf-8")
        except OSError as e:
            self.say(t("Couldn't save the calibration: {why}", why=str(e)))

    def set_action(self, spec):
        """What a double bite does (older name, kept for scripts)."""
        self.set_gesture_action("double-bite", spec)

    def find_lights(self, then_drive=False):
        """Look for lights of every brand in the background (a few seconds). then_drive: start following
        the relax level once found."""
        if self.lights_busy:
            return
        self.lights_busy = True

        def look():
            from nzeus_mind.lights import SmartLights
            from nzeus_mind.paths import load_settings
            try:
                self.lights = SmartLights(load_settings().get("lights", {}))
                n = len(self.lights.found)
                self.say(t("Found 1 light.") if n == 1 else t("Found {n} lights.", n=n) if n else t("No lights found."))
                for brand, why in self.lights.problems.items():
                    self.say(t("{brand}: {why}", brand=brand, why=why))
                if then_drive:
                    self.drive_lights = self.lights.count > 0
            finally:
                self.lights_busy = False
        threading.Thread(target=look, daemon=True).start()

    def set_drive_lights(self, on):
        """Lights follow the relax level. Looks for them first if that hasn't happened yet."""
        if on and (self.lights is None or not self.lights.count):
            self.find_lights(then_drive=True)
            return True
        self.drive_lights = on
        return True

    def _color_lights(self, rgb):
        if self._light_lock.acquire(blocking=False):      # the last change still going: skip this one
            try:
                self.lights.color(*rgb)
            finally:
                self._light_lock.release()

    def set_gesture_action(self, gesture, spec):
        """What a gesture does: an action like 'keys:right', 'open:...', 'type:...', or 'none'.
        Returns True if it worked."""
        try:
            self.board.set_action(gesture, spec)
            act = self.board.action(gesture)
            self.say(t("{g} will now: {what}", g=self.board.label(gesture), what=describe(spec)))
            return True
        except Exception as e:
            self.say(t("Can't use that: {why}", why=str(e)))
            return False

    def moves_since(self, t):
        """Head movements that finished after time t: [(time, movement)] (for teaching)."""
        return [(u, seg) for u, seg in list(self.recent_moves) if u > t]

    def set_osc(self, on, host="127.0.0.1", port=9000):
        """Turn sending to other apps on/off. Returns True if it's on."""
        if self.osc:
            self.osc.close()
            self.osc = None
        if on:
            try:
                self.osc = OscSender(host, int(port))
                self.say(t("Sending live signals to {target} over OSC (/nzeus/...).", target=f"{host}:{port}"))
            except Exception as e:
                self.say(t("Can't send to {target}: {why}", target=f"{host}:{port}", why=str(e)))
        return self.osc is not None

    def calibrate_jaw(self):
        if self.state == "running":
            self._task = "jaw"

    def calibrate_relax(self):
        if self.state == "running":
            self._task = "relax"

    def cancel_calibration(self):
        """Stop a calibration half way; the calibration you had before (if any) is kept."""
        if self.state == "calibrating":
            self._cancel.set()

    def _halted(self):
        """True when a calibration must stop: disconnecting, or Cancel."""
        return self._stop.is_set() or self._cancel.is_set()

    def mark(self, label):
        """User feedback: 'false_click' or 'missed'."""
        if self._rec:
            self._rec.event(label, "user button")
        self.say(t("Noted: that click was a mistake.") if label == "false_click" else
                 t("Noted: a double bite was missed."))

    # ---------- background thread ----------

    def _run(self, headset, address=""):
        try:
            self.say(t("Connecting to {name} ({address}) ..." if address else "Connecting to {name} ...",
                       name=device_label(headset), address=address))
            hs = Headset(headset, address=address or None)
            self._hs = hs
            hs.connect()
            self.say(t("Sensors: {names}" + ("" if hs.has_motion else "  (no motion sensor)"),
                       names=", ".join(hs.eeg_names)))
            self._jaw_ch = pick_two(hs, JAW_SENSORS)
            self._relax_ch = pick_two(hs, RELAX_SENSORS)
            self.view_names = hs.pick_channels(VIEW_SENSORS) or hs.eeg_names[:4]
            self._brain = BrainView(hs.sample_rate)
            self.has_heart = hs.has_heart
            self._heart = HeartRate(hs.light_rate) if hs.has_heart else None
            self.has_motion = hs.has_motion
            self._gestures = HeadGestures() if hs.has_motion else None
            self.motion_rate = hs.motion_rate
            self._moves = MotionEvents(hs.motion_rate) if hs.has_motion else None
            settings = {k: getattr(jaw_settings, k) for k in
                        ["THRESHOLD", "RELEASE", "PEAK_DROP", "REARM", "MIN_BITE", "MAX_BITE",
                         "DOUBLE_WINDOW", "QUIET_BEFORE", "QUIET_AFTER", "LOCKOUT", "LAST"]}
            settings.update(jaw_channels=self._jaw_ch, relax_channels=self._relax_ch)
            self._rec = SessionRecorder("app", hs, settings)
            self._battery_warned = None       # last battery warning said ('low' / 'empty')
            # same headset as before (e.g. back from the hands-free keyboard): keep its calibration
            jaw, relax = self.kept(headset)
            if jaw is not None and jaw.fs == hs.sample_rate:
                jaw.reset()
                self.jaw = jaw
            if relax is not None and relax.fs == hs.sample_rate:
                relax.score = None
                self.relax = relax
            self.state = "running"
            self.say(t("Connected. Recording to {folder}", folder=self._rec.folder.name))
            if self.jaw or self.relax:
                self.say(t("Kept your calibration from earlier (recalibrate any time)."))
            else:
                self.say(t("Next: calibrate bite and relax."))
            self._loop()
        except Exception as e:
            self.say(t("Connection problem: {why}", why=str(e)))
            self.last_error = ("lost" if self.state in ("running", "calibrating") else "failed", str(e))
        finally:
            if self._hs:
                self._hs.close()
            if self._rec:
                self._rec.close()
                self.say(t("Session saved."))
            self._hs = self._rec = None
            if self.jaw or self.relax:
                self._kept[headset] = (self.jaw, self.relax)
            self.jaw = self.relax = None
            self.relax_score, self.strength, self.battery = None, 0.0, None
            self.bite_check_until = 0.0
            self.bands = self.waves = self.waves_at = self.quality = self.heart = self.heart_wave = None
            self.head = (0.0, 0.0)
            self.state = "disconnected"
            self.instruction = ""
            self.say(t("Disconnected."))

    def _read(self):
        """Read new headset data, save it, update the battery (and warn once when it gets low)."""
        new = self._hs.poll()
        self._rec.add_data(new)
        self._new = new
        self.battery = self._hs.battery(new)
        warn = battery_warning(self.battery)
        if warn and warn != self._battery_warned:
            self._battery_warned = warn
            if warn == "low":
                self.say(t("Battery low ({n} %): charge the headset soon.", n=f"{self.battery:.0f}"))
            else:
                self.say(t("Battery almost empty ({n} %): it will switch off any minute. Charge it now.",
                           n=f"{self.battery:.0f}"))
            winsound.Beep(660, 150)

    def _wait(self, seconds, collect=None, channels=None, length=1.0, every=TICK):
        """Keep reading for `seconds`; optionally collect windows. Returns the windows."""
        out, end = [], time.time() + seconds
        while time.time() < end and not self._halted():
            time.sleep(every)
            self._read()
            eeg = self._new.get("eeg")
            if collect is not None and eeg is not None and eeg.size:
                window = self._hs.latest_eeg(channels, length)
                if window.shape[1] >= int(length * self._hs.sample_rate):
                    out.append(window)
            self.instruction = self.instruction.split(" - ")[0] + " - " + t("{s} s", s=int(end - time.time()) + 1)
        return out

    def _calibrate_jaw(self):
        self.cal_what, self.cal_start, self.cal_total = "jaw", time.time(), JAW_CAL_SECONDS
        self.state = "calibrating"
        self.instruction = t("Relax your face and jaw")
        self._cancel.clear()
        self._rec.event("jaw_cal_start")
        rest = self._wait(JAW_CAL_SECONDS, collect=True, channels=self._jaw_ch, length=1.0)
        if self._halted():
            self._cancelled("jaw")
            return
        if len(rest) < JAW_CAL_SECONDS / (2 * TICK):
            self.say(t("Not enough EEG to calibrate. Check the headset and try again."))
            return
        det = JawDetector(self._hs.sample_rate)
        det.calibrate(rest)
        self.jaw = det
        self._rec.event("jaw_cal_end", f"rest_level_uV={det.rest_level:.2f}")
        self._save_calibration(self.headset_name)
        # step 2: one test bite, so you SEE it work (the loop below watches for it)
        self.bite_ok_at = self.bite_missed_at = 0.0
        self.bite_check_until = time.time() + BITE_CHECK_S
        self.say(t("Now bite down once to test it."))
        winsound.Beep(1000, 120)

    def _calibrate_relax(self):
        self.cal_what, self.cal_start = "relax", time.time()
        self.cal_total = RELAX_WINDOW + 2 * RELAX_CAL_SECONDS + 1
        self.state = "calibrating"
        self.instruction = t("Eyes OPEN, look at one spot")
        self._cancel.clear()
        self._wait(RELAX_WINDOW)                       # make sure a full window exists
        self._rec.event("relax_cal_open")
        open_w = self._wait(RELAX_CAL_SECONDS, collect=True, channels=self._relax_ch,
                            length=RELAX_WINDOW, every=RELAX_EVERY)
        if self._halted():
            self._cancelled("relax")
            return
        self.instruction = t("Eyes CLOSED, relax (2 beeps = open)")
        winsound.Beep(800, 300)
        self._wait(1.0)
        self._rec.event("relax_cal_closed")
        closed_w = self._wait(RELAX_CAL_SECONDS, collect=True, channels=self._relax_ch,
                              length=RELAX_WINDOW, every=RELAX_EVERY)
        if self._halted():
            self._cancelled("relax")
            return
        if min(len(open_w), len(closed_w)) < RELAX_CAL_SECONDS / (2 * RELAX_EVERY):
            self.say(t("Not enough EEG to calibrate. Check the headset and try again."))
            return
        winsound.Beep(1000, 150)
        winsound.Beep(1000, 150)
        meter = RelaxMeter(self._hs.sample_rate)
        rise = meter.calibrate(open_w, closed_w)
        self._rec.note("relax_calibration", {"low": meter.low, "high": meter.high, "rise_x": rise})
        self._rec.event("relax_cal_end", f"rise_x={rise:.2f}")
        if rise < MIN_RELAX_RISE and self.headset_name != "fake":
            # alpha didn't rise with eyes closed: the level would mean nothing. Keep the earlier calibration.
            self.relax_failed = rise
            self.say(t("Relax calibration didn't work: alpha didn't rise ({x}×). Snug the band behind your "
                       "ears and try again.", x=f"{rise:.1f}") +
                     (" " + t("Your earlier calibration is still in use.") if self.relax else ""))
            return
        self.relax_failed = None
        self.relax_rise = rise
        self.relax = meter
        if rise < MIN_RELAX_RISE:
            self.say(t("Simulated headset: calibration kept anyway so you can try the app."))
        tip = "" if self.relax_rise >= 1.2 else " (small: snug the band behind your ears)"
        self.say(t("Relax meter ready: alpha rises {x}× with eyes closed" + tip + ".",
                   x=f"{self.relax_rise:.1f}"))
        self._save_calibration(self.headset_name)

    def _cancelled(self, what):
        self._cancel.clear()
        if self._stop.is_set():
            return                                     # disconnecting: nothing to say
        self._rec.event(f"{what}_cal_cancelled")
        kept = self.jaw if what == "jaw" else self.relax
        self.say(t(("Bite" if what == "jaw" else "Relax") + " calibration cancelled" +
                   ("; the earlier one is still in use." if kept else ".")))

    def _loop(self):
        last_relax = last_light = last_brain = last_heart = last_osc = 0.0
        last_rgb = None
        t0 = time.time()
        last_eeg = time.monotonic()
        signal_lost = False
        relax_samples = False
        self._eyes = EyesClosed()
        while not self._stop.is_set():
            if self._task:
                task, self._task = self._task, None
                (self._calibrate_jaw if task == "jaw" else self._calibrate_relax)()
                self.state, self.instruction = "running", ""
                self._eyes.since = None
                last_eeg = self._hs.last_eeg_data or last_eeg
                continue

            time.sleep(TICK)
            self._read()
            now = time.time()
            tick = time.monotonic()
            eeg = self._new.get("eeg")
            fresh = eeg is not None and eeg.size > 0
            if tick - last_eeg >= EEG_GAP_SECONDS and not signal_lost:
                signal_lost = True
                relax_samples = False
                self._eyes.since = None
                self._eyes.armed = False
                if self.jaw:
                    self.jaw.reset()
                if self.relax:
                    self.relax.score = None
                for combo in list(self.board.combos.values()):
                    combo.reset()
                self._gestures = HeadGestures() if self.has_motion else None
                self._moves = MotionEvents(self.motion_rate) if self.has_motion else None
                self.recent_moves.clear()
                self.relax_score = self.bands = self.waves = self.waves_at = self.quality = None
                self.heart = self.heart_wave = None
                self.strength, self.biting, self.head = 0.0, False, (0.0, 0.0)
                self.say(t("EEG signal lost. Actions are paused until it returns."))
            if fresh:
                last_eeg = tick
                relax_samples = True
                if signal_lost:
                    signal_lost = False
                    self.say(t("EEG signal restored."))
            if signal_lost:
                continue

            checking = self.bite_check_until > now                # waiting for the test bite
            listening = self.gestures_enabled or self.pause_gesture() is not None or checking
            jaw_window = self._hs.latest_eeg(self._jaw_ch, 1.0) if self.jaw and listening and fresh else None
            if jaw_window is not None and jaw_window.shape[1] >= self._hs.sample_rate:
                self.strength, events = self.jaw.update(jaw_window, now - t0)
                self.biting = self.jaw.biting
                self._rec.strength(self.strength, self.biting)
                for e in events:
                    self._rec.event("click" if e == "double" else e, f"strength={self.strength:.2f}")
                if checking and self.biting:                        # the test bite: calibrated
                    self.bite_check_until, self.bite_ok_at = 0.0, now
                    self._rec.event("jaw_check_ok", f"strength={self.strength:.2f}")
                    self.say(t("Bite calibrated."))
                    threading.Thread(target=winsound.Beep, args=(1500, 150), daemon=True).start()
                if "double" in events and now - self.bite_ok_at < 3:
                    events = [e for e in events if e != "double"]  # (biting twice to test isn't a gesture)
                if "double" in events:
                    self.clicks += 1
                    if self.osc:
                        self.osc.send("/nzeus/click", self.clicks)
                    self._gesture("double-bite", now)

            if self.bite_check_until and now > self.bite_check_until:   # no test bite came
                self.bite_check_until, self.bite_missed_at = 0.0, now
                self._rec.event("jaw_check_missed")
                self.say(t("No bite seen. Bite a bit harder, or calibrate again."))

            motion = self._hs.motion(self._new) if self.has_motion else None
            if self._gestures:
                fired = self._gestures.update(motion, now)
                self.head = self._gestures.head
                if listening:
                    for g in fired:
                        self._gesture(g, now)
            if self._moves is not None:
                for seg in self._moves.feed(motion):
                    self.recent_moves.append((now, seg))
                    if listening and not self.teaching and self.board.taught:
                        # the closest of your taught gestures, if it's close enough
                        score, name = min((g.score(seg, self.motion_rate), n) for n, g in self.board.taught.items())
                        if score <= self.board.taught[name].threshold:
                            self._gesture(name, now)

            # the waves every tick (10 a second; the window glides between them), the bars 4 a second
            eeg = self._hs.latest_eeg(self.view_names, WAVE_SECONDS)
            if eeg.shape[1] >= 2 * self._hs.sample_rate:
                self.waves = self._brain.waves(eeg, points=int(WAVE_SECONDS * 100))
                self.waves_at = self._hs.newest_eeg_time
            if now - last_brain >= BRAIN_EVERY:
                last_brain = now
                eeg = eeg[:, -4 * self._hs.sample_rate:]
                if eeg.shape[1] >= 2 * self._hs.sample_rate:
                    self.bands = self._brain.bands(eeg[:, -2 * self._hs.sample_rate:])
                    self.quality = self._brain.quality(eeg)
                if self._heart:                                    # the pulse wave, same rhythm as the waves
                    self.heart_wave = self._heart.wave(self._hs.recent_light)

            if now - last_heart >= HEART_EVERY:                    # once a second
                last_heart = now
                if self._heart:
                    self.heart = self._heart.update(self._hs.recent_light)
                sent = self.osc.sent if self.osc else 0
                self.osc_rate, self._osc_count = sent - getattr(self, "_osc_count", 0), sent

            if self.osc and now - last_osc >= OSC_EVERY:
                last_osc = now
                self._send_osc()

            if self.relax and self.relax_enabled and relax_samples and now - last_relax >= RELAX_EVERY:
                last_relax = now
                relax_samples = False
                window = self._hs.latest_eeg(self._relax_ch, RELAX_WINDOW)
                if window.shape[1] < int(RELAX_WINDOW * self._hs.sample_rate):
                    continue
                score = self.relax.update(window)
                if score is not None:
                    self.relax_score = score
                    self._rec.event("relax", f"{score:.3f}")
                    if (self.gestures_enabled or self.pause_gesture() is not None) and self._eyes.update(score, now):
                        self._gesture("eyes-closed", now)
                    rgb = relax_color(score)
                    if self.drive_lights and self.lights and now - last_light >= LIGHT_EVERY and rgb != last_rgb:
                        threading.Thread(target=self._color_lights, args=(rgb,), daemon=True).start()
                        last_light, last_rgb = now, rgb

    def _gesture(self, name, now):
        """A gesture happened: note it, tell other apps, and do its action (and any combo it completes)."""
        for n in self.board.happened(name, now):
            if self.board.specs.get(n) == "pause" and not self.teaching:
                self._pause_switch(n, now)
                continue
            if self.board.specs.get(n) == "keyboard" and not self.teaching and self.gestures_enabled:
                self.last_gesture = (n, now)
                if self._rec:
                    self._rec.event("gesture", n)
                self.fired.append((now, self.board.label(n), "open the keyboard", ""))
                self.keyboard_requested = True             # the window opens it (Tk lives on its thread)
                continue
            if not self.gestures_enabled:
                continue                  # paused: only the pause / resume gesture gets through
            self.last_gesture = (n, now)
            if self._rec:
                self._rec.event("gesture", n)
            if self.osc:
                self.osc.send("/nzeus/gesture", n)
            act = None if self.teaching else self.board.action(n)
            if not self.teaching:
                self.fired.append((now, self.board.label(n), self._what_it_does(n, act), self._app_in_front(n)))
            if act:
                threading.Thread(target=self._do_action, args=(act, self.board.label(n)),
                                 daemon=True).start()

    def pause_gesture(self):
        """The name of the gesture set to "pause / resume gestures", or None."""
        return next((n for n, spec in self.board.specs.items() if spec == "pause"), None)

    def _pause_switch(self, name, now):
        """The hands-free kill switch: flips every gesture off or back on, with a sound you can't miss
        (falling = paused, rising = back on), so you know without looking."""
        self.gestures_enabled = not self.gestures_enabled
        on = self.gestures_enabled
        self.last_gesture = (name, now)
        if self._rec:
            self._rec.event("gesture", name)
            self._rec.event("action", "gestures on" if on else "gestures paused")
        self.fired.append((now, self.board.label(name), "resumed gestures" if on else "paused gestures", ""))
        threading.Thread(target=self._chime, args=(on,), daemon=True).start()
        self.say(t("{g} → gestures on." if on else
                   "{g} → gestures paused: only this gesture works until you do it again.",
                   g=self.board.label(name)))

    def _chime(self, on):
        for hz in ((520, 880) if on else (880, 520)):
            winsound.Beep(hz, 110)

    def _what_it_does(self, name, act):
        return describe(self.board.specs.get(name, "none")) if act else "off"

    def _app_in_front(self, name):
        """For a shortcut or typed text it matters which app got it; media keys and lights work anywhere."""
        if not self.board.specs.get(name, "").startswith(("keys:", "type:")):
            return ""
        try:
            from nzeus_mind.typer import foreground
            title = foreground()[2]
        except Exception:
            return ""
        return title.split(" - ")[-1][:28] if title else ""

    def _send_osc(self):
        o = self.osc
        if self.jaw:
            o.send("/nzeus/bite", float(self.strength))
        if self.relax_score is not None:
            o.send("/nzeus/relax", float(self.relax_score))
        if self.heart is not None:
            o.send("/nzeus/heart", float(self.heart))
        if self.bands:
            o.send("/nzeus/bands", *[float(v) for v in self.bands.values()])
        if self.has_motion:
            o.send("/nzeus/head", float(self.head[0]), float(self.head[1]))
        if self.battery is not None:
            o.send("/nzeus/battery", float(self.battery))

    def _do_action(self, action, what):
        try:
            result = action.run()
        except Exception as e:
            result = f"action failed: {e}"
        self.last_action = result
        if self._rec:
            self._rec.event("action", result)
        self.say(t("{g} → {result}", g=what, result=result))      # "nod → play-pause"
        winsound.Beep(1200, 100)


def calibration_to_dict(jaw, relax):
    """The few numbers a calibration is, for the calibration file."""
    out = {}
    if jaw is not None:
        out["jaw"] = {"fs": jaw.fs, "rest_level": jaw.rest_level}
    if relax is not None:
        out["relax"] = {"fs": relax.fs, "low": relax.low, "high": relax.high, "typical_power": relax.typical_power}
    return out


def calibration_from_dict(d):
    """(JawDetector or None, RelaxMeter or None) rebuilt from calibration_to_dict()."""
    jaw = relax = None
    try:
        if d.get("jaw"):
            jaw = JawDetector(d["jaw"]["fs"])
            jaw.rest_level = float(d["jaw"]["rest_level"])
        if d.get("relax"):
            r = d["relax"]
            relax = RelaxMeter(r["fs"])
            relax.low, relax.high = float(r["low"]), float(r["high"])
            relax.typical_power = None if r.get("typical_power") is None else float(r["typical_power"])
    except (KeyError, TypeError, ValueError):
        return None, None                                  # a damaged file: calibrate again
    return jaw, relax
