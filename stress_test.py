r"""
NZEUS Mind - jaw switch stress test: try to FOOL the switch.

It walks you through everyday things (talking, chewing, drinking, smiling...) and
counts every click. Any click outside the "double bites" step is a false click,
so you don't need to press anything. It only beeps; your lights stay as they are.

Have ready: something to chew (gum or a snack) and a drink.
Run:  .venv\Scripts\python.exe stress_test.py
"""
import argparse
import signal
import time
import winsound

import nzeus_mind.jaw as jaw
from nzeus_mind.device import Headset
from nzeus_mind.jaw import JawDetector
from nzeus_mind.recorder import SessionRecorder

TEMPLE_SENSORS = ["TP9", "TP10", "T7", "T8", "FT7", "FT8", "T3", "T4"]
UPDATE_EVERY = 0.1

# (name, seconds, what to do, should it click?)
STEPS = [
    ("calm",         20, "Sit still, relax your face.", False),
    ("talk",         30, "Talk out loud: read something, count, chat - keep talking.", False),
    ("chew",         30, "Chew gum or food (or pretend to chew) the whole time.", False),
    ("drink",        30, "Take several sips of your drink and swallow.", False),
    ("smile-laugh",  20, "Smile big, laugh, raise your eyebrows, make faces.", False),
    ("swallow-yawn", 20, "Swallow a few times, yawn if you can.", False),
    ("head-move",    20, "Look around, nod, turn your head left and right.", False),
    ("single-bites", 20, "Single bites only: bite once, wait 3 s, repeat. Should NOT click.", False),
    ("double-bites", 30, "Real double bites, one every ~3 s. SHOULD click every time.", True),
]


def stop_on_break(*_):
    raise KeyboardInterrupt


def main():
    signal.signal(signal.SIGBREAK, stop_on_break)
    ap = argparse.ArgumentParser()
    ap.add_argument("--headset", default="muse-athena")
    args = ap.parse_args()

    hs = Headset(args.headset)
    channels = hs.pick_channels(TEMPLE_SENSORS) or hs.eeg_names[:2]
    input("Headset on and powered? Press Enter to connect...")
    hs.connect()
    settings = {k: getattr(jaw, k) for k in
                ["THRESHOLD", "RELEASE", "PEAK_DROP", "REARM", "MIN_BITE", "MAX_BITE", "DOUBLE_WINDOW", "QUIET_BEFORE", "QUIET_AFTER", "LOCKOUT", "LAST"]}
    settings.update(channels=channels, steps=[s[:2] for s in STEPS])
    rec = SessionRecorder("stress-test", hs, settings)
    print(f"Connected ({channels}). Recording to {rec.folder}\n")

    def tick():
        rec.add_data(hs.poll())

    results = []
    try:
        det = JawDetector(hs.sample_rate)
        input("Relax your face and jaw, then press Enter to calibrate (5 s)...")
        rec.event("calibrate_start")
        rest, end = [], time.time() + 5
        while time.time() < end:
            time.sleep(UPDATE_EVERY)
            tick()
            rest.append(hs.latest_eeg(channels, 1.0))
        det.calibrate(rest)
        rec.event("calibrate_end", f"rest_level_uV={det.rest_level:.2f}")
        rec.note("rest_level_uV", det.rest_level)

        t0 = time.time()
        for i, (name, secs, what, should_click) in enumerate(STEPS, 1):
            input(f"\nStep {i}/{len(STEPS)} - {name.upper()} ({secs} s)\n   {what}\n   Press Enter to start...")
            rec.event("step_start", name)
            clicks = bites = 0
            peak = 0.0
            end = time.time() + secs
            while time.time() < end:
                time.sleep(UPDATE_EVERY)
                tick()
                strength, events = det.update(hs.latest_eeg(channels, 1.0), time.time() - t0)
                rec.strength(strength, det.biting)
                peak = max(peak, strength)
                for e in events:
                    rec.event("click" if e == "double" else e, f"step={name} strength={strength:.2f}")
                bites += events.count("bite")
                if "double" in events:
                    clicks += 1
                    winsound.Beep(1200 if should_click else 500, 120)   # high = good, low = fooled
                left = int(end - time.time()) + 1
                print(f"\r   {left:3d} s left   clicks {clicks}   bites {bites}   strength x{strength:5.1f}  ",
                      end="", flush=True)
            rec.event("step_end", name)
            results.append((name, should_click, clicks, bites, peak))
            print()
    except KeyboardInterrupt:
        print("\nStopped early.")
    finally:
        hs.close()
        rec.note("stress_results", [dict(step=n, should_click=s, clicks=c, bites=b, peak=round(p, 1))
                                    for n, s, c, b, p in results])
        folder = rec.close()

    print("\n==== RESULTS ====")
    print(f"{'step':14s} {'clicks':>6s} {'bites':>6s} {'peak':>6s}   verdict")
    for name, should_click, clicks, bites, peak in results:
        if should_click:
            verdict = "good" if clicks >= 1 else "MISSED"
        else:
            verdict = "good" if clicks == 0 else f"FOOLED x{clicks}"
        print(f"{name:14s} {clicks:6d} {bites:6d} x{peak:5.1f}   {verdict}")
    print(f"\nSaved: {folder}")


if __name__ == "__main__":
    main()
