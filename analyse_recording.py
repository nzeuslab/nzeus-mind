r"""
Quick look at a recording made by muse_usb_stream.py.
Prints min / max / average / spread for every channel of every sensor.

Run:  .venv\Scripts\python.exe analyse_recording.py recordings\2026-11-25_171104_p1041_on-desk
      (give the file name WITHOUT the _EEG.csv / .raw ending)
"""
import csv
import sys
from pathlib import Path

import numpy as np


def load(csv_path):
    """Read a sensor CSV into a numpy array (rows = samples, columns = channels)."""
    with open(csv_path) as f:
        rows = list(csv.reader(f))[1:]          # skip the header row
    return np.array([[int(v) for v in r[1:]] for r in rows])  # skip the sample-number column


def main():
    base = sys.argv[1]
    for csv_path in sorted(Path(base).parent.glob(Path(base).name + "_*.csv")):
        sensor = csv_path.stem.split("_")[-1]
        data = load(csv_path)
        print(f"== {sensor}: {data.shape[0]} samples x {data.shape[1]} values")
        if sensor == "FG":
            print(data[:5])                     # unknown stream: just show a few rows
            continue
        for c in range(data.shape[1]):
            col = data[:, c]
            print(f"  v{c}: min {col.min():7d}  max {col.max():7d}  mean {col.mean():10.1f}  std {col.std():9.1f}")
        if sensor == "IMU":
            # Motion values are signed 16-bit numbers: above 32767 means negative
            s = data.astype(np.int64)
            s[s >= 32768] -= 65536
            acc = s[:, :3].mean(axis=0)
            print("  signed averages:", s.mean(axis=0).round(1))
            # At rest the accelerometer should read 1 g (gravity)
            print(f"  gravity check: |acc| = {np.linalg.norm(acc):.0f} raw"
                  f" -> x 0.0000610352 = {np.linalg.norm(acc) * 0.0000610352:.3f} g")


if __name__ == "__main__":
    main()
