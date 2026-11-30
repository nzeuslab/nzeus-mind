r"""
NZEUS Mind - HANDS-FREE KEYBOARD. Type Arabic or English with your head and jaw, no hands.

    tilt head LEFT / RIGHT  -> move the highlight (hold the tilt to keep moving)
    NOD down / head BACK    -> down / up one row (hold it to keep moving)
    BITE (both sides)       -> type the highlighted key
    BITE LEFT side only     -> delete          BITE RIGHT side only -> space
    top row                 -> word suggestions (bite one to type the whole word)
    SEND                    -> bite once, then bite again within 3 s to send
    EN / عربي (bottom row)  -> switch between Arabic and English
    CLOSE (bottom row)      -> bite once, then again within 3 s: closes the keyboard (NZEUS Mind reconnects)
    CENTER (next to close)  -> one bite: the way your head is right now becomes "straight" (if the dot drifts)

Uses the live rules from signal_test.py (tuned on your signal test, 2026-11-26).

EYES MODE (--control eyes): for someone who can only blink. No head, no jaw:
    the highlight walks by itself: first row by row, then key by key inside the row you picked
    BLINK TWICE             -> pick the lit row, then the lit key (a suggestion = the whole word)
    wrong key               -> pick DELETE in the bottom row;  SEND and CLOSE ask for a second double blink
A headband can't see WHERE you look, only that you blinked, so the keyboard does the moving (nzeus_mind/eyes.py).
--scan 1.6 makes it slower and easier.

TYPES INTO ANY APP (the default): click the app you want to type in (WhatsApp, Word, a browser...) and
every key you bite is typed there, like an on-screen keyboard. The keyboard window stays on top but never
takes the focus. SEND presses Enter (sends the message in chat apps).
--type-into window: the old way - the text stays in this window; SEND copies it to the clipboard and saves it
in recordings/keyboard/outbox.txt; with --whatsapp <number> (e.g. 965XXXXXXXX) it also goes to that chat.
Mouse: click a key to type it (handy if you can use a mouse a little, and for testing).

Run:       .venv\Scripts\python.exe type_hands_free.py
WhatsApp:  .venv\Scripts\python.exe type_hands_free.py --whatsapp 965XXXXXXXX
Practice with the keyboard (no headset):  --headset fake   (arrows = tilt/nod, Enter = bite)
Keys (only when this window has the focus, i.e. --type-into window): ESC quit · arrows/Enter = manual control · F mark a mistake
"""
import argparse
import ctypes
import os
import threading
import time
import urllib.parse
import webbrowser
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np

import signal_test as st
from nzeus_mind.device import battery_warning
from nzeus_mind.eyes import EAR_SENSORS, EYE_SENSORS, SCAN_S, BlinkDetector, Scanner
from nzeus_mind.keyboard import (CENTER, CLOSE, DELETE, LANG, LAYOUTS, SEND, SPACE, Keyboard, has_arabic,
                                 word_lang)
from nzeus_mind.paths import load_settings, save_settings

from nzeus_mind.paths import RECORDINGS  # noqa: E402  (project folder, or Documents\NZEUS Mind in the .exe)

OUTBOX = RECORDINGS / "keyboard" / "outbox.txt"
CALIBRATE_S = 8.0          # sit still at the start: measures your quiet level + head position
REPEAT_FIRST = 0.7         # holding a tilt: first repeat after 0.7 s...
REPEAT_EVERY = 0.45        # ...then every 0.45 s
HOLD_G = 0.30              # tilt (g) that counts as still holding
HOLD_NOD_G = 0.25          # nod down / head back (g) that counts as still holding
MAX_REPEATS = 7            # a held move stops after 7 extra steps (a full row is 7 keys)
RECENTER_S = 3.0           # head still this long, away from "straight"...
RECENTER_G = 0.15          # ...by more than this (g) -> that position becomes the new "straight"
STILL_DPS = 25             # head turning slower than this (degrees/s) = still (tuned on his session)
SIDE_RECENTER_S = 8.0      # sideways too, but only after 8 s still (a deliberate tilt is never held still that
                           # long; 2026-11-28 his "straight" read 0.38 g to the side for a minute = 16 stray rights)
CAL_STILL_S = 2.0          # calibration learns "straight" from the last 2 s, and only once they're still...
CAL_STILL_G = 0.04         # ...(the head moved less than this, g)
CAL_MAX_EXTRA_S = 10.0     # ...waiting at most this much longer for that still moment
RECONNECT_AFTER_S = 4.0    # no data this long = reconnect by itself (2026-11-26: Bluetooth dropped mid-take)
LOST_AFTER_S = 2.0         # no data for this long = show "HEADBAND LOST" (2026-11-26: it switched off mid-test)
# the names written on the special keys, in each layout
LABELS = {"ar": {SEND: "إرسال", SPACE: "مسافة", DELETE: "حذف", LANG: "EN", CLOSE: "إغلاق", CENTER: "توسيط"},
          "en": {SEND: "Send", SPACE: "space", DELETE: "delete", LANG: "عربي", CLOSE: "close", CENTER: "center"}}
SURE = {"ar": "أكيد؟", "en": "Sure?"}                     # SEND after the first bite
# the same colours as the NZEUS Mind window, so the keyboard looks like part of the app
BG, FIELD, TILE, TILE_HI, LINE = (0, 0, 0), (13, 17, 23), (22, 27, 34), (32, 40, 51), (48, 54, 61)
TEXT, DIM = (255, 255, 255), (154, 164, 174)
CYAN, CYAN_HI, CYAN_GLOW = (34, 211, 238), (103, 232, 249), (14, 58, 68)
AMBER, RED = (240, 160, 32), (248, 81, 73)
# the words on the keyboard window, in the keyboard's language (numbers are drawn beside them, never inside)
WORDS = {
    "en": {"hint": "tilt to move · nod or look up for rows · bite to type",
           "where": "it types into the app in front",
           "suggestions": "suggestions", "head": "your head", "bite": "your bite",
           "typed": "keys typed", "rate": "a minute",
           "help1": "tilt = move · nod / look up = row",
           "help2": "bite = type · left = delete · right = space",
           "sit": "Sit like you'll type and look at the keys", "sec": "s",
           "still": "Now keep your head still for a moment",
           "lost": "headband lost", "lost2": "Is it on and charged? Trying to reconnect by itself.",
           "title": "hands-free keyboard", "calibrating": "calibrating", "battery": "battery",
           "typing_into": "typing into:", "open_app": "open the app to type in",
           "return_to_app": "return to the original text box",
           "input_failed": "input failed · reopen the keyboard",
           "connecting": "connecting the headband…", "connecting2": "switch it on if it's off",
           "no_connect": "couldn't connect", "no_connect2": "Is the headband on and charged?",
           "no_motion": "this headset has no motion sensor",
           # eyes mode (--control eyes): the highlight moves by itself, a double blink picks
           "hint_eyes": "blink twice to pick · the highlight moves by itself",
           "help1_eyes": "blink twice = pick the lit row, then the key",
           "help2_eyes": "wrong key? pick delete in the bottom row",
           "blinks": "your blinks", "no_eyes": "this headset has no forehead sensors"},
    "ar": {"hint": "ميّل راسك للتنقّل · نزّله أو ارفعه لتغيير الصف · عضّة للكتابة",
           "where": "يكتب في التطبيق المفتوح قدامك",
           "suggestions": "اقتراحات", "head": "راسك", "bite": "عضّتك",
           "typed": "حرف مكتوب", "rate": "بالدقيقة",
           "help1": "إمالة = تنقّل · نزول / رفع = صف",
           "help2": "عضّة = كتابة · يسار بس = حذف · يمين بس = مسافة",
           "sit": "اجلس مثل ما راح تكتب وطالع الحروف", "sec": "ث",
           "still": "الحين خلّ راسك ثابت لحظة",
           "lost": "انقطع الاتصال بالجهاز", "lost2": "هل هو شغّال ومشحون؟ نحاول نرجع نتصل تلقائياً.",
           "title": "لوحة مفاتيح بدون يدين", "calibrating": "معايرة", "battery": "البطارية",
           "typing_into": "يكتب في:", "open_app": "افتح التطبيق اللي تبي تكتب فيه",
           "return_to_app": "عُد إلى خانة النص الأصلية",
           "input_failed": "تعذّرت الكتابة · أعد فتح لوحة المفاتيح",
           "connecting": "نتصل بالجهاز…", "connecting2": "شغّله إذا كان طافي",
           "no_connect": "ما قدرنا نتصل", "no_connect2": "هل الجهاز شغّال ومشحون؟",
           "no_motion": "هذي السماعة ما فيها حساس حركة",
           "hint_eyes": "ارمش مرتين للاختيار · التحديد يتحرك بروحه",
           "help1_eyes": "رمشتين = اختيار الصف، بعدين الحرف",
           "help2_eyes": "غلطت؟ اختار «حذف» من الصف الأخير",
           "blinks": "رمشك", "no_eyes": "هذي السماعة ما فيها حساسات جبهة"},
}


def copy_to_clipboard(text):
    """Put Unicode text on the Windows clipboard."""
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    data = text.encode("utf-16-le") + b"\0\0"
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        h = kernel32.GlobalAlloc(0x0002, len(data))               # GMEM_MOVEABLE
        ctypes.memmove(kernel32.GlobalLock(h), data, len(data))
        kernel32.GlobalUnlock(h)
        user32.SetClipboardData(13, h)                             # CF_UNICODETEXT
        return True
    finally:
        user32.CloseClipboard()


def float_without_focus(hwnd, previous):
    """Keep the keyboard window on top of everything WITHOUT ever taking the keyboard focus, so the app
    you clicked keeps receiving the typing. Then hand the focus back to the app that had it before."""
    user32 = ctypes.windll.user32
    GWL_EXSTYLE, WS_EX_NOACTIVATE, WS_EX_TOPMOST = -20, 0x08000000, 0x00000008
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]
    style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST)
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x1, 0x2, 0x10
    user32.SetWindowPos(hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)   # -1 = always on top
    if previous:
        user32.SetForegroundWindow(ctypes.c_void_p(previous))


def send_whatsapp(number, text):
    """Open the WhatsApp chat with the message filled in, then press Enter to send it."""
    url = f"whatsapp://send?phone={number}&text={urllib.parse.quote(text)}"
    webbrowser.open(url)

    def press_enter():
        from pynput.keyboard import Controller, Key
        time.sleep(4.0)                                            # let WhatsApp open the chat
        k = Controller()
        k.press(Key.enter)
        k.release(Key.enter)
    threading.Thread(target=press_enter, daemon=True).start()


def scan_in_thread(max_s, kind):
    """Look for the headband from a background thread. (Windows refuses a Bluetooth scan from the
    window's own thread: "callbacks are not working" - that broke the first auto-reconnect.)"""
    result = {}
    t = threading.Thread(target=lambda: result.update(ok=st.wait_for_headband(max_s=max_s, kind=kind)), daemon=True)
    t.start()
    t.join(max_s + 15)
    return result.get("ok", False)


class Calibration:
    """The keyboard's start-up calibration: your quiet jaw level from all CALIBRATE_S seconds, and your
    "straight" head from the last CAL_STILL_S seconds, once they are still (not an average of wherever your
    head was while you settled in)."""

    def __init__(self, wait_for_still=True):
        self.readings = []
        self.motion = []                   # (time, one motion sample)
        self.waiting_for_still = False
        self.wait_for_still = wait_for_still   # (off for the practice headset: its made-up motion never rests)

    def add(self, now, reading, motion_sample, elapsed):
        """Feed one frame. Returns True when the calibration is done."""
        self.readings.append(reading)
        if motion_sample is not None:
            self.motion.append((now, np.asarray(motion_sample)))
        if elapsed < CALIBRATE_S or len(self.readings) <= 20:
            return False
        recent = self._recent(now)
        if recent is None:                                   # (no motion sensor: nothing to wait for)
            return True
        still = not self.wait_for_still or (len(recent) >= 10 and
                                            float(recent[:, :3].std(axis=0).max()) < CAL_STILL_G)
        self.waiting_for_still = not still
        return still or elapsed > CALIBRATE_S + CAL_MAX_EXTRA_S

    def _recent(self, now):
        rows = [m for t, m in self.motion if now - t <= CAL_STILL_S]
        return np.array(rows) if rows else None

    def rest_motion(self):
        """The motion samples "straight" is learned from (the last CAL_STILL_S seconds)."""
        if not self.motion:
            return None
        return self._recent(self.motion[-1][0])


class HeadInput:
    """Turns the live detections into keyboard moves: tilt = move (with hold-to-repeat), nod = row, bite = press."""

    def __init__(self, live):
        self.live = live
        self.queue = deque()
        self.hold = None                   # (direction, next repeat time) while a tilt is held
        self.still_since = None            # last time the head moved (for auto re-center)
        self.repeats = 0                   # moves made by the current hold
        orig = live.fire

        def fire(name, now, label, rec):
            if now - live.last_fire.get(name, -9) >= st.COOLDOWN:
                self.queue.append(name)
            orig(name, now, label, rec)
        live.fire = fire

    def recenter(self, motion, nums, now):
        """Head STILL for RECENTER_S in a new position = that becomes the new "straight".
        (2026-11-26: he calibrated looking down, then sat normally = rows kept moving up;
        his resting head also drifts ~0.2 g during a session.) Returns True when it re-centers."""
        if self.still_since is None or nums.get("gyro", 0) > STILL_DPS:
            self.still_since = now
            return False
        if (motion is not None and now - self.still_since > SIDE_RECENTER_S
                and abs(nums["head"][0]) * 0.8 > RECENTER_G):
            # sideways, slowly: still this long and off to the side = that's how you sit now
            live = self.live
            ax = live.axes[0]
            live.g0 = live.g0.copy()
            live.g0[ax] = motion[ax].mean()
            live.on["tilt"] = False
            self.hold = None
            self.still_since = now
            return True
        if (motion is not None and self.hold is None and now - self.still_since > RECENTER_S
                and abs(nums["head"][1]) * 0.8 > RECENTER_G):
            # only the forward/back lean is re-centered (that's what drifts when you sit back);
            # re-centering the side tilt once made a resting head-tilt "stick" (14 stray lefts)
            live = self.live
            ax = live.axes[1]
            live.g0 = live.g0.copy()
            live.g0[ax] = motion[ax].mean()
            live.on["tilt"] = live.on["nod"] = live.on["nod_up"] = False
            self.hold = None
            self.still_since = now
            return True
        return False

    def center_now(self, motion, now):
        """The CENTER key: the head position right now becomes "straight", both directions at once.
        motion = the latest motion samples (rows = accel x,y,z...). Returns False if there's nothing to use."""
        if motion is None or len(motion) == 0:
            return False
        live = self.live
        live.g0 = np.asarray(motion, dtype=float)[:, :3].mean(axis=0)
        live.on["tilt"] = live.on["nod"] = live.on["nod_up"] = False
        self.hold = None
        self.queue.clear()                 # (a tilt that fired while you aimed for the key doesn't count)
        self.still_since = now
        return True

    def actions(self, head, now, nod_dy=None):
        """head = (x, y) from the screen numbers. Returns 'left', 'right', 'up', 'down' or 'press'
        for everything since the last frame. Holding a tilt OR a nod keeps moving."""
        out = []
        moves = {"tilt-left": "left", "tilt-right": "right", "head-move": "down", "head-up": "up"}
        while self.queue:
            name = self.queue.popleft()
            if name == "bite":
                out.append("press")                  # both sides: type the highlighted key
            elif name == "bite-left":
                out.append("delete")                 # left side only: delete
            elif name == "bite-right":
                out.append("space")                  # right side only: space
            elif name in moves:
                d = moves[name]
                out.append(d)
                self.hold = (d, now + REPEAT_FIRST)
                self.repeats = 0
        # still holding? (the screen values are g / 0.8, so multiply back)
        tx, ty = head[0] * 0.8, (nod_dy if nod_dy is not None else head[1] * 0.8)
        if self.hold:
            d, t_next = self.hold
            still = {"left": tx < -HOLD_G, "right": tx > HOLD_G,
                     "down": ty > HOLD_NOD_G, "up": ty < -HOLD_NOD_G}[d]
            if not still:
                self.hold = None
            elif now >= t_next:
                out.append(d)
                self.repeats += 1
                # a stuck position can't run away: stop after MAX_REPEATS (move again to continue)
                self.hold = None if self.repeats >= MAX_REPEATS else (d, t_next + REPEAT_EVERY)
        return out


def demo_plan(kb, text):
    """For screenshots/tests: the moves that would type `text` (shortest way round each row).
    Besides letters and spaces: \b = the delete key, \n = SEND (two bites).
    A letter from the other language first goes to the EN / عربي key and switches."""
    plan = []
    sim = Keyboard(words=[], lang=kb.lang)
    sim.row, sim.col = kb.row, kb.col

    def go(target):
        rows = sim.letter_rows()
        r = next(i + 1 for i, row in enumerate(rows) if target in row)
        while sim.row != r:
            sim.next_row()
            plan.append("down")
        n = len(rows[r - 1])
        c = rows[r - 1].index(target)
        right = (c - sim.col) % n
        step, d = (1, "right") if right <= n - right else (-1, "left")
        while sim.col != c:
            sim.move(step)
            plan.append(d)
        plan.append("press")
        if target == LANG:
            sim.press()                   # switches the layout and goes back to its first letter

    for ch in text:
        target = {" ": SPACE, "\b": DELETE, "\n": SEND}.get(ch, ch.lower())
        if not any(target in row for row in sim.letter_rows()):
            go(LANG)                      # it's in the other language
        go(target)
        if target == SEND:
            plan.append("press")          # SEND needs a second bite to confirm
    return plan


def eye_demo_targets(kb, text):
    """For tests of eyes mode: the keys to pick, in order. \b = the delete key, \n = SEND (picked twice: it
    asks "sure?"). A letter from the other language first picks the EN / عربي key."""
    out = []
    lang = kb.lang
    for ch in text:
        target = {" ": SPACE, "\b": DELETE, "\n": SEND}.get(ch, ch.lower())
        if not any(target in row for row in LAYOUTS[lang]):
            out.append(LANG)
            lang = "en" if lang == "ar" else "ar"
        out.append(target)
        if target == SEND:
            out.append(SEND)
    return out


def run(args):
    import pygame
    from nzeus_mind.device import Headset
    from nzeus_mind.recorder import SessionRecorder

    def connect_headset(result):
        """Find + connect the headband. Runs in the background while the window shows 'connecting'
        (Windows refuses a Bluetooth scan from the window's own thread). Fills result['hs'] or result['why']."""
        try:
            if args.headset != "fake" and not st.wait_for_headband(kind=args.headset):
                result["why"] = "no_connect"
                return
            hs = Headset(args.headset)
            print("Connecting the headband (Bluetooth)...")
            for attempt in range(1, 4):
                try:
                    hs.connect()
                    break
                except Exception as e:
                    print(f"  try {attempt}/3 failed: {e}")
                    hs.close()
                    if attempt == 3:
                        result["why"] = "no_connect"
                        return
                    time.sleep(3)
                    hs = Headset(args.headset)
            if args.control == "eyes":               # eyes mode needs the forehead sensors, not the motion sensor
                if not hs.pick_channels(EYE_SENSORS):
                    hs.close()
                    result["why"] = "no_eyes"
                    return
            elif not hs.has_motion:
                hs.close()
                result["why"] = "no_motion"
                return
            result["hs"] = hs
        except Exception as e:                        # (never leave the window waiting forever)
            print(f"Couldn't connect: {e}")
            result["why"] = "no_connect"

    W, H = args.size
    pygame.init()
    dw, dh = pygame.display.get_desktop_sizes()[0]
    into_app = args.type_into == "app"
    if H > dh - 80:                       # smaller screen: shrink the window to fit, same shape
        W, H = (dh - 80) * W // H, dh - 80
    if args.big:                          # full screen height, no title bar (for filming)
        H = dh
        W = H * 9 // 16
    if args.wide:                         # wide keyboard across the ultrawide (camera sees you + keys)
        H = dh
        W = min(dw, 3840)
    full = H >= dh - 40
    # typing into other apps: sit at the right edge so the app you type in stays visible
    x = (dw - W - 20) if into_app and not full else max(0, (dw - W) // 2)
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{x},{0 if full else max(30, (dh - H) // 2)}"
    previous = ctypes.windll.user32.GetForegroundWindow() if into_app else None
    screen = pygame.display.set_mode((W, H), pygame.NOFRAME if full else 0)
    pygame.display.set_caption("NZEUS Mind - hands-free keyboard")
    typer = None
    if into_app:
        from nzeus_mind.typer import AppTyper
        float_without_focus(pygame.display.get_wm_info()["window"], previous)
        typer = AppTyper(own_pids={os.getpid()})
    s = (H / 1100) if args.wide else (W / 720)
    mono = pygame.font.match_font("consolas")
    seg = r"C:\Windows\Fonts\segoeui.ttf"                 # regular Segoe UI (match_font can pick the italic one)
    seg_light = r"C:\Windows\Fonts\segoeuil.ttf"          # the light cut, for the big words
    ui = seg if os.path.exists(seg) else mono
    mono_s = pygame.font.Font(ui, int(16 * s))             # (the old names: they were Consolas)
    mono_m = pygame.font.Font(ui, int(19 * s))
    mono_l = pygame.font.Font(seg_light if os.path.exists(seg_light) else ui, int(34 * s))
    ui_s = pygame.font.Font(ui, int(16 * s))               # app titles (any language)

    # Dubai Medium (comes with Windows 10/11) is the keyboard's look; an older or trimmed Windows may lack it,
    # so fall back to any font with Arabic letters
    dubai = r"C:\Windows\Fonts\DUBAI-MEDIUM.TTF"
    arabic_font = dubai if os.path.exists(dubai) else pygame.font.match_font(("Dubai", "Tahoma", "Arial", "Segoe UI"))
    if arabic_font is None:
        raise RuntimeError("Install an Arabic-capable Windows font, such as Tahoma or Arial.")

    def arabic(size):
        f = pygame.font.Font(arabic_font, int(size * s))
        f.set_script("Arab")
        f.set_direction(pygame.DIRECTION_RTL)
        return f
    def english(size):
        f = pygame.font.Font(arabic_font, int(size * s))   # Dubai has English letters too: same look
        f.set_script("Latn")
        f.set_direction(pygame.DIRECTION_LTR)
        return f
    ar_s, ar_m, ar_l = arabic(17), arabic(20), arabic(32)

    def word(key):
        return WORDS[kb.lang][key]

    def say_left(key, color, x, y, size="s", right=None, number=None):
        """A label in the keyboard's language. English: left-aligned at x. Arabic: right-aligned at `right`.
        A number goes in its own piece (before the words in English, to their left in Arabic)."""
        if kb.lang == "ar" and right is not None:
            f = {"s": ar_s, "m": ar_m, "l": ar_l}[size]
            r = text(f, word(key), color, right, y, "topright")
            if number is not None:
                text({"s": mono_s, "m": mono_m, "l": mono_l}[size], number, color, r.left - int(6 * s), y, "topright")
            return r
        f = {"s": mono_s, "m": mono_m, "l": mono_l}[size]
        return text(f, (f"{number} " if number is not None else "") + word(key), color, x, y)

    def say_center(key, color, cx, y, size="m"):
        f = ({"s": ar_s, "m": ar_m, "l": ar_l} if kb.lang == "ar" else {"s": mono_s, "m": mono_m, "l": mono_l})[size]
        return text(f, word(key), color, cx, y, "midtop")

    def text(f, msg, color, x, y, anchor="topleft"):
        img = f.render(msg, True, color)
        r = img.get_rect(**{anchor: (x, y)})
        screen.blit(img, r)
        return r

    # ----- connect, with the window already up (it used to appear only after 5-20 s of nothing) -----
    kb = Keyboard(lang=args.lang)
    result = {}
    threading.Thread(target=connect_headset, args=(result,), daemon=True).start()
    t_wait = time.time()
    while "hs" not in result and "why" not in result:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                return
        screen.fill(BG)
        say_center("connecting", TEXT, W // 2, H // 2 - int(60 * s), size="l")
        say_center("connecting2", DIM, W // 2, H // 2, size="m")
        # a small sliding light, so you can see it's working (not frozen)
        bar = pygame.Rect(W // 2 - int(120 * s), H // 2 + int(60 * s), int(240 * s), int(4 * s))
        pygame.draw.rect(screen, TILE, bar)
        k = ((time.time() - t_wait) / 1.6) % 1.0
        pygame.draw.rect(screen, CYAN, (bar.x + int((bar.width - bar.width // 4) * k), bar.y,
                                        bar.width // 4, bar.height))
        pygame.display.flip()
        pygame.time.wait(33)
    if "hs" not in result:                           # say why on screen, then go back to NZEUS Mind
        t_fail = time.time()
        while time.time() - t_fail < 6:
            for e in pygame.event.get():
                if e.type == pygame.QUIT or e.type == pygame.KEYDOWN:
                    return
            screen.fill(BG)
            say_center(result["why"], AMBER, W // 2, H // 2 - int(60 * s), size="l")
            if result["why"] == "no_connect":
                say_center("no_connect2", TEXT, W // 2, H // 2, size="m")
            pygame.display.flip()
            pygame.time.wait(50)
        return
    hs = result["hs"]
    names = hs.pick_channels(["TP9", "AF7", "AF8", "TP10"]) or hs.eeg_names[:4]
    fs = hs.sample_rate
    rec = SessionRecorder("keyboard", hs, settings={"channels": names, "calibrate_s": CALIBRATE_S})
    sizes = (70, 66, 44) if args.wide else (46, 40, 30)
    ar_msg, ar_key, ar_small = (arabic(z) for z in sizes)
    en_msg, en_key, en_small = (english(z) for z in sizes)

    def msg_runs(line, rtl):
        """Split a line of the message into runs of one language, each with its font, in the order they
        go on screen. (A font can only draw one direction, so a mixed line is drawn piece by piece.)"""
        runs = []
        for w in line.split(" "):
            lang = word_lang(w) or (runs[-1][0] if runs else ("ar" if rtl else "en"))
            if runs and runs[-1][0] == lang:
                runs[-1][1] += " " + w
            else:
                runs.append([lang, w])
        return [((ar_msg if lang == "ar" else en_msg), t) for lang, t in runs]

    space_w = en_msg.size(" ")[0]

    def msg_width(line, rtl):
        runs = msg_runs(line, rtl)
        return sum(f.size(t)[0] for f, t in runs) + space_w * (len(runs) - 1)

    # ----- layout: where everything goes (tall 9:16, or wide across the ultrawide) -----
    M = int(18 * s)
    GW = W - 2 * M
    if args.wide:
        side_w = int(W * 0.18)
        main_w = W - side_w - 3 * M
        box = pygame.Rect(M, int(56 * s), main_w, int(200 * s))
        gap = int(10 * s)
        top = box.bottom + int(36 * s)
        row_h = (H - top - M - 6 * gap) // 7
        grid_x, grid_w = M, main_w
        pad = pygame.Rect(M + main_w + M, int(56 * s), side_w, (H - int(56 * s) - 3 * M) // 2)
        meter = pygame.Rect(pad.x, pad.bottom + M, side_w, H - pad.bottom - 2 * M)
        msg_line_h = int(82 * s)
    else:
        box = pygame.Rect(M, int(58 * s), GW, int(250 * s))
        top, row_h, gap = int(326 * s), int(86 * s), int(8 * s)
        grid_x, grid_w = M, GW
        by = top + 7 * (row_h + gap) + int(10 * s)
        bh = H - by - int(16 * s)
        pad = pygame.Rect(M, by, int(GW * 0.42), bh)
        meter = pygame.Rect(pad.right + int(12 * s), by, GW - pad.width - int(12 * s), bh)
        msg_line_h = int(56 * s)

    live = st.Live(fs)
    head_in = HeadInput(live)
    # ----- eyes mode: a double blink is the only switch; the highlight scans by itself -----
    eyes = args.control == "eyes"
    blink_det = scan = None
    blink_at, double_at = 0.0, 0.0       # when the last blink / double blink was seen (for the indicator)
    if eyes:
        def board_rows(wanted):
            return [hs.eeg_rows[hs.eeg_names.index(n)] for n in hs.pick_channels(wanted)[:2]]
        fore_rows, ear_rows = board_rows(EYE_SENSORS), board_rows(EAR_SENSORS)
        blink_det = BlinkDetector(fs)
    eye_targets = deque(eye_demo_targets(kb, args.demo)) if (eyes and args.demo) else deque()
    motion_buf = deque(maxlen=60)
    cal = Calibration(wait_for_still=args.headset != "fake")
    t_start = time.time()
    last_data = t_start                  # last time EEG arrived
    last_reconnect = 0.0                 # last automatic reconnect attempt
    battery = None                       # headband battery % (None = this headset doesn't report it)
    battery_warned = None                # last warning shown: 'low' / 'empty'
    calibrated = False
    flash = (None, 0.0)                  # (row, col) of the last pressed key, time
    toast = ("", 0.0)
    plan = deque(demo_plan(kb, args.demo)) if (args.demo and not eyes) else deque()
    demo_next = t_start + 3.0
    typed = 0
    shots = 0
    clock = pygame.time.Clock()

    def do(action, now):
        """Carry out one keyboard action. For "press", returns what the key did (see Keyboard.press)."""
        nonlocal flash, toast, typed, running
        result = None
        if action == "left":
            kb.move(-1)
        elif action == "right":
            kb.move(+1)
        elif action == "down":
            kb.next_row()
        elif action == "up":
            kb.prev_row()
        elif action in ("delete", "space"):
            kb.delete() if action == "delete" else kb.space()
            rec.event("press", action)
            if typer:
                typer.sync(kb.text)
            typed += 1
            toast = ("DELETE" if action == "delete" else "SPACE", now)
        elif action == "press":
            r, c, key = kb.row, kb.col, kb.key()
            result = kb.press(now)
            flash = ((r, c), now)
            # typing into other apps: record what kind of key, never WHAT you typed there
            rec.event("press", result if typer else f"{result}:{key}")
            if typer and result != "send":
                typer.sync(kb.text)
            if result in ("type", "space", "delete", "word"):
                typed += 1
            if result == "lang":
                flash = ((-1, -1), 0.0)            # the other layout: don't blink whatever key is now in that spot
                toast = ("ENGLISH" if kb.lang == "en" else "ARABIC", now)
                if not args.demo:                                   # (test runs leave your setting alone)
                    settings = load_settings()
                    settings["keyboard_lang"] = kb.lang
                    save_settings(settings)
            elif result == "arm-send":
                toast = ("BLINK TWICE AGAIN TO SEND" if eyes else "BITE AGAIN TO SEND", now)
            elif result == "arm-close":
                toast = ("BLINK TWICE AGAIN TO CLOSE" if eyes else "BITE AGAIN TO CLOSE", now)
            elif result == "center":
                # the last second of head motion (about 50 samples) = your new "straight"
                if head_in.center_now(np.array(list(motion_buf)[-50:]) if len(motion_buf) else None, now):
                    rec.event("recenter", "center key")
                    toast = ("CENTERED", now)
            elif result == "close":                                 # hands-free way out: back to NZEUS Mind
                rec.event("closed", "close key")
                running = False
            elif result == "send" and typer:
                # type anything still waiting, then Enter (sends in chat apps); nothing is saved or copied
                if typer.sync(kb.text) and typer.enter():
                    if not args.demo:
                        kb.learn()                                 # remember your words for suggestions (not in test runs)
                    rec.event("sent", f"{len(kb.text.strip())} chars")
                    toast = ("SENT (ENTER)", now)
                    kb.text = ""
                else:
                    toast = (word("input_failed" if typer.input_failed else
                                  "return_to_app" if typer.waiting_for_original else "open_app"), now)
            elif result == "send":
                msg = kb.text.strip()
                OUTBOX.parent.mkdir(parents=True, exist_ok=True)
                with open(OUTBOX, "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}\t{msg}\n")
                copy_to_clipboard(msg)
                if not args.demo:
                    kb.learn()
                if args.whatsapp:
                    send_whatsapp(args.whatsapp, msg)
                rec.event("sent", f"{len(msg)} chars")
                toast = ("SENT" + (" TO WHATSAPP" if args.whatsapp else " (COPIED)"), now)
                kb.text = ""
        return result

    def eye_pick(now):
        """Eyes mode: a double blink. Goes into the lit row, or types the lit key."""
        if scan.pick(now):
            scan.after_press(do("press", now), now)

    key_rects = []                        # where each key is on screen (for mouse clicks), filled when drawing
    running = True
    while running:
        now = time.time()
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                hit = next(((ri, ci) for rect, ri, ci in key_rects if rect.collidepoint(e.pos)), None)
                if hit:                                       # a click = move there + bite
                    kb.row, kb.col = hit
                    pressed_result = do("press", now)
                    if scan is not None:                      # eyes mode: the scan starts over after a click
                        scan.level = "keys"
                        scan.after_press(pressed_result, now)
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_LEFT:
                    do("left", now)
                elif e.key == pygame.K_RIGHT:
                    do("right", now)
                elif e.key == pygame.K_DOWN:
                    do("down", now)
                elif e.key == pygame.K_UP:
                    do("up", now)
                elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if scan is not None:                      # eyes mode practice: Enter = a double blink
                        eye_pick(now)
                    elif not eyes:
                        do("press", now)
                elif e.key == pygame.K_f:
                    rec.event("fail_mark", "")
                    toast = ("MISTAKE MARKED", now)

        # ----- data -----
        # Bluetooth dropped (headband still on)? Reconnect by itself, keeping the calibration.
        if (args.headset != "fake" and now - last_data > RECONNECT_AFTER_S
                and now - last_reconnect > RECONNECT_AFTER_S * 3):
            last_reconnect = now
            screen.fill(BG)
            text(mono_l, "reconnecting the headband…", AMBER, W // 2, H // 2 - int(20 * s), "midtop")
            pygame.display.flip()
            rec.event("reconnect_try", "")
            try:
                hs.close()
            except Exception:
                pass
            try:
                if scan_in_thread(30, args.headset):
                    hs = Headset(args.headset)
                    hs.connect()
                    last_data = time.time()
                    rec.event("reconnected", "")
                    toast = ("RECONNECTED", time.time())
            except Exception as e:
                rec.event("reconnect_failed", str(e)[:80])
            now = time.time()

        new = hs.poll()
        rec.add_data(new)
        eeg_new = new.get("eeg")
        if eeg_new is not None and eeg_new.size:
            last_data = now                  # headband still sending (see "HEADBAND LOST" below)
            if eyes:                         # every new sample goes through the blink detector
                ears_new = eeg_new[ear_rows] if ear_rows else None
                for name, _ in blink_det.feed(eeg_new[fore_rows], ears_new):
                    if name == "blink":
                        blink_at = now
                    else:                    # a double blink = the switch
                        double_at = now
                        rec.event("detect", "blink2")
                        if scan is not None and not args.demo:
                            eye_pick(now)
        level = hs.battery(new)
        if level is not None:
            battery = level
        warn = battery_warning(battery)
        if warn and warn != battery_warned:   # warn once at 15 %, again at 5 %
            battery_warned = warn
            rec.event("battery_" + warn, f"{battery:.0f}")
            toast = ("BATTERY LOW" if warn == "low" else "CHARGE IT NOW", now)
        mo = hs.motion(new)                  # accel x,y,z + gyro x,y,z, from whichever stream has them
        if mo is not None:
            for col in mo.T:
                motion_buf.append(col)
        nums = {"emg_x": np.zeros(4), "head": (0.0, 0.0)}
        if hs.recent is not None and hs.recent.shape[1] >= 2 * fs:
            reading = live.levels(hs.latest_eeg(names, st.WINDOW_S))
            motion = np.array(list(motion_buf)[-26:]).T if len(motion_buf) >= 4 else None
            if not calibrated:
                done = cal.add(now, reading, motion_buf[-1] if len(motion_buf) else None, now - t_start)
                if done:
                    live.set_rest(cal.readings, cal.rest_motion())
                    calibrated = True
                    head_in.queue.clear()
                    rec.event("calibrated", "")
            nums = live.update(reading, motion, now, rec)
            if calibrated and head_in.recenter(motion, nums, now):   # auto re-center (see HeadInput)
                rec.event("recenter", "")
                toast = ("RE-CENTERED", now)
            if calibrated and not args.demo and not eyes:    # (the demo types by itself instead)
                for a in head_in.actions(nums["head"], now, nums.get("nod_dy")):
                    do(a, now)
            else:
                head_in.queue.clear()
            if eyes and nums.get("gyro", 0) > st.GYRO_DPS:
                blink_det.block(0.5)                         # the head is moving: the sensors shift, not a blink
        if eyes and calibrated:
            if scan is None:
                scan = Scanner(kb, now, args.scan)           # the highlight starts walking
            scan.tick(now)
            # test runs "blink" by themselves when the wanted row, then the wanted key, is lit
            if eye_targets and now - scan.lit_since > 0.45 and now >= demo_next:
                target = eye_targets[0]
                row = kb.rows()[kb.row]
                if scan.level == "rows" and target in row:
                    eye_pick(now)
                    demo_next = now + 0.5
                elif scan.level == "keys" and row[kb.col] == target:
                    eye_targets.popleft()
                    eye_pick(now)
                    demo_next = now + 0.5
        if typer and typer.sent != kb.text:                   # text waiting (another app wasn't in front)
            typer.sync(kb.text)
        if plan and calibrated and now >= demo_next:          # demo: type by itself
            do(plan.popleft(), now)
            demo_next = now + 0.35

        # ----- draw -----
        screen.fill(BG)
        name_r = text(mono_m, "nzeus", TEXT, M, int(11 * s))
        name_r = text(mono_m, " mind", CYAN, name_r.right, int(11 * s))
        run_r = pygame.Rect(name_r.right + int(14 * s), int(10 * s), int(130 * s), int(28 * s))
        if calibrated:
            title_r = text(ar_s if kb.lang == "ar" else mono_s, word("title"), DIM, run_r.x, run_r.y + int(4 * s))
        else:                                                 # amber = do this now (like the app's banner)
            pygame.draw.rect(screen, AMBER, run_r)
            text(ar_s if kb.lang == "ar" else mono_s, word("calibrating"), BG, run_r.centerx, run_r.y + int(4 * s),
                 "midtop")
        el = int(now - t_start)
        timer_r = text(mono_s, f"{el // 60:02d}:{el % 60:02d}", DIM, W - M, int(14 * s), "topright")
        if battery is not None:                               # battery %, amber when low, red almost empty
            bcol = {"low": AMBER, "empty": RED}.get(warn, DIM)
            timer_r = text(mono_s, f"{battery:.0f}%", bcol, timer_r.left - int(14 * s), int(14 * s), "topright")
            timer_r = text(ar_s if kb.lang == "ar" else mono_s, word("battery"), bcol, timer_r.left - int(6 * s),
                           int(14 * s) - (int(3 * s) if kb.lang == "ar" else 0), "topright")
        if typer:                                             # which app the keys go to
            where = typer.target()
            label_ = f"{word('typing_into')} {where}" if where and kb.lang == "en" else \
                (where if where else word("input_failed" if typer.input_failed else
                                          "return_to_app" if typer.waiting_for_original else "open_app"))
            if calibrated:
                run_r = pygame.Rect(run_r.x, run_r.y, title_r.width, run_r.height)
            room = timer_r.left - run_r.right - int(24 * s)
            while label_ and ui_s.size(label_)[0] > room:
                label_ = label_[:-2]
            text(ui_s if (where or kb.lang == "en") else ar_s, label_, TEXT if where else AMBER,
                 run_r.right + int(12 * s), int(13 * s))

        # message box
        pygame.draw.rect(screen, FIELD, box)
        # the message reads right-to-left if its first word is Arabic, else left-to-right (like WhatsApp)
        first = next((word_lang(w) for w in kb.text.split() if word_lang(w)), kb.lang)
        rtl = first == "ar"
        lines, line = [], ""
        for w in kb.text.split(" "):
            trial = (line + " " + w).strip() if line else w
            if msg_width(trial, rtl) > box.width - int(40 * s) and line:
                lines.append(line)
                line = w
            else:
                line = trial
        lines.append(line)
        lines = lines[-((2 if args.wide else 4) - (1 if warn else 0)):]   # the battery banner takes a line
        y = box.y + int(16 * s)
        edge = box.right - int(20 * s) if rtl else box.x + int(20 * s)
        cursor_x = edge
        for ln in lines:
            x = edge
            for f, t in (msg_runs(ln, rtl) if ln else []):
                img = f.render(t, True, TEXT)
                if rtl:
                    x -= img.get_width()
                    screen.blit(img, (x, y))
                    x -= space_w
                else:
                    screen.blit(img, (x, y))
                    x += img.get_width() + space_w
            cursor_x = (x + space_w if rtl else x - space_w) if ln else edge   # x went one space past the end
            y += msg_line_h
        if kb.text.endswith(" ") and kb.text.strip():
            cursor_x += -space_w if rtl else space_w          # a typed space moves the cursor on
        if int(now * 2) % 2 == 0:                                 # blinking cursor at the end
            cy = y - msg_line_h + int(8 * s)
            cx_ = cursor_x - int(8 * s) if rtl else cursor_x + int(4 * s)
            pygame.draw.rect(screen, CYAN, (cx_, cy, int(4 * s), msg_line_h - int(12 * s)))
        if not kb.text:
            say_center("hint_eyes" if eyes else "hint", DIM, box.centerx, box.centery - int(10 * s))
            if typer:
                say_center("where", DIM, box.centerx, box.centery + int(22 * s))

        # keyboard grid (row 0 = suggestions)
        key_rects = []
        for ri, row in enumerate(kb.rows()):
            n = len(row)
            kw = (grid_w - (n - 1) * gap) / n
            for ci, key in enumerate(row):
                r = pygame.Rect(int(grid_x + ci * (kw + gap)), top + ri * (row_h + gap), int(kw), row_h)
                key_rects.append((r, ri, ci))
                here = (ri, ci) == (kb.row, kb.col)
                in_row = False
                if eyes:
                    # eyes mode: a whole row is lit while choosing the row; then one key, its row dimly lit
                    row_lit = scan is not None and ri == kb.row and bool(key) and key != CENTER
                    here = row_lit and (scan.level == "rows" or ci == kb.col)
                    in_row = row_lit and not here
                pressed = flash[0] == (ri, ci) and now - flash[1] < 0.25
                armed = (key == SEND and now < kb.send_armed_until) or (key == CLOSE and now < kb.close_armed_until)
                if pressed:
                    pygame.draw.rect(screen, TEXT, r)                  # a white blink: typed
                elif here and not (eyes and armed):
                    pygame.draw.rect(screen, CYAN, r)                  # where you are
                elif armed:
                    pygame.draw.rect(screen, AMBER, r)                 # "Sure?": bite (or blink twice) again
                elif in_row:
                    pygame.draw.rect(screen, CYAN_GLOW, r)             # the row you're in (eyes mode)
                else:
                    pygame.draw.rect(screen, TILE if ri else FIELD, r)  # flat keys, suggestions sunk
                key_names = LABELS[kb.lang]
                label = key_names.get(key, key)
                if key in (SEND, CLOSE) and armed:
                    label = SURE[kb.lang]
                if not label:
                    continue
                col = BG if (here or pressed or armed) else (TEXT if ri or key else DIM)
                small = ri == 0 or key in key_names
                if has_arabic(label):
                    f = ar_small if small else ar_key
                else:
                    f = en_small if small else en_key
                img = f.render(label, True, col)
                if img.get_width() > r.width - 8:                 # long suggestion: shrink to fit
                    img = pygame.transform.smoothscale_by(img, (r.width - 8) / img.get_width())
                screen.blit(img, img.get_rect(center=r.center))
            if ri == 0:
                say_left("suggestions", DIM, M, top - int(24 * s), right=W - M)

        # bottom: what your head and jaw (or, in eyes mode, your eyelids) are doing right now
        pygame.draw.rect(screen, TILE, pad)
        pygame.draw.rect(screen, TILE, meter)
        bar = pygame.Rect(meter.x + int(10 * s), meter.y + int(30 * s), meter.width - int(20 * s), int(26 * s))
        pygame.draw.rect(screen, FIELD, bar)
        if eyes:
            # two dots: the first lights on every blink it sees, both light on a double blink (= a pick)
            say_left("blinks", DIM, pad.x + int(10 * s), pad.y + int(6 * s), right=pad.right - int(10 * s))
            cy = pad.centery + int(8 * s)
            picked = now - double_at < 0.6
            for k, lit in enumerate((picked or now - blink_at < 0.35, picked)):
                cx = pad.centerx + int((k - 0.5) * 64 * s)
                pygame.draw.circle(screen, (TEXT if picked else CYAN) if lit else FIELD, (cx, cy), int(22 * s))
            # the bar fills until the highlight moves on: the rhythm to blink to
            if scan is not None and scan.next > scan.lit_since:
                left = max(0.0, min(1.0, (now - scan.lit_since) / (scan.next - scan.lit_since)))
                pygame.draw.rect(screen, CYAN, (bar.x, bar.y, int(bar.width * left), bar.height))
        else:
            say_left("head", DIM, pad.x + int(10 * s), pad.y + int(6 * s), right=pad.right - int(10 * s))
            cx, cy = pad.centerx, pad.centery + int(8 * s)
            pygame.draw.line(screen, LINE, (pad.x + 8, cy), (pad.right - 8, cy), 1)
            pygame.draw.line(screen, LINE, (cx, pad.y + 30), (cx, pad.bottom - 8), 1)
            hx, hy = nums["head"]
            dot = (int(cx + hx * (pad.width / 2 - 16)), int(cy + hy * (pad.height / 2 - 26)))
            pygame.draw.circle(screen, CYAN_GLOW, dot, int(16 * s))
            pygame.draw.circle(screen, CYAN, dot, int(10 * s))
            say_left("bite", DIM, meter.x + int(10 * s), meter.y + int(6 * s), right=meter.right - int(10 * s))
            ear = float(max(nums["emg_x"][0], nums["emg_x"][3]))
            fill = min(1.0, ear / (st.BITE_X * 1.5))
            pygame.draw.rect(screen, CYAN_HI if ear > st.BITE_X else CYAN,
                             (bar.x, bar.y, int(bar.width * fill), bar.height))
            lx = bar.x + int(bar.width * st.BITE_X / (st.BITE_X * 1.5))
            pygame.draw.line(screen, (255, 255, 255), (lx, bar.y - 4), (lx, bar.bottom + 4), 1)
        mins = max(1e-6, (now - t_start) / 60)
        right = meter.right - int(10 * s)
        if kb.lang == "en":
            text(mono_s, f"{typed} key{'' if typed == 1 else 's'} typed · {typed / mins:.1f} a minute", DIM,
                 meter.x + int(10 * s), bar.bottom + int(10 * s))
        else:
            r = say_left("typed", DIM, 0, bar.bottom + int(8 * s), right=right, number=str(typed))
            say_left("rate", DIM, 0, bar.bottom + int(8 * s), right=r.left - int(40 * s), number=f"{typed / mins:.1f}")
        help_size = "m" if kb.lang == "en" else "s"          # (the Arabic font runs wider)
        say_left("help1_eyes" if eyes else "help1", TEXT, meter.x + int(10 * s), bar.bottom + int(36 * s),
                 size=help_size, right=right)
        say_left("help2_eyes" if eyes else "help2", TEXT, meter.x + int(10 * s), bar.bottom + int(64 * s),
                 size=help_size, right=right)
        if not calibrated and cal.waiting_for_still:      # the 8 s are up, but the head is still moving
            say_left("still", AMBER, meter.x + int(10 * s), bar.bottom + int(96 * s), size="m", right=right)
        elif not calibrated:
            left_s = f"{max(0, CALIBRATE_S - (now - t_start)):.0f} {word('sec')}"
            if kb.lang == "en":
                text(mono_m, f"{word('sit')}: {left_s}", AMBER, meter.x + int(10 * s), bar.bottom + int(96 * s))
            else:
                say_left("sit", AMBER, 0, bar.bottom + int(96 * s), size="m", right=right,
                         number=f"{max(0, CALIBRATE_S - (now - t_start)):.0f}")

        if now - last_data > LOST_AFTER_S:   # no data: say so loudly instead of silently doing nothing
            lost = pygame.Rect(box.x, top + row_h, box.width, int(150 * s))
            pygame.draw.rect(screen, AMBER, lost)
            say_center("lost", BG, lost.centerx, lost.y + int(26 * s), size="l")
            say_center("lost2", BG, lost.centerx, lost.y + int(84 * s), size="m")

        if warn:                                               # battery banner along the bottom of the message box
            ban = pygame.Rect(box.x + 1, box.bottom - int(40 * s), box.width - 2, int(39 * s))
            pygame.draw.rect(screen, AMBER if warn == "low" else RED, ban)
            msg = (f"Battery low ({battery:.0f}%): charge the headband soon" if warn == "low" else
                   f"Battery {battery:.0f}%: it will switch off any minute. Charge it now")
            text(mono_m, msg, BG if warn == "low" else TEXT, ban.centerx,
                 ban.centery - mono_m.get_height() // 2, "midtop")
        label, t_ = toast
        if label and now - t_ < 1.5:
            img = mono_l.render(label.lower(), True, CYAN)
            screen.blit(img, img.get_rect(center=(box.centerx, box.bottom - int((64 if warn else 24) * s))))

        pygame.display.flip()
        if args.shots and shots < 4 and now - t_start > 10 + shots * 4:
            pygame.image.save(screen, str(Path(args.shots) / f"keyboard_{shots}.png"))
            shots += 1
        if args.max_seconds and now - t_start > args.max_seconds:
            running = False
        clock.tick(60)

    pygame.quit()
    hs.close()
    print("Saved session to", rec.close())


def main():
    ap = argparse.ArgumentParser(description="NZEUS Mind hands-free keyboard")
    ap.add_argument("--headset", default="muse-athena")
    ap.add_argument("--lang", choices=["ar", "en"], default=load_settings().get("keyboard_lang", "ar"),
                    help="keyboard language to start in (the EN / عربي key switches; the last one is remembered)")
    ap.add_argument("--type-into", choices=["app", "window"], default="app",
                    help="app = type into whichever app you click (default); window = keep the text here, SEND copies it")
    ap.add_argument("--whatsapp", help="with --type-into window: phone number with country code (e.g. 965XXXXXXXX), sent messages go there")
    ap.add_argument("--control", choices=["head", "eyes"], default="head",
                    help="head = tilt, nod and bite (default); eyes = the highlight moves by itself and a "
                         "double blink picks (for people who can only blink)")
    ap.add_argument("--scan", type=float, default=SCAN_S,
                    help="eyes mode: seconds each row / key stays lit (default 1.2; bigger = slower and easier)")
    ap.add_argument("--size", default="720x1280")
    ap.add_argument("--big", action="store_true", help="full screen height, no title bar (for filming)")
    ap.add_argument("--wide", action="store_true", help="wide keyboard across the ultrawide (for filming)")
    ap.add_argument("--demo", default="", help=argparse.SUPPRESS)        # type this text by itself
    ap.add_argument("--shots", help=argparse.SUPPRESS)
    ap.add_argument("--max-seconds", type=float, default=0, help=argparse.SUPPRESS)
    args = ap.parse_args()
    args.size = tuple(int(v) for v in args.size.lower().split("x"))
    run(args)


if __name__ == "__main__":
    main()
