r"""
Check the timing-test maths with SIMULATED flashes whose delay we know
(40 ms +- 5 ms). The analysis must measure those numbers back.

Run:  .venv\Scripts\python.exe tests\test_timing_analysis.py
"""
import json
import random
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import nzeus_mind.muse_clock as mc          # noqa: E402
from tools import vision_timing_test as vt             # noqa: E402

TRUE_DELAY, TRUE_JITTER = 40.0, 5.0         # ms


def main(delay=TRUE_DELAY, jitter=TRUE_JITTER):
    rng = random.Random(1)
    t_start = 1_700_000_000.0
    flashes, t = [], t_start + 1.5
    for _ in range(40):
        flashes.append((t, t + 0.25))
        t += 0.25 + rng.uniform(0.6, 1.0)

    # Fake light sensor at 64 Hz: dark 1.0, white 5.0, each edge shifted by delay +- jitter
    fs = 64
    times = np.arange(t_start, t + 1, 1 / fs)
    light = np.full(len(times), 1.0)
    for on, off in flashes:
        d_on = (delay + rng.gauss(0, jitter)) / 1000
        d_off = (delay + rng.gauss(0, jitter)) / 1000
        light[(times >= on + d_on) & (times < off + d_off)] = 5.0
    data = np.tile(light[:, None], (1, 16)) + np.random.default_rng(0).normal(0, 0.05, (len(times), 16))

    class FakeRecording:
        report = {"OPTICS": "simulated"}
        def __init__(self, path): pass
        def samples(self, kind): return times, data

    mc.MuseRecording = FakeRecording
    folder = Path(tempfile.mkdtemp())
    (folder / "events.json").write_text(json.dumps({"flashes": flashes, "screen": "simulated"}))
    vt.analyse(folder)
    r = json.loads((folder / "result.json").read_text())
    ok = abs(r["delay_on_ms_mean"] - delay) < 5 and abs(r["delay_on_ms_std"] - jitter) < 4
    print(f"\nexpected delay {delay} ms +- {jitter}: measured {r['delay_on_ms_mean']:.1f} +- {r['delay_on_ms_std']:.1f}")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
