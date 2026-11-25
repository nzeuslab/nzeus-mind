r"""
Show which frequencies are in each EEG channel of a recording, and save a chart.
Useful to spot mains hum (50 Hz in Kuwait) and, when worn, brain rhythms
like alpha (8-12 Hz, stronger with eyes closed).

Run:  .venv\Scripts\python.exe eeg_spectrum.py recordings\2026-11-25_171104_p1041_on-desk
"""
import sys

import matplotlib
matplotlib.use("Agg")                      # draw to a file, no window
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import welch

from analyse_recording import load

FS = 256                                   # EEG samples per second
UV_PER_COUNT = 1450.0 / 16383.0            # microvolts per raw count (from OpenMuse)


def main():
    base = sys.argv[1]
    eeg = load(base + "_EEG.csv").astype(float)
    eeg = (eeg - 8192) * UV_PER_COUNT      # centre on zero and convert to microvolts

    fig, ax = plt.subplots(figsize=(10, 5))
    print("channel  50Hz-hum share   alpha(8-12Hz) power")
    for c in range(eeg.shape[1]):
        f, p = welch(eeg[:, c] - eeg[:, c].mean(), fs=FS, nperseg=512)
        hum = p[(f > 48) & (f < 52)].sum() / p[(f > 1) & (f < 100)].sum()
        alpha = p[(f >= 8) & (f <= 12)].sum()
        print(f"  v{c}:   {hum * 100:6.1f} %        {alpha:10.2f}")
        ax.semilogy(f, p, label=f"v{c}")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Power (uV^2/Hz)")
    ax.set_xlim(0, 128)
    ax.axvline(50, color="grey", ls="--")
    ax.legend(ncol=5, fontsize=8)
    ax.set_title(base.split("\\")[-1].split("/")[-1])
    out = base + "_spectrum.png"
    fig.savefig(out, dpi=110, bbox_inches="tight")
    print("chart:", out)


if __name__ == "__main__":
    main()
