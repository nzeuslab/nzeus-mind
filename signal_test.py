r"""
NZEUS Mind - SIGNAL TEST: which head signals can we use for hands-free typing?

A guided test in a tall 9:16 window (made to be screen-recorded for the reel).
For each signal it shows a "NOW" cue every few seconds; you do the action on the cue.
Live on screen: the 4 sensor waves, an EYES dot, a HEAD dot and detection lights.
Everything is recorded, then scored: which signals are reliable, and can we tell
LEFT from RIGHT (bite, glance, head tilt)?

Signals tested: bite, left-side bite, right-side bite, double blink, glance left/right,
eyebrow raise, head tilt left/right, nod, eyes closed (alpha), and "act normal"
(to count false alarms).

Run:      .venv\Scripts\python.exe signal_test.py
Results:  .venv\Scripts\python.exe signal_test.py --analyse recordings\sessions\<folder>
Practice without the headset:  --headset fake

Keys:  SPACE start the next step  ·  R redo the last step  ·  F mark a funny fail
       S / H / V swap or flip the HEAD dot  ·  E flip the EYES dot  ·  ESC finish
"""
import argparse
import json
import math
import os
import random
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np
from scipy.signal import butter, iirnotch, filtfilt, sosfilt, sosfilt_zi, sosfiltfilt

ROOT = Path(__file__).resolve().parent

# ---------- the guided steps ----------
# (name, what to do, number of NOW cues, seconds between cues, seconds if no cues)
STEPS = [
    ("sync",        "Bite ONCE, hard, on NOW. (Lines up the phone video with the screen.)", 1, 4.0, 0),
    ("rest",        "Sit still, eyes open, look at the middle. Measuring your quiet level.", 0, 0, 20),
    ("bite",        "On NOW: bite down with BOTH sides, then relax.", 6, 2.5, 0),
    ("bite-left",   "On NOW: bite with your LEFT back teeth only.", 6, 2.5, 0),
    ("bite-right",  "On NOW: bite with your RIGHT back teeth only.", 6, 2.5, 0),
    ("blink2",      "On NOW: blink twice, firmly.", 6, 2.5, 0),
    ("look-left",   "On NOW: look LEFT with your eyes only, then back to the middle.", 6, 2.5, 0),
    ("look-right",  "On NOW: look RIGHT with your eyes only, then back to the middle.", 6, 2.5, 0),
    ("brows",       "On NOW: raise your eyebrows, then relax.", 6, 2.5, 0),
    ("tilt-left",   "On NOW: tilt your head LEFT (ear to shoulder), then back.", 5, 3.0, 0),
    ("tilt-right",  "On NOW: tilt your head RIGHT (ear to shoulder), then back.", 5, 3.0, 0),
    ("nod",         "On NOW: nod once (down and back up).", 5, 3.0, 0),
    ("eyes-closed", "Close your eyes and relax until the beep.", 0, 0, 20),
    ("natural",     "Act normal: talk, look around, blink, smile. (Counts false alarms.)", 0, 0, 30),
]
CUE_LEAD = 2.0            # seconds before the first cue of a step

# ---------- live detector settings (simple rules; the analysis afterwards is the real judge) ----------
EMG_BAND = (20, 100)      # muscle "buzz" band (Hz)
EOG_BAND = (0.3, 8)       # slow eye movement / blink band (Hz)
MUSCLE_X = 4.0            # muscle buzz must be 4x the quiet level
EYE_X = 5.0               # eye swing must be 5x the quiet wobble
TILT_G = 0.25             # head tilt: 0.25 g sideways
GYRO_DPS = 80             # head move: 80 degrees per second
DOUBLE_BLINK = 1.0        # two blinks within 1.0 s = a double blink
COOLDOWN = 0.6            # seconds before the same light can fire again
# live rules (tuned on the first real test, 2026-11-26; see class Live)
BITE_X = 13.0             # bite: ear buzz 13x quiet (blinks reach ~11x, his weakest bite 17x)...
BITE_RATIO = 1.25         # ...and 1.25x the forehead buzz (right-side bites: 1.3-2.0)
SIDE_LEFT, SIDE_RIGHT = 1.5, 0.85  # left-ear / right-ear buzz (uV): above = LEFT, below = RIGHT
BROWS_X = 10.0            # eyebrows: forehead buzz 10x quiet, at least as strong as the ears
BLINK_UV = 100.0          # blink: a forehead sensor swings over 100 microvolts...
BLINK_MAX_FORE = 10.0     # ...without strong forehead muscle buzz (that's eyebrows)
GLANCE_UV = 5.0           # glance: left-minus-right forehead shift of 5 microvolts...
GLANCE_EACH_UV = 1.5      # ...each sensor moving at least 1.5 uV, in opposite directions...
GLANCE_MAX_UV = 60.0      # ...and neither more than 60 uV (bigger = blink/muscle, not eyes)
TILT_ON_G, TILT_OFF_G = 0.35, 0.15     # head tilt sideways (g)
NOD_ON_G, NOD_OFF_G = 0.30, 0.12       # nod down (g): smaller nod OK (tested on both recordings, no extra false moves)
NOD_UP_ON_G = 0.25                     # head tipped back / looking up (g); a smaller move than a nod down
HEAD_MOVING_DPS = 25      # head turning faster than this: ignore the eyes for 1 s
GLANCE_RETURN_S = 1.2     # an opposite glance within 1.2 s = the eyes coming back (his: ~0.6 s)

# ---------- look: a bench oscilloscope ----------
SCOPE_BG = (8, 8, 8)
GRID = (52, 52, 52)               # dotted divisions
GRID_HI = (88, 88, 88)            # frame, centre ticks, empty boxes
TXT = (225, 225, 225)
DIMTXT = (135, 135, 135)
TRIG = (255, 150, 0)              # trigger orange: NOW and fired indicators
RUN_GREEN = (0, 200, 80)
CH_COLORS = [(247, 222, 48), (0, 220, 240), (240, 80, 200), (70, 130, 255)]   # CH1-4, like a Rigol
HEAD_COL = (120, 255, 120)
ALPHA_COL = (70, 130, 255)
SHORT = ["L-EAR", "L-FHD", "R-FHD", "R-EAR"]   # TP9, AF7, AF8, TP10
WINDOW_S = 4.0                    # seconds across the screen (10 divisions)
UV_PER_DIV = 100                  # vertical scale, microvolts per division
# which channel each detection marker is drawn on (0 = TP9 ... 3 = TP10)
MARK_CHANNEL = {"bite-left": 0, "bite": 0, "bite-right": 3, "brows": 1, "blink2": 1,
                "look-left": 2, "look-right": 2, "tilt-left": 3, "tilt-right": 3, "head-move": 3}


def beep(freq=880, ms=120):
    """Short beep without freezing the screen."""
    try:
        import winsound
        threading.Thread(target=winsound.Beep, args=(freq, ms), daemon=True).start()
    except Exception:
        pass


# =====================================================================
#  Signal maths (shared by the live screen and the analysis)
# =====================================================================
class Filters:
    def __init__(self, fs, mains=50):
        self.fs = fs
        hi = min(EMG_BAND[1], 0.45 * fs)
        self.emg = butter(4, [EMG_BAND[0], hi], btype="band", fs=fs, output="sos")
        self.notch = iirnotch(mains, 30, fs=fs)
        self.eog = butter(2, EOG_BAND, btype="band", fs=fs, output="sos")
        self.show = butter(2, [1, hi], btype="band", fs=fs, output="sos")

    def muscle(self, x):
        """Muscle buzz signal (channels x samples)."""
        return filtfilt(*self.notch, sosfiltfilt(self.emg, x, axis=-1), axis=-1)

    def eye(self, x):
        """Slow eye signal (channels x samples)."""
        return sosfiltfilt(self.eog, x, axis=-1)

    def display(self, x):
        return filtfilt(*self.notch, sosfiltfilt(self.show, x, axis=-1), axis=-1)


def eye_mix(eog):
    """From the two forehead sensors: V = both move together (blinks), H = opposite (left/right glances)."""
    af7, af8 = eog[1], eog[2]
    return (af7 + af8) / 2, af7 - af8


def alpha_ratio(x, fs):
    """Share of brain-wave power in the alpha band (8-12 Hz) out of 2-30 Hz, ear sensors."""
    from scipy.signal import welch
    f, p = welch(x, fs=fs, nperseg=min(x.shape[-1], fs * 2), axis=-1)
    a = p[..., (f >= 8) & (f <= 12)].sum(-1)
    t = p[..., (f >= 2) & (f <= 30)].sum(-1)
    return float(np.mean(a / (t + 1e-12)))


# =====================================================================
#  Live screen
# =====================================================================
class Live:
    """Turns the newest data into the numbers the screen shows, and fires detection lights.

    Rules tuned on the first real test (2026-11-26):
      - Glance = BOTH forehead sensors shift a little in OPPOSITE directions, with no muscle buzz.
        (The left forehead sensor swings hugely on bites, blinks and eyebrows, so "left minus
        right" alone fired glances all the time.)  Looking LEFT: left sensor up, right sensor down.
      - Bite side: left-ear / right-ear buzz above 1.5 = left, below 0.8 = right (his bites: left
        1.8-3.0, right 0.4-0.75, both 1.1-1.3).
      - Bite vs eyebrows: bites buzz the ears ~3x more than the forehead; eyebrows the opposite.
      - Head: accelerometer axis 1 = tilt (right = +), axis 0 = nod (down = +).
    """

    def __init__(self, fs):
        self.fs = fs
        self.f = Filters(fs)
        self.slow = butter(2, 5, btype="low", fs=fs, output="sos")
        self.rest = None                       # quiet levels, set after the "rest" step
        self.hist = deque(maxlen=600)          # recent readings, used before "rest" is done
        self.last_fire = {}
        self.blinks = deque(maxlen=4)
        self.g0 = None                         # head's resting gravity direction
        self.axes = [1, 0]                     # accel axis for the HEAD dot: [left-right, up-down]
        self.flip = [1, 1]
        self.eye_flip = 1
        self.on = {"bite": False, "brows": False, "glance": False, "tilt": False, "nod": False, "nod_up": False,
                   "blink": False}
        self.eyes_blocked_until = 0.0          # no glances right after muscle buzz, blinks or head moves
        self.bite_start = None                 # a bite decides its side 0.2 s in
        self.bite_sum = np.zeros(4)
        self.last_glance = (None, -9.0)        # (direction, time): the eyes coming BACK isn't a new glance
        self.lights = {}                       # light name -> time it fired
        self.marks = deque(maxlen=40)          # (time, name, label) drawn on the waves
        self.trail_eye = deque(maxlen=18)      # recent dot positions = "phosphor" trail
        self.trail_head = deque(maxlen=18)
        self.toast = ("", 0.0)

    def levels(self, eeg):
        """Current readings from the newest EEG (4 x samples, at least 2 s)."""
        fs = self.fs
        n = int(0.25 * fs)
        m = self.f.muscle(eeg[:, -fs:])
        emg = np.sqrt((m[:, -n:] ** 2).mean(axis=1))          # buzz per sensor, last 0.25 s
        e = self.f.eye(eeg[:, -2 * fs:])
        v = (e[1] + e[2]) / 2                                   # both forehead sensors together
        k = int(0.3 * fs)
        # slow shift of each forehead sensor: last 0.25 s vs. the 1.5-0.6 s before (glances)
        x = eeg[1:3, -2 * fs:]
        sl = sosfiltfilt(self.slow, x - x.mean(axis=1, keepdims=True), axis=-1)
        dev = sl[:, -n:].mean(axis=1) - np.median(sl[:, -int(1.5 * fs):-int(0.6 * fs)], axis=1)
        # blink: forward-only filter, so the newest sample is real (a two-way filter bends the end)
        zi = sosfilt_zi(self.f.eog)[:, None, :] * x[:, :1][None, :, :]
        fwd, _ = sosfilt(self.f.eog, x, axis=-1, zi=zi)
        blink = float(np.abs(fwd[:, -int(0.05 * fs):]).mean(axis=1).max())   # bigger forehead swing, uV
        return {"emg": emg, "v": float(np.abs(v[-k:]).max()), "v_now": float(v[-1]),
                "d7": float(dev[0]), "d8": float(dev[1]), "blink": blink}

    def quiet(self):
        """Quiet levels: from the rest step if done, otherwise the median of recent history."""
        if self.rest:
            return self.rest
        if len(self.hist) < 30:
            return None
        emg = np.median([r["emg"] for r in self.hist], axis=0) + 1e-6
        vs = np.median([abs(r["v_now"]) for r in self.hist]) * 1.5 + 1e-6
        return {"emg": emg, "v_sd": vs}

    def set_rest(self, readings, motion=None):
        """Called at the end of the rest step with all its readings (and its head motion)."""
        if len(readings) < 20:
            return
        self.rest = {"emg": np.median([r["emg"] for r in readings], axis=0) + 1e-6,
                     "v_sd": float(np.std([r["v_now"] for r in readings])) + 1e-6}
        if motion is not None and len(motion):
            self.g0 = np.asarray(motion)[:, :3].mean(axis=0)

    def fire(self, name, now, label, rec):
        if now - self.last_fire.get(name, -9) < COOLDOWN:
            return
        self.last_fire[name] = now
        self.lights[name] = now
        self.toast = (label, now)
        self.marks.append((now, name, label.replace("  ", " ")))
        if rec:
            rec.event("detect", name)

    def update(self, r, motion, now, rec):
        """r = levels(); motion = last ~0.5 s of accel+gyro (6 x n) or None. Returns screen numbers."""
        self.hist.append(r)
        q = self.quiet()
        out = {"emg_x": np.zeros(4), "eye": (0.0, 0.0), "head": (0.0, 0.0), "gyro": 0.0}
        if q is None:
            return out
        emg_x = r["emg"] / q["emg"]
        out["emg_x"] = emg_x
        ear = max(emg_x[0], emg_x[3])
        fore = max(emg_x[1], emg_x[2])
        if ear > 3 or fore > 3:
            self.eyes_blocked_until = now + 1.5        # muscle moves the sensors: ignore eyes for 1.5 s

        # Bite: big buzz at the ears, clearly more than at the forehead. Side = stronger ear.
        if not self.on["bite"] and ear > BITE_X and ear > BITE_RATIO * fore:
            self.on["bite"] = True
            self.bite_start, self.bite_sum = now, np.zeros(4)
        if self.on["bite"]:
            self.bite_sum += r["emg"]
            if self.bite_start is not None and (now - self.bite_start >= 0.2 or ear < BITE_X * 0.5):
                side = self.bite_sum[0] / self.bite_sum[3]        # which ear buzzed more, over the bite
                if side > SIDE_LEFT:
                    self.fire("bite-left", now, "BITE  LEFT", rec)
                elif side < SIDE_RIGHT:
                    self.fire("bite-right", now, "BITE  RIGHT", rec)
                else:
                    self.fire("bite", now, "BITE", rec)
                self.bite_start = None
            if ear < BITE_X * 0.5:
                self.on["bite"] = False

        # Blink: big together-swing at the forehead while the jaw is quiet. Two within 0.8 s = double.
        vx = r["blink"]
        if not self.on["blink"] and vx > BLINK_UV and not self.on["bite"] and fore < BLINK_MAX_FORE:
            self.on["blink"] = True
            self.eyes_blocked_until = now + 0.6
            self.blinks.append(now)
            self.lights["blink1"] = now
            if len(self.blinks) >= 2 and self.blinks[-1] - self.blinks[-2] < DOUBLE_BLINK:
                self.fire("blink2", now, "DOUBLE BLINK", rec)
                self.blinks.clear()
        elif self.on["blink"] and vx < BLINK_UV * 0.9:     # double blinks are close: reset quickly
            self.on["blink"] = False
        blinked = now - self.lights.get("blink1", -9) < 0.5

        # Eyebrows: big buzz at the forehead, at least as strong as at the ears (not a blink's twitch).
        if (not self.on["brows"] and not self.on["bite"] and not blinked
                and fore > BROWS_X and fore >= ear):
            self.on["brows"] = True
            self.fire("brows", now, "EYEBROWS", rec)
        elif self.on["brows"] and fore < BROWS_X * 0.5:
            self.on["brows"] = False


        # Head: tilt and nod from the accelerometer (gravity direction).
        if motion is not None and motion.shape[1] > 3:
            acc, gyr = motion[:3].mean(axis=1), motion[3:6]
            if self.g0 is None:
                self.g0 = acc.copy()
            d = acc - self.g0
            tx, ty = d[self.axes[0]] * self.flip[0], d[self.axes[1]] * self.flip[1]
            out["head"] = (float(np.clip(tx / 0.8, -1, 1)), float(np.clip(ty / 0.8, -1, 1)))
            out["gyro"] = float(np.abs(gyr).max())
            if out["gyro"] > HEAD_MOVING_DPS or abs(tx) > TILT_OFF_G or abs(ty) > NOD_OFF_G:
                self.eyes_blocked_until = now + 1.0     # eyes roll with a moving head: not a glance
            if not self.on["tilt"] and abs(tx) > TILT_ON_G:
                self.on["tilt"] = True
                self.fire("tilt-left" if tx < 0 else "tilt-right", now,
                          "TILT  LEFT" if tx < 0 else "TILT  RIGHT", rec)
            elif self.on["tilt"] and abs(tx) < TILT_OFF_G:
                self.on["tilt"] = False
            if not self.on["nod"] and ty > NOD_ON_G and abs(tx) < TILT_OFF_G * 1.5:
                self.on["nod"] = True
                self.fire("head-move", now, "NOD", rec)
            elif self.on["nod"] and ty < NOD_OFF_G:
                self.on["nod"] = False
            # Head tipped BACK (looking up) = the opposite of a nod (not in the signal test yet)
            if not self.on["nod_up"] and ty < -NOD_UP_ON_G and abs(tx) < TILT_OFF_G * 1.5:
                self.on["nod_up"] = True
                self.fire("head-up", now, "NOD UP", rec)
            elif self.on["nod_up"] and ty > -NOD_OFF_G:
                self.on["nod_up"] = False

        # Glance: forehead sensors shift a little in OPPOSITE directions (left up + right down = LEFT).
        d7, d8 = r["d7"], r["d8"]
        h = (d7 - d8) * self.eye_flip
        opposite = d7 * d8 < 0 and min(abs(d7), abs(d8)) > GLANCE_EACH_UV
        small = max(abs(d7), abs(d8)) < GLANCE_MAX_UV
        if (not self.on["glance"] and opposite and small and abs(h) > GLANCE_UV
                and now > self.eyes_blocked_until):
            self.on["glance"] = True
            way = "left" if h > 0 else "right"
            back = self.last_glance[0] not in (None, way) and now - self.last_glance[1] < GLANCE_RETURN_S
            if back:
                self.last_glance = (None, now)          # eyes coming back to the middle: no light
            else:
                self.last_glance = (way, now)
                self.fire("look-" + way, now, "LOOK  " + way.upper(), rec)
        elif self.on["glance"] and abs(h) < GLANCE_UV * 0.4:
            self.on["glance"] = False
        out["eye"] = (float(np.clip(-h / 15, -1, 1)) if small else 0.0,        # dot goes where you look
                      float(np.clip(-r["v_now"] / q["v_sd"] / 12, -1, 1)))

        return out


def wait_for_headband(max_s=120, kind="muse-athena"):
    """Look for the headband over Bluetooth until it shows up (it switches itself off when idle).
    Windows also connects more reliably right after a scan has seen it.
    Only for Bluetooth headsets with a known address; others go straight to connecting."""
    import asyncio
    from bleak import BleakScanner
    from nzeus_mind.device import connection, saved_address
    mac = saved_address(kind)
    if connection(kind) != "mac" or not mac:
        return True
    print("Looking for the headband... (switch it on: press the button until the light comes on)")
    end = time.time() + max_s
    while time.time() < end:
        if asyncio.run(BleakScanner.find_device_by_address(mac, timeout=8)) is not None:
            print("Found it.")
            return True
        print("  not seen yet - is it on, USB unplugged, phone app closed?")
    print("Gave up after 2 minutes.")
    return False


def run(args):
    import pygame
    from nzeus_mind.device import Headset
    from nzeus_mind.recorder import SessionRecorder

    # ----- connect -----
    if args.headset != "fake" and not wait_for_headband(kind=args.headset):
        return
    hs = Headset(args.headset)
    print("Connecting the headband (Bluetooth)... USB unplugged, phone app closed.")
    for attempt in range(1, 4):
        try:
            hs.connect()
            break
        except Exception as e:
            print(f"  try {attempt}/3 failed: {e}")
            hs.close()
            if attempt == 3:
                print("Couldn't connect. Is the headband on and not connected to the phone?")
                return
            time.sleep(3)
            hs = Headset(args.headset)
    names = hs.pick_channels(["TP9", "AF7", "AF8", "TP10"]) or hs.eeg_names[:4]
    fs = hs.sample_rate
    rec = SessionRecorder("signal-test", hs, settings={
        "steps": [s[:2] for s in STEPS], "channels": names, "muscle_x": MUSCLE_X, "eye_x": EYE_X,
        "tilt_g": TILT_G, "gyro_dps": GYRO_DPS})
    print("Connected. Recording to", rec.folder)

    # ----- window -----
    W, H = args.size
    pygame.init()
    # Open the window in the MIDDLE of the screen, so "look at the middle" really is straight ahead
    dw, dh = pygame.display.get_desktop_sizes()[0]
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{max(0, (dw - W) // 2)},{max(0, (dh - H) // 2)}"
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("NZEUS Mind - signal test")
    s = W / 720                                              # scale everything to the window
    mono = pygame.font.match_font("consolas") or pygame.font.match_font("lucidaconsole")
    mono_bold = pygame.font.match_font("consolas", bold=True) or mono
    mono_s = pygame.font.Font(mono, int(15 * s))           # scope-style monospace text
    mono_m = pygame.font.Font(mono, int(19 * s))
    mono_l = pygame.font.Font(mono_bold, int(32 * s))
    mono_xl = pygame.font.Font(mono_bold, int(64 * s))
    clock = pygame.time.Clock()

    live = Live(fs)
    motion_buf = deque(maxlen=60)
    step_i = -1                  # -1 = waiting to start step 0
    step = None                  # dict while a step runs
    rest_readings, rest_motion = [], []
    shots = 0
    t_start = time.time()
    alpha = {"now": None, "rest": None, "t": 0.0}
    demo_t = 0.0
    DEMO = [("bite-left", "BITE  LEFT"), ("blink2", "DOUBLE BLINK"), ("look-right", "LOOK  RIGHT"),
            ("brows", "EYEBROWS"), ("bite-right", "BITE  RIGHT"), ("tilt-left", "TILT  LEFT")]

    def text(f, msg, color, x, y, center=False):
        img = f.render(msg, True, color)
        r = img.get_rect(midtop=(x, y)) if center else img.get_rect(topleft=(x, y))
        screen.blit(img, r)
        return r

    def wrap(f, msg, width):
        words, lines, line = msg.split(), [], ""
        for w_ in words:
            if f.size(line + " " + w_)[0] > width and line:
                lines.append(line)
                line = w_
            else:
                line = (line + " " + w_).strip()
        return lines + [line]

    def start_step(i):
        name, what, n, gap, dur = STEPS[i]
        gap, dur, lead = gap / args.speed, dur / args.speed, CUE_LEAD / args.speed
        now = time.time()
        cues = [now + lead + k * gap for k in range(n)]
        end = (cues[-1] + gap) if n else now + dur
        rec.event("step_start", name)
        live.blinks.clear()
        beep(660, 100)
        return {"i": i, "name": name, "what": what, "cues": cues, "next": 0, "end": end,
                "last_cue": -9}

    running = True
    while running:
        now = time.time()
        # ----- keys -----
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_SPACE and step is None and step_i + 1 < len(STEPS):
                    step_i += 1
                    step = start_step(step_i)
                elif e.key == pygame.K_r and step is None and step_i >= 0:
                    rec.event("redo", STEPS[step_i][0])
                    step = start_step(step_i)
                elif e.key == pygame.K_f:
                    rec.event("fail_mark", step["name"] if step else "")
                    live.toast = ("FAIL MARKED", now)
                elif e.key == pygame.K_s:
                    live.axes.reverse()
                elif e.key == pygame.K_h:
                    live.flip[0] *= -1
                elif e.key == pygame.K_v:
                    live.flip[1] *= -1
                elif e.key == pygame.K_e:
                    live.eye_flip *= -1
        if args.auto and step is None and step_i + 1 < len(STEPS):
            step_i += 1
            step = start_step(step_i)

        # ----- data -----
        new = hs.poll()
        rec.add_data(new)
        mo = hs.motion(new)                                    # accel x,y,z + gyro x,y,z (None: no motion sensor)
        if mo is not None:
            for col in mo.T:
                motion_buf.append(col)
        reading, screen_nums = None, {"emg_x": np.zeros(4), "eye": (0, 0), "head": (0, 0), "gyro": 0}
        eeg = None
        if hs.recent is not None and hs.recent.shape[1] >= 2 * fs:
            eeg = hs.latest_eeg(names, WINDOW_S)
            reading = live.levels(eeg)
            motion = np.array(list(motion_buf)[-26:]).T if len(motion_buf) >= 4 else None
            screen_nums = live.update(reading, motion, now, rec)

        if eeg is not None and now - alpha["t"] > 0.5:          # alpha meter, twice a second
            alpha["now"], alpha["t"] = alpha_ratio(eeg[[0, 3], -2 * fs:], fs), now
            if alpha["rest"] is None and len(live.hist) > 120:
                alpha["rest"] = alpha["now"]

        # ----- step timing -----
        if step:
            if step["next"] < len(step["cues"]) and now >= step["cues"][step["next"]]:
                rec.event("cue", step["name"])
                step["last_cue"] = now
                step["next"] += 1
                beep(1000, 90)
            if step["name"] == "rest" and reading:
                rest_readings.append(reading)
                if len(motion_buf):
                    rest_motion.append(motion_buf[-1])
            if now >= step["end"]:
                rec.event("step_end", step["name"])
                if step["name"] == "rest":
                    live.set_rest(rest_readings, rest_motion)
                    rec.note("rest_levels", {k: (v.tolist() if hasattr(v, "tolist") else v)
                                             for k, v in (live.rest or {}).items()})
                if step["name"] in ("eyes-closed", "rest") and eeg is not None:
                    rec.note(f"alpha_{step['name']}", alpha_ratio(eeg[[0, 3]], fs))
                    if step["name"] == "rest":
                        alpha["rest"] = alpha_ratio(eeg[[0, 3]], fs)
                beep(520, 200)
                step = None

        # ----- draw: styled like a bench oscilloscope -----
        screen.fill(SCOPE_BG)
        M = int(18 * s)                                    # outer margin
        GW = W - 2 * M                                     # graticule width

        # top status bar: brand, RUN, time base, trigger, clock
        text(mono_s, "NZEUS MIND", TXT, M, int(14 * s))
        run_r = pygame.Rect(M + int(122 * s), int(10 * s), int(54 * s), int(26 * s))
        pygame.draw.rect(screen, RUN_GREEN, run_r)
        text(mono_s, "RUN", (0, 0, 0), run_r.centerx, run_r.y + int(4 * s), center=True)
        text(mono_s, f"H {int(WINDOW_S * 1000 / 10)}ms/div", TXT, M + int(196 * s), int(14 * s))
        glow = max(0.0, 1 - (now - step["last_cue"]) / 0.8) if step else 0
        trig_r = pygame.Rect(M + int(380 * s), int(10 * s), int(78 * s), int(26 * s))
        pygame.draw.rect(screen, TRIG if glow > 0 else GRID_HI, trig_r, 0 if glow > 0 else 1)
        text(mono_s, "TRIG'D" if glow > 0 else "TRIG", (0, 0, 0) if glow > 0 else DIMTXT,
             trig_r.centerx, trig_r.y + int(4 * s), center=True)
        el = int(time.time() - t_start)
        text(mono_s, f"{el // 60:02d}:{el % 60:02d}", TXT, W - M - int(56 * s), int(14 * s))
        pygame.draw.line(screen, GRID_HI, (M, int(44 * s)), (W - M, int(44 * s)), 1)

        # step + instruction
        y = int(56 * s)
        if step:
            head_txt = f"STEP {step['i'] + 1:02d}/{len(STEPS)}  {step['name'].upper()}"
            msg = step["what"]
        elif step_i + 1 < len(STEPS):
            nxt = STEPS[step_i + 1]
            head_txt = "READY" if step_i < 0 else f"NEXT  {nxt[0].upper()}"
            msg = f"{nxt[1]}  [SPACE] to start."
        else:
            head_txt, msg = "COMPLETE", "Press ESC to save and score."
        text(mono_l, head_txt, TXT, M, y)
        y += int(42 * s)
        for line in wrap(mono_m, msg, GW)[:2]:
            text(mono_m, line, DIMTXT, M, y)
            y += int(26 * s)

        # NOW trigger box (big enough to see from the chair)
        now_r = pygame.Rect(M, int(166 * s), GW, int(52 * s))
        if glow > 0:
            pygame.draw.rect(screen, tuple(int(c * (0.35 + 0.65 * glow)) for c in TRIG), now_r)
            text(mono_l, "NOW", (0, 0, 0), now_r.centerx, now_r.y + int(8 * s), center=True)
        else:
            pygame.draw.rect(screen, GRID_HI, now_r, 1)
            if step and step["next"] < len(step["cues"]):
                left = step["cues"][step["next"]] - now
                msg = f"CUE {step['next'] + 1}/{len(step['cues'])}  in {left:3.1f} s"
            elif step:
                msg = f"{max(0, step['end'] - now):3.0f} s"
            else:
                msg = "WAITING"
            text(mono_m, msg, DIMTXT, now_r.centerx, now_r.y + int(14 * s), center=True)

        # main graticule: 10 x 8 divisions, 4 channels stacked (2 divisions each)
        gx, gy, gh = M, int(232 * s), int(600 * s)
        div_w, div_h = GW / 10, gh / 8
        pygame.draw.rect(screen, (0, 0, 0), (gx, gy, GW, gh))
        for i in range(1, 10):                             # dotted grid
            x = int(gx + i * div_w)
            for yy in range(gy, gy + gh, max(2, int(6 * s))):
                screen.set_at((x, yy), GRID)
        for j in range(1, 8):
            yy = int(gy + j * div_h)
            for x in range(gx, gx + GW, max(2, int(6 * s))):
                screen.set_at((x, yy), GRID)
        cxm, cym = int(gx + GW / 2), int(gy + gh / 2)
        for i in range(0, 50):                             # centre-line ticks, like a real scope
            x = int(gx + i * div_w / 5)
            pygame.draw.line(screen, GRID_HI, (x, cym - 3), (x, cym + 3), 1)
        for j in range(0, 40):
            yy = int(gy + j * div_h / 5)
            pygame.draw.line(screen, GRID_HI, (cxm - 3, yy), (cxm + 3, yy), 1)
        pygame.draw.rect(screen, GRID_HI, (gx, gy, GW, gh), 1)

        lane = gh / 4
        if eeg is not None:
            disp = live.f.display(eeg)
            idx = np.linspace(0, disp.shape[1] - 1, GW).astype(int)
            clip = screen.get_clip()
            screen.set_clip(pygame.Rect(gx + 1, gy + 1, GW - 2, gh - 2))
            for c in range(4):
                base = gy + c * lane + lane / 2
                yv = base - np.clip(disp[c, idx] / UV_PER_DIV, -1.6, 1.6) * div_h
                pts = list(zip(range(gx, gx + GW), yv.astype(int)))
                pygame.draw.lines(screen, CH_COLORS[c], False, pts, max(1, int(1.6 * s)))
                # channel marker on the left edge (like the coloured "1 2 3 4" tabs)
                tab = pygame.Rect(gx + 2, int(base - 9 * s), int(18 * s), int(18 * s))
                pygame.draw.rect(screen, CH_COLORS[c], tab)
                text(mono_s, str(c + 1), (0, 0, 0), tab.centerx, tab.y + int(1 * s), center=True)
            # detection markers drawn right on the wave where it happened
            label_room = {}                                # channel -> left edge of the newest label
            for t_mark, name, label in reversed(live.marks):
                age = now - t_mark
                if age > WINDOW_S:
                    continue
                x = int(gx + GW - age / WINDOW_S * GW)
                ch = MARK_CHANNEL.get(name, 0)
                yy = int(gy + ch * lane + int(14 * s))
                col = HEAD_COL if name in ("tilt-left", "tilt-right", "head-move") else CH_COLORS[ch]
                pygame.draw.polygon(screen, col, [(x - int(7 * s), yy), (x + int(7 * s), yy),
                                                  (x, yy + int(10 * s))])
                pygame.draw.line(screen, col, (x, yy + int(10 * s)), (x, int(gy + (ch + 1) * lane - 4)), 1)
                lbl = mono_s.render(label, True, col)
                lx = max(gx + int(26 * s), min(x + int(6 * s), gx + GW - lbl.get_width() - 4))
                if lx + lbl.get_width() + int(8 * s) < label_room.get(ch, 10 ** 6):
                    screen.blit(lbl, (lx, yy - int(4 * s)))     # room for the label
                    label_room[ch] = lx
                else:
                    label_room[ch] = min(label_room[ch], x)    # too crowded: triangle only
            screen.set_clip(clip)
        else:
            text(mono_m, "NO SIGNAL", DIMTXT, cxm, cym - int(10 * s), center=True)

        # channel boxes under the graticule: name, scale, live muscle buzz
        cy0 = gy + gh + int(8 * s)
        bw = (GW - 3 * int(6 * s)) // 4
        for c in range(4):
            r_ = pygame.Rect(gx + c * (bw + int(6 * s)), cy0, bw, int(46 * s))
            ex = screen_nums["emg_x"][c]
            pygame.draw.rect(screen, CH_COLORS[c], r_, 1)
            pygame.draw.rect(screen, CH_COLORS[c], (r_.x, r_.y, int(20 * s), r_.h))
            text(mono_s, str(c + 1), (0, 0, 0), r_.x + int(10 * s), r_.y + int(14 * s), center=True)
            text(mono_s, f"{names[c]} {SHORT[c]}", CH_COLORS[c], r_.x + int(26 * s), r_.y + int(4 * s))
            text(mono_s, f"{UV_PER_DIV}uV  x{ex:4.1f}", TRIG if ex > MUSCLE_X else DIMTXT,
                 r_.x + int(26 * s), r_.y + int(24 * s))

        # two XY displays with phosphor trails: EYES and HEAD
        xy_y, xy_h = cy0 + int(58 * s), int(215 * s)
        xy_w = (GW - int(10 * s)) // 2
        live.trail_eye.append(screen_nums["eye"])
        live.trail_head.append(screen_nums["head"])
        for k, (label, trail, col) in enumerate([("XY  EYES (AF7-AF8)", live.trail_eye, CH_COLORS[1]),
                                                 ("XY  HEAD (ACCEL)", live.trail_head, HEAD_COL)]):
            px = gx + k * (xy_w + int(10 * s))
            pygame.draw.rect(screen, (0, 0, 0), (px, xy_y, xy_w, xy_h))
            pygame.draw.rect(screen, GRID_HI, (px, xy_y, xy_w, xy_h), 1)
            ccx, ccy = px + xy_w // 2, xy_y + xy_h // 2 + int(8 * s)
            for i in range(1, 6):
                xx = int(px + i * xy_w / 6)
                for yy in range(xy_y + int(24 * s), xy_y + xy_h, max(2, int(6 * s))):
                    screen.set_at((xx, yy), GRID)
            for j in range(1, 4):
                yy = int(xy_y + int(24 * s) + j * (xy_h - int(24 * s)) / 4)
                for xx in range(px, px + xy_w, max(2, int(6 * s))):
                    screen.set_at((xx, yy), GRID)
            text(mono_s, label, DIMTXT, px + int(8 * s), xy_y + int(5 * s))
            pts = list(trail)
            for i, (dx, dy) in enumerate(pts):
                fade = (i + 1) / len(pts)
                pos = (int(ccx + dx * (xy_w / 2 - 14)), int(ccy + dy * (xy_h / 2 - 30)))
                pygame.draw.circle(screen, tuple(int(c_ * fade) for c_ in col), pos,
                                   max(1, int((2 + 5 * fade) * s)))

        # measurement panel: square indicator per signal + alpha
        my = xy_y + xy_h + int(12 * s)
        items = [("bite-left", "BITE-L"), ("bite", "BITE"), ("bite-right", "BITE-R"), ("brows", "BROWS"),
                 ("blink2", "BLINKx2"), ("look-left", "LOOK-L"), ("look-right", "LOOK-R"),
                 ("tilt-left", "TILT-L"), ("tilt-right", "TILT-R"), ("head-move", "NOD")]
        cols, cw, rh = 5, GW // 5, int(30 * s)
        for k, (key, label) in enumerate(items):
            x = gx + (k % cols) * cw
            yy = my + (k // cols) * rh
            g = max(0.0, 1 - (now - live.lights.get(key, -9)) / 0.9)
            led = pygame.Rect(x, yy + int(5 * s), int(14 * s), int(14 * s))
            pygame.draw.rect(screen, TRIG if g > 0 else GRID_HI, led, 0 if g > 0 else 1)
            text(mono_s, label, TXT if g > 0 else DIMTXT, x + int(22 * s), yy + int(2 * s))
        ay = my + 2 * rh + int(4 * s)
        ax_ = (alpha["now"] / alpha["rest"]) if alpha["now"] and alpha["rest"] else 1.0
        text(mono_s, f"ALPHA  x{ax_:3.1f}", TXT, gx, ay)
        seg_x, segs = gx + int(130 * s), 20
        seg_w = (GW - int(130 * s)) / segs
        for i in range(segs):
            on = i < min(segs, int(ax_ / 3 * segs))
            r_ = pygame.Rect(int(seg_x + i * seg_w), ay + int(3 * s), int(seg_w - 3), int(14 * s))
            pygame.draw.rect(screen, ALPHA_COL if on else GRID_HI, r_, 0 if on else 1)

        # soft-key bar along the bottom, like the buttons under a scope screen
        keys = ["SPACE next", "R redo", "F fail", "E/H/V/S flip", "ESC end"]
        kw = (GW - 4 * int(6 * s)) // 5
        ky = H - int(40 * s)
        for k, lab in enumerate(keys):
            r_ = pygame.Rect(gx + k * (kw + int(6 * s)), ky, kw, int(28 * s))
            pygame.draw.rect(screen, (26, 26, 26), r_)
            pygame.draw.rect(screen, GRID_HI, r_, 1)
            text(mono_s, lab, DIMTXT, r_.centerx, r_.y + int(5 * s), center=True)

        # latest detection, large, over the middle of the graticule (fades out)
        label, t_ = live.toast
        if label and now - t_ < 0.9:
            img = mono_xl.render(label, True, TRIG)
            img.set_alpha(int(255 * (1 - (now - t_) / 0.9)))
            screen.blit(img, img.get_rect(center=(cxm, gy + int(gh * 0.5))))

        pygame.display.flip()

        if args.demo_marks and eeg is not None and now - demo_t > 1.1:     # screenshots: fake detections
            demo_t = now
            name, label = DEMO[int(now) % len(DEMO)]
            live.fire(name, now, label, None)
        if args.shots and shots < 6 and time.time() - t_start > 3 + shots * 2.5:
            pygame.image.save(screen, str(Path(args.shots) / f"signal_test_{shots}.png"))
            shots += 1
        if args.auto and step is None and step_i + 1 >= len(STEPS):
            running = False
        if args.max_seconds and time.time() - t_start > args.max_seconds:
            running = False
        clock.tick(60)

    pygame.quit()
    hs.close()
    folder = rec.close()
    print("Saved to", folder)
    analyse(folder)


# =====================================================================
#  Analysis: which signals are reliable?
# =====================================================================
def _fit(a, b):
    """Pick the threshold + direction that best separates scores a from b."""
    vals = np.sort(np.concatenate([a, b]))
    best = (-1, 0.0, 1)
    for t in np.concatenate([[vals[0] - 1], (vals[:-1] + vals[1:]) / 2, [vals[-1] + 1]]):
        for sign in (1, -1):
            acc = ((sign * a > sign * t).sum() + (sign * b <= sign * t).sum()) / (len(a) + len(b))
            if acc > best[0]:
                best = (acc, t, sign)
    return best[1], best[2]


def best_split(a, b):
    """How often a simple threshold tells a from b, tested fairly ("leave one out"): each try
    is judged by a rule learned from all the OTHER tries. 0.5 = coin flip, 1.0 = perfect."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 2 or len(b) < 2:
        return None
    labels = np.r_[np.ones(len(a)), np.zeros(len(b))]
    scores = np.r_[a, b]
    right = 0
    for i in range(len(scores)):
        keep = np.arange(len(scores)) != i
        t, sign = _fit(scores[keep][labels[keep] == 1], scores[keep][labels[keep] == 0])
        right += (sign * scores[i] > sign * t) == bool(labels[i])
    return float(right / len(scores))


def load_session(folder):
    folder = Path(folder)
    info = json.loads((folder / "info.json").read_text())
    ev = []
    for line in (folder / "events.csv").read_text().splitlines()[1:]:
        t, unix, name, detail = (line.split(",", 3) + [""])[:4]
        ev.append((float(unix), name, detail))
    eeg = np.loadtxt(folder / "eeg.csv", delimiter=",", ndmin=2).T
    d = info["streams"]["eeg"]
    names = info.get("settings", {}).get("channels") or d["eeg_names"].split(",")[:4]
    all_names = d["eeg_names"].split(",")
    rows = [d["eeg_channels"][all_names.index(n)] for n in names]
    out = {"info": info, "events": ev, "fs": d["sampling_rate"],
           "eeg": eeg[rows], "eeg_t": eeg[d["timestamp_channel"]]}
    mf = folder / "motion.csv"
    if mf.exists() and "accel_channels" in info["streams"].get("motion", {}):
        m = np.loadtxt(mf, delimiter=",", ndmin=2).T
        md = info["streams"]["motion"]
        out["acc"], out["gyro"] = m[md["accel_channels"]], m[md["gyro_channels"]]
        out["mot_t"] = m[md["timestamp_channel"]]
    return out


def analyse(folder, quiet=False):
    S = load_session(folder)
    fs, t = S["fs"], S["eeg_t"]
    f = Filters(fs)
    m = f.muscle(S["eeg"])
    n = int(0.25 * fs)
    # muscle buzz level over time: RMS over a sliding 0.25 s window, per sensor
    env = np.sqrt(np.array([np.convolve(c ** 2, np.ones(n) / n, "same") for c in m]))
    v, h = eye_mix(f.eye(S["eeg"]))
    # glance direction: slow left-minus-right forehead signal, shift after the cue vs. just before
    slow = sosfiltfilt(butter(2, 5, btype="low", fs=fs, output="sos"),
                       S["eeg"][1:3] - S["eeg"][1:3].mean(axis=1, keepdims=True), axis=-1)
    h_slow = slow[0] - slow[1]

    # step time ranges
    steps, cues, open_ = {}, {}, {}
    for unix, name, detail in S["events"]:
        if name == "step_start":
            open_[detail] = unix
            cues[detail] = []                      # a redo replaces the earlier attempt
        elif name == "step_end" and detail in open_:
            steps[detail] = (open_.pop(detail), unix)
        elif name == "cue":
            cues.setdefault(detail, []).append(unix)
    if "rest" not in steps:
        print("No finished 'rest' step, can't score.")
        return None
    r0, r1 = steps["rest"]
    rest = (t >= r0 + 2) & (t <= r1)
    emg_rest = np.median(env[:, rest], axis=1) + 1e-9
    v_sd, h_sd = v[rest].std() + 1e-9, h[rest].std() + 1e-9
    has_motion = "acc" in S and S["acc"].size > 10
    if has_motion:
        mt = S["mot_t"]
        mrest = (mt >= r0 + 2) & (mt <= r1)
        g0 = S["acc"][:, mrest].mean(axis=1)

    def trial(cue, length=1.5):
        w = (t >= cue) & (t <= cue + length)
        if w.sum() < fs * 0.5:
            return None
        e = env[:, w].max(axis=1) / emg_rest
        vi, hi = np.argmax(np.abs(v[w])), np.argmax(np.abs(h[w]))
        tr = {"emg": e, "v": v[w][vi] / v_sd, "h": h[w][hi] / h_sd,
              "shift": float(h_slow[(t >= cue + 0.3) & (t <= cue + 0.9)].mean()
                             - h_slow[(t >= cue - 0.4) & (t < cue)].mean())}
        if has_motion:
            mw = (mt >= cue) & (mt <= cue + 2.5)
            if mw.sum() > 5:
                d = S["acc"][:, mw] - g0[:, None]
                tr["acc"] = d[:, np.argmax(np.abs(d).max(axis=0))]
                gy = S["gyro"][:, mw]
                tr["gyro"] = gy[:, np.argmax(np.abs(gy).max(axis=0))]
        return tr

    T = {name: [x for x in (trial(c) for c in cs) if x] for name, cs in cues.items()}
    res = {"folder": str(folder), "trials": {k: len(v_) for k, v_ in T.items()}, "checks": {}}

    def check(key, label, value, what):
        res["checks"][key] = {"label": label, "value": value, "what": what}

    def frac(xs):
        return float(np.mean(xs)) if len(xs) else None

    ear = lambda tr: max(tr["emg"][0], tr["emg"][3])
    fore = lambda tr: max(tr["emg"][1], tr["emg"][2])
    bites = T.get("bite", []) + T.get("bite-left", []) + T.get("bite-right", [])
    check("bite_found", "Bite is picked up", frac([ear(x) > MUSCLE_X for x in bites]),
          "share of bite cues with ear buzz over 4x quiet")
    check("bite_side", "LEFT vs RIGHT bite can be told apart",
          best_split([math.log(x["emg"][0] / x["emg"][3]) for x in T.get("bite-left", [])],
                     [math.log(x["emg"][0] / x["emg"][3]) for x in T.get("bite-right", [])]),
          "left-ear vs right-ear buzz")
    check("brows_found", "Eyebrow raise is picked up", frac([fore(x) > MUSCLE_X for x in T.get("brows", [])]),
          "share of eyebrow cues with forehead buzz over 4x quiet")
    check("brows_vs_bite", "Eyebrows vs bite can be told apart",
          best_split([math.log(fore(x) / ear(x)) for x in T.get("brows", [])],
                     [math.log(fore(x) / ear(x)) for x in bites]), "forehead buzz vs ear buzz")
    check("blink_found", "Double blink is picked up", frac([abs(x["v"]) > EYE_X for x in T.get("blink2", [])]),
          "share of blink cues with a big together-swing at the forehead")
    looks = T.get("look-left", []) + T.get("look-right", [])
    check("look_found", "Glances are picked up", frac([abs(x["shift"]) > GLANCE_UV for x in looks]),
          "share of glance cues with a 5 uV left-minus-right shift")
    check("look_side", "LEFT vs RIGHT glance can be told apart",
          best_split([x["shift"] for x in T.get("look-left", [])], [x["shift"] for x in T.get("look-right", [])]),
          "direction of the left-minus-right shift")
    check("look_vs_blink", "Glance vs blink can be told apart",
          best_split([math.log(abs(x["h"]) / (abs(x["v"]) + 1e-9) + 1e-9) for x in looks],
                     [math.log(abs(x["h"]) / (abs(x["v"]) + 1e-9) + 1e-9) for x in T.get("blink2", [])]),
          "opposite-swing vs together-swing")
    if has_motion:
        tl = [x["acc"] for x in T.get("tilt-left", []) if "acc" in x]
        tr_ = [x["acc"] for x in T.get("tilt-right", []) if "acc" in x]
        if tl and tr_:
            tl, tr_ = np.array(tl), np.array(tr_)
            sep = np.abs(tl.mean(0) - tr_.mean(0)) / (np.concatenate([tl, tr_]).std(0) + 1e-9)
            ax = int(np.argmax(sep))
            check("tilt_side", f"LEFT vs RIGHT head tilt can be told apart (accel axis {ax})",
                  best_split(tl[:, ax], tr_[:, ax]), "sideways gravity change")
            check("tilt_found", "Head tilts are picked up",
                  frac([abs(x[ax]) > TILT_G for x in np.concatenate([tl, tr_])]), "share over 0.25 g sideways")
            res["tilt_axis"] = ax
        nods = [x["gyro"] for x in T.get("nod", []) if "gyro" in x]
        if nods:
            nods = np.array(nods)
            check("nod_found", "Nods are picked up", frac(list(np.abs(nods).max(1) > GYRO_DPS)),
                  "share of nod cues over 80 deg/s")
            res["nod_axis"] = int(np.argmax(np.abs(nods).mean(0)))

    # alpha (eyes closed vs open) and false alarms while acting normal
    for k in ("rest", "eyes-closed"):
        if k in steps:
            a, b = steps[k]
            w = (t >= a + 2) & (t <= b)
            if w.sum() > fs * 4:
                res[f"alpha_{k}"] = alpha_ratio(S["eeg"][[0, 3]][:, w], fs)
    if "alpha_rest" in res and "alpha_eyes-closed" in res:
        res["alpha_x"] = res["alpha_eyes-closed"] / res["alpha_rest"]
    if "natural" in steps:
        a, b = steps["natural"]
        det = [d for u, nm, d in S["events"] if nm == "detect" and a <= u <= b]
        mins = (b - a) / 60
        res["false_alarms_per_min"] = {k: round(det.count(k) / mins, 1) for k in sorted(set(det))}

    # live lights: did the right light fire after each cue?
    hits = {}
    for name, cs in cues.items():
        want = {"bite": ("bite", "bite-left", "bite-right"), "bite-left": ("bite-left",),
                "bite-right": ("bite-right",), "blink2": ("blink2",), "look-left": ("look-left",),
                "look-right": ("look-right",), "brows": ("brows",), "tilt-left": ("tilt-left",),
                "tilt-right": ("tilt-right",), "nod": ("head-move",)}.get(name)
        if want:
            got = sum(any(nm == "detect" and d in want and c <= u <= c + 2.0 for u, nm, d in S["events"])
                      for c in cs)
            hits[name] = f"{got}/{len(cs)}"
    res["live_hits"] = hits

    (Path(folder) / "signal_results.json").write_text(json.dumps(res, indent=1, default=float))
    if not quiet:
        print_report(res)
    return res


def print_report(res):
    def verdict(x):
        if x is None:
            return "  ?   not tested"
        mark = "GOOD" if x >= 0.9 else "SOME" if x >= 0.7 else "NO  "
        return f"{mark} {x * 100:4.0f}%"
    print("\n=========== SIGNAL TEST RESULTS ===========")
    print("(GOOD = 90%+ of tries, SOME = 70-90%, NO = below. Left/right: 50% = a coin flip.")
    print(" With only 10-12 tries, 70-80% can still be luck: trust GOOD, re-test SOME.)\n")
    for c in res["checks"].values():
        print(f"  {verdict(c['value'])}   {c['label']}")
    if "alpha_x" in res:
        print(f"\n  Alpha waves, eyes closed vs open: x{res['alpha_x']:.1f}  (above 1.5 = clear)")
    if "false_alarms_per_min" in res:
        fa = res["false_alarms_per_min"]
        print("  False alarms while acting normal (per minute):",
              ", ".join(f"{k} {v}" for k, v in fa.items()) or "none")
    print("  Live lights that fired on the right cue:", ", ".join(f"{k} {v}" for k, v in res["live_hits"].items()))
    print("\nSaved: signal_results.json in the session folder")


def main():
    ap = argparse.ArgumentParser(description="NZEUS Mind signal test")
    ap.add_argument("--headset", default="muse-athena")
    ap.add_argument("--analyse", help="score a finished session folder")
    ap.add_argument("--size", default="720x1280", help="window size, 9:16 (e.g. 810x1440)")
    ap.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--shots", help=argparse.SUPPRESS)
    ap.add_argument("--demo-marks", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--speed", type=float, default=1.0, help=argparse.SUPPRESS)
    ap.add_argument("--max-seconds", type=float, default=0, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.analyse:
        analyse(args.analyse)
        return
    args.size = tuple(int(v) for v in args.size.lower().split("x"))
    run(args)


if __name__ == "__main__":
    main()
