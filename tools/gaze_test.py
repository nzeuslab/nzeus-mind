r"""
NZEUS Mind - GAZE TEST: can your webcam tell which key you're looking at?

What happens (about a minute, no headset needed):
    1. SETUP        the screen says whether it can see your face and whether there's enough light
    2. DOTS         look at each dot while it shrinks (13 dots)
    3. HEAD         eyes on the centre dot; move your head so a small circle touches 8 marks on a big ring
                    (teaches it your head movement, so the point doesn't slide when you shift)
    4. CHECK        look at 12 more dots: this measures how far off the tracker is, and then fine-tunes it
                    (the final stretch and shift on the screen come from the newest 12 dots)
    5. TYPE         a glowing dot follows your eyes over the full keyboard; the key under it lights up.
                    BLINK TWICE to pick it. Every pick also teaches it a little: the dot should have been
                    on the middle of the key you chose, so it shifts a third of the way there.
                    (the dot is free, not snapped to the key: both were tried, and free felt better)

The calibration is remembered (recordings\gaze\my_calibration.npz) and every new round is added to it, so it
keeps getting better and next time you can go straight to the keyboard (K). The camera must not move:
if it did, press X on the first screen to forget and start fresh.
No pictures are saved: only numbers (recordings\gaze\<time>.json and .npz), so the maths can be improved
later without you sitting through it again.

First time:   .venv\Scripts\python.exe -m pip install -r requirements-gaze.txt
              .venv\Scripts\python.exe tools\gaze_test.py --get-model
Run:   .venv\Scripts\python.exe tools\gaze_test.py          (--lang en for English letters)
       add  --film reel\footage\eyes   to record the window for a reel (clean screen, running clock, N = new take)
Keys:  SPACE = start / skip to the next part    ESC = quit
       first screen, when a calibration is remembered:  K = straight to the keyboard   X = forget it
       in the play part:  T = practice (hit 12 amber keys: gives a score)
                          R = re-centre (if the dot slid off)   V = 12 dots: check + fine-tune
                          C = the full calibration again (it is added, nothing is forgotten)
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nzeus_mind.gaze import MODEL, MODEL_URL, GazeTracker, fetch_model  # noqa: E402
from nzeus_mind.keyboard import LAYOUTS  # noqa: E402
from nzeus_mind.paths import RECORDINGS  # noqa: E402

BG, TILE, TEXT, DIM = (0, 0, 0), (22, 27, 34), (255, 255, 255), (154, 164, 174)
CYAN, LIT, AMBER, GREEN = (0, 215, 234), (0, 46, 52), (240, 160, 32), (63, 185, 80)   # cyan = the lab's #00d7ea
SETTLE_S = 0.9            # your eyes travel to a new dot: nothing is collected for this long
COLLECT_S = 1.2           # ...then this long is collected
# dots: the corners, the edges, the middle and 4 in between (each 0..1 of the area)
CAL_POINTS = [(0.5, 0.5), (0.05, 0.05), (0.95, 0.05), (0.95, 0.95), (0.05, 0.95), (0.5, 0.05), (0.95, 0.5),
              (0.5, 0.95), (0.05, 0.5), (0.27, 0.27), (0.73, 0.27), (0.73, 0.73), (0.27, 0.73)]
# check dots: places the calibration never showed
CHECK_POINTS = [(0.15, 0.2), (0.38, 0.2), (0.62, 0.2), (0.85, 0.2), (0.15, 0.5), (0.38, 0.5), (0.62, 0.5),
                (0.85, 0.5), (0.15, 0.8), (0.38, 0.8), (0.62, 0.8), (0.85, 0.8)]
# a second set, so that a later check never uses dots it has already learned from
CHECK_POINTS_B = [(0.27, 0.35), (0.5, 0.35), (0.73, 0.35), (0.27, 0.65), (0.5, 0.65), (0.73, 0.65),
                  (0.1, 0.35), (0.9, 0.35), (0.1, 0.65), (0.9, 0.65), (0.5, 0.12), (0.5, 0.88)]
PHASES = ["setup", "calibrate", "head_intro", "headmove", "check", "play", "recentre", "practice"]
PRACTICE_S = 1.8          # practice: this long per key (the last 0.6 s is what counts)
# head step: turning this far reaches a mark (radians: about 9 degrees sideways, 7 up-down). That is roughly
# how far a head really wanders while typing on a wide screen.
TURN = (0.16, 0.12)
D = 0.71
MARKS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1),
         "up-left": (-D, -D), "up-right": (D, -D), "down-left": (-D, D), "down-right": (D, D)}
HEAD_MIN_S, HEAD_MAX_S = 8.0, 60.0     # the head step lasts at least / at most this long
# The typing keyboard: every letter has its own key, 4 rows of 9, plus one column for space / delete / clear.
# Few rows and many columns, because the screen is wide and up-down is the tracker's weaker direction.
# You pick the key under the dot by blinking twice. (At about 3 cm accuracy the dot is on the right key
# straight away only about half the time on keys this size; you nudge your eyes until it lights, then blink.)
ROWS, COLS = 4, 9
KB_BOTTOM = 0.82          # the keyboard stops here (0..1 down the area). Below it the camera, sitting above the
                          # screen, sees the eyes as nearly shut: practice keys down there were missed by 300-900 px
FREEZE_S = 0.45           # after a blink the dot stays put this long (lids distort the gaze while they move)
WORDS = {"en": {"space": "space", "delete": "delete"},
         "ar": {"space": "\u0645\u0633\u0627\u0641\u0629", "delete": "\u062d\u0630\u0641"}}
LEARN = 0.35              # each pick moves the calibration this far towards "the dot was on that key's middle"


class FakeGaze:
    """A stand-in for checking the screens with nobody at the camera: it 'looks' at whatever dot is shown
    (a little off, like a real eye), then wanders over the keyboard."""
    status, fps, light, latest, latest_low, mode = "tracking", 20.0, 120.0, None, None, (1280, 720, 20.0)

    def __init__(self):
        self.look_at, self.n = (0.5, 0.5), 0

    def start(self): pass
    def stop(self): pass
    def clear(self): self.n = 0
    def recentre(self, target, seen): return (0.0, 0.0)
    def save(self, path): pass
    def load(self, path): return 0

    def head(self):
        t = time.time()
        return 0.16 * np.cos(t * 2.5), 0.12 * np.sin(t * 2.5)

    def add_sample(self, target, recent=False):
        self.n += 1
        return True

    def new_round(self): pass
    def nudge(self, dx, dy): pass

    closing, blinks = False, []
    def last_blink(self): return 0.0

    def double_blink(self):                                          # the stand-in "blinks twice" now and then
        t = time.time()
        if t - getattr(self, "_b", 0) > 0.9:
            self._b = t
            return t - 0.2
        return None

    def fit(self):
        return 0.02 if self.n >= 30 else None

    def raw_point(self):
        return self.look_at[0] + 0.02, self.look_at[1] - 0.015

    def point(self):
        t = time.time()
        return 0.5 + 0.38 * np.sin(t * 0.9), 0.55 + 0.3 * np.sin(t * 1.3)


def main():
    import pygame
    ap = argparse.ArgumentParser(description="Webcam gaze test")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--width-cm", type=float, default=0,
                    help="how wide this window is on your screen, in cm (to report the error in cm)")
    ap.add_argument("--lang", choices=["ar", "en"], default="ar", help="which keyboard to show in the play part")
    ap.add_argument("--max-seconds", type=float, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--fake", action="store_true", help=argparse.SUPPRESS)      # no camera: check the screens
    ap.add_argument("--shots", default="", help=argparse.SUPPRESS)              # folder for a picture of each part
    ap.add_argument("--film", default="", metavar="FOLDER",
                    help="for filming a reel: records this window into FOLDER (needs ffmpeg), hides the help "
                         "text and shows a running clock. On the keyboard, N starts a new take")
    ap.add_argument("--get-model", action="store_true",
                    help="download Google's face-tracking model (about 4 MB, needed once) and exit")
    args = ap.parse_args()
    if args.get_model:
        print("Downloading the face-tracking model from", MODEL_URL)
        print("Saved:", fetch_model())
        return
    if not args.fake and not MODEL.exists():
        print("The face-tracking model is missing. Get it once (about 4 MB, from Google) with:")
        print("    .venv\\Scripts\\python.exe tools\\gaze_test.py --get-model")
        return

    pygame.init()
    dw, dh = pygame.display.get_desktop_sizes()[0]
    W, H = min(dw - 40, int((dh - 80) * 1.9)), dh - 80           # a wide area in the middle of the screen
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{(dw - W) // 2},40"
    screen = pygame.display.set_mode((W, H), pygame.NOFRAME)
    pygame.display.set_caption("NZEUS Mind - gaze test")
    rec = None
    if args.film and not args.fake:                                  # record this window, from now until it closes
        import subprocess
        pygame.display.flip()
        pygame.event.pump()
        Path(args.film).mkdir(parents=True, exist_ok=True)
        video = Path(args.film) / f"screen-{time.strftime('%Y-%m-%d_%H%M%S')}.mkv"
        try:
            # (crop: with Windows display scaling the grab comes out bigger than the window, with the window
            # in its top-left corner. Cropping to the window's own size is right with or without scaling.)
            pygame.mouse.set_visible(False)
            rec = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "gdigrab", "-framerate", "30",
                                    "-draw_mouse", "0", "-i", "title=NZEUS Mind - gaze test",
                                    "-vf", f"crop={W - W % 2}:{H - H % 2}:0:0", "-c:v", "h264_nvenc", "-preset", "p5",
                                    "-cq", "19", "-pix_fmt", "yuv420p", str(video)],
                                   stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            print("Could not start the screen recording (is ffmpeg installed?):", e)
    s = H / 1100
    fonts = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
    seg = fonts / "segoeui.ttf"
    segl = fonts / "segoeuil.ttf"
    f_s = pygame.font.Font(seg if seg.is_file() else None, int(22 * s))
    f_m = pygame.font.Font(seg if seg.is_file() else None, int(30 * s))
    f_l = pygame.font.Font(segl if segl.is_file() else None, int(64 * s))
    # Dubai is optional on Windows. Segoe UI also has the Arabic glyphs we need.
    key_font = next((p for p in (fonts / "DUBAI-MEDIUM.TTF", seg) if p.is_file()), None)
    f_key = pygame.font.Font(key_font, int(56 * s))
    if args.lang == "ar" and key_font:
        f_key.set_script("Arab")
        f_key.set_direction(pygame.DIRECTION_RTL)

    M = int(60 * s)                                               # margin: the dots' area inside the window
    area = pygame.Rect(M, M, W - 2 * M, H - 2 * M)

    def px(p):
        return int(area.x + p[0] * area.width), int(area.y + p[1] * area.height)

    def say(font, msg, color, cx, y):
        img = font.render(msg, True, color)
        screen.blit(img, img.get_rect(midtop=(cx, y)))

    def glow(pos, r, color=CYAN):
        """A dot with a soft halo (drawn on its own see-through layer)."""
        layer = pygame.Surface((r * 8, r * 8), pygame.SRCALPHA)
        for k, alpha in ((4.0, 18), (3.0, 30), (2.0, 55), (1.4, 90)):
            pygame.draw.circle(layer, (*color, alpha), (r * 4, r * 4), int(r * k))
        pygame.draw.circle(layer, (*color, 255), (r * 4, r * 4), r)
        pygame.draw.circle(layer, (255, 255, 255, 255), (r * 4, r * 4), max(2, r // 3))
        screen.blit(layer, (pos[0] - r * 4, pos[1] - r * 4))

    ring_r = int(230 * s)                                          # head step: how far out the marks sit

    def head_guide(c, mark, touched, far=False, r=None):
        """The head step picture: the dot you look at, the marks on a ring around it, and a circle that
        goes where your nose points."""
        r = r or ring_r
        k = r / ring_r                                             # the small preview draws everything smaller
        pygame.draw.circle(screen, AMBER if far else (50, 60, 70), c, r, max(1, int(2 * s)))
        for name, (mx, my) in MARKS.items():
            pos = (int(c[0] + mx * r), int(c[1] + my * r))
            if name in touched:
                pygame.draw.circle(screen, GREEN, pos, int(16 * s * k))
            else:
                pygame.draw.circle(screen, CYAN, pos, int(16 * s * k), max(2, int(3 * s)))
        glow(c, int(11 * s * k))
        if mark is not None:
            n = max(1.0, float(np.hypot(*mark)) / 1.6)             # never drawn further out than 1.6 rings
            pos = (int(c[0] + mark[0] / n * r), int(c[1] + mark[1] / n * r))
            pygame.draw.circle(screen, AMBER if far else TEXT, pos, int(26 * s * k), max(2, int(4 * s * k)))

    gaze = FakeGaze() if args.fake else GazeTracker(camera=args.camera)
    gaze.start()
    quick = 0.15 if args.fake else 1.0                               # the stand-in run hurries through
    settle_s, collect_s = SETTLE_S * quick, COLLECT_S * quick
    practice_s = PRACTICE_S * (0.25 if args.fake else 1.0)
    cal_file = RECORDINGS / "gaze" / "my_calibration.npz"
    remembered = 0 if args.fake else gaze.load(cal_file)            # earlier rounds of dots, if any
    shot_done = set()
    clock = pygame.time.Clock()
    t_start = time.time()
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    phase, idx, t_dot = "setup", 0, 0.0
    points_seen = []                       # check / re-centre: (target, [raw points])
    checks = []                            # one entry per accuracy check
    t_fit = None                           # when the calibration was finished
    log, last_logged = [], 0.0             # every camera frame as numbers: time, part, dot, target, the features
    recentres = 0
    cur, held, raw, looked, flash = None, None, None, [], None     # keyboard: the key under the dot, its history
    typed, picks, deletes = "", 0, 0                                # typing: the text, and how it went
    take_no, take_t0 = 1, None                                      # filming: which take, and when it began
    consolas = r"C:\Windows\Fonts\consola.ttf"
    f_clock = pygame.font.Font(consolas if os.path.exists(consolas) else None, int(34 * s))
    pick_log = []
    rtl = args.lang == "ar"
    order = [k for row in LAYOUTS[args.lang][:5] for k in (reversed(row) if rtl else row)]   # commonest first
    order += ["\u061f" if rtl else "("]                               # 35 letters + 1 = 4 rows of 9
    f_big = pygame.font.Font(key_font, int(84 * s))
    f_word = pygame.font.Font(key_font, int(42 * s))
    if rtl and key_font:
        for f in (f_big, f_word):
            f.set_script("Arab")
            f.set_direction(pygame.DIRECTION_RTL)
    practice, practice_seen, votes_now, practices = [], [], [], []                   # practice: keys to hit
    still_head, base, mark, touched = [], None, None, set()   # head step: resting head, the circle, marks done
    running = True

    def begin(new_phase):
        nonlocal phase, idx, t_dot, points_seen, base, mark, touched
        phase, idx, t_dot = new_phase, 0, time.time()
        if new_phase in ("check", "recentre"):
            points_seen = []
        if new_phase == "check":
            gaze.new_round()
        if new_phase == "calibrate":
            still_head.clear()
        if new_phase == "headmove":
            base = tuple(np.median(np.array(still_head), axis=0)) if still_head else gaze.head()
            mark, touched = None, set()

    def start_practice():
        nonlocal practice, practice_seen, votes_now
        practice = [int(k) for k in np.random.default_rng().permutation(ROWS * COLS + 2)[:12]]   # 12 of the keys
        practice_seen, votes_now = [], []
        begin("practice")

    def save():
        """Write the numbers so far (called after every check and at the end, so nothing is lost)."""
        if args.fake or not (checks or log or practices or picks):
            return None
        out = RECORDINGS / "gaze" / f"{stamp}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"window_px": [W, H], "area_px": [area.width, area.height],
                                   "camera_mode": gaze.mode, "head_marks_touched": sorted(touched),
                                   "fit": "line of sight (gaze_model)", "remembered_samples": remembered,
                                   "camera_fps": round(gaze.fps, 1), "light": round(gaze.light),
                                   "recentres": recentres, "checks": checks, "practices": practices,
                                   "typing": {"picks": picks, "deletes": deletes, "letters_now": len(typed),
                                              "log": pick_log,
                                              "blinks_seen": [[round(a - t_start, 2), round(b - a, 2)]
                                                              for a, b in getattr(gaze, "all_blinks", [])]}},
                                  indent=1), encoding="utf-8")
        if log:
            np.savez_compressed(out.with_suffix(".npz"), rows=np.array(log), phases=np.array(PHASES))
        return out

    def finish_check():
        errs, dots = [], []
        for target, seen in points_seen:
            if len(seen) >= 5:
                med = np.median(np.array(seen), axis=0)
                ex, ey = (med[0] - target[0]) * area.width, (med[1] - target[1]) * area.height
                errs.append((ex, ey))
                dots.append([target[0], target[1], round(float(ex)), round(float(ey))])
        if errs:
            e_ = np.array(errs)
            dist = np.hypot(e_[:, 0], e_[:, 1])
            checks.append(dict(seconds_after_calibration=round(time.time() - (t_fit or time.time())),
                               points=len(errs), median_px=float(np.median(dist)), worst_px=float(dist.max()),
                               median_x_px=float(np.median(np.abs(e_[:, 0]))),
                               median_y_px=float(np.median(np.abs(e_[:, 1]))),
                               shift_px=[float(np.median(e_[:, 0])), float(np.median(e_[:, 1]))],
                               recentres=recentres, dots=dots))
            save()

    while running:
        now = time.time()
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                running = False
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                if phase == "headmove":                          # skipping the head step: fit without it
                    gaze.fit()
                    t_fit = time.time()
                begin({"setup": "calibrate", "calibrate": "head_intro", "head_intro": "headmove",
                       "headmove": "check", "check": "play", "play": "play", "recentre": "play",
                       "practice": "play"}[phase])
            elif e.type == pygame.KEYDOWN and phase == "play" and e.key == pygame.K_c:
                begin("calibrate")                               # a full round again: added to what it knows
            elif (e.type == pygame.KEYDOWN and phase == "setup" and remembered and e.key == pygame.K_k
                  and not gaze.view_changed()):
                t_fit = time.time()
                begin("play")
            elif e.type == pygame.KEYDOWN and phase == "setup" and remembered and e.key == pygame.K_x:
                gaze.clear()
                remembered = 0
            elif e.type == pygame.KEYDOWN and phase == "play" and e.key == pygame.K_r:
                begin("recentre")
            elif e.type == pygame.KEYDOWN and phase == "play" and e.key == pygame.K_n:
                typed, take_no, take_t0 = "", take_no + 1, now       # a new take: empty text, clock back to zero
                pick_log.append([round(now - t_start, 2), "take", take_no])
            elif e.type == pygame.KEYDOWN and phase == "play" and e.key == pygame.K_t:
                start_practice()
            elif e.type == pygame.KEYDOWN and phase == "play" and e.key == pygame.K_v:
                begin("check")
        if args.max_seconds and now - t_start > args.max_seconds:
            running = False

        screen.fill(BG)
        tracking = gaze.status == "tracking"
        target = None                                                # the dot being shown, if any
        sampling = None                                              # head step: is this picture being used

        if phase == "setup":
            say(f_l, "gaze test", TEXT, W // 2, int(H * 0.22))
            if tracking:
                ok_light = gaze.light >= 40
                say(f_m, "I can see your face" + ("" if ok_light else " - but it's dark: turn on a light"),
                    GREEN if ok_light else AMBER, W // 2, int(H * 0.40))
                say(f_s, "Sit the way you will type. Then press SPACE and look at each dot until it's gone.", DIM,
                    W // 2, int(H * 0.48))
                if remembered and gaze.view_changed():
                    say(f_s, "The camera view changed since your last calibration (zoomed or moved), so I can't "
                             "use it.   SPACE = calibrate", AMBER, W // 2, int(H * 0.70))
                elif remembered:
                    say(f_s, "I remember your calibration.   K = straight to the keyboard   ·   SPACE = calibrate again "
                             "(adds to it)   ·   X = forget it (only if the camera moved)", CYAN,
                        W // 2, int(H * 0.70))
                if args.fake and now - t_start > 1.0:
                    begin("calibrate")
            else:
                say(f_m, {"no face": "I can't see a face: sit in front of the camera",
                          "starting": "starting the camera (about 10 seconds)…",
                          "no camera": "The camera is busy or missing: close anything else that is using it",
                          "eyes shut": "open your eyes"}.get(gaze.status, gaze.status), AMBER, W // 2, int(H * 0.40))
            mode = f"{gaze.mode[0]} x {gaze.mode[1]} · " if gaze.mode else ""
            say(f_s, f"camera {mode}{gaze.fps:.0f} pictures a second · light {gaze.light:.0f}/255", DIM,
                W // 2, int(H * 0.56))
            if tracking and 40 <= gaze.light < 90:
                say(f_s, "tip: more light on your face makes it more accurate", AMBER, W // 2, int(H * 0.62))

        elif phase == "head_intro":
            say(f_l, "now your head", TEXT, W // 2, int(H * 0.12))
            say(f_m, "Keep your EYES on the centre dot.", CYAN, W // 2, int(H * 0.26))
            say(f_m, "Move your HEAD so the white circle touches all 8 marks on the ring.", TEXT,
                W // 2, int(H * 0.32))
            say(f_s, "The circle goes where your nose points. Slow moves. Amber = too far.", DIM,
                W // 2, int(H * 0.39))
            head_guide((W // 2, int(H * 0.63)), (0.75, -0.3), {"up", "up-right"}, r=int(120 * s))   # a preview
            say(f_s, "press SPACE", DIM, W // 2, int(H * 0.86))
            if args.fake and now - t_dot > 1.0:
                begin("headmove")

        elif phase == "headmove":
            target = (0.5, 0.5)
            el = now - t_dot
            h = gaze.head()
            if h is not None and base is not None:
                raw = ((h[0] - base[0]) / TURN[0], -(h[1] - base[1]) / TURN[1])
                mark = raw if mark is None else (mark[0] + 0.5 * (raw[0] - mark[0]),
                                                 mark[1] + 0.5 * (raw[1] - mark[1]))
            far = mark is not None and np.hypot(*mark) > 1.45
            sampling = h is not None and mark is not None and not far and el > 0.5
            if sampling:
                gaze.add_sample(target)
                for name, (mx, my) in MARKS.items():
                    if np.hypot(mark[0] - mx, mark[1] - my) < 0.24:
                        touched.add(name)
            head_guide(px(target), mark if h is not None else None, touched, far)
            left = [n for n in MARKS if n not in touched]
            msg = ("too far: come back towards the middle" if far else
                   "I lost your eyes: face the camera" if h is None else
                   f"eyes on the centre dot · touch the marks with the white circle · {len(left)} left" if left
                   else "all done")
            if not args.film or far or h is None:
                say(f_s, msg, AMBER if far or h is None else DIM, W // 2, H - int(40 * s))
            if (not left and el > HEAD_MIN_S * quick) or el > HEAD_MAX_S * quick:
                fit_err = gaze.fit()
                t_fit = time.time()
                begin("check" if fit_err is not None else "setup")
                continue

        elif phase in ("calibrate", "check", "recentre"):
            pts = {"calibrate": CAL_POINTS, "check": CHECK_POINTS_B if len(checks) % 2 else CHECK_POINTS,
                   "recentre": [(0.5, 0.5)]}[phase]
            if idx >= len(pts):
                if phase == "calibrate":
                    begin("head_intro")
                elif phase == "check":
                    finish_check()
                    gaze.fit()                                   # ...and now fine-tune on these newest dots
                    gaze.save(cal_file)
                    begin("play")
                else:
                    if points_seen and gaze.recentre((0.5, 0.5), points_seen[0][1]) is not None:
                        recentres += 1
                    begin("play")
                continue
            target = pts[idx]
            if args.fake:
                gaze.look_at = target
            el = now - t_dot
            total = settle_s + collect_s
            if el >= total:
                idx, t_dot = idx + 1, now
                continue
            if el >= settle_s:
                if phase == "calibrate":
                    gaze.add_sample(target)
                    if gaze.head() is not None:
                        still_head.append(gaze.head())           # where the head rests: the head step's middle
                else:
                    if phase == "check":
                        gaze.add_sample(target, recent=True)     # kept: the fine-tune after the check
                    if len(points_seen) <= idx:
                        points_seen.append((target, []))
                    p = gaze.raw_point()
                    if p is not None:
                        points_seen[idx][1].append(p)
            r = int((26 - 16 * el / total) * s)                    # the dot shrinks: look until it's gone
            glow(px(target), r, CYAN if phase == "calibrate" else AMBER)
            label = {"calibrate": "look at each dot", "check": "accuracy check",
                     "recentre": "re-centre: look at the dot"}[phase]
            if not args.film or not tracking:
                say(f_s, label + (f"  {idx + 1}/{len(pts)}" if len(pts) > 1 else "")
                    + ("" if tracking else "   -   I lost your eyes: face the camera"), DIM if tracking else AMBER,
                    W // 2, H - int(40 * s))

        else:                                                        # play / practice: the typing keyboard
            gap = int(10 * s)
            kb = pygame.Rect(area.x, area.y + int(100 * s), area.width, int(area.height * KB_BOTTOM) - int(100 * s))
            kh = (kb.height - (ROWS - 1) * gap) / ROWS
            kw = (kb.width - COLS * gap) / (COLS + 1)               # (+1: the column of space / delete / clear)

            def cell(row, col, wide=1, tall=1):
                if rtl:                                              # Arabic: the first key is at the right
                    col = COLS + 1 - col - wide
                return pygame.Rect(int(kb.x + col * (kw + gap)), int(kb.y + row * (kh + gap)),
                                   int(kw * wide + gap * (wide - 1)), int(kh * tall + gap * (tall - 1)))

            # every letter has its own key (picking a letter group first was tried and felt worse), commonest first;
            # the last column is space and delete, both tall. (No "clear all" key: on the first real try a
            # mis-aimed double blink picked it and wiped the text.)
            tiles = [(cell(i // COLS, i % COLS), ("letter", ch)) for i, ch in enumerate(order)]
            tiles += [(cell(0, COLS, tall=2), ("space",)), (cell(2, COLS, tall=2), ("delete",))]
            actions = [t[1] for t in tiles]

            def looked_at(t0, where=False):
                """The key you were on just before time t0 (the lids distort the last moments before a blink).
                where=True: also the middle of where the dot was on that key."""
                seen = [(k, q) for t, k, q in looked if t0 - 0.5 <= t <= t0 - 0.08 and k in actions]
                if not seen:
                    return (None, None) if where else None
                keys = [k for k, _ in seen]
                best = max(set(keys), key=keys.count)
                if not where:
                    return best
                return best, np.median(np.array([q for k, q in seen if k == best]), axis=0)

            p = gaze.point()
            frozen = gaze.closing or now - gaze.last_blink() < FREEZE_S    # blinking: the dot would jump about
            if p is not None and not frozen:
                raw = (min(max(area.x + p[0] * area.width, kb.left + 2), kb.right - 3),
                       min(max(area.y + p[1] * area.height, kb.top + 2), kb.bottom - 3))
                near = [max(r.left - raw[0], 0, raw[0] - r.right) + max(r.top - raw[1], 0, raw[1] - r.bottom)
                        for r, _ in tiles]
                cur = actions[int(np.argmin(near))]                  # the key under the dot
                looked.append((now, cur, raw))
                del looked[:-200]
                held = None
            elif frozen:
                if held is None:
                    held = looked_at(now) or cur
                cur = held if held in actions else None

            pick = gaze.double_blink()
            if pick is not None and phase == "play" and now - t_dot > 0.6:
                act, spot = looked_at(pick, where=True)
                if act is not None:
                    if act[0] != "delete":                           # learn from the pick: the dot should have been
                        r = tiles[actions.index(act)][0]             # on the middle of the key you chose
                        gaze.nudge(LEARN * (spot[0] - r.centerx) / area.width,
                                   LEARN * (spot[1] - r.centery) / area.height)
                    if act[0] == "letter":
                        typed += act[1]
                    elif act[0] == "space":
                        typed += " "
                    elif act[0] == "delete":
                        typed, deletes = typed[:-1], deletes + 1
                    picks, flash = picks + 1, (act, now)
                    pick_log.append([round(now - t_start, 2), act[0], len(typed)])   # when, what kind, text length
                    save()                                           # (the letters themselves are not saved)
                    looked.clear()
                    held = cur = None
                    t_dot = now                                      # (a moment before the next pick can count)

            if phase == "practice":
                el = now - t_dot
                if idx >= len(practice):
                    hits = sum(h for _, h, _ in practice_seen)
                    practices.append(dict(seconds_after_calibration=round(now - (t_fit or now)), keys=len(practice),
                                          right=hits, detail=[[list(map(str, k)), bool(h), list(map(str, f)) if f else None]
                                                              for k, h, f in practice_seen]))
                    save()
                    begin("play")
                    continue
                want = actions[practice[idx]]
                if el >= practice_s:
                    votes = [k for k in votes_now if k is not None]
                    final = max(set(votes), key=votes.count) if votes else None
                    practice_seen.append((want, final == want, final))
                    idx, t_dot, votes_now = idx + 1, now, []
                    continue
                if el >= practice_s - 0.6 * practice_s / PRACTICE_S:   # the last 0.6 s of each key is what counts
                    votes_now.append(cur)
                    sampling = True
                else:
                    sampling = False
                wr = tiles[practice[idx]][0]
                target = ((wr.centerx - area.x) / area.width, (wr.centery - area.y) / area.height)

            for r, act in tiles:
                here = cur == act
                flashing = flash is not None and flash[0] == act and now - flash[1] < 0.3
                pygame.draw.rect(screen, (20, 70, 35) if flashing else LIT if here else TILE, r)
                if here or flashing:
                    pygame.draw.rect(screen, GREEN if flashing else CYAN, r, max(3, int(5 * s)))
                if phase == "practice" and act == actions[practice[idx]]:
                    pygame.draw.rect(screen, AMBER, r.inflate(-int(16 * s), -int(16 * s)), max(3, int(6 * s)))
                if act[0] == "letter":
                    img = f_big.render(act[1], True, TEXT)
                else:
                    img = f_word.render(WORDS[args.lang][act[0]], True, DIM)
                screen.blit(img, img.get_rect(center=r.center))
            if raw is not None and p is not None:                  # the dot itself: free, exactly where the tracker
                glow((int(raw[0]), int(raw[1])), int(14 * s), CYAN if not frozen else (40, 110, 125))   # says you look

            strip = pygame.Rect(area.x, area.y, area.width, int(88 * s))     # what you have typed
            pygame.draw.rect(screen, (13, 17, 23), strip)
            if phase == "practice":
                say(f_m, f"look at the AMBER key   {idx + 1}/{len(practice)}", AMBER, W // 2, strip.y + int(22 * s))
            elif typed:
                img = f_key.render(typed[-40:], True, TEXT)
                screen.blit(img, img.get_rect(center=strip.center))
            elif not args.film:
                say(f_m, "look at a key, then blink twice to pick it", DIM, W // 2, strip.y + int(22 * s))
            if args.film and phase == "play":                      # a running clock: proof the take is unbroken
                take_t0 = take_t0 or now
                el_take = now - take_t0
                img = f_clock.render(f"{int(el_take // 60):02d}:{el_take % 60:04.1f}", True, DIM)
                screen.blit(img, img.get_rect(midleft=(strip.left + int(24 * s), strip.centery)))
            wait2 = (not gaze.closing and gaze.blinks and now - gaze.last_blink() < 0.6)   # one blink seen: waiting
            for j in range(2):                                     # two small lamps: your blinks
                on = gaze.closing or (wait2 and j == 0)
                pygame.draw.circle(screen, CYAN if on else (40, 48, 56),
                                   (strip.right - int((70 - 36 * j) * s), strip.centery), int(11 * s))
            note = ""
            if practices:
                note = f"   ·   practice: {practices[-1]['right']} of {practices[-1]['keys']} right"
            if getattr(gaze, "forgot", 0):
                note += "   ·   the camera view had changed: the old calibration was dropped"
            if not args.film:
                say(f_s, "T = practice   ·   V = 12 dots: fine-tune   ·   R = re-centre   ·   C = full calibration   ·   "
                         "ESC = done" + note + ("" if tracking else "   ·   I lost your eyes"),
                    DIM if tracking else AMBER, W // 2, H - int(40 * s))
            elif not tracking:
                say(f_s, "I lost your eyes", AMBER, W // 2, H - int(40 * s))

        # every new camera frame, as numbers (no picture): for improving the maths later
        if gaze.latest is not None and gaze.latest[0] != last_logged:
            last_logged = gaze.latest[0]
            tx, ty = target if target is not None else (np.nan, np.nan)
            collecting = float(sampling if sampling is not None
                               else target is not None and now - t_dot >= settle_s)
            lo = gaze.latest_low                                     # the same picture tracked at 1280x720
            lo = lo[1] if lo is not None and lo[0] == last_logged else np.full(len(gaze.latest[1]), np.nan)
            log.append([last_logged, PHASES.index(phase), idx, tx, ty, collecting, *gaze.latest[1], *lo,
                        getattr(gaze, "eyes_shut", np.nan)])          # (last number: how shut the eyes looked)

        pygame.display.flip()
        shot = "play_typed" if phase == "play" and len(typed) >= 2 else phase
        if args.shots and shot not in shot_done and now - t_dot > 0.1 and (phase != "setup" or now - t_start > 0.6):
            shot_done.add(shot)
            Path(args.shots).mkdir(parents=True, exist_ok=True)
            pygame.image.save(screen, str(Path(args.shots) / f"{shot}.png"))
            if phase == "play" and not args.fake:
                running = False
        if args.fake and phase == "play" and now - t_dot > 0.4:    # the stand-in run also tries a practice round
            if practices:
                running = False
            elif len(typed) >= 3 or now - t_start > 45:
                start_practice()
        clock.tick(60)

    gaze.stop()
    if rec is not None:                                              # finish the video file before the window goes
        try:
            rec.communicate(b"q", timeout=15)
        except Exception:
            rec.kill()
        print("Screen recording saved in", args.film)
    pygame.quit()
    if not args.fake and gaze.calibrated:
        gaze.save(cal_file)
    out = save()
    if args.fake:
        print("Screens checked with the stand-in tracker (nothing measured, nothing saved).")
    elif checks or practices:
        for q in practices:
            print(f"Practice ({q['seconds_after_calibration']} s after calibration): {q['right']} of {q['keys']} keys right.")
        for n, c in enumerate(checks, 1):
            print(f"Check {n} ({c['seconds_after_calibration']} s after calibration, {c['recentres']} re-centres): "
                  f"typical miss {c['median_px']:.0f} px (sideways {c['median_x_px']:.0f}, up-down "
                  f"{c['median_y_px']:.0f}); worst {c['worst_px']:.0f} px, over {c['points']} dots.")
        print(f"The area was {area.width} x {area.height} px. Saved numbers to {out}")
    else:
        print("No accuracy measured (the check part didn't finish). Status was:", gaze.status)


if __name__ == "__main__":
    main()
