r"""
Check the jaw detector on the real wear-test recording (made over USB on 2026-11-25).
No headset needed. It replays each step 0.1 s at a time, like the live app does.

Expected: bites only in the "jaw" step; none while resting, blinking or moving the head.

Run:  .venv\Scripts\python.exe tests\test_jaw_offline.py
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import muse_usb_stream as mus                         # noqa: E402
from nzeus_mind.jaw import JawDetector               # noqa: E402

FOLDER = ROOT / "recordings" / "wear_2026-11-25_173724"   # private data, not in the repo
FS = 256
UV = 1450.0 / 16383.0
TEMPLE_CHANNELS = [2, 5]          # over USB: v2 = TP9, v5 = TP10 (found in the wear test)
STEP = 0.1                        # seconds between updates
WINDOW = 1.0                      # seconds of signal per update


def load(step_name):
    by_id, _ = mus.parse((FOLDER / f"{step_name}.raw").read_bytes())
    eeg = (np.array(by_id["EEG"], dtype=float) - 8192) * UV
    return eeg[:, TEMPLE_CHANNELS].T                  # channels x samples


def windows(signal):
    """Slide a 1 s window forward 0.1 s at a time, like live updates."""
    w, s = int(WINDOW * FS), int(STEP * FS)
    for end in range(w, signal.shape[1] + 1, s):
        yield end / FS, signal[:, end - w:end]


def main():
    if not FOLDER.exists():
        print("Recording not found (it's private data, kept only on the lab PC). Skipping.")
        return
    det = JawDetector(FS)
    det.calibrate([w for _, w in windows(load("rest-open"))])
    print(f"rest level: {det.rest_level:.2f} uV\n")

    def run(signal):
        """Replay a signal through a fresh detector state. Returns bites [(start, end)], clicks, peak."""
        det.reset()
        bites, clicks, peak = [], 0, 0.0
        for t, w in windows(signal):
            strength, events = det.update(w, t)
            peak = max(peak, strength)
            if "bite" in events:
                bites.append((round(det.bite_start, 2), round(t, 2)))
            clicks += events.count("double")
        return bites, clicks, peak

    results = {}
    for step in ["rest-open", "rest-closed", "blinks", "jaw", "head"]:
        bites, clicks, peak = run(load(step))
        results[step] = (bites, clicks)
        print(f"{step:12s} peak x{peak:5.1f}   bites {len(bites)} {[b[1] for b in bites]}   CLICKS {clicks}")

    # Build a real double bite: your first recorded bite, a short pause, the same bite again.
    # Timing copies his real double bites (session 2026-11-25_185940): bites end 0.51-0.92 s apart,
    # so: 0.6 s of biting + 0.25 s pause = bite ends ~0.85 s apart.
    jaw = load("jaw")
    start, end = results["jaw"][0][0]
    a, b = int((start - 0.15) * FS), int(min(end, start + 0.45) * FS)  # ~0.6 s incl. the rise
    rest = load("rest-open")
    spliced = np.concatenate([rest[:, :2 * FS], jaw[:, a:b], rest[:, :int(0.25 * FS)],
                              jaw[:, a:b], rest[:, 2 * FS:4 * FS]], axis=1)
    bites, clicks, peak = run(spliced)
    print(f"{'double-bite':12s} peak x{peak:5.1f}   bites {len(bites)}   CLICKS {clicks}   (spliced from your real bites)")

    no_false_clicks = all(results[s][1] == 0 for s in results)
    jaw_seen = len(results["jaw"][0]) >= 2
    stray = sum(len(results[s][0]) for s in results if s != "jaw")
    print(f"\nno false clicks: {no_false_clicks} | jaw bites seen: {jaw_seen} | double bite clicks: {clicks == 1}"
          f" | stray single bites (harmless): {stray}")
    print("PASS" if no_false_clicks and jaw_seen and clicks == 1 else "FAIL")


if __name__ == "__main__":
    main()
