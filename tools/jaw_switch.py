r"""
NZEUS Mind - jaw-clench switch.
Bite twice quickly (like a double-click) -> an action: Govee lights on/off (default if any are found,
otherwise play/pause), play/pause, mute, or any keyboard shortcut.
Every session is recorded automatically (recordings/sessions/...), so we can tune it later.

While it runs, help it learn:
    F = "that click was a mistake"   (false click)
    M = "I double-bit and nothing happened"   (missed)

Run:  .venv\Scripts\python.exe -m tools.jaw_switch                 (Muse S Athena over Bluetooth, lights or play/pause)
      .venv\Scripts\python.exe -m tools.jaw_switch --action play-pause        (pause/play music)
      .venv\Scripts\python.exe -m tools.jaw_switch --action keys:ctrl+alt+f9  (any shortcut)
      .venv\Scripts\python.exe -m tools.jaw_switch --action beep   (just beep)
      .venv\Scripts\python.exe -m tools.jaw_switch --headset fake  (test without a headset)
      add --no-record to skip recording
Stop: Ctrl+C
"""
import argparse
import msvcrt                # Windows: read single key presses without Enter
import signal
import threading
import time
import winsound

import nzeus_mind.jaw as jaw
from nzeus_mind.device import Headset
from nzeus_mind.jaw import JawDetector, THRESHOLD
from nzeus_mind.recorder import SessionRecorder

# Sensors near the temples, best first. Different headsets name them differently.
from nzeus_mind.device import JAW_SENSORS, pick_two
CALIBRATE_SECONDS = 5
UPDATE_EVERY = 0.1          # seconds

action = None               # set in main(): what a click does
rec = None                  # set in main() unless --no-record


def log(name, detail=""):
    if rec:
        rec.event(name, detail)


def on_click():
    """Run the click action in the background, so bite detection never pauses
    (switching the lights takes ~0.5 s: it asks the lights first, then sends)."""
    threading.Thread(target=click_action, daemon=True).start()


def click_action():
    """What a double bite does: the chosen action (lights, media key, shortcut...)."""
    result = action.run()
    log("action", result)
    print(f"\n   >>> CLICK! {result} <<<\n")
    winsound.Beep(1200, 120)


def check_keys():
    """F / M labels typed while the app runs."""
    while msvcrt.kbhit():
        key = msvcrt.getwch().lower()
        if key == "f":
            log("false_click", "user pressed F")
            print("\n   (noted: that click was a mistake)\n")
        elif key == "m":
            log("missed", "user pressed M")
            print("\n   (noted: a double bite was missed)\n")


def meter(strength, width=40):
    """A text bar, e.g. [#######|.....]: '|' marks the trigger line."""
    scale = THRESHOLD * 3                       # bar is full at 3x the threshold
    filled = min(width, int(strength / scale * width))
    mark = int(THRESHOLD / scale * width)
    bar = ["#" if i < filled else "." for i in range(width)]
    bar[mark] = "|"
    return "[" + "".join(bar) + "]"


def tick(hs):
    """Collect new data from the headset and save it."""
    new = hs.poll()
    if rec:
        rec.add_data(new)


def stop_on_break(*_):
    """Treat Ctrl+Break like Ctrl+C, so the session is closed and saved properly."""
    raise KeyboardInterrupt


def main():
    global action, rec
    signal.signal(signal.SIGBREAK, stop_on_break)
    ap = argparse.ArgumentParser()
    ap.add_argument("--headset", default="muse-athena")
    ap.add_argument("--action", default="auto",
                    help="auto (lights if found, else play-pause) | lights | play-pause | next-track | mute | beep | keys:ctrl+alt+f9")
    ap.add_argument("--no-record", action="store_true", help="don't save this session")
    ap.add_argument("--go", action="store_true", help="no 'press Enter' prompts (for filming): connect, then calibrate after a beep")
    args = ap.parse_args()

    from nzeus_mind.actions import make_action
    action = make_action(args.action)
    print(f"A double bite will: {action.label}")

    hs = Headset(args.headset)
    channels = pick_two(hs, JAW_SENSORS)
    if not channels:
        # Headset has no temple sensors (e.g. the fake one): use the first two so the app still runs
        channels = hs.eeg_names[:2]
        print(f"Note: no temple sensor on this headset, using {channels} instead.")
    if not args.go:
        input(f"Turn on the {args.headset} headset and put it on, then press Enter to connect...")
    print("Connecting ...")
    hs.connect()
    print(f"Connected. Using sensors {channels} at {hs.sample_rate} samples/s.")

    if not args.no_record:
        settings = {k: getattr(jaw, k) for k in
                    ["THRESHOLD", "RELEASE", "PEAK_DROP", "REARM", "MIN_BITE", "MAX_BITE", "DOUBLE_WINDOW", "QUIET_BEFORE", "QUIET_AFTER", "LOCKOUT", "LAST"]}
        settings.update(channels=channels, action=args.action)
        rec = SessionRecorder("jaw-switch", hs, settings)
        print(f"Recording this session to {rec.folder}")

    try:
        det = JawDetector(hs.sample_rate)
        if args.go:                                        # filming: no keyboard needed
            print("\nRelax your face and jaw: calibrating in 3 s (after the beep)...")
            time.sleep(3)
            winsound.Beep(880, 150)
        else:
            input(f"\nRelax your face and jaw, then press Enter. Calibrating for {CALIBRATE_SECONDS} s...")
        log("calibrate_start")
        rest = []
        end = time.time() + CALIBRATE_SECONDS
        while time.time() < end:
            time.sleep(UPDATE_EVERY)
            tick(hs)
            rest.append(hs.latest_eeg(channels, 1.0))
        det.calibrate(rest)
        log("calibrate_end", f"rest_level_uV={det.rest_level:.2f}")
        if rec:
            rec.note("rest_level_uV", det.rest_level)
        print(f"Rest level: {det.rest_level:.1f} uV. Bite twice quickly to CLICK.")
        print("Press F after a wrong click, M after a missed double bite. Ctrl+C to stop.\n")

        t0 = time.time()
        while True:
            time.sleep(UPDATE_EVERY)
            tick(hs)
            check_keys()
            strength, events = det.update(hs.latest_eeg(channels, 1.0), time.time() - t0)
            if rec:
                rec.strength(strength, det.biting)
            for e in events:
                log("click" if e == "double" else e, f"strength={strength:.2f}")
            state = "BITE " if det.biting else "     "
            print(f"\r{meter(strength)} x{strength:5.1f} {state}", end="", flush=True)
            if "double" in events:
                on_click()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        hs.close()
        if rec:
            folder = rec.close()
            c = rec.counts
            print(f"Saved session: {folder}")
            print(f"  clicks {c.get('click', 0)}, bites {c.get('bite', 0)}, "
                  f"marked wrong {c.get('false_click', 0)}, marked missed {c.get('missed', 0)}")


if __name__ == "__main__":
    main()
