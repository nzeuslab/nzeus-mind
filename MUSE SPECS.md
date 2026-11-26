# Muse S Athena headband: specs

**What it is:** a soft fabric headband that reads brain waves (EEG), blood oxygen in the front of the brain (fNIRS), heart rate and head movement, and sends it all over Bluetooth.
**Model:** Muse S Athena (3rd gen Muse S). Model number on the device: **MS-03**.
**Started:** 2026-11-25

> How we know it's the Athena: the code MS-03 matches the Athena part number (MS-03-NB-ML) in a retailer listing. The Muse S Gen 2 is MS-02 and the Muse 2 is MU-03.

## Brain sensors (EEG)
EEG = electroencephalography: tiny voltage changes on the skin caused by brain activity (millionths of a volt).

| Spec | Value | Plain meaning |
|---|---|---|
| Channels | 4 EEG + 4 extra "Aux" inputs | 4 places on your head it listens to |
| Sensor spots | TP9, AF7, AF8, TP10 | Behind left ear, left forehead, right forehead, behind right ear |
| Reference | FPz (middle of forehead) | The "zero" point the others are measured against |
| Electrode type | Dry | No gel needed, just good skin contact |
| Sample rate | 256 Hz | 256 readings per second, per channel |
| Resolution | 14 bits per sample | Each reading is a number from 0 to 16383 |

## Brain blood-oxygen sensor (fNIRS) - new on the Athena
fNIRS = functional near-infrared spectroscopy: shines near-infrared light through the skin and skull and measures how much comes back. More oxygen-rich blood in the brain changes the reading, so it shows when the front of your brain is working harder.

| Spec | Value |
|---|---|
| Optodes (light sensors) | 5, over the left and right forehead |
| Sample rate | 64 Hz |
| Resolution | 20 bits |
| Light wavelengths | Not found yet |

## Heart sensor (PPG)
PPG = photoplethysmography: measures how much light bounces back from the skin as blood pulses.

| Spec | Value |
|---|---|
| Wavelengths | Infrared 850 nm, near-infrared 730 nm, red 660 nm |
| Sample rate | 64 Hz |
| Resolution | 20 bits |

## Motion sensors
| Spec | Value |
|---|---|
| Accelerometer + gyroscope | 6 channels total (3 for movement, 3 for turning), 52 Hz |

## Power, size, radio
| Spec | Value |
|---|---|
| Wireless | Bluetooth Low Energy 5.3, 2.4 GHz (the only documented way to get data out) |
| USB-C port | Officially charging only, BUT the PC sees a data device (see below) |

## USB discovery (tested 2026-11-25 on NZEUSLAB)

Plugged into the PC with a USB-C cable, the headband shows up as a **USB serial port**, which no public source mentions:

| What Windows reports | Value | Plain meaning |
|---|---|---|
| Name the device gives itself | **MuseSG3** | Probably "Muse S Gen 3" = Athena |
| Port | COM16 | A serial port, like the ones Arduino boards use |
| USB vendor ID | 0483 | STMicroelectronics (makers of STM32 chips) |
| USB product ID | 5740 | STM32's standard "virtual COM port" ID |
| Driver | Windows built-in USB Serial | No special driver needed |

**What this tells us:** there is very likely an **STM32 microcontroller** inside, and its firmware opens a serial channel over USB. It may be for factory testing or firmware updates.

**First listen:** opened COM16 and only listened for 6 seconds: **0 bytes**. It stays silent until it's sent a command.

**Version request: IT ANSWERS.** Script: [usb_version_probe.ps1](usb_version_probe.ps1) (sends version requests only).

| Sent | Reply |
|---|---|
| `03 'v' '1' 0A` (Bluetooth style, length byte first) | nothing |
| `03 'v' '6' 0A` (same, Athena style) | nothing |
| `v1` + newline (plain text) | **154 bytes of JSON** |

The reply is 2 bytes, `01 98`, then JSON text. 0x98 = 152, which is exactly the length of the JSON, so the format is probably [type byte][length byte][message].

```json
{"fw":"3.1.9", "bn":1, "tp":"test", "hw":"00.2", "pv":4, "ap":"headset",
 "sp":"Athena_RevD", "hb":"Athena_RevC_Hb", "bl":"1.0.1", "be":"1.5.1", "rc":0}
```

| Field | Value | Our best guess at the meaning |
|---|---|---|
| fw | 3.1.9 | Main firmware version |
| bn | 1 | Build number |
| tp | test | Firmware type. Older Muse headbands say "consumer" here, so "test" is unusual. Unknown why |
| hw | 00.2 | Hardware version |
| pv | 4 | Protocol version (older Muse = 1) |
| ap | headset | Which program is running (headset app, not bootloader) |
| sp | Athena_RevD | Main board: Athena, revision D |
| hb | Athena_RevC_Hb | A second board, revision C ("Hb" maybe = headband) |
| bl | 1.0.1 | Bootloader version (the small program that installs firmware) |
| be | 1.5.1 | Probably the Bluetooth chip's own firmware |
| rc | 0 | Return code 0 = "command OK" |

**UPDATE 2026-11-25: it streams ALL sensors over USB** (EEG, motion, light sensors, battery). Commands, data format, presets and build ideas: [EXPERIMENTS 2026-11-25.md](EXPERIMENTS%202026-11-25.md).

**Rule for this port:** only read-only requests until we know more. Some commands could put the headband into firmware-update mode or change settings.
| Weight | about 41 g |
| Battery | Rechargeable; run time not confirmed yet (check the box or manual) |

## Connecting to a Windows PC

Tested with a **Qualcomm FastConnect 7800** Bluetooth adapter (any Bluetooth Low Energy adapter should work) and **Python 3.13+**.

The Athena sends its data in a **newer format** than older Muse headbands, so the older PC tools (muselsl, BlueMuse) are not built for it. Use **OpenMuse**: a free Python tool made for the Athena.

1. **Charge it** with its USB cable.
2. **Free it from the phone.** A Muse can only talk to one device at a time. Close the Muse app or turn the phone's Bluetooth off.
3. **Do NOT pair it in Windows Bluetooth settings.** OpenMuse connects to it directly.
4. **Turn it on:** hold the button until a **blue light** shows on the front.
5. **Install OpenMuse** (once):
   ```powershell
   py -m pip install https://github.com/DominiqueMakowski/OpenMuse/zipball/main
   ```
6. **Find the headband** (prints its address, like `00:55:DA:12:34:56`):
   ```powershell
   OpenMuse find
   ```
7. **Start streaming** (put your address in; keep this window open, Ctrl+C stops it):
   ```powershell
   OpenMuse stream --address 00:55:DA:XX:XX:XX
   ```
8. **See the signals live** (in a second window):
   ```powershell
   OpenMuse view
   ```
9. **Record 60 seconds to a file:**
   ```powershell
   OpenMuse record --address 00:55:DA:XX:XX:XX --duration 60 --outfile data.txt
   ```

**What the stream gives you** (over LSL, Lab Streaming Layer: a standard way for programs to pass live sensor data to each other):

| Stream | Channels | Rate |
|---|---|---|
| EEG | 8 (4 EEG + 4 Aux) | 256 Hz |
| ACCGYRO (motion) | 6 | 52 Hz |
| OPTICS (fNIRS + heart) | 16 | 64 Hz |
| Battery | 1 | every 5 seconds |

**Backup option:** Mind Monitor, a paid phone app that can forward the data to the PC over Wi-Fi (OSC). Check it supports the Athena before buying.

## Sources
- [Muse S official page](https://choosemuse.com/muse-s/)
- [Athena vs Muse S Gen 2 (Muse blog)](https://choosemuse.com/blogs/news/athena-vs-muse-s-g2-the-biggest-brain-tech-upgrade-yet)
- [Mayo Clinic store listing (part MS-03-NB-ML)](https://store.mayoclinic.com/muse-s-athena-headband.html)
- [IEEE Spectrum on the Muse S Athena](https://spectrum.ieee.org/muse-headband)
- [OpenMuse on GitHub](https://github.com/DominiqueMakowski/OpenMuse)
- [muselsl on GitHub](https://github.com/alexandrebarachant/muse-lsl)
