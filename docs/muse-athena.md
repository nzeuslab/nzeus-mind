# Muse S Athena bench notes

The Athena is the headset used to develop NZEUS Mind. Normal app setup uses Bluetooth. Turn it on, close its phone app, and press **Find**. An example address format is `00:55:DA:XX:XX:XX`.

## USB bench findings

An Athena on the bench exposed a serial port over USB-C. In the test it returned EEG, motion, optical and battery messages. Rates were roughly 256 Hz for EEG, 51 Hz for motion and 63 Hz for optics. These observations may vary by firmware.

Unworn sensors picked up mains noise and produced plausible readings. A number on screen alone does not establish reliable contact or a valid pulse. Motion and jaw clench are usable control inputs, and the alpha display is an experimental relative estimate.

See the [USB tools](../tools/README.md) for bench work. Use Bluetooth for worn testing. Status replies can contain a device address and serial number. Remove them before sharing logs.

- [BrainFlow](https://brainflow.org/) provides the headset interfaces used by the app.
- [OpenMuse](https://github.com/DominiqueMakowski/OpenMuse) is a separate Athena research tool.
