"""
Relax meter: how relaxed your brain is, from 0 % to 100 %, based on alpha waves.

Alpha waves (8-12 Hz) get stronger when you relax, especially with your eyes closed.
They are strongest over the back and sides of the head, so on the Muse we use the
sensors behind the ears (TP9 / TP10).

How it works:
  1. Every update, take the last WINDOW seconds, and measure what share of the
     brain-wave power (2-30 Hz) is alpha (8-12 Hz). That share is the "alpha ratio".
  2. Calibrate once per session: 20 s eyes open (your "awake" level) and 20 s eyes
     closed (your "relaxed" level). Everyone's alpha is different, so this makes the
     scale personal: eyes-open level = 0 %, eyes-closed level = 100 %.
  3. Smooth it so the light changes gently, not every blink.
  Big spikes (blinks, jaw, moving) are skipped instead of counted.
"""
import numpy as np
from scipy.signal import welch, iirnotch, filtfilt

WINDOW = 4.0          # seconds of signal per reading
SMOOTH = 0.15         # 0-1: how much each new reading moves the meter (smaller = calmer)
SPIKE = 4.0           # skip a reading if total power is 4x the calibration level (blink, jaw, movement)


class RelaxMeter:
    def __init__(self, sample_rate, mains_hz=50):
        self.fs = sample_rate
        self.notch = iirnotch(mains_hz, 30, fs=sample_rate)
        self.low = None          # alpha ratio with eyes open  (= 0 %)
        self.high = None         # alpha ratio with eyes closed (= 100 %)
        self.typical_power = None
        self.score = None        # smoothed 0..1

    def measure(self, window):
        """Alpha ratio and total power for a (channels x samples) window in microvolts."""
        x = window - window.mean(axis=1, keepdims=True)
        x = filtfilt(*self.notch, x, axis=1)
        f, p = welch(x, fs=self.fs, nperseg=min(x.shape[1], 2 * self.fs), axis=1)
        alpha = p[:, (f >= 8) & (f <= 12)].sum(axis=1)
        total = p[:, (f >= 2) & (f <= 30)].sum(axis=1)
        return float(np.mean(alpha / total)), float(np.mean(total))

    def calibrate(self, open_windows, closed_windows):
        """Windows recorded with eyes open and eyes closed. Returns how much alpha rose (x)."""
        open_m = [self.measure(w) for w in open_windows]
        closed_m = [self.measure(w) for w in closed_windows]
        self.typical_power = float(np.median([p for _, p in open_m + closed_m]))
        # Leave out spikes (a swallow or movement during calibration made alpha look tiny
        # in the 2026-11-25 recording) - the same rule update() uses live.
        clean = lambda m: [r for r, p in m if p <= SPIKE * self.typical_power] or [r for r, _ in m]
        self.low = float(np.median(clean(open_m)))
        self.high = float(np.median(clean(closed_m)))
        self.score = None
        return self.high / self.low

    def update(self, window):
        """Feed the newest WINDOW seconds. Returns the smoothed score 0..1, or None while unknown."""
        ratio, power = self.measure(window)
        if power > SPIKE * self.typical_power:
            return self.score                          # blink / jaw / movement: ignore this reading
        span = max(self.high - self.low, 1e-6)
        raw = min(1.0, max(0.0, (ratio - self.low) / span))
        self.score = raw if self.score is None else self.score + SMOOTH * (raw - self.score)
        return self.score
