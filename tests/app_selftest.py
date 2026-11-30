r"""
Drives the NZEUS Mind window by itself with the SIMULATED headset and saves a screenshot of every page,
so the window can be checked without anyone clicking. Uses a throwaway gestures file and never saves
settings (see App(testing=True)).

Run:  .venv\Scripts\python.exe nzeus_mind_app.py --headset fake --screenshot recordings\app_shots
"""
import time
from pathlib import Path

import winsound
from PIL import ImageGrab

import nzeus_mind.engine as engine_module
import nzeus_mind_app as appmod
from nzeus_mind.custom_gestures import Combo
from nzeus_mind.lang import t           # texts the engine writes are in the app's language (--lang ar)


def grab_window(app, path, corner=(20, 20)):
    """Screenshot of the app window only. A plain screen grab copies whatever is on top of that part of
    the screen (2026-11-27: two shots caught the owner's browser instead), so pin the window on top while
    grabbing, then check the picture really is the app (its black ground) before keeping it."""
    app.lift()
    app.attributes("-topmost", True)
    app.update()
    time.sleep(0.25)
    x, y = app.winfo_rootx(), app.winfo_rooty()
    img = ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()))
    app.attributes("-topmost", False)
    r, g, b = img.convert("RGB").getpixel(corner)[:3]
    black = max(r, g, b) < 30
    amber = abs(r - 240) < 30 and abs(g - 160) < 30 and b < 80          # the "calibrating" bar
    green = abs(r - 63) < 30 and abs(g - 185) < 30 and abs(b - 80) < 30  # the "bite calibrated" bar
    if not (black or amber or green):
        raise RuntimeError(f"screenshot {path} doesn't show the app (another window was in front); not saved")
    if img.convert("L").getextrema()[1] < 40:              # all black: the screen was off or locked
        raise RuntimeError(f"screenshot {path} is all black (screen off?); not saved")
    img.save(path)


def drive(app, folder):
    winsound.Beep = lambda *a: None          # keep the test quiet
    engine_module.RELAX_CAL_SECONDS = 3      # short calibration for the test
    out = Path(folder or "recordings/app_shots")
    out.mkdir(parents=True, exist_ok=True)
    e = app.engine
    t0 = time.time()
    n = [0]
    result = {"finished": False}

    def shot(name):
        n[0] += 1
        grab_window(app, out / f"{n[0]:02d}_{name}.png")
        print(f"screenshot {name} at {time.time() - t0:.1f} s")

    y0 = []
    sent0, opened = [], []

    def teach_btn_path():
        side = app.gest_switch.master
        # (the teach and combo buttons sit side by side in a row frame under the switch)
        buttons = [w for row in side.winfo_children() for w in [row] + row.winfo_children()
                   if isinstance(w, appmod.ctk.CTkButton)]
        return next(str(w) for w in buttons if w.cget("text") == "teach a head gesture")

    def menu_kinds(menu):
        dm = menu._dropdown_menu
        return [dm.type(i) for i in range(dm.index("end") + 1)]

    def visible_in_list(w):
        c = app.gest_list._parent_canvas
        top, bottom = c.winfo_rooty(), c.winfo_rooty() + c.winfo_height()
        return top <= w.winfo_rooty() and w.winfo_rooty() + w.winfo_height() <= bottom

    def remove_btn():
        cell = app.gest_rows["test combo"][3]
        return next(w for w in cell.winfo_children() if getattr(w, "cget", None) and
                    isinstance(w, appmod.ctk.CTkButton))

    def edit_action():
        app._action_chosen("tilt-right", "type text…")

    def cancel_edit():
        app._build_gesture_rows()

    def press_enter(widget):
        # Grabbing a screenshot can change focus on Windows. Restore it immediately before the event.
        app.focus_force()
        widget.focus_set()
        app.update()
        widget.event_generate("<Return>")

    steps = [
        ("start",         lambda: True,                              lambda: (shot("home_disconnected"),
                                                                              y0.append(app.settings_btn.winfo_rooty()))),
        ("help",          lambda: True,                              lambda: app.show("help")),
        ("help shot",     lambda: True,                              lambda: shot("help")),
        ("settings",      lambda: True,                              lambda: app.show("settings")),
        ("settings shot", lambda: True,                              lambda: shot("settings")),
        ("home",          lambda: True,                              lambda: app.show("home")),
        ("connect",       lambda: True,                              lambda: app.connect_btn.invoke()),
        ("connected",     lambda: e.state == "running" and e.bands,  lambda: shot("home_connected")),
        ("header steady", lambda: abs(app.settings_btn.winfo_rooty() - y0[0]) <= 1, lambda: None),
        ("brain",         lambda: True,                              lambda: app.show("brain")),
        ("brain shot",    lambda: True,                              lambda: shot("brain")),
        ("gestures",      lambda: True,                              lambda: app.show("gestures")),
        ("cal to cancel", lambda: True,                              lambda: app.jaw_cal.invoke()),
        ("cancel shot",   lambda: e.state == "calibrating",          lambda: shot("calibrating_cancel")),
        ("esc cancels",   lambda: True,                              lambda: app._back()),
        ("cancelled",     lambda: e.state == "running" and e.jaw is None and app.current == "gestures", lambda: None),
        ("cal jaw",       lambda: True,                              lambda: app.jaw_cal.invoke()),
        ("calibrating",   lambda: e.state == "calibrating" and t("Relax your face and jaw") in app.jaw_cal.cget("text"),
                                                                     lambda: shot("gestures_calibrating")),
        # after the relax part: amber "bite once" on the banner AND the button (owner 2026-11-28)
        ("bite asked",    lambda: e.state == "running" and e.jaw and app.banner_look is not None
                                  and app.banner_look[0] == "Now bite down once"
                                  and app.jaw_cal.cget("text") == "Now bite down once", lambda: None),
        ("jaw ready",     lambda: e.state == "running" and e.jaw,    lambda: (e.set_gesture_action("nod", "beep"),
                                                                              e._gesture("nod", time.time()))),
        ("gestures shot", lambda: app.gest_rows["nod"][1].get() == "beep", lambda: shot("gestures")),
        # Tab goes down the left column in reading order: gestures on, then teach, then make a combo
        ("tab order",     lambda: str(app.gest_switch.tk_focusNext()).endswith(teach_btn_path())
                                  , lambda: None),
        ("edit action",   lambda: True,                              edit_action),
        ("edit shot",     lambda: True,                              lambda: shot("gestures_type_text")),
        ("cancel edit",   lambda: True,                              cancel_edit),
        ("teach",         lambda: True,                              app._start_teach),
        ("teach shot",    lambda: True,                              lambda: shot("teach_name")),
        ("teach esc",     lambda: True,                              lambda: app._back()),
        ("esc to gest",   lambda: app.current == "gestures",         lambda: None),
        ("add combo",     lambda: True,                              lambda: (e.board.add_combo(
                                                                              Combo("test combo", "nod", "look-up")),
                                                                              app._build_gesture_rows())),
        # Tab to the bottom of the list (the new combo's Remove): the list scrolls so it can be seen
        ("focus bottom",  lambda: True,                              lambda: (app.focus_force(), remove_btn().focus_set())),
        ("scrolled to it", lambda: visible_in_list(remove_btn()),   lambda: shot("gestures_focus_scrolled")),
        # the action menus are grouped: off first, lines between the groups
        ("menu grouped",  lambda: menu_kinds(app.gest_rows["nod"][1])[:2] == ["command", "separator"]
                                  and menu_kinds(app.gest_rows["nod"][1]).count("separator") == 4, lambda: None),
        ("remove once",   lambda: True,                              lambda: remove_btn().invoke()),
        ("asks first",    lambda: "test combo" in e.board.combos and remove_btn().cget("text") == "Sure?",
                                                                     lambda: shot("gestures_remove_sure")),
        ("remove twice",  lambda: True,                              lambda: remove_btn().invoke()),
        ("removed",       lambda: "test combo" not in e.board.combos, lambda: None),
        ("combo",         lambda: True,                              app._start_combo),
        ("combo shot",    lambda: "does nothing yet" in app.combo_msg.cget("text"), lambda: shot("combo")),
        ("relax",         lambda: True,                              lambda: app.show("relax")),
        ("cal relax",     lambda: True,                              lambda: app.relax_cal.invoke()),
        ("relax eyes",    lambda: e.instruction.startswith(t("Eyes CLOSED, relax (2 beeps = open)")),
                                                                     lambda: shot("relax_calibrating")),
        ("relax ready",   lambda: e.state == "running" and e.relax_score is not None and len(app.relax_hist) >= 8, lambda: shot("relax")),
        # a failed new try (as a real headset would report it): the page says so in amber
        ("relax failed",  lambda: True,                              lambda: setattr(e, "relax_failed", 0.8)),
        ("failed said",   lambda: t("The new calibration didn't work ({x}×); the earlier one is still in use.",
                                    x="").split("(")[0] in app.relax_text.cget("text"),
                                                                     lambda: shot("relax_failed_retry")),
        ("failed clear",  lambda: True,                              lambda: setattr(e, "relax_failed", None)),
        ("heart",         lambda: True,                              lambda: app.show("heart")),
        ("heart shot",    lambda: True,                              lambda: shot("heart")),
        ("send",          lambda: True,                              lambda: app.show("send")),
        ("send on",       lambda: True,                              lambda: (app.osc_switch.select(), app._toggle_osc())),
        ("send test",     lambda: e.osc is not None,                 lambda: (sent0.append(e.osc.sent), app._osc_test())),
        ("test went",     lambda: e.osc.sent > sent0[0] and app.osc_big.cget("text") != "off", lambda: None),
        # (the note names where the test went; the Arabic note leaves the path out, both name the address)
        ("note shows",    lambda: f"{e.osc.target[0]}:{e.osc.target[1]}" in app.note.cget("text"), lambda: None),
        ("send shot",     lambda: True,                              lambda: shot("send")),
        # a gesture set to "open the keyboard" reaches the window (the real keyboard isn't started in a test)
        ("kb gesture",    lambda: True,                              lambda: (setattr(app, "_open_keyboard",
                                                                              lambda: opened.append(1)),
                                                                              setattr(e, "keyboard_requested", True))),
        ("kb asked",      lambda: opened and not e.keyboard_requested, lambda: delattr(app, "_open_keyboard")),
        ("keyboard",      lambda: True,                              lambda: app.show("keyboard")),
        ("keyboard shot", lambda: True,                              lambda: shot("keyboard")),
        ("log",           lambda: True,                              lambda: app.show("log")),
        ("log shot",      lambda: True,                              lambda: shot("log")),
        ("home again",    lambda: True,                              lambda: app.show("home")),
        ("keyboard focus", lambda: True,                             lambda: (app.focus_force(), app.t_gest.focus_set())),
        ("mouse leaves",  lambda: str(app.focus_get()) == str(app.t_gest), lambda: app.t_gest._hover(False)),
        ("ring stays",    lambda: app.t_gest.cget("border_color") == appmod.CYAN, lambda: None),
        ("focus shot",    lambda: True,                              lambda: shot("home_keyboard_focus")),
        ("back focus",    lambda: True,                              lambda: (app.show("heart"), app.after(300, lambda: app.page["heart"].winfo_children()[0].focus_set()))),
        ("back shot",     lambda: True,                              lambda: shot("heart_back_focused")),
        ("switch focus",  lambda: True,                              lambda: (app.show("send"), app.after(300, app.osc_switch.focus_set))),
        ("switch shot",   lambda: True,                              lambda: shot("send_switch_focused")),
        ("home again 2",  lambda: True,                              lambda: app.show("home")),
        ("gesture flash", lambda: True,                              lambda: e._gesture("tilt-left", time.time())),
        ("home shot",     lambda: True,                              lambda: shot("home_running")),
        # a gesture set to off is seen (grey blink), not celebrated (no cyan); +0.4 s keeps the blink up for the shot
        ("off seen",      lambda: True,                              lambda: e._gesture("tilt-left", time.time() + 0.4)),
        ("off seen shot", lambda: True,                              lambda: shot("home_off_gesture_seen")),
        ("arabic keys",   lambda: True,                              lambda: setattr(app, "keys_lang", "ar")),
        ("arabic shot",   lambda: True,                              lambda: shot("home_keys_arabic")),
        ("keys switch",   lambda: True,                              lambda: setattr(app, "keys_lang", "en")),
        # the relax corner and the heart up top: Tab reaches them, the ring shows, Enter opens their page
        ("relax focus",   lambda: True,                              lambda: (app.focus_force(), app.relax_box.focus_set())),
        ("relax ring",    lambda: str(app.focus_get()) == str(app.relax_box)
                                  and app.relax_box.cget("border_color") == appmod.CYAN, lambda: shot("home_relax_focus")),
        ("relax tab",     lambda: print("tab after brain tile:", app.t_brain.tk_focusNext()) or True,
                                                                     lambda: press_enter(app.relax_box)),
        ("relax opened",  lambda: app.current == "relax",            lambda: app.show("home")),
        ("heart focus",   lambda: True,                              lambda: (app.focus_force(), app.hr_box.focus_set())),
        ("heart ring",    lambda: str(app.focus_get()) == str(app.hr_box)
                                  and app.hr_box.cget("border_color") == appmod.CYAN, lambda: shot("home_heart_focus")),
        ("heart enter",   lambda: True,                              lambda: press_enter(app.hr_box)),
        ("heart opened",  lambda: app.current == "heart",            lambda: app.show("home")),
        # hands-free pause: look up is set to pause (not eyes closed: the simulator can trigger that by itself) / resume (throwaway gestures file), done twice
        ("pause gesture", lambda: True,                              lambda: (e.set_gesture_action("look-up", "pause"),
                                                                              e._gesture("look-up", time.time()))),
        ("paused by it",  lambda: not e.gestures_enabled,            lambda: shot("home_paused_by_gesture")),
        ("resume by it",  lambda: True,                              lambda: e._gesture("look-up", time.time())),
        ("resumed",       lambda: e.gestures_enabled,                lambda: e.set_gesture_action("look-up", "none")),
        ("pause",         lambda: True,                              app._toggle_pause),
        ("pause shot",    lambda: not e.gestures_enabled,            lambda: shot("home_paused")),
        ("resume",        lambda: True,                              app._toggle_pause),
        ("mini",          lambda: e.gestures_enabled,                app._open_mini),
        ("mini nod",      lambda: True,                              lambda: e._gesture("nod", time.time())),
        ("mini shot",     lambda: True,                              lambda: grab_window(app.mini, out / "mini_bar.png", (3, 3))),
        ("mini close",    lambda: True,                              app._close_mini),
        ("disconnect",    lambda: True,                              lambda: app.connect_btn.invoke()),
        ("disconnected",  lambda: e.state == "disconnected",         lambda: shot("home_after")),
        ("reconnect",     lambda: True,                              lambda: app.connect_btn.invoke()),
        ("cal kept",      lambda: e.state == "running" and e.jaw is not None and e.relax is not None,
                                                                     lambda: shot("home_reconnected_kept")),
        ("disconnect 2",  lambda: True,                              lambda: app.connect_btn.invoke()),
        ("fake error",    lambda: e.state == "disconnected",         lambda: setattr(e, "last_error", ("failed", "test"))),
        # the error sits under the one Connect button (the header Connect hides while that one shows)
        ("error shot",    lambda: app.brain_error.winfo_ismapped() and not app.connect_btn.winfo_ismapped(),
                                                                     lambda: shot("home_connect_error")),
        ("quit",          lambda: True,                              lambda: app.destroy()),
    ]

    def tick():
        if time.time() - t0 > 150:
            print("TIMEOUT waiting for:", steps[0][0])
            app.destroy()
            return
        name, cond, act = steps[0]
        if cond():
            print(f"step: {name}")
            steps.pop(0)
            try:
                act()
            except Exception:
                app.destroy()
                raise
        if steps:
            app.after(800, tick)
        else:
            result["finished"] = True
            print(f"PASS: {n[0]} page screenshots and mini bar")

    app.after(1500, tick)
    return result
