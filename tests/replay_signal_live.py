r"""
Replay a recorded signal-test session through the LIVE rules (signal_test.Live), as if it
were happening now, and count which lights fire in which step.

Good result: each step lights mostly its own signal, and "natural" / "rest" stay quiet.

Run:  .venv\Scripts\python.exe tests\replay_signal_live.py recordings\sessions\<signal-test folder>
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import signal_test as st  # noqa: E402

# which lights count as "right" for each cued step
EXPECT = {"sync": {"bite", "bite-left", "bite-right"}, "bite": {"bite", "bite-left", "bite-right"},
          "bite-left": {"bite-left"}, "bite-right": {"bite-right"}, "blink2": {"blink2"},
          "look-left": {"look-left"}, "look-right": {"look-right"}, "brows": {"brows"},
          "tilt-left": {"tilt-left"}, "tilt-right": {"tilt-right"}, "nod": {"head-move"}}
# lights that are fine to see anywhere: the head coming BACK after a tilt or nod, etc.
HARMLESS = {"tilt-left": {"tilt-right"}, "tilt-right": {"tilt-left"}}


def replay(folder, step_s=0.05):
    S = st.load_session(folder)
    fs, t, eeg = S["fs"], S["eeg_t"], S["eeg"]
    mt = S.get("mot_t")
    mot = np.vstack([S["acc"], S["gyro"]]) if "acc" in S else None
    steps, open_ = [], {}
    for u, name, d in S["events"]:
        if name == "step_start":
            open_[d] = u
        elif name == "step_end" and d in open_:
            steps.append((d, open_.pop(d), u))
    cues = defaultdict(list)
    for u, name, d in S["events"]:
        if name == "cue":
            cues[d].append(u)

    live = st.Live(fs)
    fired = []                                  # (time, light)
    live.fire = (lambda orig: (lambda name, now, label, rec:
                               (fired.append((now, name)) if now - live.last_fire.get(name, -9) >= st.COOLDOWN
                                else None, orig(name, now, label, rec))))(live.fire)
    rest = next((x for x in steps if x[0] == "rest"), None)
    rest_read, rest_mot, rest_done = [], [], False
    for now in np.arange(t[0] + 2.5, t[-1], step_s):
        i = np.searchsorted(t, now)
        if i < 2 * fs:
            continue
        r = live.levels(eeg[:, max(0, i - 4 * fs):i])
        m = None
        if mot is not None:
            j = np.searchsorted(mt, now)
            if j >= 4:
                m = mot[:, max(0, j - 26):j]
        live.update(r, m, now, None)
        if rest and rest[1] <= now <= rest[2]:
            rest_read.append(r)
            if m is not None:
                rest_mot.append(m[:, -1])
        elif rest and now > rest[2] and not rest_done:
            live.set_rest(rest_read, rest_mot)
            rest_done = True

    def step_at(u):
        for name, a, b in steps:
            if a <= u <= b:
                return name
        return "(between steps)"

    table = defaultdict(Counter)
    for u, name in fired:
        table[step_at(u)][name] += 1
    print(f"\n{'step':16s} lights fired")
    for name, a, b in steps:
        print(f"  {name:14s} {dict(table[name])}")
    print(f"  {'(between)':14s} {dict(table['(between steps)'])}")

    print("\nRight light within 2 s after each NOW cue:")
    total_hit = total = 0
    for name, cs in cues.items():
        want = EXPECT.get(name)
        if not want:
            continue
        hit = sum(any(w in want and c <= u <= c + 2.0 for u, w in fired) for c in cs)
        total_hit, total = total_hit + hit, total + len(cs)
        print(f"  {name:12s} {hit}/{len(cs)}")
    wrong = 0
    for name, a, b in steps:
        ok = EXPECT.get(name, set()) | HARMLESS.get(name, set())
        wrong += sum(c for k, c in table[name].items() if k not in ok)
    print(f"\nTOTAL right: {total_hit}/{total}   wrong lights inside steps: {wrong}")
    return total_hit, total, wrong


if __name__ == "__main__":
    replay(sys.argv[1])
