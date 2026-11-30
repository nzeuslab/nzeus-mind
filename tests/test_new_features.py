"""
Checks for the brain view, heart rate, head gestures and OSC output.

Made-up signals (always run):
  - OSC: messages read back exactly, and really arrive over the network (UDP on this PC)
  - brain bands: a 10 Hz wave is "alpha"; a flat line is "flat"
  - heart rate: a 72 bpm pulse hidden in noise on 16 light channels reads 72; pure noise reads nothing
  - gestures: a made-up tilt / nod / look-up fires the right gesture once; holding still fires nothing

Your own recordings (if there are any in recordings/sessions; they're never uploaded):
  - gestures: replays a signal test (the cued tilt-left / tilt-right / nod steps) and the "act normal" step
  - heart rate: every Muse S Athena session gives a steady, believable rate

Run:  .venv\\Scripts\\python.exe tests\\test_new_features.py [signal-test session folder]
"""
import json
import socket
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nzeus_mind.brain import BrainView                     # noqa: E402
from nzeus_mind.gestures import HeadGestures               # noqa: E402
from nzeus_mind.heart import HeartRate                     # noqa: E402
from nzeus_mind.osc import OscSender, message, parse       # noqa: E402

ok = True


def check(name, good, detail=""):
    global ok
    ok &= bool(good)
    print(("PASS" if good else "FAIL"), name, detail)


def made_up():
    rng = np.random.default_rng(1)

    # --- OSC ---
    for addr, vals in [("/nzeus/relax", [0.5]), ("/nzeus/click", [7]), ("/nzeus/gesture", ["tilt-left"]),
                       ("/nzeus/bands", [0.1, 0.2, 0.3, 0.25, 0.15])]:
        a, v = parse(message(addr, *vals))
        check(f"OSC reads back {addr}", a == addr and np.allclose(v, vals) if not isinstance(vals[0], str)
              else v == vals, str(v))
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx.bind(("127.0.0.1", 0))
    rx.settimeout(2)
    tx = OscSender("127.0.0.1", rx.getsockname()[1])
    tx.send("/nzeus/heart", 71.5)
    got = parse(rx.recv(1024))
    check("OSC arrives over UDP", got[0] == "/nzeus/heart" and abs(got[1][0] - 71.5) < 1e-4, str(got))
    tx.close()
    rx.close()

    # --- brain view ---
    fs = 256
    t = np.arange(4 * fs) / fs
    eeg = np.vstack([20 * np.sin(2 * np.pi * 10 * t) + rng.normal(0, 2, t.size) for _ in range(4)])
    bv = BrainView(fs)
    b = bv.bands(eeg[:, -2 * fs:])
    check("10 Hz wave = alpha", max(b, key=b.get) == "alpha", str({k: round(v, 2) for k, v in b.items()}))
    check("bands add up to 1", abs(sum(b.values()) - 1) < 1e-6)
    check("flat line = flat", bv.quality(np.zeros((4, 4 * fs))) == ["flat"] * 4)
    check("small wave = steady", bv.quality(eeg / 4) == ["steady"] * 4, str(bv.quality(eeg / 4)))
    check("waves for drawing", bv.waves(eeg).shape == (4, 400))

    # --- heart rate ---
    fo = 64
    t = np.arange(12 * fo) / fo
    pulse = np.sin(2 * np.pi * 1.2 * t)                    # 1.2 beats per second = 72 bpm
    light = np.vstack([1000 + 30 * pulse * rng.uniform(0.5, 1.5) + rng.normal(0, 15, t.size) for _ in range(16)])
    hr = HeartRate(fo)
    bpm = None
    for _ in range(5):
        bpm = hr.update(light)
    check("72 bpm pulse reads 72", bpm is not None and abs(bpm - 72) < 3, f"{bpm}")
    hr = HeartRate(fo)
    check("noise reads nothing", hr.update(1000 + rng.normal(0, 15, (16, t.size))) is None, f"clarity {hr.clarity:.1f}")

    # --- gestures (Muse axes: 1 = sideways, 0 = forward) ---
    def run(path):
        g = HeadGestures()
        out = []
        for i, (side, fwd) in enumerate(path):
            m = np.tile(np.array([[fwd], [side], [1.0], [0], [0], [0]]), (1, 5))
            out += g.update(m, i * 0.1)
        return out
    still = [(0, 0)] * 50
    for name, pose in [("tilt-left", (-0.5, 0)), ("tilt-right", (0.5, 0)), ("nod", (0, 0.45)), ("look-up", (0, -0.4))]:
        got = run(still + [pose] * 8 + still)
        check(f"made-up {name}", got == [name], str(got))
    check("holding still fires nothing", run(still * 6) == [])
    # putting the band on (his 2026-11-29 session): held in the hand (gravity along axis 0), then worn
    g, got = HeadGestures(), []
    poses = [(1.0, 0.0, 0.0)] * 5 + [(0.7, 0.0, 0.7)] * 3 + [(-0.45, 0.0, 0.9)] * 30
    for i, (fwd, side, up) in enumerate(poses):
        got += g.update(np.tile(np.array([[fwd], [side], [up], [0], [0], [0]]), (1, 5)), i * 0.1)
    check("putting the band on fires nothing", got == [], str(got))
    got = []
    for i, pose in enumerate([(-0.45, 0.0, 0.9)] * 5 + [(-0.85, 0.0, 0.4)] * 5 + [(-0.45, 0.0, 0.9)] * 10):
        got += g.update(np.tile(np.array([[pose[0]], [pose[1]], [pose[2]], [0], [0], [0]]), (1, 5)), 10 + i * 0.1)
    check("...then a real look-up still works", got == ["look-up"], str(got))


def real_gestures(folder):
    info = json.loads((folder / "info.json").read_text())
    mot = info["streams"]["motion"]
    data = np.loadtxt(folder / "motion.csv", delimiter=",")
    ts = data[:, mot["timestamp_channel"]]
    rows = mot["accel_channels"] + mot["gyro_channels"]
    events = [line.split(",") for line in (folder / "events.csv").read_text().splitlines()[1:]]
    cues = [(float(u), d) for _, u, e, d in events if e == "cue"]
    starts = [(float(u), d) for _, u, e, d in events if e == "step_start"]

    g = HeadGestures()
    fired = []
    t = ts[0]
    while t < ts[-1]:
        sel = (ts >= t) & (ts < t + 0.1)
        if sel.any():
            fired += [(t, name) for name in g.update(data[sel][:, rows].T, t)]
        t += 0.1

    want = {"tilt-left": "tilt-left", "tilt-right": "tilt-right", "nod": "nod"}
    for step, gesture in want.items():
        times = [u for u, d in cues if d == step]
        hit = sum(any(gesture == n and u <= ft <= u + 3 for ft, n in fired) for u in times)
        check(f"your {step} cues detected", hit >= len(times) - 1, f"{hit}/{len(times)}")
    nat = [u for u, d in starts if d == "natural"]
    if nat:
        after = [u for u, _ in starts if u > nat[0]]
        end = after[0] if after else ts[-1]
        extra = [n for ft, n in fired if nat[0] <= ft < end]
        check("'act normal' step: few false gestures", len(extra) <= 2,
              f"{len(extra)} in {end - nat[0]:.0f} s: {extra}")


def made_up_custom():
    """Custom actions, combos and saving gestures (no headset)."""
    import tempfile
    from nzeus_mind.actions import describe, keys_from_tk, make_action
    from nzeus_mind.custom_gestures import Combo
    from nzeus_mind.gesture_board import GestureBoard
    check("record shortcut ctrl+shift+m", keys_from_tk("M", 0x4 | 0x1) == "keys:ctrl+shift+m")
    check("record shortcut waits for a real key", keys_from_tk("Control_L", 0x4) is None)
    check("record shortcut arrow", keys_from_tk("Right", 0) == "keys:right")
    check("friendly names", [describe(x) for x in ("keys:ctrl+right", "type:hi", "none", "play-pause")]
          == ["shortcut: ctrl + right", 'type: "hi"', "off", "play / pause"])
    check("open / type actions build", make_action("open:https://example.com").label.startswith("Open")
          and make_action("type:On my way!").label.startswith("Type"))
    for bad in ("open:", "type:"):
        try:
            make_action(bad)
            check(f"empty {bad} refused", False)
        except ValueError:
            check(f"empty {bad} refused", True)
    def combo():
        return Combo("nod then bite", "nod", "double-bite", 2.0)
    c = combo()
    check("combo fires in time", [c.see("nod", 0), c.see("double-bite", 1.5)] == [False, True])
    c = combo()
    check("combo too slow: no", [c.see("nod", 0), c.see("double-bite", 2.5)] == [False, False])
    check("combo: a stale first part expires", c.see("double-bite", 2.6) is False)
    c = combo()
    check("combo wrong order: no", [c.see("double-bite", 0), c.see("nod", 1)] == [False, False])
    path = Path(tempfile.mkdtemp()) / "gestures.json"
    b = GestureBoard(path)
    b.add_combo(Combo("nod then bite", "nod", "double-bite"), "type:hi")
    b.set_action("tilt-left", "keys:left")
    fired = b.happened("nod", 0) + b.happened("double-bite", 1)
    check("board: combo completes", fired == ["nod", "double-bite", "nod then bite"], str(fired))
    b2 = GestureBoard(path)
    check("board: saved and loaded", b2.specs["tilt-left"] == "keys:left" and "nod then bite" in b2.combos
          and b2.specs["nod then bite"] == "type:hi")

    # what fired: each gesture is remembered with what it did (shown on the tiles and the mini bar).
    # Only "none" and "beep" are fired here, so the test never presses keys in the app in front.
    import winsound
    from nzeus_mind.engine import Engine
    winsound.Beep = lambda *a: None
    e = Engine(Path(tempfile.mkdtemp()) / "g.json")
    e.set_gesture_action("tilt-left", "keys:left")
    e.set_gesture_action("nod", "beep")
    e._gesture("tilt-right", 5.0)
    e._gesture("nod", 6.0)
    check("what fired: off", e.fired[0] == (5.0, "tilt right", "off", ""), str(e.fired[0]))
    check("what fired: the action", e.fired[-1][1:3] == ("nod", "beep"), str(e.fired[-1]))
    check("what fired: app only for keys / text", e._app_in_front("nod") == ""
          and isinstance(e._app_in_front("tilt-left"), str))
    e.teaching = True
    e._gesture("nod", 7.0)
    check("what fired: practice while teaching isn't listed", len(e.fired) == 2, str(len(e.fired)))

    # "eyes closed": relax level held high for 3 s fires once; opening your eyes re-arms it
    from nzeus_mind.gestures import EyesClosed
    eyes = EyesClosed()

    def feed(levels, t0):
        return [t0 + i * 0.5 for i, lv in enumerate(levels) if eyes.update(lv, t0 + i * 0.5)]
    check("eyes closed: a short relaxed moment doesn't fire", feed([0.3, 0.8, 0.8, 0.8, 0.3], 0) == [])
    check("eyes closed: 3 s relaxed fires once", feed([0.8] * 12, 10) == [13.0])
    check("eyes closed: stays relaxed, no repeat", feed([0.8] * 10, 40) == [])
    check("eyes closed: open eyes, close again = fires again", feed([0.3] + [0.8] * 8, 50) == [53.5])
    # every built-in gesture has a solid picture, and the pictures differ from each other
    from nzeus_mind.gesture_board import BUILT_IN
    from nzeus_mind.pictograms import gesture_picture
    pics = {n: gesture_picture(n, 64, "#ffffff") for n, _, _ in BUILT_IN}
    check("pictures: one per built-in gesture, none empty",
          all(im.size == (64, 64) and im.getbbox() for im in pics.values()))
    check("pictures: all different", len({im.tobytes() for im in pics.values()}) == len(pics))
    check("eyes closed: it's in the gesture list", "eyes-closed" in GestureBoard(Path(tempfile.mkdtemp()) / "x.json").names())

    # hands-free pause: a gesture set to "pause / resume gestures" flips them all off, is the only one that
    # still works while paused, and turns them back on (critique 2026-11-27: nobody could pause without hands)
    e = Engine(Path(tempfile.mkdtemp()) / "p.json")
    e.set_gesture_action("nod", "beep")
    check("pause: no pause gesture yet", e.pause_gesture() is None)
    e.set_gesture_action("eyes-closed", "pause")
    check("pause: it has a name on screen", describe("pause") == "pause / resume gestures")
    check("pause: found", e.pause_gesture() == "eyes-closed")
    e._gesture("eyes-closed", 1.0)
    check("pause: the gesture pauses", e.gestures_enabled is False and e.fired[-1][2] == "paused gestures",
          str(e.fired[-1]))
    n = len(e.fired)
    e._gesture("nod", 2.0)
    check("pause: other gestures do nothing while paused", len(e.fired) == n and e.last_gesture[0] == "eyes-closed")
    e._gesture("eyes-closed", 3.0)
    check("pause: the same gesture resumes", e.gestures_enabled is True and e.fired[-1][2] == "resumed gestures")
    e._gesture("nod", 4.0)
    check("pause: gestures work again", e.fired[-1][1:3] == ("nod", "beep"), str(e.fired[-1]))
    e.teaching = True
    e._gesture("eyes-closed", 5.0)
    check("pause: practising while teaching doesn't pause", e.gestures_enabled is True)
    e.teaching = False
    # on a combo: the parts must still be seen while paused, or you could never resume
    e = Engine(Path(tempfile.mkdtemp()) / "c.json")
    e.board.add_combo(Combo("nod then bite", "nod", "double-bite"), "pause")
    e._gesture("nod", 10.0)
    e._gesture("double-bite", 11.0)
    check("pause: a combo pauses", e.gestures_enabled is False)
    e._gesture("nod", 20.0)
    e._gesture("double-bite", 21.0)
    check("pause: the combo resumes while paused", e.gestures_enabled is True)

    # Cancel on the calibration banner: only while calibrating, and it stops the wait at once
    import time as _time
    e = Engine(Path(tempfile.mkdtemp()) / "k.json")
    e._read = lambda: None
    e.cancel_calibration()
    check("cancel: does nothing unless calibrating", not e._cancel.is_set())
    e.state = "calibrating"
    e.cancel_calibration()
    t = _time.time()
    e._wait(5.0)
    check("cancel: the calibration wait stops at once", _time.time() - t < 0.5, f"{_time.time() - t:.2f} s")

    # calibration is saved to disk per headset and comes back in a new run (no 50 s of recalibrating)
    from nzeus_mind.jaw import JawDetector
    from nzeus_mind.relax import RelaxMeter
    cal = Path(tempfile.mkdtemp()) / "calibration.json"
    e = Engine(Path(tempfile.mkdtemp()) / "c1.json")
    e.calibration_file = cal
    e.jaw = JawDetector(256)
    e.jaw.rest_level = 3.25
    e.relax = RelaxMeter(256)
    e.relax.low, e.relax.high, e.relax.typical_power = 0.4, 1.3, 55.0
    e._save_calibration("muse-athena")
    e2 = Engine(Path(tempfile.mkdtemp()) / "c2.json")           # a new run of the app
    e2.calibration_file = cal
    jaw, relax = e2.kept("muse-athena")
    check("calibration: comes back in a new run", jaw is not None and jaw.rest_level == 3.25 and jaw.fs == 256
          and relax is not None and (relax.low, relax.high, relax.typical_power) == (0.4, 1.3, 55.0))
    check("calibration: per headset", e2.kept("muse-2") == (None, None))
    e3 = Engine(Path(tempfile.mkdtemp()) / "c3.json")            # tests and screenshot runs: no file
    check("calibration: no file, nothing kept", e3.kept("muse-athena") == (None, None))
    cal.write_text("{ broken", encoding="utf-8")
    e4 = Engine(Path(tempfile.mkdtemp()) / "c4.json")
    e4.calibration_file = cal
    check("calibration: a damaged file just means calibrate again", e4.kept("muse-athena") == (None, None))

    # a relax calibration where alpha doesn't rise with eyes closed is a failed one (real headsets)
    import nzeus_mind.engine as engine_mod

    class _Rec:
        def note(self, *a): pass
        def event(self, *a): pass

    class _Hs:
        sample_rate = 256

    def relax_cal(rise, headset="muse-athena", before=None):
        e = Engine(Path(tempfile.mkdtemp()) / "r.json")
        e._hs, e._rec, e.headset_name, e.relax, e._relax_ch = _Hs(), _Rec(), headset, before, []
        e._wait = lambda *a, **k: [None] * 20 if k.get("collect") else []
        real = engine_mod.RelaxMeter.calibrate
        engine_mod.RelaxMeter.calibrate = lambda self, o, c: rise
        try:
            e._calibrate_relax()
        finally:
            engine_mod.RelaxMeter.calibrate = real
        return e
    e = relax_cal(0.8)
    check("relax: alpha falling = calibration failed, not used", e.relax is None and e.relax_failed == 0.8)
    old_meter = RelaxMeter(256)
    e = relax_cal(0.8, before=old_meter)
    check("relax: a failed one keeps the earlier calibration", e.relax is old_meter)
    e = relax_cal(1.3)
    check("relax: alpha rising = calibrated", e.relax is not None and e.relax_failed is None and e.relax_rise == 1.3)
    e = relax_cal(0.8, headset="fake")
    check("relax: the simulated headset keeps it (it can't close its eyes)", e.relax is not None)

    # a gesture can open the hands-free keyboard (the window opens it)
    e = Engine(Path(tempfile.mkdtemp()) / "kb.json")
    e.set_gesture_action("look-up", "keyboard")
    check("keyboard gesture: has a name", describe("keyboard") == "open the keyboard")
    e._gesture("look-up", 1.0)
    check("keyboard gesture: asks the window to open it", e.keyboard_requested
          and e.fired[-1][2] == "open the keyboard")
    e.keyboard_requested = False
    e.gestures_enabled = False
    e._gesture("look-up", 2.0)
    check("keyboard gesture: not while paused", not e.keyboard_requested)


def real_taught(folder):
    """Teach 'nod' from 3 of your cued nods; it must catch the other 2 and stay quiet elsewhere.
    A held tilt (two movements) must be refused rather than saved as a gesture that misfires."""
    from nzeus_mind.custom_gestures import MotionEvents, TaughtGesture
    info = json.loads((folder / "info.json").read_text())
    mot = info["streams"]["motion"]
    rate = mot["sampling_rate"]
    data = np.loadtxt(folder / "motion.csv", delimiter=",")
    ts = data[:, mot["timestamp_channel"]]
    m = data[:, mot["accel_channels"] + mot["gyro_channels"]]
    events = [line.split(",") for line in (folder / "events.csv").read_text().splitlines()[1:]]
    cues = [(float(u), d) for _, u, e, d in events if e == "cue"]
    me = MotionEvents(rate)
    moves = []
    for i in range(0, len(m), 5):
        moves += [(ts[min(i + 4, len(ts) - 1)], seg) for seg in me.feed(m[i:i + 5].T)]

    def tries(name):
        out = []
        for u in [u for u, d in cues if d == name]:
            inside = [seg for t, seg in moves if u <= t <= u + 3.5]
            if inside:
                out.append(max(inside, key=lambda s: np.abs(s[:, 3:6]).sum()))
        return out
    minutes = (ts[-1] - ts[0]) / 60
    # the rule: whatever it agrees to learn must catch new tries and stay quiet elsewhere;
    # tries too different from each other must be refused instead (a held tilt often is)
    learned = 0
    for name in ("nod", "tilt-left", "tilt-right"):
        times = [u for u, d in cues if d == name]
        try:
            g = TaughtGesture.learn("my " + name, tries(name)[:3], rate)
        except ValueError:
            check(f"taught {name}: refused (tries too different)", True)
            continue
        learned += 1
        caught = sum(any(g.matches(seg, rate) for t, seg in moves if u <= t <= u + 3.5) for u in times[3:])
        elsewhere = sum(1 for t, seg in moves if g.matches(seg, rate)
                        and not any(u - 1 <= t <= u + 20 for u in times))
        check(f"taught {name}: catches the tries it didn't learn from", caught >= len(times[3:]) - 0, f"{caught}/{len(times[3:])}")
        check(f"taught {name}: quiet elsewhere", elsewhere <= 2, f"{elsewhere} in {minutes:.0f} min")
    check("taught: at least the nod was learned", learned >= 1)


def real_heart(sessions):
    n = 0
    for d in sessions:
        info = json.loads((d / "info.json").read_text())
        opt = info["streams"].get("optics")
        if not opt or not (d / "optics.csv").exists():
            continue
        data = np.loadtxt(d / "optics.csv", delimiter=",")
        light = data[:, opt["optical_channels"]].T
        hr = HeartRate(opt["sampling_rate"])
        vals = [hr.update(light[:, :end]) for end in range(640, light.shape[1], 128)]
        good = [v for v in vals if v is not None]
        n += 1
        check(f"heart rate in {d.name}", len(good) >= 0.6 * len(vals) and 50 <= np.median(good) <= 110,
              f"{len(good)}/{len(vals)} clear, median {np.median(good) if good else 0:.0f} bpm")
    return n


def main():
    made_up()
    made_up_custom()
    sessions = sorted((ROOT / "recordings" / "sessions").glob("*")) if (ROOT / "recordings" / "sessions").exists() else []
    athena = [d for d in sessions if (d / "info.json").exists()
              and json.loads((d / "info.json").read_text()).get("headset") == "muse-athena"]
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else next(
        (d for d in athena if "signal-test" in d.name and "step_start,nod" in (d / "events.csv").read_text()), None)
    if folder:
        real_gestures(folder)
        real_taught(folder)
    else:
        print("SKIP gestures on a real recording (no signal test in recordings/sessions)")
    if not real_heart([d for d in athena if "relax" in d.name or "jaw-switch" in d.name]):
        print("SKIP heart rate on real recordings (none found)")
    print("ALL PASS" if ok else "SOMETHING FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
