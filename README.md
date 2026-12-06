# NZEUS Mind

## Webcam eye keyboard

اكتب بعيونك باستخدام كاميرا الكمبيوتر. طالع الحرف، ولما يضوي ارمش مرتين عشان ينكتب.

**[نزّل لوحة المفاتيح لويندوز · Download the webcam keyboard for Windows x64](https://github.com/nzeuslab/nzeus-mind/releases/download/eye-keyboard-v0.1.0/NZEUS-Eye-Keyboard-v0.1.0-Windows-x64.zip)**

[![Illustrated webcam beside the real Arabic keyboard, with the gaze point on ك](docs/assets/eye-keyboard-hero.webp)](https://github.com/nzeuslab/nzeus-mind/releases/tag/eye-keyboard-v0.1.0)

Extract the ZIP and open **NZEUS Eye Keyboard.exe**. All you need is a Windows x64 PC and an ordinary webcam. The first launch downloads a 4 MB tracking model from Google. After that it runs offline. Press **Space** to calibrate, look at a letter and blink twice to type inside the app. [Setup and controls](docs/guide.md#8-eye-typing-with-a-webcam) · [Release notes](https://github.com/nzeuslab/nzeus-mind/releases/tag/eye-keyboard-v0.1.0)

## Headband app

Use a jaw clench or a head movement to control your Windows PC. I built NZEUS Mind with a Muse S Athena to try hands-free shortcuts and typing in Arabic and English. It also shows live signals and can control lights or send signals to another app.

[**Download NZEUS Mind v0.1 beta for Windows**](https://github.com/nzeuslab/nzeus-mind/releases/download/v0.1-beta/NZEUS-Mind-v0.1-windows.zip) · [Project and demo](https://nzeuslab.com/projects/nzeus-mind/) · [Report a bug](https://github.com/nzeuslab/nzeus-mind/issues/new)

![NZEUS Mind in simulated mode beside a Muse S Athena headband](docs/assets/mind-presentation.webp)

*Website preview with simulated signals. The beta screens are shown below.*

## Try it in three steps

1. Unzip the download and open **NZEUS Mind.exe**. You don’t need Python. The beta is unsigned, so Windows may show a warning.
2. Put on your headband, close its phone app, and click **Connect**. In **Settings**, choose **Simulated headset (test)** if you just want to look around.
3. Open **Gestures** and choose **Calibrate bite**. Follow the prompts, set **Double bite** to **Beep**, then bite twice to hear it work.

I tested the **Muse S Athena** on hardware. Other headsets use BrainFlow and are experimental here. Most controls use muscle or motion. The alpha display shows a relative signal from your calibration. This maker project has not been validated for medical or accessibility use.

**Your data:** Connected sessions record signals and events locally. OSC sends live measurements to the destination you choose when you turn it on. Keep recordings and credentials out of public issue reports.

## Screenshots

![English dashboard with simulated waves and the gesture controls](docs/assets/app-english.webp)

<details>
<summary>Arabic dashboard and hands-free keyboard</summary>

![Arabic dashboard with the controls mirrored](docs/assets/app-arabic.webp)

![Arabic hands-free keyboard with selectable letters and word suggestions](docs/assets/keyboard-arabic.webp)

</details>

## More

- [User guide](docs/guide.md) for headsets, the keyboard, lights and OSC
- [Webcam keyboard controls](docs/guide.md#8-eye-typing-with-a-webcam)
- [Build and test](docs/development.md) if you want to run the source
- [Muse S Athena bench notes](docs/muse-athena.md) and [experimental tools](tools/README.md)

Free and open source under the [MIT license](LICENSE). Muse is made by Interaxon. NZEUS Mind is an independent project by [NZEUS LAB](https://nzeuslab.com/projects/nzeus-mind/).
