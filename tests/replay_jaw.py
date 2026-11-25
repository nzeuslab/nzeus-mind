r"""
Replay recorded sessions through the CURRENT jaw detector, exactly like live
(1 s window, update every 0.1 s), and count clicks. Use it after changing jaw.py
to see what the change would have done on your real data - no headset needed.

Run:  .venv\Scripts\python.exe tests\replay_jaw.py            (all recorded sessions)
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nzeus_mind.jaw import JawDetector          # noqa: E402

SESSIONS = ROOT / "recordings" / "sessions"
TEMPLE = ["TP9", "TP10"]


def replay(folder):
    info = json.loads((folder / "info.json").read_text())
    if info["headset"] == "fake":
        return None
    eeg = np.loadtxt(folder / "eeg.csv", delimiter=",")
    descr = info["streams"]["eeg"]
    ts = eeg[:, descr["timestamp_channel"]] - info["start_unix"]   # seconds since session start
    rows = [info["eeg_rows"][info["eeg_names"].index(n)] for n in TEMPLE]
    sig = eeg[:, rows].T
    fs = descr["sampling_rate"]

    det = JawDetector(fs)
    det.rest_level = info["rest_level_uV"]       # same calibration as the live run
    events = list(csv.DictReader(open(folder / "events.csv")))
    steps = [(e["detail"], float(e["time_s"])) for e in events if e["event"] == "step_start"]
    ends = {e["detail"]: float(e["time_s"]) for e in events if e["event"] == "step_end"}
    cal_end = next(float(e["time_s"]) for e in events if e["event"] == "calibrate_end")

    clicks = []
    t = cal_end
    while t < ts[-1]:
        t += 0.1
        i = np.searchsorted(ts, t)                # samples up to time t
        if i < fs:
            continue
        _, evs = det.update(sig[:, i - fs:i], t)
        clicks += [t] * evs.count("double")

    if steps:                                     # stress test: clicks per step
        out = {}
        for name, start in steps:
            n = sum(start <= c <= ends.get(name, 1e9) + 1.0 for c in clicks)   # +1 s: click lands after the step's last bite
            out[name] = n
        return out
    return {"all": len(clicks)}


def main():
    for folder in sorted(SESSIONS.iterdir()):
        r = replay(folder)
        if r is None:
            continue
        print(folder.name)
        for k, v in r.items():
            expected = "should click" if k in ("double-bites", "all") else "should be 0"
            print(f"   {k:14s} clicks {v:3d}   ({expected})")


if __name__ == "__main__":
    main()
