r"""
Eye typing, no headset needed: the blink detector on made-up signals, and the scanner typing by itself.

Run:  .venv\Scripts\python.exe tests\test_eye_typing.py
(For how it does on REAL blinks, see tests\replay_blinks.py: that needs your own recordings.)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nzeus_mind.eyes import BlinkDetector, Scanner, SCAN_S  # noqa: E402
from nzeus_mind.keyboard import DELETE, SEND, Keyboard  # noqa: E402

FS = 256
results = []


def check(name, ok, detail=""):
    results.append(ok)
    # (a Windows console can't always print Arabic letters: show them as codes instead of crashing)
    print("PASS" if ok else "FAIL", name, str(detail).encode("ascii", "backslashreplace").decode())


# ---------- the blink detector ----------
def signal(seconds, blinks=(), slow=(), buzz_ears=(), buzz_forehead=(), seed=1):
    """Forehead + ear signals (microvolts): quiet noise, plus blinks at the given times (a 0.12 s bump of
    250 uV), slow 0.5 s swings (eyebrows / looking down), and muscle buzz (60 Hz-ish) at the ears or forehead
    during the given (start, end) spans."""
    rng = np.random.default_rng(seed)
    n = int(seconds * FS)
    t = np.arange(n) / FS
    fore = rng.normal(0, 4, (2, n))
    ears = rng.normal(0, 4, (2, n))
    for at in blinks:
        fore += 250 * np.exp(-0.5 * ((t - at) / 0.035) ** 2)
    for at in slow:
        fore += 300 * np.exp(-0.5 * ((t - at) / 0.16) ** 2)
    for spans, target in ((buzz_ears, ears), (buzz_forehead, fore)):
        for a, b in spans:
            on = (t >= a) & (t <= b)
            target[:, on] += 120 * np.sin(2 * np.pi * 63 * t[on]) * rng.normal(1, 0.3, on.sum())
    return fore, ears


def doubles(fore, ears, chunk=13):
    det = BlinkDetector(FS)
    events = []
    for i in range(0, fore.shape[1], chunk):                 # fed in small pieces, like the headband sends it
        events += det.feed(fore[:, i:i + chunk], ears[:, i:i + chunk])
    return [round(w, 2) for name, w in events if name == "double"], sum(1 for name, w in events if name == "blink")


d, b = doubles(*signal(12, blinks=(5.0, 5.4)))
check("two blinks 0.4 s apart = one double blink", len(d) == 1, f"{d}, {b} blinks")
d, b = doubles(*signal(12, blinks=(5.0,)))
check("one blink alone = no double", d == [] and b == 1, f"{d}, {b} blinks")
d, b = doubles(*signal(14, blinks=(5.0, 6.6, 8.3)))
check("blinks 1.6 s apart (normal blinking) = no double", d == [] and b == 3, f"{d}, {b} blinks")
d, b = doubles(*signal(12, blinks=(5.0, 5.4), buzz_ears=[(4.8, 5.8)]))
check("the same swings during a bite (ear buzz) = no double", d == [], f"{d}")
d, b = doubles(*signal(12, blinks=(5.0, 5.4), buzz_forehead=[(4.8, 5.8)]))
check("the same swings with forehead buzz (eyebrows) = no double", d == [], f"{d}")
d, b = doubles(*signal(12, slow=(5.0, 5.6)))
check("two slow swings (eyebrows, looking down) = no double", d == [], f"{d}")
d, b = doubles(*signal(20, blinks=(5.0, 5.4, 12.0, 12.35)))
check("two double blinks = two picks", len(d) == 2, f"{d}")


# ---------- the scanner ----------
def type_keys(kb, scan, targets, step=0.05, limit_s=400):
    """Run the clock; 'blink twice' whenever the wanted row, then the wanted key, has been lit for 0.4 s."""
    now, targets = 0.0, list(targets)
    while targets and now < limit_s:
        now += step
        scan.tick(now)
        row = kb.rows()[kb.row]
        if now - scan.lit_since < 0.4:
            continue
        if scan.level == "rows" and targets[0] in row:
            scan.pick(now)
        elif scan.level == "keys" and row[kb.col] == targets[0]:
            targets.pop(0)
            if scan.pick(now):
                scan.after_press(kb.press(now), now)
    return now, targets


kb = Keyboard(words=[], lang="ar")
scan = Scanner(kb, 0.0)
took, left = type_keys(kb, scan, ["س", "ل", "ا", "م"])
check("the scanner types an Arabic word", kb.text == "سلام" and not left, f"{kb.text!r} in {took:.0f} s")

kb = Keyboard(words=[], lang="en")
scan = Scanner(kb, 0.0)
took, left = type_keys(kb, scan, ["h", "i", "x", DELETE])
check("...an English word, and delete removes a wrong letter", kb.text == "Hi", f"{kb.text!r}")

took, left = type_keys(kb, scan, [SEND, SEND])
check("SEND waits on its key for the second pick", not left and scan.level == "rows", f"left {left}")

kb = Keyboard(words=[], lang="en")
scan = Scanner(kb, 0.0)
scan.pick(1.0)                                              # into the first row...
now = 1.0
while scan.level == "keys" and now < 60:                    # ...and never pick a key
    now += 0.05
    scan.tick(now)
check("a row nobody picks from goes back to the rows", scan.level == "rows" and now < 2 * 7 * SCAN_S + 5,
      f"after {now - 1:.1f} s")

kb = Keyboard(words=["hello", "help", "here"], lang="en")
scan = Scanner(kb, 0.0)
took, left = type_keys(kb, scan, ["h", "Hello"])
check("a suggestion can be picked as a whole word", kb.text == "Hello " and not left, f"{kb.text!r}")

print("ALL PASS" if all(results) else "SOME FAILED")
sys.exit(0 if all(results) else 1)
