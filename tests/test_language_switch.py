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
