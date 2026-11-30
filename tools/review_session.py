r"""
Look back at a recorded NZEUS Mind session: summary + a chart of the bite strength
with every click and every F / M label you pressed.

Run:  .venv\Scripts\python.exe -m tools.review_session            (newest session)
      .venv\Scripts\python.exe -m tools.review_session <folder>   (a specific one)
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                     # draw to a file, no window
import matplotlib.pyplot as plt

SESSIONS = Path(__file__).resolve().parents[1] / "recordings" / "sessions"


def read_csv(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(SESSIONS.iterdir())[-1]
    info = json.loads((folder / "info.json").read_text())
    events = read_csv(folder / "events.csv")
    strength = read_csv(folder / "strength.csv")
    threshold = info["settings"].get("THRESHOLD", 4.0)

    print(f"Session: {folder.name}")
    print(f"  headset {info['headset']}, {info.get('duration_s', '?')} s, rest level "
          f"{info.get('rest_level_uV', 0):.1f} uV, threshold x{threshold}")
    counts = {}
    for e in events:
        counts[e["event"]] = counts.get(e["event"], 0) + 1
    print("  events:", counts)
    for name in ["eeg", "motion", "optics"]:
        p = folder / f"{name}.csv"
        if p.exists():
            with open(p) as f:
                n = sum(1 for _ in f)
            print(f"  {name}.csv: {n} samples")

    clicks = counts.get("click", 0)
    wrong = counts.get("false_click", 0)
    missed = counts.get("missed", 0)
    if "stress_results" in info:
        print("  stress test:")
        for r in info["stress_results"]:
            ok = (r["clicks"] >= 1) if r["should_click"] else (r["clicks"] == 0)
            print(f"    {r['step']:14s} clicks {r['clicks']:2d}  bites {r['bites']:2d}  peak x{r['peak']:5.1f}"
                  f"   {'good' if ok else 'FOOLED' if not r['should_click'] else 'MISSED'}")
    elif clicks:
        print(f"  -> {clicks - wrong} of {clicks} clicks were wanted "
              f"({100 * (clicks - wrong) / clicks:.0f} %), {missed} double bites missed")

    # Chart: strength over time, trigger line, and markers for clicks and your labels
    t = [float(r["time_s"]) for r in strength]
    s = [float(r["strength"]) for r in strength]
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(t, s, lw=0.8, color="steelblue", label="bite strength")
    ax.axhline(threshold, color="grey", ls="--", label="trigger line")
    styles = {"click": ("green", "o", "click"), "false_click": ("red", "x", "F: wrong click"),
              "missed": ("orange", "v", "M: missed")}
    top = max(s) if s else threshold
    for name, (color, marker, label) in styles.items():
        times = [float(e["time_s"]) for e in events if e["event"] == name]
        if times:
            ax.scatter(times, [top * 1.05] * len(times), color=color, marker=marker, s=60, label=label)
    # Stress-test steps: shade each one and write its name at the bottom
    starts = {e["detail"]: float(e["time_s"]) for e in events if e["event"] == "step_start"}
    ends = {e["detail"]: float(e["time_s"]) for e in events if e["event"] == "step_end"}
    for i, (name, t_start) in enumerate(starts.items()):
        t_end = ends.get(name, t[-1] if t else t_start)
        ax.axvspan(t_start, t_end, color="green" if name == "double-bites" else "grey",
                   alpha=0.12 if i % 2 == 0 else 0.06)
        ax.text((t_start + t_end) / 2, 0.55, name, ha="center", fontsize=7, rotation=0)

    ax.set_xlabel("seconds")
    ax.set_ylabel("x resting level")
    ax.set_yscale("log")                  # log scale: small and huge bites both stay visible
    ticks = [0.5, 1, 2, 4, 8, 16, 32, 64]
    ax.set_yticks(ticks, [f"{v:g}" for v in ticks])   # plain numbers instead of 4x10^0
    ax.minorticks_off()
    ax.legend(loc="upper right", fontsize=8)
    ax.set_title(folder.name)
    out = folder / "review.png"
    fig.savefig(out, dpi=110, bbox_inches="tight")
    print(f"  chart: {out}")


if __name__ == "__main__":
    main()
