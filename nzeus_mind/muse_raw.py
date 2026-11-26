"""
Record the Muse S Athena's raw Bluetooth packets with OpenMuse in the background.

Used by the vision experiment: raw packets keep the headset's sample counter, which
gives precise sample times (see muse_clock.py). BrainFlow's arrival-time stamps
wobble too much (~30 ms) for "what did I see" brain waves.

    rec = RawRecorder(folder)
    if rec.start(): ...show pictures...
    rec.stop()          # file: folder / "muse_raw.txt"
"""
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class RawRecorder:
    def __init__(self, folder, max_seconds=3600):
        self.folder = Path(folder)
        self.raw = self.folder / "muse_raw.txt"
        self.max_seconds = max_seconds
        self.proc = None

    def start(self, timeout=180):
        """Connect and start recording. Returns True once data is really arriving."""
        mac = json.loads((ROOT / "my_muse.json").read_text())["ble_mac"]
        # Our wrapper scans first (connecting by address alone times out on Windows)
        self.proc = subprocess.Popen(
            [str(ROOT / ".venv/Scripts/python.exe"), "-m", "nzeus_mind.muse_record_cli", "--address", mac,
             "--duration", str(self.max_seconds), "--outfile", str(self.raw)],
            cwd=str(ROOT), stdout=open(self.folder / "openmuse_log.txt", "w"), stderr=subprocess.STDOUT)
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                return False                     # OpenMuse gave up (headband off / busy)
            if self.raw.exists() and self.raw.stat().st_size > 20_000:
                return True
            time.sleep(0.5)
        self.stop()
        return False

    def stop(self):
        """Stop recording. Everything up to here is already written to the file."""
        if self.proc and self.proc.poll() is None:
            time.sleep(1.5)                      # let the last packets arrive
            self.proc.kill()
            self.proc.wait(timeout=5)
