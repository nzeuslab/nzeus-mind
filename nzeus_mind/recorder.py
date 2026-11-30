"""
Session recorder: every time an NZEUS Mind app runs, save what happened so we can
learn from it later (tune detectors now, train AI builds later).

One folder per session, e.g. recordings/sessions/YYYY-MM-DD_HHMMSS-jaw-switch/
    info.json       headset, channel names, settings, start time, rest level
    eeg.csv         raw EEG (BrainFlow format: one row per sample, one column per data row)
    motion.csv      accelerometer + gyro (if the headset has them)
    optics.csv      light sensors + battery (if the headset has them)
    strength.csv    the detector's reading every update (time, strength, biting)
    events.csv      time, event, detail: bite, click, lights_on/off, and YOUR labels:
                    false_click (you pressed F) and missed (you pressed M)

Everything stays on this PC (recordings/ is in .gitignore): it's your personal health data.
"""
import csv
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from nzeus_mind.paths import RECORDINGS  # noqa: E402  (project folder, or Documents\NZEUS Mind in the .exe)

SESSIONS = RECORDINGS / "sessions"


class SessionRecorder:
    def __init__(self, app_name, headset, settings=None):
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        self.folder = SESSIONS / f"{stamp}_{app_name}"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.t0 = time.time()
        self.info = {"app": app_name, "started": datetime.now().isoformat(timespec="seconds"),
                     "start_unix": self.t0, "settings": settings or {}, **headset.describe()}
        self._save_info()

        self._events = open(self.folder / "events.csv", "w", newline="", encoding="utf-8")   # Arabic-safe
        self._events_csv = csv.writer(self._events)
        self._events_csv.writerow(["time_s", "unix", "event", "detail"])
        self._strength = open(self.folder / "strength.csv", "w", newline="")
        self._strength_csv = csv.writer(self._strength)
        self._strength_csv.writerow(["time_s", "strength", "biting"])
        self.counts = {}

    def _save_info(self):
        (self.folder / "info.json").write_text(json.dumps(self.info, indent=1))

    def note(self, key, value):
        """Store a fact about the session in info.json (e.g. the rest level)."""
        self.info[key] = value
        self._save_info()

    def add_data(self, new):
        """Append raw data chunks from Headset.poll(): {stream name: rows x samples}."""
        for name, chunk in new.items():
            if chunk is None or chunk.size == 0:
                continue
            with open(self.folder / f"{name}.csv", "a", newline="") as f:
                np.savetxt(f, chunk.T, delimiter=",", fmt="%.6f")   # one line per sample

    def event(self, name, detail=""):
        now = time.time()
        self._events_csv.writerow([f"{now - self.t0:.3f}", f"{now:.3f}", name, detail])
        self._events.flush()                 # safe even if the app is closed suddenly
        self.counts[name] = self.counts.get(name, 0) + 1

    def strength(self, value, biting):
        self._strength_csv.writerow([f"{time.time() - self.t0:.3f}", f"{value:.3f}", int(biting)])
        self._strength.flush()               # saved straight away, even if the window is closed

    def close(self):
        self.note("ended", datetime.now().isoformat(timespec="seconds"))
        self.note("duration_s", round(time.time() - self.t0, 1))
        self.note("event_counts", self.counts)
        self._events.close()
        self._strength.close()
        return self.folder
