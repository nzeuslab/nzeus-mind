# Build and test

## Run from the code (Windows)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe nzeus_mind_app.py
```

Build the .exe yourself:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist --workpath build "packaging\NZEUS Mind.spec"
```

## Build the standalone webcam keyboard on Windows x64

In a Python 3.13 virtual environment, run these commands to build the portable folder.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-gaze.txt pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist --workpath build "packaging\NZEUS Eye Keyboard.spec"
```

Zip the whole `dist\NZEUS Eye Keyboard` folder. The first launch downloads the pinned Google model into the user's local cache. To check the packaged model loader without opening a webcam, run the executable with `--get-model`, then with `--check-runtime`. The existing `--fake --max-seconds 5` option exercises the keyboard window with simulated input.

## Test with simulated input

From the project root:

    .\.venv\Scripts\python.exe tests\test_release_regressions.py
    .\.venv\Scripts\python.exe tests\test_keyboard_lang.py
    .\.venv\Scripts\python.exe tests\test_eye_typing.py
    .\.venv\Scripts\python.exe tests\test_language_switch.py
    .\.venv\Scripts\python.exe tests\test_lights.py
    .\.venv\Scripts\python.exe tests\test_signal_analysis.py
    .\.venv\Scripts\python.exe tests\test_typer_diff.py
    .\.venv\Scripts\python.exe tests\test_timing_analysis.py
    .\.venv\Scripts\python.exe nzeus_mind_app.py --headset fake --screenshot build\preview

Add --lang ar for Arabic screenshots. The screenshot run needs a visible Windows desktop.

The jaw and relax replay tests accept an optional path to a wear-test session you record yourself. They skip without a path. Keep recordings private when reporting a bug.

`tests\replay_blinks.py` replays your own recorded sessions through the blink detector (eyes-only typing): how many cued double blinks it catches in a signal test, and how many fire by accident in other sessions.

The app runs the keyboard in a separate process while it owns the headset. The GUI reads updates from the background engine. See [lang.py](../nzeus_mind/lang.py) and [rtl.py](../nzeus_mind/rtl.py) for the main UI translations and layout.

See [bench tools](../tools/README.md) for the experimental scripts.
