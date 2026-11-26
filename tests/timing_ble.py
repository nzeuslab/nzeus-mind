r"""
Stage 1 timing test, part 1: how much does Bluetooth delay wobble?

Every Muse Athena data packet carries the HEADSET's own clock (bytes 2-5, counting
ticks). OpenMuse also writes down when the PC RECEIVED each packet. If the delay were
constant, "received time" vs "headset time" would be a perfect straight line.
How far each packet sits above that line = extra delay = the wobble.

For "what did I see" brain signals (waves lasting ~0.1 s), the timing must be good to
about 10 ms. More wobble than that smears the signal.

Run:  .venv\Scripts\python.exe tests\timing_ble.py <OpenMuse record file>
"""
import sys
from datetime import datetime

import numpy as np

EEG_UUID = "273e0013"


def load(path):
    recv, ticks = [], []
    for line in open(path).read().splitlines():
        iso, uuid, hx = line.split("\t")
        if EEG_UUID not in uuid:
            continue
        b = bytes.fromhex(hx)
        recv.append(datetime.fromisoformat(iso).timestamp())
        ticks.append(int.from_bytes(b[2:6], "little"))
    recv, ticks = np.array(recv), np.array(ticks, dtype=np.int64)
    ticks = np.unwrap(ticks, period=2 ** 32)          # the counter wraps around at 2^32
    return recv - recv[0], ticks - ticks[0]


def main():
    recv, ticks = load(sys.argv[1])
    # How fast does the headset clock tick? (fit over the whole recording)
    rate = np.polyfit(recv, ticks, 1)[0]
    dev_s = ticks / rate                                # headset time in seconds
    # Delay of each packet, relative to the fastest one (best case = 0)
    delay_ms = (recv - dev_s) * 1000
    delay_ms -= delay_ms.min()
    # The fastest packets show the true path; use the lower edge as "no extra delay"
    print(f"packets: {len(recv)} over {recv[-1]:.1f} s")
    print(f"headset clock: {rate:,.0f} ticks per second")
    for p in (50, 90, 99):
        print(f"  extra delay, {p}th percentile: {np.percentile(delay_ms, p):6.1f} ms")
    print(f"  extra delay, worst:           {delay_ms.max():6.1f} ms")
    print(f"  spread (std):                 {delay_ms.std():6.1f} ms")
    gaps = np.diff(recv)
    print(f"arrival gaps: median {np.median(gaps)*1000:.1f} ms, longest {gaps.max()*1000:.0f} ms")


if __name__ == "__main__":
    main()
