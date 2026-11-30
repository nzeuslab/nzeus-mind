r"""
Guided "wear it" tests for the Muse S Athena over USB.
It tells you what to do, records each step, then prints a short report:
  - sensor contact quality
  - eyes closed vs open (alpha brain waves, 8-12 Hz)
  - blinks
  - jaw clench (muscle signal)
  - head movement (motion sensor)
  - heart rate (from the light sensors)

SAFETY: while you WEAR it on the USB cable, the sensors on your skin are wired to
the computer. Use a laptop running on battery (charger unplugged) or a USB
isolator, not the mains-powered desktop.

Run:  .venv\Scripts\python.exe -m tools.wear_tests --port COM3
      .venv\Scripts\python.exe -m tools.wear_tests --report-only recordings\wear_2026-...
"""
import argparse
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy.signal import welch, butter, filtfilt

from tools import muse_usb_stream as mus

STEPS = [
    ("rest-open",   20, "Sit still, eyes OPEN, look at one spot."),
    ("rest-closed", 20, "Sit still, eyes CLOSED, relax."),
    ("blinks",      10, "Eyes open. Blink firmly 5 times, about 1 per second."),
    ("jaw",         10, "Clench your jaw hard for 2 s, relax 2 s, repeat."),
    ("head",        10, "Slowly nod yes, then shake no."),
]
FS_EEG, FS_OPT = 256, 64
UV = 1450.0 / 16383.0                       # microvolts per EEG count


def eeg_uv(rows):
    """Raw EEG counts -> microvolts centred on zero."""
    return (np.array(rows, dtype=float) - 8192) * UV


def band(x, fs, lo, hi):
    """Power of signal x between lo and hi Hz."""
    f, p = welch(x - x.mean(), fs=fs, nperseg=min(len(x), fs * 2))
    return p[(f >= lo) & (f <= hi)].sum()


def run_steps(folder, port):
    for name, secs, what in STEPS:
        input(f"\n>>> {what}\n    Press Enter to start ({secs} s)...")
        raw, _ = mus.record(port, secs, "p1041")
        (folder / f"{name}.raw").write_bytes(raw)
        print("    done.")


def report(folder):
    data = {}
    for name, secs, _ in STEPS:
        by_id, _ = mus.parse((folder / f"{name}.raw").read_bytes())
        data[name] = (by_id, secs)

    eeg_rest = eeg_uv(data["rest-open"][0]["EEG"])
    print("\n== Contact quality (rest, eyes open). Good = small wobble, little 50 Hz hum")
    for c in range(eeg_rest.shape[1]):
        x = eeg_rest[:, c]
        hum = band(x, FS_EEG, 48, 52) / max(band(x, FS_EEG, 1, 100), 1e-9)
        verdict = "good" if x.std() < 60 and hum < 0.3 else "check"
        print(f"  v{c}: wobble {x.std():7.1f} uV   hum {hum * 100:5.1f} %   {verdict}")

    print("\n== Alpha waves: eyes closed / eyes open (above ~1.5 = classic alpha effect)")
    eeg_closed = eeg_uv(data["rest-closed"][0]["EEG"])
    for c in range(eeg_rest.shape[1]):
        ratio = band(eeg_closed[:, c], FS_EEG, 8, 12) / max(band(eeg_rest[:, c], FS_EEG, 8, 12), 1e-9)
        print(f"  v{c}: x{ratio:5.2f}")

    print("\n== Blinks: biggest slow swing (0.5-8 Hz) per channel vs rest")
    b, a = butter(2, [0.5, 8], btype="band", fs=FS_EEG)
    eeg_blink = eeg_uv(data["blinks"][0]["EEG"])
    for c in range(eeg_blink.shape[1]):
        peak_blink = np.abs(filtfilt(b, a, eeg_blink[:, c])).max()
        peak_rest = np.abs(filtfilt(b, a, eeg_rest[:, c])).max()
        print(f"  v{c}: blink peak {peak_blink:8.1f} uV  vs rest {peak_rest:8.1f} uV")

    print("\n== Jaw clench: muscle power 20-100 Hz vs rest")
    eeg_jaw = eeg_uv(data["jaw"][0]["EEG"])
    for c in range(eeg_jaw.shape[1]):
        ratio = band(eeg_jaw[:, c], FS_EEG, 20, 100) / max(band(eeg_rest[:, c], FS_EEG, 20, 100), 1e-9)
        print(f"  v{c}: x{ratio:6.1f}")

    print("\n== Head movement: gyro activity (signed 16-bit) head step vs rest")
    def gyro(rows):
        s = np.array(rows, dtype=np.int64)[:, 3:6]
        s[s >= 32768] -= 65536
        return s.std(axis=0)
    print("  rest:", gyro(data["rest-open"][0]["IMU"]).round(1), "  head:", gyro(data["head"][0]["IMU"]).round(1))

    print("\n== Heart rate from the light sensors (rest, eyes open)")
    opt = np.array(data["rest-open"][0]["OPTICS"], dtype=float)
    b, a = butter(2, [0.7, 3.0], btype="band", fs=FS_OPT)
    best = None
    for c in range(opt.shape[1]):
        x = filtfilt(b, a, opt[:, c] - opt[:, c].mean())
        f, p = welch(x, fs=FS_OPT, nperseg=min(len(x), FS_OPT * 8))
        m = (f >= 0.7) & (f <= 3.0)
        peak = f[m][p[m].argmax()]
        sharp = p[m].max() / p[m].mean()        # how clear the pulse peak is
        print(f"  ch{c:2d}: {peak * 60:5.0f} bpm  clarity {sharp:5.1f}")
        if best is None or sharp > best[1]:
            best = (peak * 60, sharp, c)
    print(f"  -> best guess {best[0]:.0f} bpm (channel {best[2]}, clarity {best[1]:.1f})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="The headset's COM port in Device Manager")
    ap.add_argument("--report-only", help="folder of an earlier run")
    args = ap.parse_args()
    if args.report_only:
        report(Path(args.report_only))
        return
    if not args.port:
        ap.error("--port is required when capturing a new session")
    folder = Path(__file__).resolve().parents[1] / "recordings" / f"wear_{datetime.now():%Y-%m-%d_%H%M%S}"
    folder.mkdir(parents=True)
    print(__doc__.split("Run:")[0])
    run_steps(folder, args.port)
    report(folder)
    print("\nSaved in", folder)


if __name__ == "__main__":
    main()
