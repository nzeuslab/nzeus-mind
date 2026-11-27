"""
Live brain view: the raw waves, how much of each brain-wave speed ("band") there is, and whether each
sensor's signal looks steady.

Bands (how fast the waves are, in waves per second = Hz):
    delta 1-4    deep sleep, also eye and head movement
    theta 4-8    drowsy, daydreaming
    alpha 8-13   relaxed, eyes closed (the one this headset reads best)
    beta 13-30   alert, thinking
    gamma 30-45  very fast; on a forehead headset mostly muscle (jaw, eyebrows)

Signal check (per sensor, last 2 s, measured on his recordings 2026-11-27): a still sensor on the skin
reads ~3-15 uV; bites and movement 50-300 uV; a flat line means no signal at all.
"""
import numpy as np
from scipy.signal import butter, iirnotch, sosfiltfilt, tf2sos, welch

BANDS = [("delta", 1, 4), ("theta", 4, 8), ("alpha", 8, 13), ("beta", 13, 30), ("gamma", 30, 45)]
STEADY_UV = 30          # below this (rms, 1-40 Hz) the signal is steady
NOISY_UV = 80           # above this it's mostly movement/muscle (or a loose sensor)
FLAT_UV = 0.5           # below this nothing is coming in


class BrainView:
    def __init__(self, fs, mains=50):
        self.fs = fs
        self.band_sos = butter(4, [1, 40], btype="band", fs=fs, output="sos")
        b, a = iirnotch(mains, 30, fs)                     # remove mains hum (50 Hz in Kuwait/Europe)
        self.notch = tf2sos(b, a)

    def clean(self, eeg):
        x = eeg - eeg.mean(axis=1, keepdims=True)
        x = sosfiltfilt(self.notch, x, axis=-1)
        return sosfiltfilt(self.band_sos, x, axis=-1)

    def bands(self, eeg):
        """Share of each band (0-1, adds up to 1), averaged over the sensors. eeg = (sensors x >= 2 s)."""
        f, p = welch(eeg - eeg.mean(axis=1, keepdims=True), fs=self.fs, nperseg=min(eeg.shape[1], 2 * self.fs),
                     axis=-1)
        power = np.array([p[:, (f >= lo) & (f < hi)].sum(axis=1) for _, lo, hi in BANDS])   # bands x sensors
        share = power / (power.sum(axis=0, keepdims=True) + 1e-12)
        mid = np.median(share, axis=1)                     # middle sensor: one bad sensor can't take over
        mid = mid / (mid.sum() + 1e-12)                    # ...then make them add up to 1 again
        return {name: float(v) for (name, _, _), v in zip(BANDS, mid)}

    def waves(self, eeg, points=400):
        """Cleaned waves for drawing: (sensors x points) in uV."""
        x = self.clean(eeg)
        idx = np.linspace(0, x.shape[1] - 1, points).astype(int)
        return x[:, idx]

    def quality(self, eeg):
        """'steady', 'noisy' or 'flat' for each sensor, from the last 2 s."""
        x = self.clean(eeg[:, -2 * self.fs:])
        rms = np.sqrt((x ** 2).mean(axis=1))
        return ["flat" if r < FLAT_UV else "noisy" if r > NOISY_UV else "steady" if r < STEADY_UV else "busy"
                for r in rms]
