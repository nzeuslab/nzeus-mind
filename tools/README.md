# Bench tools

Run these from the project root in PowerShell. The desktop app runs independently.

| Command | What it does |
| --- | --- |
| `.\.venv\Scripts\python.exe -m tools.jaw_switch --headset fake` | Standalone jaw-switch demo |
| `.\.venv\Scripts\python.exe -m tools.relax_light --headset fake --no-lights` | Standalone alpha display |
| `.\.venv\Scripts\python.exe -m tools.muse_usb_stream --help` | Record sensor data over USB |
| `.\.venv\Scripts\python.exe -m tools.wear_tests --help` | Collect your own optional replay data |
| `.\.venv\Scripts\python.exe -m tools.vision_timing_test --help` | Compare flash timing against recorded sensor data |
| `.\.venv\Scripts\python.exe -m tools.gaze_test` | Experimental: a webcam follows your eyes and a glowing dot shows which key you look at (needs `pip install mediapipe` and the `face_landmarker.task` model in `models\`) |

The USB PowerShell scripts and capture tools are experimental. Use Bluetooth for worn tests. For USB bench work, leave the device on the bench and confirm the serial port in Device Manager. Keep captures and local settings out of Git.
