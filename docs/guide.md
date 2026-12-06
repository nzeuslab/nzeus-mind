# NZEUS Mind user guide

[Back to the quick start](../README.md)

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

**Teach your own head gesture** (**+ teach a head gesture**): name it, do it 5 times after the beeps, then a 10-try test shows how many it **caught** and how often it **fired by itself** while you sat still. It's only saved if the test looks reliable. Pick movements you can repeat the same way, in one smooth go: a head shake, a double nod, turning your head to one side and back. If your tries are too different from each other it says so instead of saving a gesture that would misfire (a held tilt is two movements: use the built-in tilt).

**Combos** (**+ make a combo**): two gestures in a row, e.g. **nod, then double bite** within 2 s, become one more switch. Two deliberate moves rarely happen by accident, which can reduce accidental triggers. If you only want the combo, set its two parts to "off".

Your gestures are saved on your PC (`%APPDATA%\NZEUS Mind\gestures.json` in the ready-made app) and are there next time.

### 4. Relax meter: alpha waves

- Press **Calibrate relax (45 s)**: about 20 s with **eyes open** looking at one spot, then 20 s with **eyes closed**, relaxed. A yellow bar at the top tells you what to do; two beeps tell you to open your eyes.
- Click **relax** on the brain tile (or step 4 of the setup strip) to calibrate.
- After that the brain tile shows a relative alpha signal compared with your calibration with a colour square going from magenta (alert) to blue (relaxed). A small rise with eyes closed usually means the sensors behind the ears aren't touching well.
- **Eyes closed is a gesture**: close your eyes and relax for about 3 s and the **eyes closed** gesture fires once (open your eyes to use it again). Pick what it does on the gestures page, like any gesture. It's the one switch that's a real brain signal (alpha waves), not a muscle.
- **Lights follow my relax level** (Settings > lights): the lights fade red-to-blue.

### 5. Heart rate

Read from the light sensor on your forehead (blood flow changes how much light bounces back with each heartbeat). Sit still: moving or talking hides the pulse, and then it shows **--** rather than guess. Needs a headset with a heart sensor (Muse S Athena, Muse 2, Muse S). Not a medical device.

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

**Choose the text box before typing.** The keyboard stays on top and shows **Typing into: …** with the app's name. Once a message starts, the keyboard keeps it with that window and Windows control until you press Send. If you switch away, go back to the original text box to continue. To start over in another app, close and reopen the keyboard. Keep the cursor at the end of the text while composing.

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

**Eyes only (experimental):** for someone who can't move their head or bite. Turn on **Eyes only: blink twice to pick** on the keyboard page before opening the keyboard. The highlight then moves by itself, first row by row, then key by key inside the row you picked, and a firm **double blink** picks what is lit. A wrong letter: pick **delete** in the bottom row. SEND and close ask for a second double blink. A headband can only feel *that* you blinked, not *where* you look, which is why the keyboard does the moving. Sit still: biting or raising your eyebrows can look like a blink. `--scan 1.6` (code version) makes the highlight slower.

**Privacy:** your messages are not saved. Two things stay on your PC: new words you send are added to your word-suggestion list (`recordings\keyboard\learned_words.txt`, delete it any time), and the session recording notes *that* a key was pressed (for tuning the detection), never *which* key.

**Keep the text in the keyboard window instead** (the older mode, code version): `type_hands_free.py --type-into window`. Then SEND copies the message to the clipboard and saves it in `recordings\keyboard\outbox.txt`, and `--whatsapp <number>` also sends it to that WhatsApp chat.

<a id="8-eye-typing-with-a-webcam-experimental-code-version"></a>

### 8. Eye typing with a webcam

Look at a letter and a glowing dot follows your eyes. Blink twice to type it inside the webcam keyboard. The keyboard opens in Arabic and works with an ordinary webcam.

**On Windows x64**, [download the webcam keyboard ZIP](https://github.com/nzeuslab/nzeus-mind/releases/download/eye-keyboard-v0.1.0/NZEUS-Eye-Keyboard-v0.1.0-Windows-x64.zip), extract the entire folder and double-click **NZEUS Eye Keyboard.exe**. Keep the included `_internal` folder beside it. Allow the first launch to download Google's 4 MB face model. The keyboard then runs offline, without a separate Python installation. Windows may identify this beta as unsigned.

**From the source**, create a Python 3.13 virtual environment as in [Build and test](development.md) and run:

    .\.venv\Scripts\python.exe -m pip install -r requirements-gaze.txt
    .\.venv\Scripts\python.exe tools\gaze_test.py --get-model

The second line downloads Google's face-tracking model (about 4 MB) into `models\`.

**Run it:**

    .\.venv\Scripts\python.exe tools\gaze_test.py

Add `--lang en` for English letters or `--camera 1` to choose a second webcam. Both options also work with the Windows executable.

1. Sit the way you will type, with light on your face, and press **SPACE**.
2. Look at each of the 13 dots until it's gone.
3. Keep your eyes on the centre dot and move your head so the white circle touches the 8 marks. This teaches it your head movement.
4. Look at 12 more dots. They measure the accuracy and fine-tune it.
5. The keyboard: the key under the dot lights up. **Blink twice** to type it.

| Key | What it does |
|---|---|
| **K** (first screen) | skip the dots and use the calibration it remembers |
| **V** | 12 dots again: do this at the start of each sitting |
| **R** | re-centre, if the dot has slid to one side |
| **T** | practice: look at 12 highlighted keys and get a score |
| **C** | the full calibration again (added to what it knows) |
| **X** (first screen) | forget the calibration |
| **ESC** | quit |

**What to expect:** a webcam sees each eye as a few dozen pixels. On my setup the dot is typically 2 to 3 cm from where I look, so it lights the neighbouring key about half the time. Look a little past your letter until the right key lights, then blink. A dedicated eye tracker is several times more accurate. This is a proof of concept, not an assistive product.

**What helps:** light on your face, your face filling a good part of the picture (zoom the camera if it can), and a camera that doesn't move. If it does move or you change its zoom, the old calibration is dropped by itself.

The webcam images are processed on your PC. The Windows app stores calibration and session measurements under `Documents\NZEUS Mind\recordings\gaze`. The source version uses the project's `recordings\gaze` folder. The first launch downloads the model from Google and saves it under `%LOCALAPPDATA%\NZEUS Eye Keyboard\models` in the Windows app.

### Your data

Every session is recorded (brain signals, motion, your clicks and marks) in **Documents\NZEUS Mind\recordings** when you use the ready-made app, or `recordings\` when you run the code. You can delete the files any time. Turning on OSC sends live measurements to the destination you set.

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
