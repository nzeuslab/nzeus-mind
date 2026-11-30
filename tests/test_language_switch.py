r"""
The language button on the first screen: English -> Arabic -> English while the (simulated) headset is
connected. Checks the window really rebuilds in the other language, the connection and engine survive,
and nothing is saved to your settings (testing mode).

Run:  .venv\Scripts\python.exe tests\test_language_switch.py [folder for screenshots]
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import nzeus_mind.lang as lang  # noqa: E402
import nzeus_mind_app as appmod  # noqa: E402
from app_selftest import grab_window  # noqa: E402
from nzeus_mind.paths import SETTINGS_FILE  # noqa: E402

shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if shots:
    shots.mkdir(parents=True, exist_ok=True)
settings_before = SETTINGS_FILE.read_bytes() if SETTINGS_FILE.exists() else None
results = []


def all_labels(widget):
    """Every plain Tk label in the window (what customtkinter draws its words with)."""
    import tkinter as tk
    for w in widget.winfo_children():
        if isinstance(w, tk.Label):
            yield w
        yield from all_labels(w)


def check(name, ok, detail=""):
    results.append(ok)
    print("PASS" if ok else "FAIL", name, detail)


lang.set_language("en")
gestures = Path(tempfile.mkdtemp()) / "g.json"
app = appmod.App("fake", gestures_file=gestures, testing=True)
first_engine = app.engine
step = {"n": 0}


def first_window():
    app.engine.connect("fake")
    app.after(4000, lambda: (check("connected in English", app.engine.state == "running"),
                             check("button offers Arabic", app.lang_btn.cget("text") == "العربية"),
                             app.lang_btn.invoke()))


app.after(1500, first_window)
app.mainloop()
check("asked to rebuild in Arabic", app.reload_language == "ar")

# what main() does when the button closes the window (the same function)
windows = [1]


def ready(app):
    windows[0] += 1
    n = windows[0]

    def in_new_window():
        same = app.engine is first_engine
        check(f"window {n}: same engine, still connected", same and app.engine.state == "running")
        if n == 2:
            check("window 2 is Arabic", lang.is_rtl() and app.lang_btn.cget("text") == "English")
            # Tk scrambles Arabic lines over ~100 characters (critique 2026-11-30): every drawn line stays short
            longest = max(len(line) for w in all_labels(app) for line in w.cget("text").split("\n"))
            check("no Arabic line over 90 characters on screen", longest <= 92, f"longest {longest}")
            # words that start with a space keep it (the logo's " mind", a title's second word)
            check("the logo keeps its space", any(w.cget("text") == " mind" for w in all_labels(app)))
            # the drop-down's own words are not swapped over its arrow: they stay in the menu's first column
            menu = app.headset
            info = menu._text_label.grid_info()
            pad = [int(x) for x in str(info["padx"]).strip("()").replace(",", " ").split()]
            # the big gap (the arrow's room) must stay on the right, where customtkinter draws the arrow
            check("drop-down words beside its arrow, not over it", len(pad) == 2 and pad[1] > pad[0], str(pad))
            if shots:
                grab_window(app, shots / "after_switch_arabic.png")
            app.lang_btn.invoke()                       # and back to English
        else:
            check("window 3 is English", not lang.is_rtl() and app.lang_btn.cget("text") == "العربية")
            if shots:
                grab_window(app, shots / "after_switch_back_english.png")
            app._close()                                # (a normal close: no rebuild)
    app.after(2500, in_new_window)


appmod.reopen(app, gestures, testing=True, ready=ready)
check("3 windows in all", windows[0] == 3)

after = SETTINGS_FILE.read_bytes() if SETTINGS_FILE.exists() else None
check("your settings file untouched", after == settings_before)
print("ALL PASS" if all(results) else "SOME FAILED")
sys.exit(0 if all(results) else 1)
