# Bench tools

Run these from the project root in PowerShell. The desktop app runs independently.

| Command | What it does |
| --- | --- |
| `.\.venv\Scripts\python.exe -m tools.jaw_switch --headset fake` | Standalone jaw-switch demo |
| `.\.venv\Scripts\python.exe -m tools.relax_light --headset fake --no-lights` | Standalone alpha display |
| `.\.venv\Scripts\python.exe -m tools.muse_usb_stream --help` | Record sensor data over USB |
| `.\.venv\Scripts\python.exe -m tools.wear_tests --help` | Collect your own optional replay data |
| `.\.venv\Scripts\python.exe -m tools.vision_timing_test --help` | Compare flash timing against recorded sensor data |
| `.\.venv\Scripts\python.exe tools\gaze_test.py` | Experimental: type with your eyes using a webcam. A glowing dot follows your gaze and a double blink picks the key. See [the guide](../docs/guide.md#8-eye-typing-with-a-webcam-experimental-code-version) |

The USB PowerShell scripts and capture tools are experimental. Use Bluetooth for worn tests. For USB bench work, leave the device on the bench and confirm the serial port in Device Manager. Keep captures and local settings out of Git.
