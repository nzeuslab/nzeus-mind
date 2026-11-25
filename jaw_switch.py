r"""
NZEUS Mind - jaw-clench switch.
Bite twice quickly (like a double-click) -> all Govee lights switch on/off.
Every session is recorded automatically (recordings/sessions/...), so we can tune it later.

While it runs, help it learn:
    F = "that click was a mistake"   (false click)
    M = "I double-bit and nothing happened"   (missed)

Run:  .venv\Scripts\python.exe jaw_switch.py                 (Muse S Athena over Bluetooth, lights)
      .venv\Scripts\python.exe jaw_switch.py --action beep   (just beep, no lights)
      .venv\Scripts\python.exe jaw_switch.py --headset fake  (test without a headset)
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
TEMPLE_SENSORS = ["TP9", "TP10", "T7", "T8", "FT7", "FT8", "T3", "T4"]
CALIBRATE_SECONDS = 5
UPDATE_EVERY = 0.1          # seconds

lights = None               # set in main() when --action lights
rec = None                  # set in main() unless --no-record


def log(name, detail=""):
    if rec:
        rec.event(name, detail)


def on_click():
    """Run the click action in the background, so bite detection never pauses
    (switching the lights takes ~0.5 s: it asks the lights first, then sends)."""
    threading.Thread(target=click_action, daemon=True).start()


def click_action():
    """What a double bite does: toggle all Govee lights (or just beep)."""
    if lights:
        now_on = lights.toggle()
        log("lights_on" if now_on else "lights_off")
        print(f"\n   >>> CLICK! lights {'ON' if now_on else 'OFF'} <<<\n")
    else:
        print("\n   >>> CLICK! <<<\n")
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
    global lights, rec
    signal.signal(signal.SIGBREAK, stop_on_break)
    ap = argparse.ArgumentParser()
    ap.add_argument("--headset", default="muse-athena")
    ap.add_argument("--action", default="lights", choices=["lights", "beep"],
                    help="lights = toggle all Govee lights, beep = just beep")
    ap.add_argument("--no-record", action="store_true", help="don't save this session")
    args = ap.parse_args()

    if args.action == "lights":
        from nzeus_mind.govee import GoveeLights
        lights = GoveeLights()
        print(f"Lights ready: {len(lights.ips)} Govee lights. A double bite switches them all on/off.")

    hs = Headset(args.headset)
    channels = hs.pick_channels(TEMPLE_SENSORS)
    if not channels:
        # Headset has no temple sensors (e.g. the fake one): use the first two so the app still runs
        channels = hs.eeg_names[:2]
        print(f"Note: no temple sensor on this headset, using {channels} instead.")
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
