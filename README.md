# NZEUS Mind

One Windows app for building things that react to your brain, muscles and heart through an EEG headset: see your brain waves live, control your PC with bites and head gestures (including ones you teach it), type hands-free in Arabic or English, watch your relax level and heart rate, and stream it all to TouchDesigner, Unity and more.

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

The app has three live tiles: **brain** (your waves, with your **relax** level in its corner), **gestures** and the **hands-free keyboard**. Everything you set once (which headset, lights, send to apps, the log and this guide) is under **Settings** (the gear, top right). Click a tile to open its page, and **Esc** (or the arrow at the top left) brings you back. Until you're set up, a strip of 4 steps under the name shows what's done and what's next (connect, check the signal, calibrate bite, calibrate relax); click a step to go there. It hides once all four are done. During a calibration, **Cancel** on the amber bar (or Esc) stops it and keeps the calibration you had before. If your alpha doesn't rise when you close your eyes, the relax calibration says it didn't work (usually the band isn't snug behind your ears) instead of giving you a level that means nothing. What the app just did, or what went wrong, shows for a few seconds along the bottom of the window. Your **heart rate** sits in the line under the name (a small heart that beats at your rate, and the bpm; only on headsets with a heart sensor); click it for the heart page with your live pulse wave.

- The **gestures** tile has a card for each gesture with a small picture of it: bright with what it does when it's on, dim with "off" when it does nothing. A card flashes cyan when its gesture fires (grey if it's set to off: seen, but it does nothing).
- If connecting fails, the line under the name says why in amber and what to try.
- Under the gestures tile's name: the last gesture and what it did ("last: nod → play / pause", and for shortcuts and typed text, which app got it). The full log is in Settings.
- **Pause gestures** (top right) stops every gesture at once; press **Resume gestures** to turn them back on. The status line says "gestures paused" while they're off.
- **Hands-free pause:** set one gesture (or a combo, so it can't happen by accident) to **pause / resume gestures**. It is the only gesture that still works while paused, so doing it again turns everything back on. You hear a falling tone when it pauses and a rising tone when it resumes.
- **Mini bar** (top right) shrinks the app to a slim strip that stays on top of every other window while you work: the last gesture and what it did, relax level and heart rate, plus Pause and Open. The tile flashes cyan when a gesture fires. Click a mini tile to open its page.

### 1. Connect

1. Put the headset on: snug, sensors touching skin (on a Muse: forehead, and behind both ears).
2. Turn it on. Close its phone app (a headset talks to one device at a time) and unplug its USB cable.
3. Pick your headset in **Settings** (once; it's remembered) and press **Connect**. Bluetooth headsets with no address yet are searched for automatically (or press **Find**). The first connection takes about 15 seconds.
4. **Battery** (headsets that report it, like the Muse S Athena): shown under the name. At 15 % it turns amber and warns you to charge soon; at 5 % it turns red (it will switch off any minute). The hands-free keyboard shows the same level and warning.

### 2. Brain: see your signals

Four live waves (one per sensor) and five bars for the brain-wave bands: delta, theta, **alpha** (rises when you close your eyes and relax), beta and gamma (on a forehead headset gamma is mostly muscle). A dot per sensor shows the signal: **green** = steady, **amber** = busy or noisy, **red** = no signal or very noisy. Press an amber or red sensor onto your skin. A good first test: close your eyes for 10 s and watch alpha rise.

### 3. Gestures: what your body controls

One page for every gesture, each with a drop-down for what it does:

| Gesture | How |
|---|---|
| double bite | two quick bites, mouth closed (press **Calibrate bite (5 s)** first, face relaxed) |
| tilt left / tilt right | ear to shoulder |
| nod | down and back up |
| look up | tip your head back |

Head gestures work as soon as you connect (they need a headset with a motion sensor). New head gestures start as "off" so nothing happens by surprise; the double bite starts as play/pause. Chewing and talking are filtered out of the double bite on purpose. Wrong click? Press **F**. A double bite that did nothing? Press **M** (both are saved for tuning). The **gestures on** switch pauses them all.

**What a gesture can do:**

| Choice | Does |
|---|---|
| play / pause, next track, previous track, mute | media keys: music, YouTube, Netflix, Spotify |
| lights on / off | your smart lights, any brand ([setup](#smart-lights-optional)) |
| **record a shortcut…** | press the keys you want (e.g. Ctrl+Shift+M to mute in Teams, → for the next slide, Win+Shift+S for a screenshot); it goes to whichever window is in front |
| **open an app or website…** | e.g. `https://youtube.com` or `notepad` |
| **type text…** | types it into whichever app is in front, e.g. "On my way!" |
| open the keyboard | opens the hands-free keyboard (a combo is a good choice, so it can't happen by accident) |
| pause / resume gestures | the hands-free kill switch: stops every other gesture, and the same gesture turns them back on |
| beep, off | to practise, or do nothing |

**Teach your own head gesture** (**+ teach a head gesture**): name it, do it 5 times after the beeps, then a 10-try test shows how many it **caught** and how often it **fired by itself** while you sat still. It's only saved if the test looks reliable. Pick movements you can repeat the same way, in one smooth go: a head shake, a double nod, turning your head to one side and back. If your tries are too different from each other it says so instead of saving a gesture that would misfire (a held tilt is two movements: use the built-in tilt). Tested on the author's recordings: a taught nod caught every new nod and fired 0 times in 7 minutes.

**Combos** (**+ make a combo**): two gestures in a row, e.g. **nod, then double bite** within 2 s, become one more switch. Two deliberate moves rarely happen by accident, so combos are very reliable. If you only want the combo, set its two parts to "off".

Your gestures are saved on your PC (`%APPDATA%\NZEUS Mind\gestures.json` in the ready-made app) and are there next time.

### 4. Relax meter: alpha waves

- Press **Calibrate relax (45 s)**: about 20 s with **eyes open** looking at one spot, then 20 s with **eyes closed**, relaxed. A yellow bar at the top tells you what to do; two beeps tell you to open your eyes.
- Click **relax** on the brain tile (or step 4 of the setup strip) to calibrate.
- After that the brain tile shows how relaxed you are (eyes closed, calm breathing = high) with a colour square going from magenta (alert) to blue (relaxed). A small rise with eyes closed usually means the sensors behind the ears aren't touching well.
- **Eyes closed is a gesture**: close your eyes and relax for about 3 s and the **eyes closed** gesture fires once (open your eyes to use it again). Pick what it does on the gestures page, like any gesture. It's the one switch that's a real brain signal (alpha waves), not a muscle.
- **Lights follow my relax level** (Settings > lights): the lights fade red-to-blue.

### 5. Heart rate

Read from the light sensor on your forehead (blood flow changes how much light bounces back with each heartbeat). Sit still: moving or talking hides the pulse, and then it shows **--** rather than guess. Needs a headset with a heart sensor (Muse S Athena, Muse 2, Muse S). On the author's 20 recorded sessions it read a steady 66-98 bpm, and a headband lying on the desk is rejected; it hasn't been compared with a watch yet. Not a medical device.

### 6. Send to apps (OSC): build with it

In **Settings > Send to apps**, turn on **sending** and every signal streams to other programs over OSC, 10 times a second: TouchDesigner, Unity, Unreal, Max, Pure Data, Processing, Resolume… Point the other program's OSC input at the address and port shown (default `127.0.0.1` port `9000`). To check it arrives, press **Send a test** (it sends `/nzeus/test 1`); the line beside it counts the messages going out.

| Address | Type | What |
|---|---|---|
| `/nzeus/bite` | float | bite strength (a bite is about 4 and up) |
| `/nzeus/click` | int | count, sent at each double bite |
| `/nzeus/gesture` | string | the gesture's name when one happens (yours and combos too) |
| `/nzeus/relax` | float | 0-1 relax level (after calibrating) |
| `/nzeus/heart` | float | heart rate in bpm (when the pulse is clear) |
| `/nzeus/bands` | 5 floats | share of delta, theta, alpha, beta, gamma (add up to 1) |
| `/nzeus/head` | 2 floats | head tilt sideways and forward (g) |
| `/nzeus/battery` | float | battery % |

Check it's arriving: `.\.venv\Scripts\python.exe -m nzeus_mind.osc` prints what it receives for 10 s.

### 7. Hands-free keyboard (Arabic + English): types into any app

Open the **hands-free keyboard** tile and press **Open the keyboard**. The app lets go of the headset by itself and the keyboard connects to it (a headset talks to one program at a time). To close it hands-free, bite its **close** key twice (bottom row, like Send), or press Esc. When you close the keyboard, the app connects again by itself, and your bite and relax calibration are still there (the app saves them for each headset, so they're there next time you open the app too). It needs a headset with a motion sensor.

**Hands-free start** (for someone who can't use a mouse; a helper sets it up once): in **Settings**, turn on **Connect by itself when the app starts**, calibrate the bite and relax once, and set a gesture or combo to **open the keyboard**. From then on: open the app, it connects, the gesture opens the keyboard, and its close key brings you back. Inside the keyboard: bite = type, bite on the **left side only** = delete, on the **right side only** = space.

**It types into the app in front** (open it first, or click it once), like an on-screen keyboard: WhatsApp, Telegram, Word, Notepad, a browser, a search box. The keyboard sits on the right of the screen, stays on top, and never takes the focus away from your app. Its top bar shows **Typing into: …** with the app's name; if it says **open the app to type in**, click the text box you want once. Letters typed before that aren't lost: they're typed in as soon as you click an app.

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

One window of live tiles: brain view, gestures (double bite, head gestures, your own taught gestures and combos, each doing whatever you pick), relax meter, heart rate, the hands-free keyboard and OSC output. Every session is recorded locally for tuning.

Stand-alone versions: `jaw_switch.py`, `relax_light.py`, `stress_test.py` (try to fool the jaw switch), `review_session.py` (chart of a session).

**Hands-free keyboard** (`type_hands_free.py`): type Arabic or English with no hands. Tilt your head to move, nod for the next row, bite to type; word suggestions on top; SEND needs two bites. `--whatsapp <number>` sends to a WhatsApp chat. Practice without the headset: `--headset fake` (arrow keys + Enter).

**Signal test** (`signal_test.py`): a guided, screen-recordable test of every signal for hands-free typing: bite (left/right side), double blink, glance left/right, eyebrows, head tilt and nod, eyes-closed alpha. Scores afterwards which ones are reliable. `--analyse <session folder>` re-scores an old one.

## English and Arabic

The whole app runs in English or Arabic: the button at the top of the first screen switches (it shows the other language's name, **العربية** or **English**). The window rebuilds in that language at once, right to left in Arabic, and the headset stays connected. The choice is remembered.

The Arabic texts live in `nzeus_mind/lang.py` (one table, English → Arabic); `nzeus_mind/rtl.py` makes the window read right to left. A text missing from the table just shows in English. The hands-free keyboard has its own EN / عربي key.

## Smart lights (optional)

A gesture (or your relax level) can drive your lights over your home network. **Settings > lights** lists every light it found; untick one to leave it alone.

| Lights | Setup |
|---|---|
| Govee | Turn on **LAN Control** for each light in the Govee Home app. They're then found by themselves. |
| WiZ (Philips WiZ and brands built on it) | None: found by themselves. |
| LIFX | None: found by themselves. |
| Philips Hue | Press the round button on the Hue Bridge, then **Pair** within 30 s. |
| Home Assistant (and Matter lights) | Its address and a token (Home Assistant: your profile > Security > Long-lived access tokens), then **Connect**. Every light Home Assistant has comes in, Matter lights too. |

Why Matter goes through Home Assistant: the official Matter software runs only on Linux and macOS, so a Windows app can't control Matter lights by itself. Home Assistant is a full Matter controller.

The Hue key and the Home Assistant token are kept only in your settings file on this PC.

If Govee lights aren't found (some routers block the discovery message), list them in `govee_lights.local.json` next to the app:

```json
{"Desk lamp": "192.168.1.50", "Shelf strip": "192.168.1.51"}
```

Check what it can reach: `.\.venv\Scripts\python.exe -m nzeus_mind.lights`. With no lights found, the jaw switch defaults to play/pause.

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
| `tests/test_new_features.py` | Brain bands, heart rate, head gestures, OSC, custom actions, combos; plus (if you have recordings) gestures and taught gestures replayed from a real signal test, and heart rate on real sessions |
| `tests/test_lights.py` | Smart lights with pretend WiZ, LIFX, Hue and Home Assistant lights on this PC: finding, pairing, on/off, colour, unticked lights |
| `tests/test_keyboard_lang.py` | Arabic + English keyboard: every key reachable, language switch, capitals, suggestions |
| `tests/test_language_switch.py` | The language button: English → Arabic → English while connected; same connection, settings untouched |
| `nzeus_mind_app.py --headset fake --screenshot <folder>` | Drives the app by itself and saves screenshots (add `--lang ar` for Arabic) |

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
- [x] Live brain view, heart rate, head gestures, teach-your-own gestures, combos, OSC output
- [ ] Faster typing: smarter word prediction, numbers, typing speed score
- [ ] Learn each person's own signals from their labelled recordings (blink vs eyebrows vs glance)
- [ ] Stress from heart-rate variability
- [ ] Sleep tracking

## License

[MIT](LICENSE): use it, change it, share it; keep the copyright line.
