r"""
Vision experiment, stage 2: record your brain while you look at FACES and HOUSES.

Your brain answers a face with a quick automatic dip about 0.17 s later (the "N170"),
strongest over the sides/back of the head - near the Muse's TP9/TP10 sensors.
This recorder shows pictures in random order and writes down the exact moment each
appeared, while the headband records raw Bluetooth packets (precise headset clock).

Fairness rules (so a model can't "cheat" later):
  - every picture is made grey and given the SAME average brightness and contrast
  - random order, random gaps (0.6-1.0 s)
  - eyes on the centre cross; blink only in the gaps

Session: 4 blocks x 60 pictures (~1 min each) with rests = ~6 minutes.
Do 3 sessions on different days before training (stage 3).

Run:  .venv\Scripts\python.exe -m tools.vision_record
      .venv\Scripts\python.exe -m tools.vision_record --images stimuli\face_house --blocks 4
Test without headset:  --no-headset --auto
"""
import argparse
import json
import random
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ON = 0.3                          # seconds a picture stays on screen
GAP_MIN, GAP_MAX = 0.6, 1.0       # seconds of grey between pictures
SIZE = 360                        # picture size on screen (pixels)
GREY = 128                        # background grey = the pictures' average brightness
CONTRAST = 45                     # every picture gets this brightness spread (std)


def load_pictures(folder):
    """{category: [(name, grey picture as array)]} from sub-folders like faces/ and houses/."""
    pics = {}
    for sub in sorted(p for p in Path(folder).iterdir() if p.is_dir()):
        items = []
        for f in sorted(sub.iterdir()):
            if f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".bmp"):
                continue
            img = Image.open(f).convert("L").resize((SIZE, SIZE), Image.LANCZOS)
            a = np.asarray(img, dtype=float)
            a = (a - a.mean()) / (a.std() + 1e-6) * CONTRAST + GREY     # same brightness + contrast
            items.append((f.name, np.clip(a, 0, 255).astype(np.uint8)))
        if items:
            pics[sub.name] = items
    return pics


def make_order(pics, n_trials):
    """Balanced random order: equal numbers of each category, pictures reused evenly."""
    cats = sorted(pics)
    per_cat = n_trials // len(cats)
    order = []
    for c in cats:
        pool = []
        while len(pool) < per_cat:
            batch = list(range(len(pics[c])))
            random.shuffle(batch)
            pool += batch
        order += [(c, i) for i in pool[:per_cat]]
    random.shuffle(order)
    return order


def run(pics, blocks, per_block, auto, shot_folder=None):
    import pygame
    pygame.init()
    flags = pygame.FULLSCREEN | pygame.SCALED
    screen = pygame.display.set_mode(pygame.display.get_desktop_sizes()[0], flags, vsync=1)
    W, H = screen.get_size()
    font = pygame.font.SysFont("segoeui", 30)
    surfaces = {c: [pygame.surfarray.make_surface(np.stack([a.T] * 3, axis=-1)) for _, a in items]
                for c, items in pics.items()}

    def cross():
        pygame.draw.line(screen, (230, 230, 230), (W // 2 - 12, H // 2), (W // 2 + 12, H // 2), 3)
        pygame.draw.line(screen, (230, 230, 230), (W // 2, H // 2 - 12), (W // 2, H // 2 + 12), 3)

    def message(lines):
        screen.fill((GREY,) * 3)
        for i, text in enumerate(lines):
            img = font.render(text, True, (20, 20, 20))
            screen.blit(img, img.get_rect(center=(W // 2, H // 3 + i * 50)))
        pygame.display.flip()

    def wait_key():
        if auto:
            time.sleep(0.5)
            return True
        while True:
            e = pygame.event.wait()
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                return False
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                return True

    trials = []
    message(["Look at the CROSS in the middle the whole time.",
             "Pictures of faces and houses will flash. Just look at them.",
             "Blink in the grey gaps, not while a picture is showing.",
             "Sit still, relax your jaw.", "", "SPACE = start    ESC = stop"])
    if not wait_key():
        pygame.quit()
        return trials
    for b in range(blocks):
        order = make_order(pics, per_block)
        screen.fill((GREY,) * 3); cross(); pygame.display.flip(); time.sleep(1.5)
        for n, (cat, i) in enumerate(order):
            surf = surfaces[cat][i]
            screen.fill((GREY,) * 3)
            screen.blit(surf, surf.get_rect(center=(W // 2, H // 2)))
            cross()
            pygame.display.flip()
            on = time.time()
            if shot_folder and len(trials) < 2:
                pygame.image.save(screen, str(Path(shot_folder) / f"trial_{len(trials)}.png"))
            time.sleep(ON)
            screen.fill((GREY,) * 3); cross(); pygame.display.flip()
            off = time.time()
            trials.append({"block": b, "category": cat, "image": pics[cat][i][0], "on": on, "off": off})
            if any(e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE for e in pygame.event.get()):
                pygame.quit()
                return trials
            time.sleep(random.uniform(GAP_MIN, GAP_MAX) if not auto else 0.05)
        if b < blocks - 1:
            message([f"Block {b + 1} of {blocks} done. Rest your eyes, blink, move.",
                     "", "SPACE = next block"])
            if not wait_key():
                break
    message(["All done - thank you!"])
    time.sleep(1.0)
    pygame.quit()
    return trials


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", default=str(ROOT / "stimuli" / "face_house"))
    ap.add_argument("--blocks", type=int, default=4)
    ap.add_argument("--per-block", type=int, default=60)
    ap.add_argument("--no-headset", action="store_true", help="test the screens without recording")
    ap.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--shots", help=argparse.SUPPRESS)
    args = ap.parse_args()

    pics = load_pictures(args.images)
    if len(pics) < 2:
        print(f"Need at least 2 picture folders (e.g. faces/ and houses/) in {args.images}")
        return
    print("Pictures:", {c: len(v) for c, v in pics.items()})

    folder = ROOT / "recordings" / "vision" / f"{datetime.now():%Y-%m-%d_%H%M%S}_faces-houses"
    folder.mkdir(parents=True)
    rec = None
    if not args.no_headset:
        from nzeus_mind.muse_raw import RawRecorder
        rec = RawRecorder(folder)
        print("Connecting the headband (Bluetooth)...")
        if not rec.start():
            print("The headband didn't start streaming. Is it on, USB unplugged, phone app closed?")
            return
        print("Recording. Opening the picture screen...")

    t0 = time.time()
    trials = run(pics, args.blocks, args.per_block, args.auto, args.shots)
    if rec:
        rec.stop()
    info = {"started": datetime.fromtimestamp(t0).isoformat(timespec="seconds"),
            "headset": None if args.no_headset else "muse-athena (raw BLE via OpenMuse)",
            "images": args.images, "categories": {c: len(v) for c, v in pics.items()},
            "settings": {"on_s": ON, "gap_s": [GAP_MIN, GAP_MAX], "size_px": SIZE,
                         "grey": GREY, "contrast_std": CONTRAST, "blocks": args.blocks,
                         "per_block": args.per_block},
            "trials": trials}
    (folder / "trials.json").write_text(json.dumps(info, indent=1))
    counts = {c: sum(t["category"] == c for t in trials) for c in pics}
    print(f"Done: {len(trials)} pictures shown {counts}. Saved to {folder}")


if __name__ == "__main__":
    main()
