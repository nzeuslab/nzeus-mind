r"""
Check the relax meter on the real wear-test recording (USB, 2026-11-25).
Calibrate on the FIRST half of eyes-open and eyes-closed, then test on the SECOND
halves (data the meter has never seen). Eyes closed should read clearly higher.

Run:  .venv\Scripts\python.exe tests\test_relax_offline.py
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools import muse_usb_stream as mus                     # noqa: E402
from nzeus_mind.relax import RelaxMeter, WINDOW   # noqa: E402

FOLDER = Path(sys.argv[1]) if len(sys.argv) > 1 else None
FS = 256
UV = 1450.0 / 16383.0
CHANNELS = [2, 5]                  # over USB: v2 = TP9, v5 = TP10


def load(step):
    by_id, _ = mus.parse((FOLDER / f"{step}.raw").read_bytes())
    return ((np.array(by_id["EEG"], dtype=float) - 8192) * UV)[:, CHANNELS].T


def windows(sig, step=0.5):
    w = int(WINDOW * FS)
    return [sig[:, e - w:e] for e in range(w, sig.shape[1] + 1, int(step * FS))]


def main():
    if FOLDER is None or not FOLDER.is_dir():
        print("SKIP: pass the path to your own wear-test session.")
        return
    eo, ec = load("rest-open"), load("rest-closed")
    half_o, half_c = eo.shape[1] // 2, ec.shape[1] // 2
    meter = RelaxMeter(FS)
    rise = meter.calibrate(windows(eo[:, :half_o]), windows(ec[:, :half_c]))
    print(f"calibration: eyes-open alpha ratio {meter.low:.3f}, eyes-closed {meter.high:.3f} (x{rise:.2f})")

    def run(sig):
        meter.score = None
        scores = [meter.update(w) for w in windows(sig)]
        return np.mean([s for s in scores if s is not None]) * 100

    open_score, closed_score = run(eo[:, half_o:]), run(ec[:, half_c:])
    print(f"unseen eyes OPEN   -> relax {open_score:5.1f} %")
    print(f"unseen eyes CLOSED -> relax {closed_score:5.1f} %")
    ok = closed_score > open_score + 25
    print("PASS" if ok else "FAIL: eyes closed is not clearly more relaxed")


if __name__ == "__main__":
    main()
