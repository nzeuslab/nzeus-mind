"""
Precise sample times for the Muse S Athena, using the HEADSET's own sample counter.

Why: the PC receives Bluetooth packets with a wobbly delay (measured 2026-11-25:
median +29 ms, up to +149 ms). BrainFlow stamps samples with that arrival time, which
smears brain responses that last ~0.1 s.

What the packets really contain (checked 2026-11-25):
  - the packet clock (pkt_time_raw, 256,000 ticks/s) says when a packet was SENT,
    not when its samples were measured, so it can't time samples on its own;
  - every sub-packet has a SEQUENCE NUMBER per sensor (0, 1, 2 ... wrapping at 256).
    The headset measures at a perfectly steady rate, so
        sample time = (sequence number x samples per sub-packet + k) / sample rate
    Gaps in the sequence show exactly where samples were lost.

Then headset time is turned into PC time with one straight line, lined up with the
FASTEST packets (a packet can never arrive before its newest sample was measured).

    rec = MuseRecording("x.txt")
    t, eeg = rec.samples("EEG")       # t = PC time (seconds since 1970) for every sample
"""
from collections import defaultdict

import numpy as np
from OpenMuse.decode import SENSORS, parse_message

SEQ_WRAP = 256                      # sequence numbers are one byte


class MuseRecording:
    def __init__(self, path):
        self.subpackets = defaultdict(list)          # sensor type -> sub-packets in arrival order
        for line in open(path).read().splitlines():
            if not line.strip():
                continue
            try:
                parsed = parse_message(line)
            except Exception:
                continue                             # half-written last line (recording stopped early)
            for kind, subs in parsed.items():
                for s in subs:
                    if s.get("data") is not None:
                        self.subpackets[kind].append(s)
        self.report = {}

    def samples(self, kind):
        """All samples of one sensor ('EEG', 'OPTICS', 'ACCGYRO') with precise PC times.
        Returns (pc_times, data) with data shaped (samples x channels)."""
        seq_abs, last = [], None
        for s in self.subpackets[kind]:
            idx = s["subpkt_index"]
            if idx is None:                          # first sub-packet in a packet carries no number:
                n = last + 1 if last is not None else 0   # it comes right after the previous one
            else:
                base = last + 1 if last is not None else idx
                # nearest value to the expected one that matches idx (handles the 0-255 wrap)
                n = base + ((idx - base) % SEQ_WRAP)
                if n - base > SEQ_WRAP // 2:
                    n -= SEQ_WRAP
            seq_abs.append(n)
            last = n

        rate = SENSORS[self.subpackets[kind][0]["tag_byte"]]["rate"]
        times, rows, newest, arrivals = [], [], [], []
        for s, n in zip(self.subpackets[kind], seq_abs):
            per = s["data"].shape[0]                 # samples in this sub-packet
            for k in range(per):
                times.append((n * per + k) / rate)
                rows.append(s["data"][k])
            newest.append((n * per + per - 1) / rate)
            arrivals.append(s["message_time"].timestamp())

        # Headset time -> PC time: fit a line, then shift it onto the fastest packets
        newest, arrivals = np.array(newest), np.array(arrivals)
        slope, offset = np.polyfit(newest, arrivals, 1)
        late = arrivals - (slope * newest + offset)
        offset += np.percentile(late, 1)
        delay_ms = (arrivals - (slope * newest + offset)) * 1000

        times = np.array(times)
        order = np.argsort(times, kind="stable")
        times, data = times[order], np.array(rows)[order]
        steps = np.round(np.diff(times) * rate).astype(int)
        self.report[kind] = {
            "samples": len(times),
            "lost_samples": int(steps[steps > 1].sum() - (steps > 1).sum()),
            "duplicates": int((steps == 0).sum()),
            "clock_ratio": float(slope),             # ~1.0: headset vs PC clock speed
            "arrival_delay_ms_median": float(np.median(delay_ms)),
            "arrival_delay_ms_p99": float(np.percentile(delay_ms, 99)),
        }
        return slope * times + offset, data
