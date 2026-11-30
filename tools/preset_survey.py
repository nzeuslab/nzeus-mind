r"""
Try several sensor presets over USB and report what each one streams.
A preset tells the headband which sensors to switch on (it is re-sent every
session by the official tools, so it is not a permanent setting).

Run:  .venv\Scripts\python.exe -m tools.preset_survey --port COM3
"""
import argparse
import json
import time
from collections import Counter
from pathlib import Path

import serial

SECONDS = 3
# Preset names seen in Muse tools (the 10xx ones are Athena-era). Unknown ones are just refused.
PRESETS = ["p20", "p21", "p22", "p50", "p51", "p1034", "p1035", "p1041", "p1042",
           "p1043", "p1044", "p1045", "p1046", "p4129"]


def send(port, text):
    port.write((text + "\n").encode("ascii"))


def read_for(port, seconds):
    data = bytearray()
    end = time.time() + seconds
    while time.time() < end:
        n = port.in_waiting
        if n:
            data += port.read(n)
        else:
            time.sleep(0.005)
    return bytes(data)


def summarise(raw):
    """Count lines per sensor id and the number of values in each."""
    counts, widths = Counter(), {}
    for line in raw.split(b"\n"):
        i = line.find(b"{")
        if i < 0:
            continue
        try:
            msg = json.loads(line[i:])
        except ValueError:
            continue
        if "id" in msg:
            counts[msg["id"]] += 1
            widths[msg["id"]] = len(msg["sample"])
    return {k: f"{counts[k] / SECONDS:.0f}/s x{widths[k]}" for k in sorted(counts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="The headset's COM port in Device Manager")
    args = parser.parse_args()
    out = Path(__file__).resolve().parents[1] / "recordings" / "preset_survey"
    out.mkdir(parents=True, exist_ok=True)
    with serial.Serial(args.port, 115200, timeout=0) as port:
        port.dtr = port.rts = True
        for preset in PRESETS:
            send(port, "h"); read_for(port, 0.4)
            port.reset_input_buffer()
            send(port, preset)
            reply = read_for(port, 0.4)                 # {"rc":0} = accepted
            accepted = b'"rc":0' in reply
            if not accepted:
                print(f"{preset:6s} refused  reply={reply[2:60]!r}")
                continue
            send(port, "dc001")
            raw = read_for(port, SECONDS)
            send(port, "h"); read_for(port, 0.5)
            (out / f"{preset}.raw").write_bytes(raw)
            print(f"{preset:6s} accepted  {summarise(raw)}")
        # health check
        port.reset_input_buffer(); send(port, "v1")
        print("health:", b'"rc":0' in read_for(port, 1.5))


if __name__ == "__main__":
    main()
