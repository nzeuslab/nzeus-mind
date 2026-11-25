# Muse S Athena: experiment results, 2026-11-25

Done on the PC (NZEUSLAB) with the headband **on the desk, plugged in by USB-C, nobody wearing it**.
Raw files are in [recordings](recordings) and [logs](logs).

## The big result: full sensor data over the USB cable

Muse says the USB-C port only charges. It actually opens a **serial port** (COM16, named "MuseSG3", STM32 chip ID) that takes plain text commands and **streams every sensor as text**:

```
{"id":"EEG","sample":["1FFF","2004","1FBF",...10 values]}
{"id":"IMU","sample":["31CB","034F","28EA","00C2","00FD","01FD"]}
{"id":"OPTICS","sample":[...16 values]}
{"id":"FG","sample":[...10 values]}
```

| Stream | Rate measured | Values | What it is |
|---|---|---|---|
| EEG | 256 per second | 10 | Brain-sensor channels (14-bit, 0-16383, middle = 8192) |
| IMU | ~51 per second | 6 | 3 accelerometer + 3 gyro. Gravity check: **1.005 g**, so the scale is right |
| OPTICS | ~63 per second | 16 | fNIRS + heart light sensors (20-bit) |
| FG | 1 per second | 10 | "Fuel gauge": value 1 ÷ 256 = **battery %** (66.5 %, matches the status reply) |

**Why this is great for builds:**
- **No Bluetooth needed:** no pairing problems and no dropped packets.
- **It charges while it streams:** the battery went from 65.8 % to 66.2 % during the tests, so desk projects can run for hours.
- **Plain text** is easy to read from Python, Arduino-style tools, Node, anything.

## Commands that work over USB

Send the text plus a newline (`\n`). Replies start with 2 bytes (`01` + length), then JSON.

| Command | What it does | Reply |
|---|---|---|
| `v1` | Version info | firmware 3.1.9, board Athena_RevD, bootloader 1.0.1 |
| `s` | Status | Bluetooth name (**MuseS-XXXX**), MAC address, serial, **battery %** (`bp`), `ps` (probably battery voltage in mV, ~4130-4160) |
| `h` | Halt (stop streaming) | `{"rc":0}` |
| `p1041` etc. | Choose sensor preset | `{"rc":0}` accepted, `{"rc":69}` refused |
| `dc001` | Start streaming | `{"rc":0}` then the data lines |

**Presets tested** (3 s each):

| Preset | Result |
|---|---|
| p21 | EEG + motion only (light sensors off) |
| p1034, p1035, p1041-p1046 | EEG + motion + all 16 light channels |
| p20, p22, p50, p51, p4129 | refused (rc 69), no harm |

After every test the headband still answered `v1` normally.

## What the desk data shows (not worn)

- **4 channels (v2-v5) are 75-95 % 50 Hz mains hum.** These are almost certainly the 4 brain sensors picking up the room's wiring while touching nothing.
- **There's a peak at 64 Hz** on most channels. Likely the light sensors' LEDs flashing at 64 Hz and leaking into the EEG.
- **v0 is almost flat** (wobble 0.5 µV), probably an internal reference. v1 is quiet. v6-v9 swing a lot. The exact channel map needs a worn test.
- **Fake readings with nobody wearing it:** an "alpha effect" of about x1.7 and a "45 bpm heartbeat" on all 16 light channels. Something in the room flickers about 0.75 times per second (the PC's RGB lights are a suspect). **Real tests must clearly beat this baseline.**

Chart: [recordings/2026-11-25_171104_p1041_on-desk_spectrum.png](recordings/2026-11-25_171104_p1041_on-desk_spectrum.png)

## Wear test (worn, through the USB isolator), 17:37

The isolator works: full stream, and it still charges through it (battery 74 %). Report: [logs/2026-11-25_wear-test-report.txt](logs/2026-11-25_wear-test-report.txt)

**Channel map (worked out from how each channel behaved):**

| Channel | Sensor | Evidence |
|---|---|---|
| v2 | TP9, behind left ear | Alpha x2.4 eyes closed, jaw clench x62 |
| v3 | AF7, left forehead | Blinks 16x bigger than rest, best contact |
| v4 | AF8, right forehead | Blinks 4x |
| v5 | TP10, behind right ear | Alpha x3.0 eyes closed |
| v0, v1, v6-v9 | not electrodes (reference/aux/internal) | Don't react to anything |

| Signal | Result | Good for builds? |
|---|---|---|
| Eyes-closed alpha waves | x2.4 (v2), x3.0 (v5); desk "ghost" was only x1.4 | ✅ Relax / focus light |
| Blinks | v3: 236 µV vs 14 at rest | ✅ Blink switch |
| Jaw clench | v2: 62x stronger | ✅✅ The strongest, easiest trigger |
| Head nod/shake | gyro 20-120x stronger | ✅ Head controller |
| Heart rate | **80-83 bpm**, steady across all 4 steps, 2 methods agree (desk ghost was 45) | ✅ Probably real; check against a watch |

Contact wasn't perfect: v4/v5 still had ~50 % hum. A slightly tighter band or damp sensors would help.

## Not done yet (needs you)

| Test | Why it's waiting |
|---|---|
| ~~Bluetooth streaming~~ | **DONE ~17:52: works.** The headband advertises with **no name**, so `OpenMuse find` misses it. Connect by address instead: `.venv\Scripts\OpenMuse.exe stream --address <your-muse-MAC>` (the MAC is in the `s` status reply over USB as `"ma"`; ours is saved in the private `my_muse.json`) (or `record ... --duration 15 --outfile x.txt`). Same streams and rates as USB, plus named channels: EEG TP9/AF7/AF8/TP10 + 4 aux; light = left/right x outer/inner x near-IR/IR/red/**ambient**. Log: [logs/2026-11-25_ble-transcript.txt](logs/2026-11-25_ble-transcript.txt) |
| (old note) | `OpenMuse find` found nothing. The headband probably doesn't advertise over Bluetooth while it's on the USB cable or switched off. **Try:** unplug it, press the button, run `.venv\Scripts\OpenMuse.exe find` |
| ~~Real brain, blink, jaw and heart tests~~ | DONE 17:37, see "Wear test" above |

**⚠️ Safety when wearing it on the cable:** the sensors on your skin are then wired to the computer. Don't do that on the mains-powered desktop. Use a **laptop on battery** (charger unplugged) or a **USB isolator**, or use Bluetooth. The headband is designed to be battery-powered when worn.

## Scripts made today

| File | What it does |
|---|---|
| [muse_usb_cmd.ps1](muse_usb_cmd.ps1) | Send any command(s), save the reply, health check |
| [muse_usb_stream.py](muse_usb_stream.py) | Record N seconds of all sensors to .raw + CSVs |
| [analyse_recording.py](analyse_recording.py) | Min/max/average per channel, gravity check |
| [eeg_spectrum.py](eeg_spectrum.py) | Frequency chart: hum, alpha |
| [preset_survey.py](preset_survey.py) | Try many presets, report what each streams |
| [wear_tests.py](wear_tests.py) | Guided tests: contact, eyes closed/open, blinks, jaw, head, heart rate |

## Build ideas, based on what's proven

**Proven now** = shown in today's data. **Needs wear test** = should work, still to confirm on your head.

| Build | Uses | Status |
|---|---|---|
| **Live brain dashboard** on the PC or a bench screen: all 10 EEG channels, motion and battery scrolling live | USB stream | Proven now (data path) |
| **Head-tilt mouse or game controller:** tilt your head to steer a game or move the cursor | IMU, 52 Hz | Proven now (motion data is clean) |
| **Posture / "stop looking down" alarm** at the bench | Accelerometer (gravity angle) | Proven now |
| **Blink or jaw-clench switch:** double blink or a clench triggers something (a Stream Deck action, a Govee light, an Arduino relay) | EEG muscle/blink spikes | Needs wear test |
| **Focus / relax light:** desk lights turn calm blue when your alpha waves rise (eyes closed or relaxed) | EEG alpha band | Needs wear test |
| **Heart-rate display** on an OLED or the R36S | Light sensors | Needs wear test (beat the 45 bpm desk ghost) |
| **"Brain effort" meter** for studying: the fNIRS shows frontal blood-oxygen changes during hard mental work | fNIRS (OPTICS) | Needs wear test and research on the 16-channel layout |
| **Sleep or nap logger** (Muse S is made for sleep): record a night, chart movement + heart + brain | All, Bluetooth | Needs the Bluetooth test |
| **Reverse-engineering Reel:** "Muse says this port only charges... watch" | The USB discovery itself | Ready for content now |

**Learning bonus:** the inside is very likely an **STM32**, the same chip family on your learning plan, so this is also a real STM32 USB device to study.
