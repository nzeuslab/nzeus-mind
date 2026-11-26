"""
Record raw Muse S Athena Bluetooth packets with OpenMuse - reliably on Windows.

Two Windows Bluetooth problems found 2026-11-25:
  1. Connecting by address alone times out (blank "Error:" after 15 s), while
     "scan, then connect to the found device" works in ~0.5 s.
  2. Sometimes Windows hands over an incomplete list of the headset's features
     (the Muse control channel 273e0001 "not found"). Asking the headset fresh
     (no Windows cache) and simply retrying fixes it.
So this wrapper scans first, connects without the cache, and retries up to 5 times.

Run:  python -m nzeus_mind.muse_record_cli --address 00:55:DA:XX:XX:XX --duration 60 --outfile x.txt
"""
import argparse
import asyncio
import importlib
import sys
import types

import bleak
from bleak import BleakScanner

# OpenMuse has a FUNCTION called "record" that hides its FILE record.py, so load the file directly
om_record = importlib.import_module("OpenMuse.record")

ATTEMPTS = 5


class FreshClient(bleak.BleakClient):
    """BleakClient that always reads the headset's features fresh, with a longer timeout."""
    def __init__(self, address, **kw):
        kw.setdefault("winrt", {"use_cached_services": False})
        kw["timeout"] = max(kw.get("timeout", 15.0), 20.0)
        super().__init__(address, **kw)


# Give OpenMuse a copy of the bleak module where BleakClient is our FreshClient
_patched = types.ModuleType("bleak")
_patched.__dict__.update(bleak.__dict__)
_patched.BleakClient = FreshClient
om_record.bleak = _patched


async def main(address, duration, outfile, preset):
    for attempt in range(1, ATTEMPTS + 1):
        print(f"Scanning for {address} (try {attempt}/{ATTEMPTS}) ...", flush=True)
        device = await BleakScanner.find_device_by_address(address, timeout=15)
        if device is None:
            print("Not found - is the headband on and not connected to the phone?", flush=True)
            await asyncio.sleep(2)
            continue
        try:
            await om_record._record_async(address=device, duration=duration, outfile=outfile, preset=preset)
            return 0
        except Exception as e:
            print(f"Connection failed: {type(e).__name__} {e}", flush=True)
            await asyncio.sleep(4)                    # let the headset start advertising again
    return 2


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--address", required=True)
    ap.add_argument("--duration", type=float, default=60)
    ap.add_argument("--outfile", required=True)
    ap.add_argument("--preset", default="p1041")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.address, a.duration, a.outfile, a.preset)))
