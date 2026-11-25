# Muse S Athena: existing repos and tools (don't reinvent the wheel)

Researched 2026-11-25. ✅ = I checked it myself on this PC. Everything else comes from reading the project's own pages.

## Big picture

- **Reading the headband is solved.** Three free Python tools already talk to the Athena over Bluetooth.
- **Nobody has a ready jaw-clench or blink detector for the Athena.** The old ones relied on Muse's discontinued official software. Mind Monitor (a paid phone app) *might* have one; unconfirmed.
- **So we reuse the reading, viewing, recording and heart-rate parts, and write only the small "detector + action" part ourselves** (~60 lines).

Key trick: OpenMuse publishes the data as **LSL streams**. LSL (Lab Streaming Layer) is a standard "radio station" for live sensor data on your PC, and **any LSL tool can tune in**. That's why so many tools below work with no changes.

## 1. Connecting to the headband (pick one)

| Tool | Athena support | Status | Use it for |
|---|---|---|---|
| **[OpenMuse](https://github.com/DominiqueMakowski/OpenMuse)** (Python) | ✅ **Works on your headband** (tested today) | Semi-active | **Our main tool.** Stream to LSL, record, view |
| **[BrainFlow](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html)** (Python/C#/…) | ✅ Board `MUSE_S_ATHENA_BOARD` = 67 exists in v5.24 with EEG/motion/optics presets. Live test pending (headband had gone to sleep) | Active, MIT | Backup: clean library with built-in filters and brain-wave band powers |
| **[muselsl](https://github.com/alexandrebarachant/muse-lsl)** 2.5.3 (Python) | ✅ Has a full `athena.py` (README is just outdated) | Active, BSD | Backup streamer, plus its **neurofeedback example** (see below) |
| [BlueMuse](https://github.com/kowalej/BlueMuse) (Windows app) | "Experimental, not verified" | Revived | Skip for now |
| [muse-rs](https://github.com/eugenehp/muse-rs) (Rust) | Claimed | Active | Read its firmware notes only if something breaks |
| [amused](https://github.com/nexon33/amused), [muse.js (Polobase)](https://github.com/Polobase/muse.js), [Aetheria-Athena](https://github.com/Lilrobodue/Aetheria-Athena), [muse-athena-protocol](https://github.com/mind-vault-lab/muse-athena-protocol) | Claimed, not proven | New/small | Reference only |
| [muse-js (urish)](https://github.com/urish/muse-js) | ❌ Too old for the Athena | Stale | Avoid |
| [Mind Monitor](https://mind-monitor.com) (phone app, paid ~$15) | Says it supports the Athena | Active, closed source | The only possible **ready-made jaw/blink detector** (sends events over Wi-Fi). Unconfirmed on Athena |
| Official Muse developer kit | Unknown (needs an application) | — | Skip |

⚠️ **Name trap:** `pip install OpenMuse` from the normal Python package store installs a **different, unrelated program** (an AI-agent project with the same name). Always install from GitHub:
`pip install https://github.com/DominiqueMakowski/OpenMuse/zipball/main`

## 2. Viewing and recording (reuse as-is)

| Tool | What it does |
|---|---|
| `OpenMuse view` | Live graphs (already installed) |
| [LabRecorder](https://github.com/labstreaminglayer/App-LabRecorder) | Records all live streams to one file (good for sleep or long sessions) |
| [mne-lsl](https://github.com/mne-tools/mne-lsl) | Reads LSL in Python with a rolling buffer, plus a viewer (already installed with OpenMuse) |
| [PhysioLabXR](https://github.com/PhysioLabXR/PhysioLabXR-Community) | A nicer live viewer/recorder app |

## 3. Per build: reuse vs write

| Build | Reuse | Write ourselves |
|---|---|---|
| **Jaw-clench switch** | OpenMuse (stream) + mne-lsl (read). Detection recipe from [NeuroSkill's notes](https://cdn.jsdelivr.net/npm/neuroloop@0.1.2/METRICS.md): filter 30-50 Hz on TP9/TP10, trigger above 5x rest, 500 ms lockout. Ideas from [Blink Pong](https://github.com/baljo/Muse-EEG) and [TelekinesisCar](https://github.com/devindelfino/TelekinesisCar) | The ~60-line detector + action (a key press via `pynput`, or your Govee lights) |
| **Blink switch** | Same; recipe: 0.5-5 Hz on AF7/AF8, 4x rest, 200 ms lockout | Same small script |
| **Relax / focus light** | **muselsl `examples/neurofeedback.py`**: alpha "relax" score, works with OpenMuse as-is | Swap its chart for a Govee colour change; use TP9/TP10 |
| **Head-tilt controller** | Nothing worth reusing | Tilt angle from the accelerometer → keys or gamepad (simple maths) |
| **Heart-rate display** | **[NeuroKit2](https://github.com/neuropsychology/NeuroKit)** or **[HeartPy](https://github.com/paulvangentcom/heartrate_analysis_python)**: pulse from the light channels | Rolling 10 s window + display; subtract the AMB (room light) channel |
| **Sleep logger** | LabRecorder (record the night) + **[YASA](https://github.com/raphaelvallat/yasa)** (sleep stages) | Treat YASA's stages as experimental: its examples use other head positions than the Muse has |
| **fNIRS "brain effort"** | [MNE-NIRS](https://github.com/mne-tools/mne-nirs) | Big job: describe the Athena's optical layout first. Later |
| No-code option | [EEGsynth](https://github.com/eegsynth/eegsynth), [Timeflux](https://github.com/timeflux/timeflux) | Heavier to set up, and they can't press keys. Skip for now |

## Old projects = ideas only

These need Muse's discontinued official software, so we copy only the idea: [muse-blink-lights-demo](https://github.com/jnaulty/muse-blink-lights-demo) (blink → Arduino LEDs), [TelekinesisCar](https://github.com/devindelfino/TelekinesisCar) (blink/jaw drive an Arduino car), [MindPong](https://github.com/PolyCortex/MindPong) (focus → fan).

## Not verified

- Mind Monitor's jaw/blink events on the Athena
- BrainFlow live on this PC (the headband was asleep)
- OpenMuse's licence (no licence file on GitHub; fine for personal use)
- Our firmware is 3.1.9, while some tools mention 3.1.18 and newer; ours worked with OpenMuse anyway
