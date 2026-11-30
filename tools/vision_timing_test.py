r"""
Vision experiment, stage 1: TIMING TEST (screen flashes seen by the headset itself).

The headband has light sensors (fNIRS / heart). Hold its sensor side flat against the
screen: the screen flashes white 40 times, the app writes down the exact PC time of each
flash, and the headset records when its light sensors saw it. If the delay between the
two is STEADY, our sample times are precise enough to catch "what did I see" brain waves.

Run:  .venv\Scripts\python.exe -m tools.vision_timing_test
      .venv\Scripts\python.exe -m tools.vision_timing_test --analyse <folder>   (re-check an old run)
Needs: headband ON (not worn), USB unplugged, phone app closed. Not for people with
photosensitive epilepsy (the screen flashes).
"""
import argparse
import json
import random
import subprocess
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FLASHES = 40
FLASH_ON = 0.25                     # seconds white
DARK_MIN, DARK_MAX = 0.6, 1.0       # seconds black between flashes (random, so nothing locks in)


def show_flashes(folder):
    """Fullscreen black window; flash white FLASHES times. Returns [(on_time, off_time)]."""
    import pygame
    pygame.init()
    screen = pygame.display.set_mode(pygame.display.get_desktop_sizes()[0], pygame.FULLSCREEN | pygame.SCALED, vsync=1)
    font = pygame.font.SysFont("segoeui", 34)

    def message(lines):
        screen.fill((0, 0, 0))
        for i, text in enumerate(lines):
            img = font.render(text, True, (200, 200, 200))
            screen.blit(img, img.get_rect(center=(screen.get_width() // 2, 200 + i * 60)))
        pygame.display.flip()

    message(["Hold the INSIDE of the headband (sensor side) flat",
             "against the CENTRE of this screen and keep it still.",
             "", "Press SPACE to start (about 45 s).   ESC = cancel"])
    while True:
        e = pygame.event.wait()
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            pygame.quit()
            return None
        if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
            break

    flips = []                                   # every frame flip time (to check the screen)
    events = []
    screen.fill((0, 0, 0)); pygame.display.flip(); time.sleep(1.5)
    for i in range(FLASHES):
        screen.fill((255, 255, 255)); pygame.display.flip(); on = time.time()
        time.sleep(FLASH_ON)
        screen.fill((0, 0, 0)); pygame.display.flip(); off = time.time()
        events.append((on, off))
        pygame.event.pump()
        if any(e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE for e in pygame.event.get()):
            break
        time.sleep(random.uniform(DARK_MIN, DARK_MAX))
    # Measure how steady screen flips are: 120 quick flips
    for _ in range(120):
        pygame.display.flip(); flips.append(time.perf_counter())
    message(["Done - you can put the headband down."])
    time.sleep(1.5)
    pygame.quit()
    frame_ms = np.diff(flips) * 1000
    return events, {"frame_ms_median": float(np.median(frame_ms)), "frame_ms_std": float(frame_ms.std())}


def edge_time(t, x, near, rising, look=(-0.15, 0.45)):
    """Time the light level crossed halfway between dark and bright, near `near` (interpolated)."""
    m = (t >= near + look[0]) & (t <= near + look[1])
    tt, xx = t[m], x[m]
    if len(xx) < 6:
        return None
    lo, hi = np.percentile(xx, 10), np.percentile(xx, 90)
    if hi - lo < 1e-6:
        return None
    mid = (lo + hi) / 2
    above = xx > mid if rising else xx < mid
    idx = np.argmax(above)
    if idx == 0 or not above[idx]:
        return None
    # straight-line interpolation between the two samples around the crossing
    x0, x1, t0, t1 = xx[idx - 1], xx[idx], tt[idx - 1], tt[idx]
    return t0 + (mid - x0) / (x1 - x0) * (t1 - t0)


def analyse(folder):
    import sys
    sys.path.insert(0, str(ROOT))
    from nzeus_mind.muse_clock import MuseRecording
    events = json.loads((folder / "events.json").read_text())
    rec = MuseRecording(folder / "muse_raw.txt")
    t, x = rec.samples("OPTICS")

    # Which light channel sees the screen best? Biggest bright-vs-dark difference.
    on_mask = np.zeros(len(t), bool)
    for on, off in events["flashes"]:
        on_mask |= (t > on + 0.08) & (t < off)
    contrast = [abs(np.nanmean(x[on_mask, c]) - np.nanmean(x[~on_mask, c])) / (np.nanstd(x[~on_mask, c]) + 1e-9)
                for c in range(x.shape[1])]
    ch = int(np.nanargmax(contrast))
    sig = x[:, ch]

    lat_on, lat_off = [], []
    for on, off in events["flashes"]:
        a = edge_time(t, sig, on, rising=np.nanmean(sig[on_mask]) > np.nanmean(sig[~on_mask]))
        b = edge_time(t, sig, off, rising=not (np.nanmean(sig[on_mask]) > np.nanmean(sig[~on_mask])))
        if a is not None:
            lat_on.append((a - on) * 1000)
        if b is not None:
            lat_off.append((b - off) * 1000)
    lat = np.array(lat_on + lat_off)
    lat_on, lat_off = np.array(lat_on), np.array(lat_off)

    result = {
        "light_channel": ch, "contrast": float(contrast[ch]),
        "flashes": len(events["flashes"]), "edges_found": int(len(lat)),
        "delay_on_ms_mean": float(lat_on.mean()) if len(lat_on) else None,
        "delay_on_ms_std": float(lat_on.std()) if len(lat_on) else None,
        "delay_off_ms_mean": float(lat_off.mean()) if len(lat_off) else None,
        "delay_off_ms_std": float(lat_off.std()) if len(lat_off) else None,
        "screen": events.get("screen"), "optics": rec.report.get("OPTICS"),
    }
    (folder / "result.json").write_text(json.dumps(result, indent=1))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    t0 = events["flashes"][0][0] - 1
    axes[0].plot(t - t0, sig, lw=0.8)
    for on, off in events["flashes"]:
        axes[0].axvspan(on - t0, off - t0, color="gold", alpha=0.25)
    axes[0].set_title(f"light channel {ch} (yellow = screen white)")
    axes[0].set_xlabel("seconds")
    axes[1].hist([lat_on, lat_off], bins=20, label=["dark->white", "white->dark"])
    axes[1].set_title("delay: screen flip -> headset saw it (ms)")
    axes[1].legend()
    fig.savefig(folder / "timing.png", dpi=110, bbox_inches="tight")

    print(f"light channel {ch} (contrast {contrast[ch]:.1f}), edges found {len(lat)} of {2 * len(events['flashes'])}")
    if len(lat_on):
        print(f"dark->white: delay {lat_on.mean():6.1f} ms, spread (std) {lat_on.std():5.1f} ms")
    if len(lat_off):
        print(f"white->dark: delay {lat_off.mean():6.1f} ms, spread (std) {lat_off.std():5.1f} ms")
    print(f"screen frames: {events['screen']}")
    print(f"optics stream: {rec.report.get('OPTICS')}")
    spread = np.nanmax([lat_on.std() if len(lat_on) else np.nan, lat_off.std() if len(lat_off) else np.nan])
    print("VERDICT:", "GOOD - timing is steady enough (<10 ms spread)" if spread < 10 else
          "CHECK - spread is above 10 ms" if spread < 20 else "TOO WOBBLY for the vision experiment")
    print("chart:", folder / "timing.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyse", help="folder of an earlier run")
    args = ap.parse_args()
    if args.analyse:
        analyse(Path(args.analyse))
        return

    from nzeus_mind.muse_raw import RawRecorder
    folder = ROOT / "recordings" / "vision" / f"{datetime.now():%Y-%m-%d_%H%M%S}_timing"
    folder.mkdir(parents=True)
    print("Starting the headband recording (Bluetooth)...")
    rec = RawRecorder(folder, max_seconds=300)
    if not rec.start():
        print("The headband didn't start streaming. Is it on, USB unplugged, phone app closed?")
        return
    print("Streaming. Opening the flash screen...")
    out = show_flashes(folder)
    rec.stop()
    if out is None:
        print("Cancelled.")
        return
    flashes, screen = out
    (folder / "events.json").write_text(json.dumps({"flashes": flashes, "screen": screen}, indent=1))
    analyse(folder)


if __name__ == "__main__":
    main()
