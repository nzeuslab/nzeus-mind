r"""
Muse S Athena: record sensor data over the USB cable (no Bluetooth).

What it does:
  1. Opens the headband's USB serial port.
  2. Sends the same start commands the Bluetooth apps use: h (halt), preset, dc001 (start).
  3. Saves every byte for N seconds to a .raw file (the untouched original).
  4. Sends h (halt) to stop the stream.
  5. Splits the data into lines like {"id":"EEG","sample":["1FFF",...]} and
     writes one CSV per sensor (EEG, IMU, OPTICS, ...) with the hex turned into numbers.

Run:
  .venv\Scripts\python.exe -m tools.muse_usb_stream --port COM3 --seconds 20
  .venv\Scripts\python.exe -m tools.muse_usb_stream --port COM3 --seconds 20 --preset p1041
"""
import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import serial  # pyserial


def send(port, text):
    """Send one plain-text command ending in a newline (the form the USB port accepts)."""
    port.write((text + "\n").encode("ascii"))


def read_for(port, seconds):
    """Read everything that arrives for `seconds` and return it as bytes."""
    data = bytearray()
    end = time.time() + seconds
    while time.time() < end:
        waiting = port.in_waiting
        if waiting:
            data += port.read(waiting)
        else:
            time.sleep(0.005)
    return bytes(data)


def record(port_name, seconds, preset):
    """Start the stream, record raw bytes, stop the stream. Returns (raw_bytes, start_time)."""
    with serial.Serial(port_name, 115200, timeout=0) as port:
        port.dtr = True
        port.rts = True
        port.reset_input_buffer()
        for cmd in ["h", preset]:          # stop anything running, choose the sensor preset
            send(port, cmd)
            read_for(port, 0.3)
        port.reset_input_buffer()
        t0 = time.time()
        send(port, "dc001")                # start streaming
        raw = read_for(port, seconds)
        send(port, "h")                    # stop streaming
        raw += read_for(port, 0.5)         # catch the last lines after the stop
    return raw, t0


def parse(raw):
    """Turn the raw bytes into {sensor_id: [list of samples]} plus anything we couldn't read."""
    by_id = defaultdict(list)
    other = []
    for line in raw.split(b"\n"):
        line = line.strip()
        start = line.find(b"{")            # replies start with 2 framing bytes, skip them
        if start < 0:
            continue
        try:
            msg = json.loads(line[start:])
        except ValueError:
            other.append(line[:80])        # cut-off or unknown line
            continue
        if "id" in msg and "sample" in msg:
            by_id[msg["id"]].append([int(v, 16) for v in msg["sample"]])
        else:
            other.append(line[:80])        # e.g. {"rc":0} replies
    return by_id, other


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True, help="The headset's COM port in Device Manager")
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--preset", default="p1041")
    ap.add_argument("--tag", default="test", help="short label for the file name")
    args = ap.parse_args()

    out_dir = Path(__file__).resolve().parents[1] / "recordings"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    base = out_dir / f"{stamp}_{args.preset}_{args.tag}"

    raw, t0 = record(args.port, args.seconds, args.preset)
    base.with_suffix(".raw").write_bytes(raw)

    by_id, other = parse(raw)
    print(f"Recorded {len(raw)} bytes in {args.seconds} s with preset {args.preset}")
    for sensor, rows in sorted(by_id.items()):
        widths = Counter(len(r) for r in rows)
        rate = len(rows) / args.seconds
        print(f"  {sensor:8s} {len(rows):6d} samples  ~{rate:7.1f} per second  values per sample: {dict(widths)}")
        with open(f"{base}_{sensor}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["n"] + [f"v{i}" for i in range(max(widths))])
            for i, r in enumerate(rows):
                w.writerow([i] + r)
    print(f"  other lines: {len(other)}  e.g. {other[:3]}")
    print(f"Saved: {base}.raw and one CSV per sensor")


if __name__ == "__main__":
    main()
