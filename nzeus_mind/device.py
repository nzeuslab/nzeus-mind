"""
Talks to the EEG headset through BrainFlow, so the rest of NZEUS Mind never
has to care which headset you own.

    hs = Headset("muse-athena")                 # or "fake" to test without a headset
    hs = Headset("cyton", address="COM3")       # headsets on a USB dongle need its COM port
    hs.connect()
    new = hs.poll()                 # collect everything that arrived since last time
    window = hs.latest_eeg(["TP9", "TP10"], seconds=1.0)   # microvolts
    head = hs.motion(new)           # accel x,y,z + gyro x,y,z (6 x n), or None without a motion sensor
    hs.close()

poll() empties BrainFlow's queue each time. The newest few seconds of EEG are kept
here for the detectors, and every new chunk is handed back so a recorder can save it.
"""
import json
import os
import time
from pathlib import Path

import numpy as np
from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams, BrainFlowPresets

from nzeus_mind.lang import t
from nzeus_mind.paths import load_settings

# Every headset the app offers: short name -> (name on screen, BrainFlow board, how it connects).
# How it connects decides what the "address" box means:
#   "mac"    Bluetooth address, like 00:55:DA:12:34:56 (optional for most: BrainFlow searches by name)
#   "port"   the USB dongle's COM port, like COM3 (needed)
#   "serial" the device's serial number / ID (optional, except the Neurosity Crown)
#   "none"   nothing to fill in
# Only the Muse S Athena has been tried on real hardware; the others use BrainFlow's own support for them.
HEADSETS = {
    "muse-athena":     ("Muse S Athena",               "MUSE_S_ATHENA_BOARD",   "mac"),
    "muse-s":          ("Muse S (Gen 2)",              "MUSE_S_BOARD",          "mac"),
    "muse-2":          ("Muse 2",                      "MUSE_2_BOARD",          "mac"),
    "muse-2016":       ("Muse (2016)",                 "MUSE_2016_BOARD",       "mac"),
    "muse-s-dongle":   ("Muse S + BLED112 dongle",     "MUSE_S_BLED_BOARD",     "port"),
    "muse-2-dongle":   ("Muse 2 + BLED112 dongle",     "MUSE_2_BLED_BOARD",     "port"),
    "ganglion":        ("OpenBCI Ganglion",            "GANGLION_NATIVE_BOARD", "mac"),
    "ganglion-dongle": ("OpenBCI Ganglion + dongle",   "GANGLION_BOARD",        "port"),
    "cyton":           ("OpenBCI Cyton",               "CYTON_BOARD",           "port"),
    "cyton-daisy":     ("OpenBCI Cyton + Daisy",       "CYTON_DAISY_BOARD",     "port"),
    "brainbit":        ("BrainBit",                    "BRAINBIT_BOARD",        "serial"),
    "unicorn":         ("g.tec Unicorn",               "UNICORN_BOARD",         "serial"),
    "enophone":        ("Enophone",                    "ENOPHONE_BOARD",        "mac"),
    "crown":           ("Neurosity Crown",             "CROWN_BOARD",           "serial"),
    "fake":            ("Simulated headset (test)",    "SYNTHETIC_BOARD",       "none"),
}
# keep only the headsets this BrainFlow version knows
HEADSETS = {k: v for k, v in HEADSETS.items() if hasattr(BoardIds, v[1])}
# can't connect at all without the address box filled in (the Athena shows no name over Bluetooth,
# so BrainFlow can't find it by itself on Windows: press Find in the app)
ADDRESS_NEEDED = {"crown", "muse-athena"}

# What to type in the address box, per connection type (shown in the app)
ADDRESS_HINT = {"mac": "Bluetooth address (optional)", "port": "COM port, e.g. COM3",
                "serial": "serial number (optional)", "none": ""}

# Battery warnings (2026-11-27: the headband died mid-session at ~3 %, with no warning)
BATTERY_LOW = 15        # % : "charge it soon"
BATTERY_EMPTY = 5       # % : "it will switch off any minute"


def battery_warning(level):
    """None, 'low' or 'empty' for a battery % (None = unknown = no warning)."""
    if level is None:
        return None
    return "empty" if level <= BATTERY_EMPTY else "low" if level <= BATTERY_LOW else None


# BrainFlow splits some headsets into several data streams ("presets").
# On the Muse Athena: default = EEG, auxiliary = motion, ancillary = light sensors + battery.
PRESETS = {
    "eeg": BrainFlowPresets.DEFAULT_PRESET,
    "motion": BrainFlowPresets.AUXILIARY_PRESET,
    "optics": BrainFlowPresets.ANCILLARY_PRESET,
}

KEEP_SECONDS = 10          # how much recent EEG to keep for the detectors
EEG_GAP_SECONDS = 1.0     # longer gaps break a detector's continuous sample window
LIGHT_SECONDS = 12         # recent heart-sensor light kept (heart rate uses 10 s)

# Which sensors each feature prefers, best first (headsets name their sensor spots differently).
# A jaw clench is a muscle signal: strongest near the temples/ears, also seen on the forehead.
JAW_SENSORS = ["TP9", "TP10", "T7", "T8", "FT7", "FT8", "T3", "T4", "A1", "A2", "F7", "F8", "Fp1", "Fp2",
               "AF7", "AF8", "F5", "F6"]
# Alpha waves (relaxed, eyes closed) are strongest at the back of the head, then the sides.
RELAX_SENSORS = ["O1", "O2", "Oz", "PO7", "PO8", "PO3", "PO4", "P7", "P8", "Pz", "TP9", "TP10", "T7", "T8",
                 "T3", "T4", "CP3", "CP4"]


def pick_two(hs, wanted):
    """The two best sensors this headset has for a feature (falls back to its first two)."""
    return (hs.pick_channels(wanted) or hs.eeg_names)[:2]

# Older private file with this Muse's Bluetooth address (from before the app had an address box)
MY_HEADSET_FILE = Path(__file__).resolve().parent.parent / "my_muse.json"


def find_bluetooth(kind, seconds=8):
    """Search for this kind of headset over Bluetooth. Returns [(address, name, signal strength)], strongest first.
    Muse headbands are recognised by their address: every Muse starts with 00:55:DA (Interaxon's block),
    even the Athena, which shows no name. Others by the name they show."""
    import asyncio
    import bleak
    found = asyncio.run(bleak.BleakScanner.discover(timeout=seconds, return_adv=True))
    out = []
    for address, (dev, adv) in found.items():
        name = dev.name or ""
        if kind.startswith("muse"):
            ok = address.upper().startswith("00:55:DA") or name.lower().startswith("muse")
        elif kind.startswith("ganglion"):
            ok = "ganglion" in name.lower()
        elif kind == "enophone":
            ok = "enophone" in name.lower()
        else:
            ok = False
        if ok:
            out.append((address.upper(), name, adv.rssi))
    return sorted(out, key=lambda d: -d[2])


def label(kind):
    return HEADSETS[kind][0]


def connection(kind):
    return HEADSETS[kind][2]


def saved_address(kind):
    """The address typed in the app last time for this headset ('' if none)."""
    address = load_settings().get("addresses", {}).get(kind, "")
    if not address and kind == "muse-athena" and MY_HEADSET_FILE.exists():
        address = json.loads(MY_HEADSET_FILE.read_text()).get("ble_mac", "")
    return address


class Headset:
    def __init__(self, kind="muse-athena", address=None, mac=None):
        if kind not in HEADSETS:
            raise ValueError(f"Unknown headset '{kind}'. Choose from: {', '.join(HEADSETS)}")
        self.kind = kind
        self.board_id = getattr(BoardIds, HEADSETS[kind][1]).value
        how = connection(kind)
        address = (address or mac or saved_address(kind) or "").strip()

        params = BrainFlowInputParams()
        if how == "mac" and address:
            # BrainFlow lists addresses in lowercase and compares letter-for-letter,
            # so "00:55:DA:..." never matches "00:55:da:...". Always send lowercase.
            params.mac_address = address.lower()
        elif how == "port":
            if not address:
                raise ValueError(t("{name} needs its dongle's COM port (like COM3): see Device Manager > Ports",
                                   name=label(kind)))
            params.serial_port = address.upper()
        elif how == "serial":
            if not address and kind in ADDRESS_NEEDED:
                raise ValueError(t("{name} needs its device ID in the address box", name=label(kind)))
            params.serial_number = address
        if how == "mac" and not address and kind in ADDRESS_NEEDED:
            raise ValueError(t("{name} needs its Bluetooth address: press Find (headset on) or type it in",
                               name=label(kind)))
        params.timeout = 20                  # seconds to wait while connecting
        self.address = address

        BoardShim.disable_board_logger()     # keep the screen clean
        self.board = BoardShim(self.board_id, params)

        self.sample_rate = BoardShim.get_sampling_rate(self.board_id)
        self.eeg_rows = BoardShim.get_eeg_channels(self.board_id)   # rows in BrainFlow's data table
        try:
            self.eeg_names = BoardShim.get_eeg_names(self.board_id)  # e.g. TP9, AF7, AF8, TP10
        except Exception:
            # some headsets (OpenBCI Ganglion) have no fixed sensor positions: number them instead
            self.eeg_names = [f"Ch{i + 1}" for i in range(len(self.eeg_rows))]

        # Which of the streams this headset has. Ask BrainFlow for its list: asking about a
        # stream that doesn't exist leaves BrainFlow unable to start (found the hard way).
        available = set(BoardShim.get_board_presets(self.board_id))
        self.streams = {name: p for name, p in PRESETS.items() if int(p) in available}

        # Where the motion sensor's numbers are (Muse: own stream; OpenBCI: inside the EEG stream)
        self.motion_stream, self.accel_rows, self.gyro_rows, self.motion_rate = None, [], [], 0
        for name, preset in self.streams.items():
            descr = BoardShim.get_board_descr(self.board_id, preset)
            if descr.get("accel_channels"):
                self.motion_stream = name
                self.accel_rows = descr["accel_channels"][:3]
                self.gyro_rows = descr.get("gyro_channels", [])[:3]
                self.motion_rate = descr["sampling_rate"]
                break

        # Where the battery level is. Only some headsets report it (Muse S Athena); others: None.
        self.battery_stream, self.battery_row = None, None
        for name, preset in self.streams.items():
            row = BoardShim.get_board_descr(self.board_id, preset).get("battery_channel")
            if row is not None:
                self.battery_stream, self.battery_row = name, row
                break
        self.battery_level = None            # last battery % seen (None = not known)

        # Heart (light) sensors: Muse S Athena "optical", Muse 2 / S "ppg". Others: none.
        self.light_stream, self.light_rows, self.light_rate = None, [], 0
        for name, preset in self.streams.items():
            descr = BoardShim.get_board_descr(self.board_id, preset)
            rows = descr.get("optical_channels") or descr.get("ppg_channels")
            if rows:
                self.light_stream, self.light_rows, self.light_rate = name, rows, descr["sampling_rate"]
                break
        self.recent_light = None             # newest LIGHT_SECONDS of light data (light rows only)

        self.recent = None                   # newest KEEP_SECONDS of EEG-stream data (all rows)
        self.last_eeg_data = None           # monotonic arrival time, independent of the drawing clock
        # a steady clock for the EEG: the headband sends samples in bursts (4-24 at a time), so "when did it
        # arrive" jumps about. Counting samples instead gives each one an even time, so the waves can glide.
        self.eeg_count = 0                   # EEG samples received so far
        self.eeg_clock0 = None               # time of sample 0, as if every sample came exactly on time

    @property
    def newest_eeg_time(self):
        """When the newest EEG sample was taken (on the steady clock), or None before any arrived."""
        if self.eeg_clock0 is None:
            return None
        return self.eeg_clock0 + self.eeg_count / self.sample_rate

    @property
    def has_motion(self):
        return self.motion_stream is not None

    def describe(self):
        """Everything a recording needs to be read back later."""
        info = {"headset": self.kind, "board_id": self.board_id, "eeg_names": self.eeg_names,
                "eeg_rows": self.eeg_rows, "streams": {}}
        for name, preset in self.streams.items():
            info["streams"][name] = BoardShim.get_board_descr(self.board_id, preset)
        return info

    def connect(self):
        """Open the connection and start streaming. Takes a few seconds."""
        self.board.prepare_session()
        self.board.start_stream()
        time.sleep(1.5)                      # let the first data arrive
        self.poll()

    def poll(self):
        """Collect everything that arrived since the last poll.
        Returns {stream name: new data (rows x samples)}; also updates the recent EEG."""
        new = {}
        for name, preset in list(self.streams.items()):
            try:
                new[name] = self.board.get_board_data(preset=preset)
            except Exception:
                if name == "eeg":
                    raise                    # the primary stream failed: disconnect instead of showing cached data
                del self.streams[name]       # stream turned out not to exist: stop asking
        eeg = new.get("eeg")
        if eeg is not None and eeg.size:
            now = time.monotonic()
            if self.last_eeg_data is not None and now - self.last_eeg_data >= EEG_GAP_SECONDS:
                self.recent = self.recent_light = self.eeg_clock0 = None
                self.eeg_count = 0
            self.last_eeg_data = now
            self.recent = eeg if self.recent is None else np.hstack([self.recent, eeg])
            self.recent = self.recent[:, -KEEP_SECONDS * self.sample_rate:]
            self.eeg_count += eeg.shape[1]
            earliest = time.time() - self.eeg_count / self.sample_rate     # sample 0's time, judged by this burst
            # keep the earliest guess (bursts only ever arrive late); after a real gap (lost data) start afresh
            if self.eeg_clock0 is None or earliest < self.eeg_clock0 or earliest - self.eeg_clock0 > 0.5:
                self.eeg_clock0 = earliest
        light = new.get(self.light_stream) if self.light_stream else None
        if light is not None and light.size:
            light = light[self.light_rows]
            self.recent_light = light if self.recent_light is None else np.hstack([self.recent_light, light])
            self.recent_light = self.recent_light[:, -LIGHT_SECONDS * self.light_rate:]
        return new

    @property
    def has_heart(self):
        return self.light_stream is not None

    def motion(self, new):
        """Head motion from one poll(): accel x,y,z + gyro x,y,z as a (6 x samples) array.
        Headsets without a gyro get zeros there. None if this headset has no motion sensor or nothing arrived."""
        data = new.get(self.motion_stream) if self.motion_stream else None
        if data is None or not data.size:
            return None
        acc = data[self.accel_rows]
        gyr = data[self.gyro_rows] if len(self.gyro_rows) == 3 else np.zeros_like(acc)
        return np.vstack([acc, gyr])

    def battery(self, new):
        """Battery % from one poll() (keeps the last one seen). None if this headset doesn't report it."""
        data = new.get(self.battery_stream) if self.battery_stream else None
        if data is not None and data.size:
            # the Muse sends 0 % for its first moments, before it has read its battery: skip those
            # (a truly flat headset turns itself off, so a real 0 never reaches us)
            real = data[self.battery_row, -5:]
            real = real[real > 0]
            if real.size:
                self.battery_level = float(np.median(real))
        if self.kind == "fake" and os.environ.get("NZEUS_FAKE_BATTERY"):
            self.battery_level = float(os.environ["NZEUS_FAKE_BATTERY"])    # tests: pretend a level
        return self.battery_level

    def pick_channels(self, wanted):
        """Return the wanted channel names this headset actually has, in order."""
        return [name for name in wanted if name in self.eeg_names]

    def latest_eeg(self, names, seconds):
        """The newest `seconds` of EEG for the given channels, as a (channels x samples) array in microvolts."""
        n = int(seconds * self.sample_rate)
        rows = [self.eeg_rows[self.eeg_names.index(name)] for name in names]
        if self.recent is None:
            return np.empty((len(rows), 0))
        return self.recent[rows, -n:]

    def close(self):
        try:
            self.board.stop_stream()
        except Exception:
            pass
        try:
            self.board.release_session()
        except Exception:
            pass
