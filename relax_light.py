r"""
NZEUS Mind - relax light.
Your Govee lights follow how relaxed your brain is (alpha waves):
amber = alert, violet = settling, deep blue = relaxed.

Calibration (once per session, ~45 s): 20 s eyes open, then 20 s eyes closed.
A beep tells you when to close and open your eyes.

Run:  .venv\Scripts\python.exe relax_light.py
      .venv\Scripts\python.exe relax_light.py --headset fake --no-lights   (test)
Stop: Ctrl+C
"""
import argparse
import signal
import time
import winsound

from nzeus_mind.colors import relax_color
from nzeus_mind.device import Headset
from nzeus_mind.recorder import SessionRecorder
from nzeus_mind.relax import RelaxMeter, WINDOW

BACK_SENSORS = ["TP9", "TP10", "O1", "O2", "P7", "P8", "T7", "T8"]   # alpha is strongest at the back/sides
CAL_SECONDS = 20
UPDATE_EVERY = 0.5
LIGHT_EVERY = 1.0           # seconds between colour changes (the lights don't like floods)

# --snap: no fade. Jump to BLUE when relaxed, back to RED when alert. The gap between the two
# switch points stops it flickering back and forth.
SNAP_BLUE_ABOVE = 0.60      # relax score above this -> blue
SNAP_RED_BELOW = 0.35       # relax score below this -> red
SNAP_WINDOW = 2.0           # seconds of signal per reading (faster than the normal 4 s)
SNAP_SMOOTH = 0.7           # meter follows new readings quickly
RED, BLUE = (255, 0, 0), (0, 40, 255)


def stop_on_break(*_):
    raise KeyboardInterrupt


def collect(hs, rec, channels, seconds):
    """Record `seconds` of windows for calibration."""
    out, end = [], time.time() + seconds
    while time.time() < end:
        time.sleep(UPDATE_EVERY)
        rec.add_data(hs.poll())
        out.append(hs.latest_eeg(channels, WINDOW))
    return out


def bar(score, width=40):
    filled = int(score * width)
    return "[" + "#" * filled + "." * (width - filled) + "]"


def main():
    signal.signal(signal.SIGBREAK, stop_on_break)
    ap = argparse.ArgumentParser()
    ap.add_argument("--headset", default="muse-athena")
    ap.add_argument("--no-lights", action="store_true", help="just show the meter")
    ap.add_argument("--go", action="store_true",
                    help="no 'press Enter' prompts (for filming): one long beep = eyes OPEN starts")
    ap.add_argument("--snap", action="store_true", help="instant red/blue switch instead of a slow fade")
    args = ap.parse_args()
    if args.snap:
        global WINDOW
        import nzeus_mind.relax as relax_mod
        WINDOW = SNAP_WINDOW
        relax_mod.SMOOTH = SNAP_SMOOTH

    lights = None
    if not args.no_lights:
        from nzeus_mind.govee import GoveeLights
        lights = GoveeLights()

    hs = Headset(args.headset)
    channels = hs.pick_channels(BACK_SENSORS) or hs.eeg_names[:2]
    if not args.go:
        input("Headset on and powered? Press Enter to connect...")
    hs.connect()
    rec = SessionRecorder("relax-light", hs, {"channels": channels, "window": WINDOW})
    print(f"Connected ({channels}). Recording to {rec.folder}")

    try:
        meter = RelaxMeter(hs.sample_rate)
        time.sleep(WINDOW)                          # fill the first window
        rec.add_data(hs.poll())
        if args.go:                                 # filming: no keyboard needed
            print(f"\nCalibration in 3 s: at the long beep keep your EYES OPEN on one spot ({CAL_SECONDS} s)...")
            time.sleep(3)
            winsound.Beep(600, 600)
        else:
            input(f"\nCalibration: keep your EYES OPEN and look at one spot, then press Enter ({CAL_SECONDS} s)...")
        rec.event("cal_eyes_open")
        open_w = collect(hs, rec, channels, CAL_SECONDS)
        print("Now CLOSE your eyes and relax. I'll beep twice when it's time to open them.")
        winsound.Beep(800, 300)
        rec.event("cal_eyes_closed")
        time.sleep(1)                               # give you a second to close them
        closed_w = collect(hs, rec, channels, CAL_SECONDS)
        winsound.Beep(1000, 150); winsound.Beep(1000, 150)
        rise = meter.calibrate(open_w, closed_w)
        rec.note("relax_calibration", {"low": meter.low, "high": meter.high, "rise_x": rise})
        rec.event("cal_done", f"rise_x={rise:.2f}")
        print(f"\nCalibrated: your alpha rises x{rise:.1f} with eyes closed.")
        if rise < 1.2:
            print("  (That's a small rise - check the headband sits snugly behind your ears.)")
        print("Lights now follow your brain. Ctrl+C to stop.\n")

        last_light, last_rgb = 0.0, None
        while True:
            time.sleep(UPDATE_EVERY)
            rec.add_data(hs.poll())
            score = meter.update(hs.latest_eeg(channels, WINDOW))
            if score is None:
                continue
            if args.snap:                            # instant switch, with a gap so it can't flicker
                if score > SNAP_BLUE_ABOVE:
                    rgb = BLUE
                elif score < SNAP_RED_BELOW or last_rgb is None:
                    rgb = RED
                else:
                    rgb = last_rgb                   # in the gap: keep the current colour
            else:
                rgb = relax_color(score)
            rec.event("relax", f"{score:.3f}")
            print(f"\r relax {bar(score)} {score * 100:5.1f} %  rgb{rgb}   ", end="", flush=True)
            wait = 0.3 if args.snap else LIGHT_EVERY
            if lights and time.time() - last_light >= wait and rgb != last_rgb:
                lights.color(*rgb)
                last_light, last_rgb = time.time(), rgb
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        hs.close()
        print(f"Saved session: {rec.close()}")


if __name__ == "__main__":
    main()
