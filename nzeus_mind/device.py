"""
Talks to the EEG headset through BrainFlow, so the rest of NZEUS Mind never
has to care which headset you own.

    hs = Headset("muse-athena")     # or "fake" to test without a headset
    hs.connect()
    new = hs.poll()                 # collect everything that arrived since last time
    window = hs.latest_eeg(["TP9", "TP10"], seconds=1.0)   # microvolts
    hs.close()

poll() empties BrainFlow's queue each time. The newest few seconds of EEG are kept
here for the detectors, and every new chunk is handed back so a recorder can save it.
"""
import json
import time
from pathlib import Path

import numpy as np
from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams, BrainFlowPresets

# Friendly names -> BrainFlow board numbers. Add more headsets here.
HEADSETS = {
    "muse-athena": BoardIds.MUSE_S_ATHENA_BOARD,
    "muse-s": BoardIds.MUSE_S_BOARD,
    "muse-2": BoardIds.MUSE_2_BOARD,
    "fake": BoardIds.SYNTHETIC_BOARD,      # built-in pretend headset for testing
}

# BrainFlow splits some headsets into several data streams ("presets").
# On the Muse Athena: default = EEG, auxiliary = motion, ancillary = light sensors + battery.
PRESETS = {
    "eeg": BrainFlowPresets.DEFAULT_PRESET,
    "motion": BrainFlowPresets.AUXILIARY_PRESET,
    "optics": BrainFlowPresets.ANCILLARY_PRESET,
}

KEEP_SECONDS = 10          # how much recent EEG to keep for the detectors

# Private file with this headset's Bluetooth address (never uploaded to GitHub)
MY_HEADSET_FILE = Path(__file__).resolve().parent.parent / "my_muse.json"


class Headset:
    def __init__(self, kind="muse-athena", mac=None):
        if kind not in HEADSETS:
            raise ValueError(f"Unknown headset '{kind}'. Choose from: {', '.join(HEADSETS)}")
        self.kind = kind
        self.board_id = HEADSETS[kind].value

        # The Athena advertises with no name, so we connect by its address.
        if mac is None and MY_HEADSET_FILE.exists():
            mac = json.loads(MY_HEADSET_FILE.read_text()).get("ble_mac")
        params = BrainFlowInputParams()
        if mac and kind != "fake":
            # BrainFlow lists addresses in lowercase and compares letter-for-letter,
            # so "00:55:DA:..." never matches "00:55:da:...". Always send lowercase.
            params.mac_address = mac.lower()
        params.timeout = 20                  # seconds to wait while connecting

        BoardShim.disable_board_logger()     # keep the screen clean
        self.board = BoardShim(self.board_id, params)

        self.sample_rate = BoardShim.get_sampling_rate(self.board_id)
        self.eeg_rows = BoardShim.get_eeg_channels(self.board_id)   # rows in BrainFlow's data table
        self.eeg_names = BoardShim.get_eeg_names(self.board_id)     # e.g. TP9, AF7, AF8, TP10

        # Which of the streams this headset has. Ask BrainFlow for its list: asking about a
        # stream that doesn't exist leaves BrainFlow unable to start (found the hard way).
        available = set(BoardShim.get_board_presets(self.board_id))
        self.streams = {name: p for name, p in PRESETS.items() if int(p) in available}

        self.recent = None                   # newest KEEP_SECONDS of EEG-stream data (all rows)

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
                del self.streams[name]       # stream turned out not to exist: stop asking
        eeg = new.get("eeg")
        if eeg is not None and eeg.size:
            self.recent = eeg if self.recent is None else np.hstack([self.recent, eeg])
            self.recent = self.recent[:, -KEEP_SECONDS * self.sample_rate:]
        return new

    def pick_channels(self, wanted):
        """Return the wanted channel names this headset actually has, in order."""
        return [name for name in wanted if name in self.eeg_names]

    def latest_eeg(self, names, seconds):
        """The newest `seconds` of EEG for the given channels, as a (channels x samples) array in microvolts."""
        n = int(seconds * self.sample_rate)
        rows = [self.eeg_rows[self.eeg_names.index(name)] for name in names]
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
