r"""
Offline check of signal_test.py's scoring, with made-up signals we fully control.

1. "Clear" session: left bites buzz the LEFT ear, glances swing the forehead sensors
   in opposite directions, tilts move one accelerometer axis... -> every check must say GOOD.
2. "Mutated" session: left and right bites are made identical -> the left/right bite
   check must drop to about a coin flip. (Proves the test can fail.)

Run:  .venv\Scripts\python.exe tests\test_signal_analysis.py
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import signal_test as st  # noqa: E402

FS, MFS = 256, 52
EEG_ROWS, MOT_ROWS = 11, 9          # BrainFlow layout for the Muse Athena
rng = np.random.default_rng(7)


def make_session(folder, same_sides=False):
    """Write eeg.csv, motion.csv, events.csv, info.json like a real signal-test session."""
    t0 = 1_700_000_000.0
    plan, t = [], t0 + 1
    for name, _, n, gap, dur in st.STEPS:
        start = t
        cues = [start + 2 + k * gap for k in range(n)]
        end = (cues[-1] + gap) if n else start + dur
        plan.append((name, start, cues, end))
        t = end + 1
    total = t - t0 + 2

    te = t0 + np.arange(int(total * FS)) / FS
    eeg = rng.normal(0, 10, (4, te.size))                 # TP9, AF7, AF8, TP10 quiet noise
    tm = t0 + np.arange(int(total * MFS)) / MFS
    acc = np.tile([[0.0], [0.0], [1.0]], tm.size) + rng.normal(0, 0.01, (3, tm.size))
    gyr = rng.normal(0, 3, (3, tm.size))

    def burst(ch, c, amp, length=0.4):
        w = (te >= c + 0.2) & (te < c + 0.2 + length)
        eeg[ch, w] += rng.normal(0, amp, w.sum())          # broadband muscle buzz

    def bump(ch, c, amp, width=0.08):
        eeg[ch] += amp * np.exp(-((te - c) / width) ** 2)

    for name, _, cues, _ in plan:
        for c in cues:
            if name in ("sync", "bite"):
                burst(0, c, 200); burst(3, c, 200)
            elif name == "bite-left":
                burst(0, c, 200); burst(3, c, 200 if same_sides else 50)
            elif name == "bite-right":
                burst(0, c, 200 if same_sides else 50); burst(3, c, 200)
            elif name == "brows":
                burst(1, c, 200); burst(2, c, 200); burst(0, c, 30); burst(3, c, 30)
            elif name == "blink2":
                for k in (0.3, 0.6):
                    bump(1, c + k, 300); bump(2, c + k, 300)
            elif name in ("look-left", "look-right"):
                s = 1 if name == "look-left" else -1
                w = (te >= c + 0.3) & (te < c + 0.9)
                eeg[1, w] += 120 * s; eeg[2, w] -= 120 * s
            elif name in ("tilt-left", "tilt-right"):
                w = (tm >= c + 0.3) & (tm < c + 1.3)
                acc[1, w] += -0.4 if name == "tilt-left" else 0.4
            elif name == "nod":
                w = (tm >= c + 0.3) & (tm < c + 0.6)
                gyr[0, w] += 150

    E = np.zeros((EEG_ROWS, te.size)); E[1:5] = eeg; E[9] = te
    M = np.zeros((MOT_ROWS, tm.size)); M[1:4] = acc; M[4:7] = gyr; M[7] = tm
    np.savetxt(folder / "eeg.csv", E.T, delimiter=",", fmt="%.6f")
    np.savetxt(folder / "motion.csv", M.T, delimiter=",", fmt="%.6f")
    lines = ["time_s,unix,event,detail"]
    for name, start, cues, end in plan:
        lines.append(f"0,{start:.3f},step_start,{name}")
        lines += [f"0,{c:.3f},cue,{name}" for c in cues]
        lines.append(f"0,{end:.3f},step_end,{name}")
    (folder / "events.csv").write_text("\n".join(lines) + "\n")
    info = {"settings": {"channels": ["TP9", "AF7", "AF8", "TP10"]},
            "streams": {"eeg": {"eeg_channels": [1, 2, 3, 4], "eeg_names": "TP9,AF7,AF8,TP10",
                                "sampling_rate": FS, "timestamp_channel": 9},
                        "motion": {"accel_channels": [1, 2, 3], "gyro_channels": [4, 5, 6],
                                   "sampling_rate": MFS, "timestamp_channel": 7}}}
    (folder / "info.json").write_text(json.dumps(info))


def main():
    ok = True
    with tempfile.TemporaryDirectory() as d:
        clear = Path(d) / "clear"; clear.mkdir()
        make_session(clear)
        res = st.analyse(clear, quiet=True)
        print("CLEAR session:")
        for key, c in res["checks"].items():
            good = c["value"] is not None and c["value"] >= 0.9
            ok &= good
            print(f"  {'PASS' if good else 'FAIL'}  {key:14s} {c['value']}")

        mutated = Path(d) / "mutated"; mutated.mkdir()
        make_session(mutated, same_sides=True)
        side = st.analyse(mutated, quiet=True)["checks"]["bite_side"]["value"]
        good = side <= 0.7
        ok &= good
        print(f"MUTATED (left bite = right bite): bite_side = {side}  "
              f"{'PASS (coin flip, as it should be)' if good else 'FAIL (scoring is fooled)'}")
    print("\nALL PASS" if ok else "\nSOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
