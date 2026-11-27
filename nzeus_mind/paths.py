"""
Where NZEUS Mind keeps its files.

Running from the code (python nzeus_mind_app.py): everything sits in the project folder, as before.
Running the ready-made app (NZEUS Mind.exe): the program folder may be read-only and gets replaced on
updates, so recordings go to  Documents\\NZEUS Mind  and settings to  %APPDATA%\\NZEUS Mind.
"""
import json
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)          # True inside the .exe made by PyInstaller

if FROZEN:
    DATA = Path.home() / "Documents" / "NZEUS Mind"
    SETTINGS_FILE = Path(os.environ.get("APPDATA", str(Path.home()))) / "NZEUS Mind" / "settings.json"
else:
    DATA = Path(__file__).resolve().parent.parent
    SETTINGS_FILE = DATA / "nzeus_settings.local.json"     # *.local.* is never uploaded to GitHub

RECORDINGS = DATA / "recordings"
# your gestures (what each does, the ones you taught, combos): next to the settings
GESTURES_FILE = SETTINGS_FILE.parent / ("gestures.json" if FROZEN else "nzeus_gestures.local.json")
# your bite and relax calibration for each headset, so you don't redo them every time the app starts
CALIBRATION_FILE = SETTINGS_FILE.parent / ("calibration.json" if FROZEN else "nzeus_calibration.local.json")


def load_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(settings):
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(settings, indent=1), encoding="utf-8")
