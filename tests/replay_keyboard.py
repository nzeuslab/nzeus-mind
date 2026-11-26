r"""
Replay a recorded signal test through the hands-free keyboard's controls, as if it were live,
and count the keyboard actions in each step.

Good result:
  tilt-left -> mostly "left" moves      tilt-right -> mostly "right"      nod -> "down"
  bite steps -> "press"                 rest / eyes-closed -> nothing
  look / blink / eyebrows / natural -> as few actions as possible (those are mistakes)

Run:  .venv\Scripts\python.exe tests\replay_keyboard.py recordings\sessions\<signal-test folder>
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import signal_test as st  # noqa: E402
from type_hands_free import CALIBRATE_S, HeadInput  # noqa: E402

WANTED = {"tilt-left": {"left"}, "tilt-right": {"right"}, "nod": {"down"},
          "bite": {"press"}, "bite-left": {"delete"}, "bite-right": {"space"}, "sync": {"press"}}


def replay(folder, step_s=1 / 30):
    S = st.load_session(folder)
    fs, t, eeg = S["fs"], S["eeg_t"], S["eeg"]
    mt, mot = S["mot_t"], np.vstack([S["acc"], S["gyro"]])
    steps, open_ = [], {}
    for u, name, d in S["events"]:
        if name == "step_start":
            open_[d] = u
        elif name == "step_end" and d in open_:
            steps.append((d, open_.pop(d), u))
    rest = next(x for x in steps if x[0] == "rest")

    live = st.Live(fs)
    head_in = HeadInput(live)
    actions = []
    cal_r, cal_m, calibrated = [], [], False
    # calibrate like the app does: the first CALIBRATE_S seconds of the rest step
    for now in np.arange(t[0] + 4.5, t[-1], step_s):
        i = np.searchsorted(t, now)
        r = live.levels(eeg[:, i - 4 * fs:i])
        j = np.searchsorted(mt, now)
        m = mot[:, max(0, j - 26):j]
        if not calibrated and rest[1] + 1 <= now:
            cal_r.append(r)
            cal_m.append(m[:, -1])
            if now >= rest[1] + 1 + CALIBRATE_S:
                live.set_rest(cal_r, cal_m)
                calibrated = True
                head_in.queue.clear()
        out = live.update(r, m, now, None)
        if calibrated:
            head_in.recenter(m, out, now)                  # same auto re-center as the app
            for a in head_in.actions(out["head"], now, out.get("nod_dy")):
                actions.append((now, a))
        else:
            head_in.queue.clear()

    def step_at(u):
        for name, a, b in steps:
            if a <= u <= b:
                return name
        return "(between steps)"

    table = defaultdict(Counter)
    for u, a in actions:
        table[step_at(u)][a] += 1
    good = bad = 0
    print(f"{'step':14s} keyboard actions")
    for name, a, b in steps:
        c = table[name]
        want = WANTED.get(name, set())
        g = sum(v for k, v in c.items() if k in want)
        w = sum(v for k, v in c.items() if k not in want)
        good, bad = good + g, bad + w
        flag = "" if not w else "   <- mistakes"
        print(f"  {name:12s} {dict(c)}{flag}")
    print(f"  {'(between)':12s} {dict(table['(between steps)'])}")
    print(f"\nRight actions in their steps: {good}   wrong actions inside steps: {bad}")
    return table


if __name__ == "__main__":
    replay(sys.argv[1])
