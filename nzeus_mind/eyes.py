"""
Blinks, as a switch: tells a deliberate DOUBLE BLINK from the blinks you make all day.

    det = BlinkDetector(fs)
    for event, when in det.feed(forehead, ears):      # new samples only, each call
        ...                                           # ("blink", t) for every blink, ("double", t) for two in a row

forehead / ears: (2 x n) arrays in microvolts, the two forehead sensors (AF7, AF8 on a Muse) and the two
ear sensors (TP9, TP10). Give it only NEW samples each time: it keeps its own filters running.

What a blink looks like here (measured on his signal tests, 2026-11-30): the eyelid sweeps over the eye and
the forehead sensors swing up 150-400 microvolts and back within about a third of a second. A deliberate
double blink is two of those 0.25-0.6 s apart. Two things fake that swing, and each brings a muscle "buzz"
(fast 20-100 Hz wobble) a blink doesn't have:
  - raising your eyebrows: buzz on the forehead
  - biting: buzz at the ears
So a swing only counts as a blink while both buzzes stay near their quiet level.

It cannot tell WHERE you look: a headband feels the eyelids and big sideways glances, nothing finer.
"""
from collections import deque

import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi

# sensors, best first, per job (headsets name their spots differently)
EYE_SENSORS = ["AF7", "AF8", "Fp1", "Fp2", "F7", "F8", "AF3", "AF4", "F3", "F4"]
EAR_SENSORS = ["TP9", "TP10", "T7", "T8", "FT7", "FT8", "T3", "T4", "A1", "A2"]

BLINK_UV = 75.0         # a blink swings the forehead pair at least this far (his deliberate ones: 150-400)
SECOND_UV = 75.0        # the SECOND blink of a double may be softer than the first (people ease off): this far
BLINK_MAX_UV = 700.0    # ...and not more than this (bigger = eyebrows or the band being touched)
BLINK_MIN_S = 0.05      # how long the swing lasts: his deliberate blinks 0.09-0.18 s; shorter = the filter ringing...
BLINK_MAX_S = 0.20      # ...longer = eyebrows (0.2-0.4 s), looking down / up, or the head moving
GAP_MIN_S = 0.18        # a double blink: the second blink starts 0.18-0.75 s after the first
GAP_MAX_S = 0.75
FORE_BUZZ_X = 7.0       # forehead muscle buzz over 7x its quiet level = eyebrows (his blinks: 1.4-6.4x, eyebrows up to 14x)
EAR_BUZZ_X = 6.5        # ear muscle buzz over 6.5x its quiet level = a bite (his blinks: 1.2-5.4x, bites 8-16x)
BUZZ_FLOOR_UV = 4.0     # (quiet level never counted lower than this, so a very still moment isn't "x3" of nothing)
QUIET_AFTER_S = 0.5     # after a double blink, nothing fires for this long (the eyes settle)
AFTER_S = 0.0           # a swing can be judged a moment after it ends (tried 0.12 s for bites, 2026-11-30: no gain)


class BlinkDetector:
    def __init__(self, fs):
        self.fs = fs
        self._eye = butter(2, [0.5, 6], btype="band", fs=fs, output="sos")       # the slow swing of a blink
        self._buzz = butter(4, [20, min(100, 0.45 * fs)], btype="band", fs=fs, output="sos")
        self._eye_zi = None
        self._fore_zi = None
        self._ear_zi = None
        self.t = 0.0                       # seconds of signal seen so far (its own clock: counts samples)
        self.fore_buzz = self.ear_buzz = 0.0
        self._quiet = deque(maxlen=80)     # (forehead buzz, ear buzz) every 0.25 s: the last 20 s
        self._quiet_next = 0.0
        self.swings = deque(maxlen=2000)   # every finished swing, for tuning: (start, peak uV, width s, fore x, ear x, kept?)
        self._above = None                 # the swing in progress: [start, peak uV, peak time, worst fore x, worst ear x]
        self._pending = []                 # swings that ended, waiting AFTER_S for their verdict
        self._last_blink = None            # time of the last single blink (waiting for a second one)
        self._silent_until = 0.0
        self.blocked_until = 0.0           # set by the caller while the head moves: eyes roll with it

    def block(self, seconds):
        """Ignore the eyes for a while (the head is moving, so the sensors shift on the skin)."""
        self.blocked_until = max(self.blocked_until, self.t + seconds)

    def _quiet_levels(self):
        if len(self._quiet) < 8:
            return BUZZ_FLOOR_UV, BUZZ_FLOOR_UV
        q = np.median(np.array(self._quiet), axis=0)
        return max(q[0], BUZZ_FLOOR_UV), max(q[1], BUZZ_FLOOR_UV)

    def feed(self, forehead, ears=None):
        """New samples in, events out: [("blink", t), ("double", t)] with t in seconds on this detector's clock."""
        forehead = np.atleast_2d(np.asarray(forehead, dtype=float))
        n = forehead.shape[1]
        if n == 0:
            return []
        if self._eye_zi is None:           # start the filters at the first sample's level (no start-up kick)
            zi = sosfilt_zi(self._eye)
            self._eye_zi = zi[:, None, :] * forehead[:, :1][None, :, :]
            self._fore_zi = np.zeros((self._buzz.shape[0], forehead.shape[0], 2))
            if ears is not None:
                self._ear_zi = np.zeros((self._buzz.shape[0], np.atleast_2d(ears).shape[0], 2))
        slow, self._eye_zi = sosfilt(self._eye, forehead, axis=-1, zi=self._eye_zi)
        v = slow.mean(axis=0)                                   # both forehead sensors together
        fb, self._fore_zi = sosfilt(self._buzz, forehead, axis=-1, zi=self._fore_zi)
        fore = np.abs(fb).max(axis=0)
        if ears is not None and self._ear_zi is not None:
            eb, self._ear_zi = sosfilt(self._buzz, np.atleast_2d(np.asarray(ears, dtype=float)), axis=-1,
                                       zi=self._ear_zi)
            ear = np.abs(eb).max(axis=0)
        else:
            ear = np.zeros(n)

        events = []
        dt = 1.0 / self.fs
        k = dt / 0.1                                            # buzz levels smoothed over ~0.1 s
        for i in range(n):
            self.t += dt
            self.fore_buzz += k * (fore[i] - self.fore_buzz)
            self.ear_buzz += k * (ear[i] - self.ear_buzz)
            q_fore, q_ear = self._quiet_levels()
            fore_x, ear_x = self.fore_buzz / q_fore, self.ear_buzz / q_ear
            if self.t >= self._quiet_next:
                self._quiet_next = self.t + 0.25
                if self._above is None:                         # (not during a swing: that's not "quiet")
                    self._quiet.append((self.fore_buzz, self.ear_buzz))
            x = v[i]
            # swings that just ended wait a moment: a bite's buzz peaks a little AFTER its swing
            for p in self._pending:
                p[3], p[4] = max(p[3], fore_x), max(p[4], ear_x)
            while self._pending and self.t >= self._pending[0][5]:
                self._decide(self._pending.pop(0), events)
            if self._above is None:
                if x > min(BLINK_UV, SECOND_UV):
                    self._above = [self.t, x, self.t, fore_x, ear_x]
                continue
            a = self._above
            a[3], a[4] = max(a[3], fore_x), max(a[4], ear_x)
            if x > a[1]:
                a[1], a[2] = x, self.t
            if x > a[1] * 0.5 and self.t - a[0] < BLINK_MAX_S * 2:
                continue                                        # still in the swing
            start, peak, _, worst_fore, worst_ear = a           # the swing is over
            self._above = None
            self._pending.append([start, peak, self.t - start, worst_fore, worst_ear, self.t + AFTER_S])
        return events

    def _decide(self, swing, events):
        """A finished swing, AFTER_S later: was it a blink? And the second of a double?"""
        start, peak, width, worst_fore, worst_ear, _ = swing
        buzzing = worst_fore >= FORE_BUZZ_X or worst_ear >= EAR_BUZZ_X
        ok = (BLINK_MIN_S <= width <= BLINK_MAX_S and peak <= BLINK_MAX_UV and not buzzing
              and start >= self.blocked_until and start >= self._silent_until)
        self.swings.append((start, peak, width, worst_fore, worst_ear, ok))
        if not ok:
            if buzzing or peak > BLINK_MAX_UV:
                self._last_blink = None                         # a bite / eyebrows: whatever came before is void
            return
        second = self._last_blink is not None and GAP_MIN_S <= start - self._last_blink <= GAP_MAX_S
        if second and peak >= SECOND_UV:
            events.append(("blink", start))
            events.append(("double", self.t))
            self._last_blink = None
            self._silent_until = self.t + QUIET_AFTER_S
        elif peak >= BLINK_UV:                                  # a full blink: maybe the first of a double
            events.append(("blink", start))
            self._last_blink = start


# =====================================================================
#  Scanning: typing with one switch (the double blink)
# =====================================================================
SCAN_S = 1.2            # each row, then each key, stays lit this long
FIRST_S = 1.6           # ...the first one a little longer (your eyes need a moment to find it)
PASSES = 2              # inside a row: after 2 rounds with no pick, back to choosing a row
AFTER_PICK_S = 0.8      # a short breath after a key is typed, before the rows start again
CONFIRM_S = 3.0         # SEND and CLOSE ask "sure?": the highlight waits on them this long for a second pick
SKIP_KEYS = ("CENTER",)  # keys that only make sense with head control


class Scanner:
    """The highlight walks by itself; a pick (a double blink) chooses what is lit.

        level "rows": one whole row is lit at a time     -> pick = go into that row
        level "keys": one key of that row is lit at a time -> pick = type that key

    The classic way to type with a single switch, so it works for someone who can only blink.
    It drives a Keyboard (keyboard.py) by setting its row and col.

        scan = Scanner(kb, now)
        scan.tick(now)               # every frame: moves the highlight when it's time
        if scan.pick(now):           # on a double blink: True = "press the lit key now" ...
            scan.after_press(kb.press(now), now)       # ...then tell it what the key did
    """

    def __init__(self, kb, now, step_s=SCAN_S):
        self.kb = kb
        self.step = step_s
        self.level = "rows"
        self.passes = 0
        self.hold_until = 0.0              # waiting on SEND / CLOSE for the second pick
        self.kb.row = self._rows()[0]
        self.kb.col = 0
        self.next = now + FIRST_S * self.step / SCAN_S
        self.lit_since = now               # when the current row / key lit up

    # ----- what can be lit -----
    def _rows(self):
        """Row numbers in scanning order: the suggestions first, but only when there are some."""
        rows = self.kb.rows()
        letters = list(range(1, len(rows)))
        return ([0] if any(rows[0]) else []) + letters

    def _cols(self):
        """Keys of the current row in scanning order (Arabic starts from the right), without empty ones."""
        row = self.kb.rows()[self.kb.row]
        cols = [c for c, key in enumerate(row) if key and key not in SKIP_KEYS]
        return list(reversed(cols)) if self.kb.lang == "ar" else cols

    def _light(self, now, first=False):
        self.lit_since = now
        self.next = now + (FIRST_S if first else SCAN_S) * self.step / SCAN_S

    # ----- every frame -----
    def tick(self, now):
        """Move the highlight on when its time is up. Returns True if it moved."""
        if now < self.hold_until or now < self.next:
            return False
        self.hold_until = 0.0
        if self.level == "rows":
            order = self._rows()
            i = order.index(self.kb.row) if self.kb.row in order else -1
            self.kb.row = order[(i + 1) % len(order)]
        else:
            cols = self._cols()
            i = cols.index(self.kb.col) if self.kb.col in cols else -1
            if i + 1 >= len(cols):                       # end of the row
                self.passes += 1
                if self.passes >= PASSES:                # nobody picked: back to the rows
                    self.level = "rows"
                    self._light(now, first=True)
                    return True
                i = -1
            self.kb.col = cols[i + 1]
        self._light(now)
        return True

    # ----- a double blink -----
    def pick(self, now):
        """Returns True when the lit KEY should be pressed now; False when it only went into a row."""
        if self.level == "rows":
            cols = self._cols()
            if not cols:
                return False
            self.level, self.passes = "keys", 0
            self.kb.col = cols[0]
            self._light(now, first=True)
            return False
        return True

    def after_press(self, result, now):
        """What the pressed key did (kb.press's answer) decides where the highlight goes next."""
        if result in ("arm-send", "arm-close"):          # "sure?": stay on the key for the second pick
            self.hold_until = now + CONFIRM_S
            self.next = self.hold_until
            return
        self.level, self.passes, self.hold_until = "rows", 0, 0.0
        order = self._rows()
        self.kb.row = order[0]
        self.kb.col = 0
        self.lit_since = now
        self.next = now + AFTER_PICK_S + FIRST_S * self.step / SCAN_S
