"""
Heart rate from the headset's light sensors (PPG: light bounced off the skin pulses with each heartbeat).

How: take the last 10 s of every light channel, keep only heartbeat speeds (0.7-3 beats per second
= 42-180 bpm), and find the strongest repeating speed. The channels are added up after each is
scaled to the same size, so one noisy channel can't decide on its own.
It only answers when the pulse stands out clearly ("clarity"); moving or talking breaks the pulse,
and then it says nothing instead of guessing.

Found on the Muse S Athena (2026-11-25 wear test): 80-83 bpm at rest, two methods agreeing.
Nobody wearing it gave a fake ~45 bpm "pulse" from room light flicker, so readings need the
headset on the skin; the clarity check is tuned to reject that.
"""
import numpy as np
from scipy.signal import butter, sosfiltfilt, welch

WINDOW_S = 10.0          # seconds of light data per reading
LOW_BPM, HIGH_BPM = 42, 180
MIN_CLARITY = 6.0        # pulse peak must be this many times the average (tuned on his recordings)


class HeartRate:
    def __init__(self, fs):
        self.fs = fs
        self.sos = butter(2, [LOW_BPM / 60, HIGH_BPM / 60], btype="band", fs=fs, output="sos")
        self.bpm = None          # last good reading
        self.clarity = 0.0

    def estimate(self, light):
        """light = (channels x samples), at least WINDOW_S long. Returns (bpm or None, clarity)."""
        n = int(WINDOW_S * self.fs)
        if light is None or light.shape[1] < n:
            return None, 0.0
        x = light[:, -n:].astype(float)
        x = x[x.std(axis=1) > 1e-6]                          # skip dead / flat channels
        if not len(x):
            return None, 0.0
        x = sosfiltfilt(self.sos, x - x.mean(axis=1, keepdims=True), axis=-1)
        f, p = welch(x, fs=self.fs, nperseg=n, axis=-1)
        keep = (f >= LOW_BPM / 60) & (f <= HIGH_BPM / 60)
        f, p = f[keep], p[:, keep]
        p = p / (p.sum(axis=1, keepdims=True) + 1e-12)       # every channel counts the same
        total = p.sum(axis=0)
        i = int(total.argmax())
        clarity = float(total[i] / (total.mean() + 1e-12))
        # a finer peak position: centre of the peak and its two neighbours
        lo, hi = max(0, i - 1), min(len(f), i + 2)
        peak = float((f[lo:hi] * total[lo:hi]).sum() / total[lo:hi].sum())
        return peak * 60, clarity

    def wave(self, light, seconds=4.0):
        """The pulse itself, for drawing: every light channel filtered to heartbeat speeds, scaled to the
        same size and averaged, last `seconds`. None until there's enough data."""
        n = int(seconds * self.fs)
        if light is None or light.shape[1] < n + 2 * self.fs:
            return None
        x = light[:, -(n + 2 * self.fs):].astype(float)
        x = x[x.std(axis=1) > 1e-6]
        if not len(x):
            return None
        x = sosfiltfilt(self.sos, x - x.mean(axis=1, keepdims=True), axis=-1)
        x = x / (x.std(axis=1, keepdims=True) + 1e-9)
        return -x.mean(axis=0)[-n:]          # more blood = less light back: flip so a beat points up

    def update(self, light):
        """Call every second or so. Returns the bpm to show, or None while the pulse isn't clear."""
        bpm, self.clarity = self.estimate(light)
        if bpm is not None and self.clarity >= MIN_CLARITY:
            # smooth a little: a real heart rate doesn't jump 20 bpm in one second
            self.bpm = bpm if self.bpm is None else 0.7 * self.bpm + 0.3 * bpm
            return self.bpm
        self.bpm = None
        return None
