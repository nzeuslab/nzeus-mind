r"""
Drives the NZEUS Mind window by itself with the FAKE headset and saves screenshots,
so the window can be checked without anyone clicking.

Run:  .venv\Scripts\python.exe nzeus_mind_app.py --headset fake --screenshot recordings\app_shots
"""
import time
from pathlib import Path

import winsound
from PIL import ImageGrab

import nzeus_mind.engine as engine_module


def drive(app, folder):
    winsound.Beep = lambda *a: None          # keep the test quiet
    engine_module.RELAX_CAL_SECONDS = 3      # short calibration for the test
    out = Path(folder or "recordings/app_shots")
    out.mkdir(parents=True, exist_ok=True)
    e = app.engine
    app.action.set("beep")                   # don't switch the real lights during a test
    e.set_action("beep")
    t0 = time.time()
    steps = []                               # (name, condition, what to do)

    def shot(name):
        app.update()
        x, y = app.winfo_rootx(), app.winfo_rooty()
        w, h = app.winfo_width(), app.winfo_height()
        ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(out / f"{name}.png")
        print(f"screenshot {name} at {time.time() - t0:.1f} s")

    steps = [
        ("start",        lambda: True,                                   lambda: shot("1_start")),
        ("connect",      lambda: True,                                   lambda: app.connect_btn.invoke()),
        ("connected",    lambda: e.state == "running",                   lambda: shot("2_connected")),
        ("cal jaw",      lambda: True,                                   lambda: app.jaw_cal.invoke()),
        ("calibrating",  lambda: e.state == "calibrating",               lambda: shot("3_calibrating")),
        ("cal relax",    lambda: e.state == "running" and e.jaw,         lambda: app.relax_cal.invoke()),
        ("relax eyes",   lambda: "CLOSED" in e.instruction,              lambda: shot("4_eyes_closed")),
        ("all set",      lambda: e.state == "running" and e.relax and e.relax_score is not None,
                                                                         lambda: None),
        ("click",        lambda: True,                                   lambda: (setattr(e, "clicks", e.clicks + 1), e._do_action())),
        ("running",      lambda: time.time() - t0 > 2,                   lambda: shot("5_running")),
        ("disconnect",   lambda: True,                                   lambda: app.connect_btn.invoke()),
        ("disconnected", lambda: e.state == "disconnected",              lambda: shot("6_disconnected")),
        ("quit",         lambda: True,                                   lambda: app.destroy()),
    ]

    def tick():
        if time.time() - t0 > 90:
            print("TIMEOUT waiting for:", steps[0][0])
            app.destroy()
            return
        name, cond, act = steps[0]
        if cond():
            print(f"step: {name}")
            steps.pop(0)
            act()
        if steps:
            app.after(700, tick)

    app.after(1200, tick)
