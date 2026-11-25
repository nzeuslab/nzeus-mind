"""
Jaw-clench detector.

Biting down tightens the chewing muscle at the temples. The sensors behind the
ears pick that up as a fast "buzz" (20-100 Hz), much stronger than brain waves.

How it decides:
  1. Calibrate: measure how much buzz there is while you relax ("rest level").
  2. Every update, measure the buzz in the last 0.25 s and compare: strength = buzz / rest.
  3. Strength above THRESHOLD  -> a bite starts.
     Strength falls below 60 % of THRESHOLD -> the bite ends (the gap stops flickering).
  4. A CLICK is a deliberate double bite:  quiet -> bite, bite -> quiet.
       - exactly two bites, ending within DOUBLE_WINDOW seconds of each other
       - no bite for QUIET_BEFORE seconds before the first one
       - no third bite for QUIET_AFTER seconds after the second one
     Chewing is a non-stop stream of bites, so it never passes the quiet checks.
     (Stress test 2026-11-25: chewing gave 19 false clicks before this rule.)
"""
import numpy as np
from scipy.signal import butter, iirnotch, filtfilt

THRESHOLD = 4.0          # bite = buzz at least 4x the resting level
RELEASE = 0.6            # bite ends below 60 % of the threshold...
PEAK_DROP = 0.35         # ...or below 35 % of this bite's own peak (splits two quick bites
                         #    that never fully relax in between). None = off
REARM = 1.8              # after such a split, the next bite must rise 1.8x above the dip
MIN_BITE = 0.08          # seconds: shorter spikes are ignored
MAX_BITE = 2.5           # seconds: longer is a hold, not a bite
DOUBLE_WINDOW = 1.0      # seconds between the end of bite 1 and the end of bite 2
                         # (his real double bites: 0.5-0.9 s; single bites came 1.2+ s apart)
QUIET_BEFORE = 1.0       # seconds with no bite before the first bite of a double
QUIET_AFTER = 0.6        # seconds with no new bite after the second bite (then it clicks)
LOCKOUT = 1.0            # seconds after a click before another can happen
LAST = 0.25              # seconds of signal used for each strength reading


class JawDetector:
    def __init__(self, sample_rate, mains_hz=50):
        self.fs = sample_rate
        high = min(100, 0.45 * sample_rate)                  # stay below half the sample rate
        self.band = butter(4, [20, high], btype="band", fs=sample_rate)
        self.notch = iirnotch(mains_hz, 30, fs=sample_rate)  # remove mains hum (50 Hz in Kuwait)
        self.rest_level = None
        self.reset()

    def reset(self):
        """Forget recent bites (e.g. when starting a new test step)."""
        self.biting = False
        self.bite_start = 0.0
        self.peak = 0.0            # strongest reading in the current bite
        self.start_level = THRESHOLD   # what the next bite must exceed to start
        self.bites = []            # recent valid bites as (start, end)
        self.pending = False       # True = two bites seen, waiting to make sure no third comes
        self.last_click = -99.0

    def buzz(self, window):
        """Muscle buzz in the last LAST seconds: RMS after filtering, strongest channel wins."""
        x = window - window.mean(axis=1, keepdims=True)      # remove each channel's offset
        x = filtfilt(*self.band, x, axis=1)
        x = filtfilt(*self.notch, x, axis=1)
        tail = x[:, -int(LAST * self.fs):]
        return float(np.sqrt((tail ** 2).mean(axis=1)).max())

    def calibrate(self, rest_windows):
        """rest_windows: list of (channels x samples) arrays recorded while relaxed."""
        self.rest_level = float(np.median([self.buzz(w) for w in rest_windows]))

    def update(self, window, now):
        """Feed the newest window. Returns (strength, events).
        Events: 'bite' when a bite ends, 'cancel' when a third bite spoils a double, 'double' = click."""
        strength = self.buzz(window) / self.rest_level
        events = []

        if not self.biting:
            # Below the trigger line the "must exceed" level goes back to normal
            if strength < THRESHOLD:
                self.start_level = THRESHOLD
            if strength > self.start_level:
                self.biting, self.bite_start, self.peak = True, now, strength
                if self.pending:             # a third bite: this is chewing, not a click
                    self.pending = False
                    events.append("cancel")
        else:
            self.peak = max(self.peak, strength)
            end_level = THRESHOLD * RELEASE
            if PEAK_DROP is not None:
                end_level = max(end_level, self.peak * PEAK_DROP)
            if strength < end_level:
                self._end_bite(now, strength, events)
                self.start_level = max(THRESHOLD, strength * REARM)

        # Two bites seen and still quiet long enough after the second one -> click
        if self.pending and not self.biting and now - self.bites[-1][1] >= QUIET_AFTER:
            self.pending = False
            if now - self.last_click >= LOCKOUT:
                events.append("double")
                self.last_click = now
            self.bites = []
        return strength, events

    def _end_bite(self, now, strength, events):
        """A bite just ended: keep it if its length makes sense, then check for a double."""
        self.biting = False
        if MIN_BITE <= now - self.bite_start <= MAX_BITE:
            events.append("bite")
            self.bites = [b for b in self.bites if now - b[1] <= 5] + [(self.bite_start, now)]
            self._check_double(now)

    def _check_double(self, now):
        """After a bite ends: are the last two bites a clean double?"""
        if len(self.bites) < 2:
            return
        (s1, e1), (s2, e2) = self.bites[-2], self.bites[-1]
        before = [b for b in self.bites[:-2] if s1 - b[1] < QUIET_BEFORE]
        if e2 - e1 <= DOUBLE_WINDOW and not before:
            self.pending = True
        else:
            self.pending = False
