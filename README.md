# NZEUS Mind

One Windows app for building things that react to your brain, muscles and heart through an EEG headset: jaw-clench switches, relax lights, heart rate, and brain-state-driven AI.

- **One app, one install:** it talks to the headset itself through [BrainFlow](https://brainflow.org), with no separate streaming program needed.
- **Many headsets:** pick yours in the app (list below). Each feature uses the best sensors your headset has.
- First developed and tested on the **Muse S Athena** (MS-03).

## Download (Windows, no Python needed)

Get **NZEUS-Mind-v0.1-windows.zip** from the [Releases](../../releases) page, unzip it, and double-click **NZEUS Mind.exe**.
Windows may say "Windows protected your PC" because the app isn't code-signed: click **More info**, then **Run anyway**.
No headset yet? Pick **Simulated headset (test)** to look around.

## Headsets

| Headset | What to put in the address box |
|---|---|
| Muse S Athena | its Bluetooth address: turn it on and press **Find** (it doesn't show its name to Windows) |
| Muse S (Gen 2), Muse 2, Muse (2016) | nothing (optional: Bluetooth address) |
| Muse S / Muse 2 with a BLED112 dongle | the dongle's COM port, e.g. `COM3` |
| OpenBCI Ganglion | nothing (optional: Bluetooth address); with the dongle: its COM port |
| OpenBCI Cyton, Cyton + Daisy | the dongle's COM port |
| BrainBit, g.tec Unicorn | nothing (optional: serial number) |
| Enophone | nothing (optional: Bluetooth address) |
| Neurosity Crown | its device ID |
| Simulated headset (test) | nothing |

Only the **Muse S Athena** has been tested on real hardware so far; the others connect through [BrainFlow](https://brainflow.org)'s own support for them. If yours works (or doesn't), please open an issue. The **Find** button searches Bluetooth for Muse, Ganglion and Enophone headsets and fills in the address. The hands-free keyboard needs a headset with a motion sensor (Muse, OpenBCI, Unicorn).

> Not affiliated with or endorsed by Interaxon Inc., the maker of Muse. "Muse" is their trademark.
>
> **Not a medical device.** This is a maker project for fun and learning: don't use it to diagnose, treat or rely on anything health-related.

**Honest note:** with 4 dry sensors on the forehead and behind the ears, most of the "control" signals here (bites, head tilts, glances) are muscle and movement signals that the headset picks up, not thoughts. The real brain signal it reads well is alpha waves (relaxed, eyes closed), which is what the relax meter uses.

## Muse S Athena findings so far

- **The USB-C port streams every sensor.** Officially it only charges. Plugged into a PC, it shows up as a serial port and streams EEG, motion, light sensors and battery as plain-text JSON. See [EXPERIMENTS 2026-11-25.md](EXPERIMENTS%202026-11-25.md).
- **Bluetooth streaming** with [OpenMuse](https://github.com/DominiqueMakowski/OpenMuse). Connect by MAC address, because the headband advertises with no name on Windows.
- **Specs:** [MUSE SPECS.md](MUSE%20SPECS.md)
- **Tools that already work with the Athena** (so we don't reinvent them): [REPOS - what to reuse.md](REPOS%20-%20what%20to%20reuse.md)

## The app

```powershell
.\.venv\Scripts\python.exe nzeus_mind_app.py
```

One window: connect, calibrate, live **jaw switch** (double bite = play/pause, mute, any keyboard shortcut, or Govee lights) and **relax meter** (alpha waves, lights can follow it). Every session is recorded locally for tuning. Press **F** after a wrong click and **M** after a missed one.

Stand-alone versions: `jaw_switch.py`, `relax_light.py`, `stress_test.py` (try to fool the jaw switch), `review_session.py` (chart of a session).

**Hands-free keyboard** (`type_hands_free.py`): type Arabic with no hands. Tilt your head to move, nod for the next row, bite to type; word suggestions on top; SEND needs two bites. `--whatsapp <number>` sends to a WhatsApp chat. Practice without the headset: `--headset fake` (arrow keys + Enter).

**Signal test** (`signal_test.py`): a guided, screen-recordable test of every signal for hands-free typing: bite (left/right side), double blink, glance left/right, eyebrows, head tilt and nod, eyes-closed alpha. Scores afterwards which ones are reliable. `--analyse <session folder>` re-scores an old one.

## Govee lights (optional)

A double bite (or your relax level) can drive Govee lights over your home network, with no cloud and no API key. Turn on **LAN Control** for each light in the Govee Home app. The app then finds them by itself; if it can't (some routers block the discovery message), list them in `govee_lights.local.json` next to the app:

```json
{"Desk lamp": "192.168.1.50", "Shelf strip": "192.168.1.51"}
```

Check what it can reach: `.\.venv\Scripts\python.exe -m nzeus_mind.govee`. With no lights found, the jaw switch defaults to play/pause.

## Tests (no headset needed)

`test_jaw_offline.py` and `test_relax_offline.py` replay a recorded wear test from `recordings/`. Recordings are personal brain data, so they are never in this repo: record your own with `wear_tests.py` first and point the test at that folder. The other tests use made-up signals and run as they are.

| File | Checks |
|---|---|
| `tests/test_jaw_offline.py` | Jaw switch on a recorded wear test: no false clicks, a real double bite clicks |
| `tests/test_relax_offline.py` | Relax meter: eyes closed reads clearly higher than eyes open, on unseen data |
| `tests/replay_jaw.py`, `tests/tune_jaw.py` | Replay recorded sessions through the detector and compare settings |
| `tests/replay_signal_live.py <session>` | Replays a recorded signal test through the live rules: which lights fire in which step |
| `tests/replay_keyboard.py <session>` | Replays a recorded signal test through the keyboard controls: moves, rows and key presses per step |
| `tests/test_signal_analysis.py` | Signal-test scoring on made-up signals: finds real left/right differences, calls identical ones a coin flip |
| `nzeus_mind_app.py --headset fake --screenshot <folder>` | Drives the app by itself and saves screenshots |

## Scripts (Muse S Athena USB research)

| File | What it does |
|---|---|
| `muse_usb_cmd.ps1` | Send commands over USB, save replies |
| `muse_usb_stream.py` | Record all sensors over USB to CSV |
| `analyse_recording.py` | Per-channel summary of a recording |
| `eeg_spectrum.py` | Frequency chart (mains hum, alpha waves) |
| `preset_survey.py` | Which sensor presets the headband accepts |
| `wear_tests.py` | Guided tests: contact, eyes closed/open, blinks, jaw, head, heart rate |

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

## Safety

If you **wear** the headband while it is plugged into a mains-powered PC by USB, your skin is wired to the computer. Use a USB isolator or a laptop on battery, or just use Bluetooth.

## Roadmap

- [x] Jaw-clench switch (Bluetooth)
- [x] Relax meter (alpha waves) + lights that follow it
- [x] Hands-free Arabic keyboard
- [ ] Faster typing: smarter word prediction, an English layout, typing speed score
- [ ] Learn each person's own signals from their labelled recordings (blink vs eyebrows vs glance)
- [ ] Heart rate and stress from the headband's heart sensor
- [ ] Sleep tracking

## License

[MIT](LICENSE): use it, change it, share it; keep the copyright line.
