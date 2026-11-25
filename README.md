# NZEUS Muse

Tools and experiments for the **Muse S Athena** (MS-03) brain-sensing headband: reading its EEG, motion, heart and fNIRS light sensors on Windows, and building things that react to them.

> Not affiliated with or endorsed by Interaxon Inc., the maker of Muse. "Muse" is their trademark.

## What's here so far

- **The USB-C port streams every sensor.** Officially it only charges. Plugged into a PC, it shows up as a serial port and streams EEG, motion, light sensors and battery as plain-text JSON. See [EXPERIMENTS 2026-11-25.md](EXPERIMENTS%202026-11-25.md).
- **Bluetooth streaming** with [OpenMuse](https://github.com/DominiqueMakowski/OpenMuse). Connect by MAC address, because the headband advertises with no name on Windows.
- **Specs:** [MUSE SPECS.md](MUSE%20SPECS.md)
- **Tools that already work with the Athena** (so we don't reinvent them): [REPOS - what to reuse.md](REPOS%20-%20what%20to%20reuse.md)

## Scripts

| File | What it does |
|---|---|
| `muse_usb_cmd.ps1` | Send commands over USB, save replies |
| `muse_usb_stream.py` | Record all sensors over USB to CSV |
| `analyse_recording.py` | Per-channel summary of a recording |
| `eeg_spectrum.py` | Frequency chart (mains hum, alpha waves) |
| `preset_survey.py` | Which sensor presets the headband accepts |
| `wear_tests.py` | Guided tests: contact, eyes closed/open, blinks, jaw, head, heart rate |

## Setup (Windows)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Safety

If you **wear** the headband while it is plugged into a mains-powered PC by USB, your skin is wired to the computer. Use a USB isolator or a laptop on battery, or just use Bluetooth.

## Roadmap

1. Jaw-clench switch (Bluetooth)
2. Labelled recorder (your own training data)
3. Relax light and heart rate
4. Brain-state-driven AI builds
