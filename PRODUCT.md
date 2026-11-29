# Product

<!-- impeccable:product-schema 1 -->

## Platform

windows-desktop (a native Windows app written in Python with customtkinter; shipped as a portable .exe folder. Not web, not mobile.)

## Users
Two audiences with equal weight (confirmed 2026-11-27):
- **Makers**: hobbyists and creators who own a consumer EEG headset (first and best tested: Muse S Athena) and want to see their brain signals and wire them into their own projects: keyboard shortcuts, smart lights, and other programs over OSC (TouchDesigner, Unity, Max).
- **People who need hands-free control**: someone who can't easily use their hands, using a double bite, head gestures and the hands-free keyboard (Arabic + English) to control a PC and type into any app.
Many are beginners in both electronics and code.

## Product Purpose
One app that turns an EEG headset into switches and live signals: connect any of 15 supported headsets, calibrate, and use bites, head gestures, relax level (alpha waves) and heart rate to control things or send them to other programs. Success = a new user connects, sees a believable signal, and triggers something real within a few minutes.

## Positioning
Free and open-source (MIT); one app, one install, any BrainFlow-supported headset; and honest about what 4 dry sensors can really do: most "control" signals are muscle and movement; alpha (eyes closed) and heart rate are the real body signals. No "mind reading" claims.

## Operating Context
- Day to day: connect and calibrate, then it runs in the background while the user works in other apps (the keyboard types into whichever app is in front); glanced at now and then.
- Also kept on screen to watch live signals and filmed for Instagram/TikTok reels and screen recordings, so it must read well on camera.
- The headset talks to one program at a time: the hands-free keyboard opens its own window and takes over the headset.
- Every session is recorded locally (Documents\NZEUS Mind\recordings); nothing leaves the PC.

## Capabilities and Constraints
- Connect: headset picker (15 types), address box (Bluetooth MAC / COM port / serial) with Find (Bluetooth search); auto-find on Connect.
- Brain view: 4 sensor waves, delta/theta/alpha/beta/gamma shares, per-sensor signal label (steady / busy / noisy / flat).
- Jaw switch: 5 s calibration, bite meter, click count, "Click does" action (play-pause, lights, next track, mute, beep, keys:...), wrong/missed marks (F / M).
- Relax meter: 45 s calibration (eyes open then closed), 0-100 %, smart lights (any brand) can follow it.
- Heart rate: bpm, or nothing while the pulse is unclear; only headsets with light/PPG sensors.
- Head gestures: tilt left, tilt right, nod, look up; each mapped to an action; needs a motion sensor.
- Hands-free keyboard: separate window, Arabic + English, types into any app.
- Send to apps: OSC over UDP (default 127.0.0.1:9000), /nzeus/... messages.
- Battery level with warnings at 15 % and 5 % (headsets that report it).
- Some headsets lack heart or motion sensors: those features must say so, not break.
- UI toolkit is customtkinter (Tk): no web tech, limited animation, canvas drawing for live graphs.

## Brand Commitments
- Name: NZEUS Mind (part of NZEUS LAB). Existing identity: dark UI with a cyan accent, matching NZEUS Stream Deck icons; Segoe UI Light (large, lowercase) for headings and tile values, Segoe UI for text. The brief asks to keep the dark + cyan identity.
- Voice: plain words, short sentences, explains what to do next; honest notes over hype.

## Evidence on Hand
- Real recordings from the Muse S Athena (personal data, never published).
- Measured results: 15/15 cued head gestures detected on a real recording; heart rate 66-98 bpm across 20 real sessions, desk ghost rejected.
- English + Arabic demo reels of hands-free typing.
- No user testimonials, download numbers or third-party headset test results exist yet; only the Athena is tested on real hardware.

## Product Principles
1. Something real in minutes: connect, calibrate, see it work, with the next step always stated.
2. Honest signals: show "--" or "no sensor" rather than a guessed number.
3. Hands-free features must be dependable and never act on the wrong app or by surprise.
4. Builders get the raw material: every signal is visible and can be sent out.
5. Missing hardware degrades gracefully: features a headset can't do say so plainly.

## Accessibility & Inclusion
Half the audience may have limited hand use: large click targets, keyboard-reachable controls, no tiny hit areas, clear status text, and nothing that relies on fast precise mouse work. Arabic text must render correctly where it appears.
