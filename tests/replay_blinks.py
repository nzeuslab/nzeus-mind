r"""
Replay recorded sessions through the blink detector (nzeus_mind/eyes.py), as if live.

On a signal test: how many of the cued double blinks it catches, and what fires in the other steps.
On any other session (typing, relaxing, the app): how many double blinks fire by accident per minute.
Recordings are personal data and never in the repo: this needs your own in recordings\sessions.

Run:  .venv\Scripts\python.exe tests\replay_blinks.py                 (all sessions)
      .venv\Scripts\python.exe tests\replay_blinks.py <session folder> --swings
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import signal_test as st  # noqa: E402
from nzeus_mind.eyes import BlinkDetector  # noqa: E402


def load(folder):
    """A session's forehead and ear sensors, whatever the session itself used: {fs, eeg_t, eeg (TP9, AF7, AF8,
    TP10), events}. (signal_test.load_session only gives the channels that session worked with.)"""
    folder = Path(folder)
    info = json.loads((folder / "info.json").read_text())
    d = info["streams"]["eeg"]
    names = d["eeg_names"].split(",")
    raw = np.loadtxt(folder / "eeg.csv", delimiter=",", ndmin=2).T
    rows = [d["eeg_channels"][names.index(n)] for n in ("TP9", "AF7", "AF8", "TP10")]
    events = []
    for line in (folder / "events.csv").read_text(encoding="utf-8").splitlines()[1:]:
        _, unix, name, detail = (line.split(",", 3) + [""])[:4]
        events.append((float(unix), name, detail))
    return {"fs": d["sampling_rate"], "eeg": raw[rows], "eeg_t": raw[d["timestamp_channel"]], "events": events}


def replay(folder, chunk_s=0.05):
    """Returns (session dict, detector, [(event, unix time)])."""
    S = load(folder)
    fs, t, eeg = S["fs"], S["eeg_t"], S["eeg"]          # eeg rows: TP9, AF7, AF8, TP10
    det = BlinkDetector(fs)
    events = []
    step = max(1, int(chunk_s * fs))

    def real_time(when):
        """The detector's clock counts samples; the recording has small gaps (Bluetooth), so look the sample's
        own timestamp up instead of adding seconds (that drifted 2 s by mid-session and missed the cues)."""
        return t[min(len(t) - 1, max(0, int(round(when * fs)) - 1))]

    for i in range(0, eeg.shape[1], step):
        for name, when in det.feed(eeg[1:3, i:i + step], eeg[[0, 3], i:i + step]):
            events.append((name, real_time(when)))
    det.real_time = real_time
    return S, det, events


def steps_of(S):
    steps, open_ = [], {}
    for u, name, d in S["events"]:
        if name == "step_start":
            open_[d] = u
        elif name == "step_end" and d in open_:
            steps.append((d, open_.pop(d), u))
    return steps


def report_signal_test(folder, show_swings=False):
    S, det, events = replay(folder)
    doubles = [u for name, u in events if name == "double"]
    cues = [u for u, name, d in S["events"] if name == "cue" and d == "blink2"]
    hit = sum(any(c <= u <= c + 2.5 for u in doubles) for c in cues)
    steps = steps_of(S)
    table = Counter()
    for u in doubles:
        table[next((n for n, a, b in steps if a <= u <= b), "(between)")] += 1
    wrong = sum(c for k, c in table.items() if k not in ("blink2", "(between)"))
    print(f"{Path(folder).name}: double blinks caught {hit}/{len(cues)} | elsewhere: "
          f"{ {k: v for k, v in table.items() if k != 'blink2'} }")
    if show_swings:
        for start, peak, width, fx, ex, ok in det.swings:
            u = det.real_time(start)
            where = next((n for n, a, b in steps if a <= u <= b), "-")
            print(f"   {where:12s} peak {peak:5.0f} uV  width {width:.2f} s  forehead x{fx:5.1f}  ear x{ex:5.1f}  "
                  f"{'blink' if ok else ''}")
    return hit, len(cues), wrong


def report_other(folder):
    S, det, events = replay(folder)
    minutes = (S["eeg_t"][-1] - S["eeg_t"][0]) / 60
    doubles = sum(1 for name, u in events if name == "double")
    blinks = sum(1 for name, u in events if name == "blink")
    return minutes, doubles, blinks


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sessions = ROOT / "recordings" / "sessions"
    if args:
        report_signal_test(args[0], "--swings" in sys.argv)
        return
    hit = total = wrong = 0
    for d in sorted(sessions.glob("*_signal-test")):
        h, n, w = report_signal_test(d)
        hit, total, wrong = hit + h, total + n, wrong + w
    print(f"SIGNAL TESTS: caught {hit}/{total}, fired in other steps {wrong}\n")
    groups = {}
    for d in sorted(sessions.iterdir()):
        kind = d.name.split("_")[-1]
        if kind == "signal-test" or not (d / "eeg.csv").exists():
            continue
        try:
            if "athena" not in (d / "info.json").read_text().lower():
                continue                                     # (simulated-headset runs have no real blinks)
            m, dbl, bl = report_other(d)
        except (OSError, ValueError, KeyError, IndexError, json.JSONDecodeError):
            continue
        if m < 0.5:
            continue
        g = groups.setdefault(kind, [0.0, 0, 0])
        g[0], g[1], g[2] = g[0] + m, g[1] + dbl, g[2] + bl
    print("OTHER SESSIONS (nobody was double-blinking on purpose, so every double is a false alarm):")
    for kind, (m, dbl, bl) in groups.items():
        print(f"  {kind:12s} {m:6.1f} min   blinks {bl / m:5.1f}/min   false doubles {dbl:3d} = {dbl / m:.2f}/min")


if __name__ == "__main__":
    main()
