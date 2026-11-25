r"""
Try several jaw-detector settings on all recorded sessions and print a score table.
Score = wrong clicks (should be 0) and clicks in the steps where clicks are wanted.

Run:  .venv\Scripts\python.exe tests\tune_jaw.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import nzeus_mind.jaw as jaw      # noqa: E402
import replay_jaw                 # noqa: E402

# Each variant changes a few settings; everything else stays as in jaw.py
VARIANTS = {
    "current jaw.py":            {},
    "no peak-split":             {"PEAK_DROP": None},
    "peak-split 0.5":            {"PEAK_DROP": 0.5},
    "peak-split 0.35 + 0.15 s":  {"LAST": 0.15},
    "peak-split 0.5 + 0.15 s":   {"PEAK_DROP": 0.5, "LAST": 0.15},
    "window 1.2":                {"DOUBLE_WINDOW": 1.2},
}


def main():
    defaults = {k: getattr(jaw, k) for k in ["PEAK_DROP", "LAST", "DOUBLE_WINDOW", "QUIET_BEFORE", "QUIET_AFTER"]}
    folders = [f for f in sorted(replay_jaw.SESSIONS.iterdir())]
    print(f"{'variant':26s} {'session1 (16 wanted)':>20s} {'stress: wrong clicks':>21s} {'stress double-bites':>20s}   wrong by step")
    for name, changes in VARIANTS.items():
        for k, v in defaults.items():
            setattr(jaw, k, v)
        for k, v in changes.items():
            setattr(jaw, k, v)
        s1, wrong, dbl, detail = 0, 0, 0, []
        for f in folders:
            r = replay_jaw.replay(f)
            if r is None:
                continue
            if "all" in r:
                s1 = r["all"]
            else:
                dbl = r.get("double-bites", 0)
                for step, n in r.items():
                    if step != "double-bites" and n:
                        wrong += n
                        detail.append(f"{step}:{n}")
        print(f"{name:26s} {s1:20d} {wrong:21d} {dbl:20d}   {' '.join(detail)}")


if __name__ == "__main__":
    main()
