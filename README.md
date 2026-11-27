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

## How to use

### 1. Connect

1. Put the headset on: snug, sensors touching skin (on a Muse: forehead, and behind both ears).
2. Turn it on. Close its phone app (a headset talks to one device at a time) and unplug its USB cable.
3. Pick your headset at the top and press **Connect**. Bluetooth headsets with no address yet are searched for automatically (or press **Find**). The first connection takes about 15 seconds.
4. The log at the bottom lists the sensors it found, and says if the headset has no motion sensor.
5. **Battery** (headsets that report it, like the Muse S Athena): shown at the top. At 15 % it turns amber and warns you to charge soon; at 5 % it turns red (it will switch off any minute). The hands-free keyboard shows the same level and warning.

### 2. Jaw switch: a click from a double bite

- Press **Calibrate (5 s)** and keep your face and jaw relaxed while it measures your quiet level.
- Then **bite twice quickly** (like a double-click), with your mouth closed. The bar shows your bite strength; crossing the line counts as a bite, two in a row is a click.
- Chewing and talking are filtered out on purpose (two bites close together, with quiet before and after).
- Wrong click? Press **F**. A double bite that did nothing? Press **M**. These marks are saved with the session so the detector can be tuned.

**Click does** (the drop-down under the counter):

| Choice | What a click does |
|---|---|
| `play-pause` | the media play/pause key: music, YouTube, Netflix, Spotify |
| `lights` | Govee lights on/off ([setup](#govee-lights-optional)) |
| `next-track` | the next song |
| `mute` | mutes/unmutes the PC sound |
| `beep` | just a beep (to practise) |
| `keys:...` | presses any keyboard shortcut (below) |

**Your own shortcut:** click in the box, type `keys:` and the keys joined with `+`, then press **Enter**:

| Type this | A double bite will… |
|---|---|
| `keys:right` | go to the next slide (PowerPoint, Google Slides) |
| `keys:space` | pause/play a video (with the video's window in front) |
| `keys:win+shift+s` | open the Windows screenshot tool |
| `keys:ctrl+shift+m` | mute/unmute in Microsoft Teams |
| `keys:ctrl+alt+f9` | anything you link to it: e.g. in OBS, set "Start Recording" to Ctrl+Alt+F9 |

Key names: `ctrl`, `alt`, `shift`, `win`, `enter`, `space`, `tab`, `esc`, `up`, `down`, `left`, `right`, `f1` to `f20`, and any single letter or number. The shortcut goes to whichever window is in front.

### 3. Relax meter: alpha waves

- Press **Calibrate (45 s)**: about 20 s with **eyes open** looking at one spot, then 20 s with **eyes closed**, relaxed. Two beeps tell you to open your eyes.
- After that the meter shows how relaxed you are (eyes closed, calm breathing = high). The log says how much your alpha rose with eyes closed; a small rise usually means the sensors behind the ears aren't touching well.
- **Lights follow my relax level**: Govee lights fade from red (alert) to blue (relaxed).

### 4. Hands-free keyboard (Arabic + English): types into any app

Press **Hands-free keyboard** (disconnect first: it connects to the headset by itself). It needs a headset with a motion sensor.

**It types into whichever app you click on**, like an on-screen keyboard: WhatsApp, Telegram, Word, Notepad, a browser, a search box. The keyboard sits on the right of the screen, stays on top, and never takes the focus away from your app. Its top bar shows **Typing into: …** with the app's name; if it says **CLICK THE APP TO TYPE IN**, click the text box you want once. Letters typed before that aren't lost: they're typed in as soon as you click an app.

| Do this | It does |
|---|---|
| sit still for the first 8 s | measures your quiet level and head position |
| tilt your head left / right | moves the highlight (hold the tilt to keep moving) |
| nod down / tip your head back | down / up one row |
| bite (both sides) | types the highlighted key |
| bite on the left side only | delete |
| bite on the right side only | space |
| top row | word suggestions: bite one to type the whole word |
| **EN** / **عربي** (bottom row, left) | switches between the Arabic and English keyboard |
| SEND (إرسال) | bite once, then again within 3 s: presses **Enter** (sends the message in chat apps) |
| click a key with the mouse | types it (if you can use a mouse a little) |

Close the keyboard with its window's **X**. Words you send often are learned and suggested first next time.

**Arabic and English:** bite **EN** to switch to English and **عربي** to switch back, as often as you like, even in the middle of a message. Each layout puts its most-used letters closest to where the highlight starts (Arabic on the right, English on the left: e, t, a, o, i, n, s), so common words need the fewest moves. English gets a capital letter at the start of each sentence, and a lone "i" becomes "I" by itself. The keyboard opens in the language you used last.

**Privacy:** your messages are not saved. Two things stay on your PC: new words you send are added to your word-suggestion list (`recordings\keyboard\learned_words.txt`, delete it any time), and the session recording notes *that* a key was pressed (for tuning the detection), never *which* key.

**Keep the text in the keyboard window instead** (the older mode, code version): `type_hands_free.py --type-into window`. Then SEND copies the message to the clipboard and saves it in `recordings\keyboard\outbox.txt`, and `--whatsapp <number>` also sends it to that WhatsApp chat.

### Your data

Every session is recorded (brain signals, motion, your clicks and marks) in **Documents\NZEUS Mind\recordings** when you use the ready-made app, or `recordings\` when you run the code. It never leaves your PC; delete the folder any time.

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

**Hands-free keyboard** (`type_hands_free.py`): type Arabic or English with no hands. Tilt your head to move, nod for the next row, bite to type; word suggestions on top; SEND needs two bites. `--whatsapp <number>` sends to a WhatsApp chat. Practice without the headset: `--headset fake` (arrow keys + Enter).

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
- [x] Hands-free keyboard, Arabic + English
- [ ] Faster typing: smarter word prediction, numbers, typing speed score
- [ ] Learn each person's own signals from their labelled recordings (blink vs eyebrows vs glance)
- [ ] Heart rate and stress from the headband's heart sensor
- [ ] Sleep tracking

## License

[MIT](LICENSE): use it, change it, share it; keep the copyright line.
