r"""
NZEUS Mind - the app window.

Three live tiles: brain (with your relax level), gestures, and the hands-free keyboard. Heart rate sits
in the line under the name; the setup things (headset, lights, send to apps, log, help) live in settings.
Each tile shows its live value and opens its own page when clicked (Esc or "tiles" goes back).
Until you're set up, a strip of 4 steps under the name says what to do next (connect, check, calibrate x2).
The mini bar keeps the live tiles on top of other windows while you work; Pause gestures stops them all.

Run:  .venv\Scripts\python.exe nzeus_mind_app.py
      .venv\Scripts\python.exe nzeus_mind_app.py --headset fake   (test without a headset)
      .venv\Scripts\python.exe nzeus_mind_app.py --keyboard       (the hands-free keyboard; the .exe uses this)
"""
import argparse
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path

import customtkinter as ctk
import numpy as np

from nzeus_mind import rtl  # noqa: F401  (Arabic: hooks tkinter so the window reads right to left)
from nzeus_mind.actions import describe, keys_from_tk
from nzeus_mind.lang import LANGUAGES, PROBLEM_WORDS, TITLES, is_rtl, set_language, t, tr
from nzeus_mind.rtl import mirror
from nzeus_mind.brain import BANDS
from nzeus_mind.colors import blend
from nzeus_mind.custom_gestures import Combo, TaughtGesture
from nzeus_mind.device import (ADDRESS_HINT, ADDRESS_NEEDED, HEADSETS, battery_warning, connection, find_bluetooth,
                               label, saved_address)
from nzeus_mind.keyboard import LAYOUTS
from nzeus_mind.paths import CALIBRATION_FILE
from nzeus_mind.pictograms import gesture_picture
from nzeus_mind.engine import JAW_CAL_SECONDS, RELAX_CAL_SECONDS, Engine
from nzeus_mind.gesture_board import BUILT_IN
from nzeus_mind.gestures import EYES_ON
from nzeus_mind.home_assistant import DEFAULT_URL as HA_URL
from nzeus_mind.jaw import THRESHOLD
from nzeus_mind.osc import DEFAULT_HOST, DEFAULT_PORT
from nzeus_mind.paths import FROZEN, load_settings, save_settings

# ---- the look: black ground, flat tiles, cyan = live / selected (NZEUS identity, Windows tile grammar) ----
BG = "#000000"
TILE = "#161b22"          # a resting tile
TILE_HI = "#202833"       # a tile under the mouse
FIELD = "#0d1117"         # inputs and drawing areas
LINE = "#30363d"
TEXT = "#ffffff"
DIM = "#9aa4ae"           # secondary text: 7:1 on black, 6:1 on a tile
CYAN = "#22d3ee"
CYAN_HI = "#67e8f9"
HEART = "#b91c1c"
GREEN = "#3fb950"
AMBER = "#f0a020"
RED = "#f85149"
PULSE_FAINT = "#e9a3a3"   # the pulse line on the heart tile while the beat isn't clear yet
CYAN_GLOW = "#0e3a44"     # the soft ring round the head dot
# the relax TILE runs magenta -> violet -> blue (the lights still go red -> blue): pure red next to the
# heart tile read as two hearts (critique 2026-11-27)
RELAX_TILE_STOPS = [(0.0, (200, 0, 160)), (0.5, (140, 0, 210)), (1.0, (0, 40, 255))]
VIOLET = "#a78bfa"
# the 4 brain-wave lanes: cyan, violet, white, slate (green / amber / red mean contact quality on the dots)
WAVE_COLS = [CYAN, VIOLET, TEXT, DIM]
QUALITY_COL = {"steady": GREEN, "busy": AMBER, "noisy": RED, "flat": RED}
WAVE_VIEW_S = 4.0       # seconds of brain wave on screen
WAVE_LAG = 0.25         # the waves run this far behind, so the headband's bursts never leave a gap at the end
WAVE_FRAME_MS = 25      # ~30 frames a second (Windows timers tick every 15.6 ms: 25 gives ~32): the waves glide instead of jumping (owner 2026-11-29: "it lagged")
LABEL_TO_KIND = {label(k): k for k in HEADSETS}     # the drop-down shows names, the code uses short keys

# what a gesture can do (shown in each gesture's drop-down; the last three ask for more)
PRESETS = ["off",
           "play / pause", "next track", "previous track", "mute",          # media keys
           "lights on / off", "beep",
           "pause / resume gestures", "open the keyboard"]                  # the app itself
PRESET_SPEC = {"play / pause": "play-pause", "next track": "next-track", "previous track": "prev-track",
               "mute": "mute", "lights on / off": "lights", "beep": "beep", "pause / resume gestures": "pause",
               "open the keyboard": "keyboard",
               "off": "none"}
RECORD, OPEN, TYPE = "record a shortcut…", "open an app or website…", "type text…"
ACTION_CHOICES = PRESETS + [RECORD, OPEN, TYPE]
GROUP_STARTS = ["play / pause", "lights on / off", "pause / resume gestures", RECORD]   # a line above each
# the 4 setup steps shown under the name until they're all done: (text, page it opens)
SETUP = [("connect", None), ("check the signal", "brain"), ("calibrate bite", "gestures"),
         ("calibrate relax", "relax")]

_FONTS = {}
UI_SCALE = 1.0          # set at start from the screen: a small laptop screen gets slightly smaller text


def font(size, kind="text", latin=False):
    """kind: 'light' for the big tile numbers and page titles, 'text', or 'bold'.
    Windows 11 names its fonts 'Segoe UI Variable ...', Windows 10 'Segoe UI ...': use what exists.
    In Arabic: Dubai (comes with Windows, has Arabic and English letters). latin=True keeps Segoe (the logo)."""
    lang = "ar" if is_rtl() and not latin else "en"
    if lang not in _FONTS:
        import tkinter.font
        have = set(tkinter.font.families())

        def pick(*names):
            return next((n for n in names if n in have), "TkDefaultFont")
        if lang == "ar":
            _FONTS["ar"] = {"light": pick("Dubai Light", "Dubai", "Segoe UI"), "text": pick("Dubai", "Segoe UI"),
                            "bold": pick("Dubai Medium", "Dubai", "Segoe UI")}
        else:
            _FONTS["en"] = {"light": pick("Segoe UI Variable Display Light", "Segoe UI Light", "Segoe UI"),
                            "text": pick("Segoe UI Variable Text", "Segoe UI", "Arial"),
                            "bold": pick("Segoe UI Variable Text Semibold", "Segoe UI Semibold", "Segoe UI")}
    if lang == "ar" and size >= 28:
        size *= 0.92                      # big Dubai titles stand taller than Segoe; body text stays full size
    if size <= 17:                        # (Arabic letter bodies are small: shrinking body text made it too
        size += 2                         #  small on the laptop, critique 2026-11-30) small text 2 pt bigger
    return (_FONTS[lang][kind], max(10 if lang == "ar" else 9, round(size * UI_SCALE)))


def hex_color(rgb):
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)


def gear_image(size=20, color=TEXT):
    """A gear drawn with Pillow (8 square teeth, a hole in the middle), smoothed by drawing it 4x and
    shrinking it. Drawn, not an emoji, so it matches the flat look."""
    import math
    from PIL import Image, ImageDraw
    k = 4
    big = size * k
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c, outer, inner, teeth = big / 2, big * 0.48, big * 0.36, 8
    pts = []
    for i in range(teeth * 2):                       # alternate: a tooth, a gap, a tooth...
        r = outer if i % 2 == 0 else inner
        mid = math.pi * 2 * i / (teeth * 2)
        for side in (-0.45, 0.45):
            a = mid + side * math.pi * 2 / (teeth * 2)
            pts.append((c + r * math.cos(a), c + r * math.sin(a)))
    d.polygon(pts, fill=color)
    hole = big * 0.16
    d.ellipse((c - hole, c - hole, c + hole, c + hole), fill=(0, 0, 0, 0))
    img = img.resize((size, size), Image.LANCZOS)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))


def lighten(hex_colour, k):
    """The colour mixed k of the way to white (a line that has to read on a dark panel)."""
    rgb = [int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(v + (255 - v) * k) for v in rgb)


def relax_tile_color(score):
    return hex_color(blend(score, RELAX_TILE_STOPS))


def ago(when):
    """'just now', '20 s ago', '3 min ago' or 'never'."""
    if not when:
        return t("never")
    s = time.time() - when
    return t("just now") if s < 3 else t("{n} s ago", n=f"{s:.0f}") if s < 60 else \
        t("{n} min ago", n=f"{s / 60:.0f}")


def keyboard_ready(widget, activate, ring=None):
    """Tab reaches it, Enter / Space use it, and a cyan ring shows where the keyboard focus is
    (half the audience may not use a mouse well). CTk widgets are tk Frames underneath."""
    ring = ring or widget
    tk.Frame.configure(widget, takefocus=1)
    tk.Frame.bind(widget, "<Return>", lambda e: activate())
    tk.Frame.bind(widget, "<space>", lambda e: activate())
    tk.Frame.bind(widget, "<FocusIn>", lambda e: ring.configure(border_width=2, border_color=CYAN), "+")
    tk.Frame.bind(widget, "<FocusOut>", lambda e: ring.configure(border_width=0), "+")
    return widget


def switch_ready(sw):
    """A switch's own border hides on its cyan track, so focus shows as a cyan label instead."""
    tk.Frame.configure(sw, takefocus=1)
    tk.Frame.bind(sw, "<Return>", lambda e: sw.toggle())
    tk.Frame.bind(sw, "<space>", lambda e: sw.toggle())
    tk.Frame.bind(sw, "<FocusIn>", lambda e: sw.configure(text_color=CYAN), "+")
    tk.Frame.bind(sw, "<FocusOut>", lambda e: sw.configure(text_color=TEXT), "+")


def grouped(menu):
    """Lines between the groups of an action menu (off | media keys | lights, beep | the app | the editors).
    customtkinter rebuilds the list now and then, so the lines go back in every time it does."""
    dm = menu._dropdown_menu
    rebuild = dm._add_menu_commands

    def with_lines():
        rebuild()
        starts = [dm._values.index(v) for v in GROUP_STARTS if v in dm._values]
        for i in sorted(starts, reverse=True):               # from the bottom up, so the places stay right
            dm.insert_separator(i)
    dm._add_menu_commands = with_lines
    with_lines()
    return menu


def button(parent, text, command, primary=False, **kw):
    b = ctk.CTkButton(parent, text=text, command=command, corner_radius=0, height=kw.pop("height", 40),
                      font=font(15, "bold" if primary else "text"), border_width=0,
                      fg_color=CYAN if primary else TILE_HI, hover_color=CYAN_HI if primary else LINE,
                      text_color=BG if primary else TEXT, **kw)
    return keyboard_ready(b, lambda: b.invoke())


def bite_step(e, now):
    """Where the bite calibration is: 'relax' (5 s still), 'bite' (one test bite), 'done' (green for 4 s),
    'missed' (no test bite came; amber for 6 s) or '' (not calibrating)."""
    if e.state == "calibrating" and e.cal_what == "jaw":
        return "relax"
    if e.bite_check_until > now:
        return "bite"
    if now - e.bite_ok_at < 4:
        return "done"
    if now - e.bite_missed_at < 6:
        return "missed"
    return ""


def enable(btn, on, primary=False):
    """A disabled button must look disabled: grey, not a bright button you can't press."""
    if on:
        btn.configure(state="normal", fg_color=CYAN if primary else TILE_HI, text_color=BG if primary else TEXT)
    else:
        btn.configure(state="disabled", fg_color=LINE, text_color_disabled=DIM)   # visible on black and on tiles


def option_menu(parent, values, command=None, width=260):
    m = ctk.CTkOptionMenu(parent, values=values, command=command, width=width, height=40, corner_radius=0,
                          font=font(15), dropdown_font=font(15), fg_color=TILE, button_color=TILE_HI,
                          button_hover_color=LINE, dropdown_fg_color=TILE, dropdown_hover_color=TILE_HI,
                          text_color=TEXT,
                          anchor="e" if is_rtl() else "w")    # Arabic words sit right, beside the arrow
    # an option menu has no border of its own: the ring is drawn by changing its colour
    tk.Frame.configure(m, takefocus=1)
    tk.Frame.bind(m, "<Return>", lambda e: m._open_dropdown_menu())
    tk.Frame.bind(m, "<space>", lambda e: m._open_dropdown_menu())
    tk.Frame.bind(m, "<FocusIn>", lambda e: m.configure(button_color=CYAN), "+")
    tk.Frame.bind(m, "<FocusOut>", lambda e: m.configure(button_color=TILE_HI), "+")
    return m


def entry(parent, width=260, placeholder=""):
    return ctk.CTkEntry(parent, width=width, height=40, corner_radius=0, font=font(15), fg_color=FIELD,
                        border_color=LINE, text_color=TEXT, placeholder_text=placeholder,
                        placeholder_text_color=DIM)


def wrap_to(tile, pad=36):
    """The text lines in a tile wrap to the tile's own width, whatever the window size."""
    def fit(e):
        # e.width is in screen pixels; a CTk label scales its wrap width itself (e.g. 150 % displays)
        width = e.width / ctk.ScalingTracker.get_widget_scaling(tile) - pad
        for w in tile.winfo_children():
            if isinstance(w, ctk.CTkLabel) and w.cget("wraplength"):
                w.configure(wraplength=max(160, int(width)))
    tile.bind("<Configure>", fit, add="+")


def back_arrow(parent, command, text="tiles"):
    """A drawn arrow + where it goes ('tiles', or 'gestures' from teach / combo); Esc does the same.
    A big target (170 x 48) that Tab can reach, for people who can't aim a mouse precisely."""
    row = ctk.CTkFrame(parent, fg_color=BG, corner_radius=0, width=170, height=48, border_width=0,
                       cursor="hand2")
    row.grid_propagate(False)
    row.pack_propagate(False)
    c = tk.Canvas(row, width=22, height=22, bg=BG, highlightthickness=0, cursor="hand2")
    if is_rtl():                              # Arabic reads right to left: "back" points right
        c.create_line(4, 11, 17, 11, fill=DIM, width=2)
        c.create_line(12, 5, 18, 11, 12, 17, fill=DIM, width=2)
    else:
        c.create_line(18, 11, 5, 11, fill=DIM, width=2)
        c.create_line(10, 5, 4, 11, 10, 17, fill=DIM, width=2)
    c.pack(side="left", padx=(14, 0))
    lab = ctk.CTkLabel(row, text=text, font=font(17), text_color=DIM, cursor="hand2")
    lab.pack(side="left", padx=(8, 0))

    def hover(on):
        row.configure(fg_color=TILE if on else BG)
        c.configure(bg=TILE if on else BG)
    for w in (row, c, lab):
        w.bind("<Button-1>", lambda e: command())
        w.bind("<Enter>", lambda e: hover(True))
        w.bind("<Leave>", lambda e: hover(False))
    keyboard_ready(row, command)
    return row


def settings_tile(parent, name, hint=""):
    """A tile with its control inside (no page behind it): .inner holds the control, top-left."""
    f = ctk.CTkFrame(parent, fg_color=TILE, corner_radius=0)
    f.grid_columnconfigure(0, weight=1)
    # the control's row never shrinks below the control (Arabic's taller words squashed the headset menu
    # into a sliver on the laptop, critique 2026-11-30); minsize is in screen pixels
    f.grid_rowconfigure(0, weight=1, minsize=int((40 + 32) * ctk.ScalingTracker.get_widget_scaling(f)))
    f.inner = ctk.CTkFrame(f, fg_color=TILE, corner_radius=0)
    f.inner.grid(row=0, column=0, sticky="nw", padx=16, pady=16)
    f.value = ctk.CTkLabel(f, text="", font=font(46 if not is_rtl() else 40, "light"), text_color=TEXT,
                           anchor="w")   # its state, big
    f.value.grid(row=1, column=0, sticky="w", padx=16)
    ctk.CTkLabel(f, text=name, font=font(34, "light"), text_color=TEXT, anchor="w").grid(row=2, column=0,
                                                                                         sticky="w", padx=16)
    ctk.CTkLabel(f, text=hint, font=font(13), text_color=DIM, anchor="w").grid(row=3, column=0, sticky="w",
                                                                              padx=16, pady=(0, 12))
    return f


class Tile(ctk.CTkFrame):
    """One live tile: a big value, a name and a small line under it. Click (or Enter when focused) opens its page."""

    def __init__(self, parent, name, on_open, color=TILE):
        super().__init__(parent, fg_color=color, corner_radius=0, border_width=2, border_color=color)
        mirror(self, 2)                # Arabic: the corner box (relax) moves to the left side
        self.color = color
        self.flash_until = 0.0
        self.hovered = False
        self.focused = False           # keyboard focus: the ring stays even when the mouse leaves
        self.list_mode = False         # small lines at the top instead of one big value
        self.big_font = font(46, "light")
        self.list_font = font(16)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.value = ctk.CTkLabel(self, text="", font=self.big_font, text_color=TEXT, anchor="sw", justify="left")
        self.value.grid(row=1, column=0, sticky="sw", padx=16)
        self.name = ctk.CTkLabel(self, text=name, font=font(34, "light"), text_color=TEXT, anchor="w")
        self.name.grid(row=2, column=0, sticky="w", padx=16)
        self.sub = ctk.CTkLabel(self, text="", font=font(13), text_color=DIM, anchor="w")
        self.sub.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 12))
        self.configure(cursor="hand2")
        self.bind_all_children(on_open)
        tk.Frame.configure(self, takefocus=1)
        tk.Frame.bind(self, "<Return>", lambda e: on_open())
        tk.Frame.bind(self, "<space>", lambda e: on_open())
        tk.Frame.bind(self, "<FocusIn>", lambda e: self._focus(self._has_focus()))
        tk.Frame.bind(self, "<FocusOut>", lambda e: self._focus(False))

    def bind_all_children(self, on_open, widget=None):
        widget = widget or self
        widget.bind("<Button-1>", lambda e: on_open())
        widget.bind("<Enter>", lambda e: self._hover(True))
        widget.bind("<Leave>", lambda e: self._hover(False))
        for child in widget.winfo_children():
            self.bind_all_children(on_open, child)

    def _hover(self, on):
        self.hovered = on
        self._ring()

    def _has_focus(self):
        try:
            return str(self.focus_get()) == str(self)
        except KeyError:                       # focus is in a pop-up Tk doesn't name (a drop-down list)
            return False

    def _focus(self, on):
        self.focused = on
        self._ring()

    def _ring(self):
        self.configure(border_color=CYAN if self.hovered or self.focused else self._face())

    def set_list(self, on):
        """List mode: a few small lines at the top-left (the gestures and what they do)."""
        if on == self.list_mode:
            return
        self.list_mode = on
        if on:
            self.value.configure(font=self.list_font, anchor="nw")
            self.value.grid_configure(row=0, sticky="nw", pady=(14, 0))
        else:
            self.value.configure(font=self.big_font, anchor="sw")
            self.value.grid_configure(row=1, sticky="sw", pady=0)

    def _face(self):
        return CYAN if time.time() < self.flash_until else self.color

    def flash(self):
        """The signature move: the tile floods cyan for a moment when its signal fires."""
        self.flash_until = time.time() + 0.6

    def show(self, value, sub="", color=None):
        if color:
            self.color = color
        face = self._face()
        on_cyan = face == CYAN
        self.configure(fg_color=face)
        if not (self.hovered or self.focused):
            self.configure(border_color=face)
        self.value.configure(text=value, text_color=BG if on_cyan else TEXT)
        self.name.configure(text_color=BG if on_cyan else TEXT)
        self.sub.configure(text=sub, text_color=BG if on_cyan else (TEXT if self.color not in (TILE,) else DIM))


class App(ctk.CTk):
    def __init__(self, headset, gestures_file=None, testing=False, engine=None, kb_proc=None):
        """engine / kb_proc: handed over when the window is rebuilt in another language, so the headset
        stays connected (and an open keyboard stays known)."""
        super().__init__()
        self.reload_language = None               # set when the language button asks for a rebuild
        self.mini = None                          # the always-on-top mini bar, when open
        self.seen_signal = False                  # setup step 2: you looked at the brain page while connected
        self._strip_state = None                  # what the step strip / pause button show now (redraw on change)
        self._pause_state = None
        self.kb_proc = kb_proc                    # the hands-free keyboard, while it's open
        self.kb_opening = False                   # Open was clicked; its window isn't started yet
        self.kb_took = False                      # it took the headset from us: connect again when it closes
        ctk.set_appearance_mode("dark")
        self.testing = testing                    # screenshot runs never change your saved settings
        self.engine = engine or Engine(gestures_file)
        if not testing and engine is None:
            self.engine.calibration_file = CALIBRATION_FILE      # bite + relax calibration kept between runs
        self.title("NZEUS Mind")
        # fit the window to this screen, and never let it stretch the tiles into strips: on a 5120-wide
        # ultrawide a maximised window made 600-px-wide tiles with tiny text (owner, 2026-11-27)
        global UI_SCALE
        scale = ctk.ScalingTracker.get_window_scaling(self)
        sw, sh = self.winfo_screenwidth() / scale, self.winfo_screenheight() / scale
        w, h = min(1320, int(sw * 0.92)), min(900, int(sh * 0.86))
        UI_SCALE = max(0.75, min(1.0, w / 1320, h / 900))
        self.geometry(f"{w}x{h}+{int((sw - w) / 2)}+{max(0, int((sh - h) / 2) - 20)}")
        self.minsize(min(w, 960), min(h, 640))
        self.maxsize(max(w, 1600), max(h, 1040))      # maximising stops here instead of filling an ultrawide
        self.configure(fg_color=BG)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        # what the app just said (it used to go only to the log): dim for news, amber for problems
        self.note = ctk.CTkLabel(self, text="", font=font(15), text_color=DIM, anchor="w", height=30)
        self.note.grid(row=2, column=0, sticky="ew", padx=48, pady=(0, 8))
        self.note_until = 0.0

        # calibration banner: shown above every page while you're asked to do something
        self.banner = ctk.CTkLabel(self, text="", font=font(20, "bold"), fg_color=AMBER, text_color=BG,
                                   corner_radius=0, height=52)
        self.banner_cancel = button(self.banner, "Cancel  (Esc)", self.engine_cancel, width=140, height=40)
        self.banner_cancel.place(relx=1.0, rely=0.5, x=-16, anchor="e")
        self.banner_look = None                   # (text, colour, cancel shown?) the banner shows now
        self.pages = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.pages.grid(row=1, column=0, sticky="nsew")
        self.pages.grid_columnconfigure(0, weight=1)
        self.pages.grid_rowconfigure(0, weight=1)
        self.page = {}
        self.current = "home"
        self.log_lines = []
        from collections import deque
        self.head_hist = deque(maxlen=90)          # (time, sideways, forward) for the teach trace
        self.trace = None
        self.relax_hist = deque(maxlen=400)        # (time, relax level) for the relax page's 2-minute graph

        self._home(headset)
        self._brain_page()
        self._gestures_page()
        self._teach_page()
        self._combo_page()
        self._relax_page()
        self._heart_page()
        self._keyboard_page()
        self._send_page()
        self._lights_page()
        self._log_page()
        self._help_page()
        self._settings_page(headset)
        self.show("home")

        self.bind("<Escape>", lambda e: self._back())
        self.bind("<Key-f>", lambda e: self._mark("false_click"))
        self.bind("<Key-m>", lambda e: self._mark("missed"))
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._refresh)
        self.wave_end = None                # the time at the right edge of the waves (moves at real speed)
        self.wave_frame_at = time.time()
        self.after(WAVE_FRAME_MS, self._animate_brain)

    # ================= pages =================

    def _new_page(self, key, title=None, accent=None, back="home"):
        """A page: the back arrow and a big two-colour title, then its own content frame."""
        page = ctk.CTkFrame(self.pages, fg_color=BG, corner_radius=0)
        page.grid(row=0, column=0, sticky="nsew")
        page.grid_columnconfigure(0, weight=1)
        self.page[key] = page
        if title is None:
            return page
        if is_rtl():                               # Arabic titles put their words in another order
            title, accent = TITLES.get((title, accent or ""), (title, accent))
        back_arrow(page, lambda: self.show(back), "tiles" if back == "home" else back
                   ).grid(row=0, column=0, sticky="w", padx=34, pady=(18, 0))
        head = ctk.CTkFrame(page, fg_color=BG)
        head.grid(row=1, column=0, sticky="w", padx=44, pady=(0, 18))
        if title:
            ctk.CTkLabel(head, text=title, font=font(64, "light"), text_color=TEXT).pack(side="left")
        if accent:
            ctk.CTkLabel(head, text=(" " if title else "") + accent, font=font(64, "light"),
                         text_color=CYAN).pack(side="left")
        body = ctk.CTkFrame(page, fg_color=BG)
        body.grid(row=2, column=0, sticky="nsew", padx=48, pady=(0, 32))
        page.grid_rowconfigure(2, weight=1)
        page.body = body
        return page

    def show(self, key):
        self.current = key
        self.page[key].tkraise()
        self.focus_set()
        if key == "lights" and self.engine.lights is None:
            self.engine.find_lights()               # the first time: look for lights straight away

    BACK = {"teach": "gestures", "combo": "gestures", "send": "settings", "lights": "settings", "log": "settings",
            "help": "settings"}

    def _back(self):
        """Esc: cancels a calibration first; otherwise teach and combo go back to gestures, the pages inside
        settings to settings, the rest home."""
        if self.engine.state == "calibrating":
            self.engine_cancel()
            return
        self.show(self.BACK.get(self.current, "home"))

    def engine_cancel(self):
        self.engine.cancel_calibration()

    # ---------- home: the tile wall ----------
    def _home(self, headset):
        page = self._new_page("home")
        page.grid_rowconfigure(1, weight=1)
        top = mirror(ctk.CTkFrame(page, fg_color=BG), 3)
        top.grid(row=0, column=0, sticky="ew", padx=44, pady=(22, 18))
        top.grid_columnconfigure(1, weight=1)
        name = ctk.CTkFrame(top, fg_color=BG)
        name.grid(row=0, column=0, sticky="w")
        # the logo reads left to right in both languages
        name_l = ctk.CTkLabel(name, text="nzeus", font=font(76, "light", latin=True), text_color=TEXT)
        name_r = ctk.CTkLabel(name, text=" mind", font=font(76, "light", latin=True), text_color=CYAN)
        name_l.pack(side="right" if is_rtl() else "left")     # (in Arabic, "left" would be swapped to right)
        name_r.pack(side="right" if is_rtl() else "left")
        # the language, first thing on the first screen: it names the OTHER language, in that language
        other = "en" if is_rtl() else "ar"
        self.lang_btn = button(top, LANGUAGES[other], lambda: self._switch_language(other), width=120, height=40)
        self.lang_btn.configure(font=font(16, latin=True) if other == "en" else
                                ("Dubai Medium", max(9, round(17 * UI_SCALE))))
        self.lang_btn.grid(row=0, column=2, sticky="ne", pady=(12, 0))
        status = ctk.CTkFrame(top, fg_color=BG)
        # full width: the words on the left, heart + Disconnect on the right, lined up over Settings (owner
        # 2026-11-29: floating in the middle they "felt weird")
        status.grid(row=1, column=0, columnspan=3, sticky="ew", padx=(4, 0))
        self._status_line(status)
        # under them: the setup steps (left, until all done) and pause / mini bar (right)
        self.step_strip = ctk.CTkFrame(top, fg_color=BG)
        self.step_strip.grid(row=2, column=0, columnspan=2, sticky="w", pady=(14, 0))
        self._setup_steps(self.step_strip)
        # one row of tools: [Pause gestures] Mini bar  Settings
        tools = ctk.CTkFrame(top, fg_color=BG)
        tools.grid(row=2, column=2, sticky="e", pady=(14, 0))
        self.pause_btn = button(tools, "Pause gestures", self._toggle_pause, width=190)
        self.mini_btn = button(tools, "Mini bar", self._open_mini, width=120)
        self.settings_btn = button(tools, " Settings", lambda: self.show("settings"), width=140, image=gear_image(),
                                   compound="left")
        self._tools_state = None
        self._arrange_tools(False, False)

        # the tile wall: 6 columns x 2 rows: brain (left, both rows), gestures and keyboard (right)
        wall = mirror(ctk.CTkFrame(page, fg_color=BG), 6)          # Arabic: the brain tile on the right
        wall.grid(row=1, column=0, sticky="nsew", padx=(44, 34), pady=(0, 18))
        for c in range(6):
            wall.grid_columnconfigure(c, weight=1, uniform="tile")
        for r in range(2):
            wall.grid_rowconfigure(r, weight=1, uniform="row")
        self.wall = wall
        g = 10                                            # gap between tiles

        def place(tile, r, c, rs=1, cs=1):
            tile.grid(row=r, column=c, rowspan=rs, columnspan=cs, sticky="nsew", padx=(0, g), pady=(0, g))
            tile.grid_propagate(False)
            return tile

        # brain: live waves + bands, drawn on a canvas inside the tile
        self.t_brain = place(Tile(wall, "brain", lambda: self.show("brain"), color=FIELD), 0, 0, 2, 3)
        self.t_brain.value.grid_remove()
        self.brain_canvas = tk.Canvas(self.t_brain, bg=FIELD, highlightthickness=0, cursor="hand2")
        self.brain_canvas.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=14, pady=(14, 4))
        self.brain_canvas.bind("<Button-1>", lambda e: self.show("brain"))
        # while disconnected, the biggest tile holds the one thing to do first
        self.brain_connect = button(self.t_brain, "Connect the headset", self._toggle_connect, primary=True,
                                    width=260, height=56)
        # why the last try failed, right under the button you'll press again (+ a way to pick another headset)
        self.brain_error = ctk.CTkFrame(self.t_brain, fg_color=FIELD, corner_radius=0)
        self.brain_error_text = ctk.CTkLabel(self.brain_error, text="", font=font(16), text_color=AMBER,
                                             wraplength=520, justify="center")
        self.brain_error_text.pack()
        button(self.brain_error, "Change headset", lambda: self.show("settings"), width=170, height=40
               ).pack(pady=(12, 0))
        # relax lives on the brain tile (it IS your alpha waves): a colour square + "relax 62%"; click = relax page
        self.relax_box = ctk.CTkFrame(self.t_brain, fg_color=FIELD, cursor="hand2", corner_radius=0,
                                      border_width=0)
        self.relax_box.grid(row=2, column=1, rowspan=2, sticky="se", padx=16, pady=(0, 12))
        self.relax_swatch = tk.Canvas(self.relax_box, width=26, height=26, bg=FIELD, highlightthickness=0,
                                      cursor="hand2")
        self.relax_swatch.pack(side="left", padx=(6, 12), pady=6)
        self.relax_label = ctk.CTkLabel(self.relax_box, text="", font=font(34, "light"), text_color=TEXT,
                                        cursor="hand2")
        self.relax_label.pack(side="left", padx=(0, 8), pady=5)
        for w in (self.relax_box, self.relax_swatch, self.relax_label):
            w.bind("<Button-1>", lambda e: self.show("relax"))
        keyboard_ready(self.relax_box, lambda: self.show("relax"))
        self._relax_shown = None
        self.t_gest = place(Tile(wall, "gestures", lambda: self.show("gestures")), 0, 3, 1, 3)
        self.t_gest.value.grid_remove()
        self.cards_canvas = tk.Canvas(self.t_gest, bg=TILE, highlightthickness=0, cursor="hand2")
        self.cards_canvas.grid(row=0, column=0, sticky="nsew", padx=16, pady=(16, 8))
        self.cards_canvas.bind("<Button-1>", lambda e: self.show("gestures"))
        self.cards_canvas.bind("<Enter>", lambda e: self.t_gest._hover(True))
        self.cards_canvas.bind("<Leave>", lambda e: self.t_gest._hover(False))
        self._cards_drawn = None
        self._pictures = {}                    # (gesture, size, colour) -> picture (Tk needs us to keep them)
        self.t_keys = place(Tile(wall, "hands-free keyboard", lambda: self.show("keyboard")), 1, 3, 1, 3)
        self.t_keys.value.grid_remove()
        self.keys_canvas = tk.Canvas(self.t_keys, bg=TILE, highlightthickness=0, cursor="hand2")
        self.keys_canvas.grid(row=0, column=0, sticky="nsew", padx=16, pady=(16, 8))
        self.keys_canvas.bind("<Button-1>", lambda e: self.show("keyboard"))
        self._keys_drawn = None
        # the picture shows the keys of the app's language (owner: English keys); None = swap every 5 s
        self.keys_lang = "ar" if is_rtl() else "en"


    def _status_line(self, parent, bg=BG):
        self.status_dot = tk.Canvas(parent, width=12, height=12, bg=bg, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(0, 8))
        # the words live in a box of fixed width: whatever they say, the heart and Disconnect stay put
        self.status_box = ctk.CTkFrame(parent, fg_color=bg, corner_radius=0, width=int(760 * UI_SCALE), height=46)
        self.status_box.pack_propagate(False)
        self.status_box.pack(side="left")
        self.status = ctk.CTkLabel(self.status_box, text="", font=font(16), text_color=DIM, anchor="w")
        self.status.pack(side="left")
        self.pause_note = ctk.CTkLabel(self.status_box, text="gestures paused", font=font(16), text_color=AMBER)
        self.pause_shown = False
        # heart rate lives up here: a small drawn heart that beats at your rate + the bpm; click = heart page
        self.hr_box = ctk.CTkFrame(parent, fg_color=bg, cursor="hand2", corner_radius=0, border_width=0)
        self.hr_heart = tk.Canvas(self.hr_box, width=24, height=22, bg=bg, highlightthickness=0, cursor="hand2")
        self.hr_heart.pack(side="left", padx=(6, 6), pady=4)
        self.hr_text = ctk.CTkLabel(self.hr_box, text="", font=font(16), text_color=TEXT, cursor="hand2")
        self.hr_text.pack(side="left", padx=(0, 6), pady=4)
        for w in (self.hr_box, self.hr_heart, self.hr_text):
            w.bind("<Button-1>", lambda e: self.show("heart"))
        keyboard_ready(self.hr_box, lambda: self.show("heart"))
        self.hr_shown = False
        # Connect / Disconnect at the right end of the line, in a slot that keeps the line the same height with
        # or without it (the header used to jump when you connected)
        self.conn_slot = ctk.CTkFrame(parent, fg_color=bg, width=1, height=46, corner_radius=0)
        self.conn_slot.pack(side="right")
        self.connect_btn = button(self.conn_slot, "Connect", self._toggle_connect, width=130, height=40)

    def _show_heart(self, connected, now):
        """Heart up top: hidden without a heart sensor; grey '--' while the pulse isn't clear."""
        e = self.engine
        want = connected and e.has_heart
        if want != self.hr_shown:
            self.hr_shown = want
            # (packed after the slot, so it sits just left of Disconnect)
            self.hr_box.pack(side="right", padx=(0, 22), after=self.conn_slot) if want else self.hr_box.pack_forget()
        if not want:
            return
        c = self.hr_heart
        c.delete("all")
        beat = bool(e.heart) and (now % (60 / e.heart)) < 0.16      # a short "thump" once per beat
        k = 1.0 if beat else 0.8
        cx, cy = 12, 11
        col = HEART if e.heart else LINE

        def pt(x, y):                                            # heart drawn round its centre, scaled
            return cx + (x - 12) * k, cy + (y - 11) * k
        c.create_oval(*pt(2, 2), *pt(12.5, 12.5), fill=col, outline="")
        c.create_oval(*pt(11.5, 2), *pt(22, 12.5), fill=col, outline="")
        c.create_polygon(*pt(2.6, 9.5), *pt(12, 20.5), *pt(21.4, 9.5), fill=col, outline="")
        self.hr_text.configure(text=t("{n} bpm", n=f"{e.heart:.0f}") if e.heart else "-- bpm",
                               text_color=TEXT if e.heart else DIM)

    def _settings_page(self, headset):
        """Everything you set once, as a wall of tiles like home: headset and start on top; lights, send to
        apps, log and how to use below. A tile you use in place holds its control; the others open a page."""
        page = self._new_page("settings", "", "settings")
        body = mirror(page.body, 6)
        for c in range(6):
            body.grid_columnconfigure(c, weight=1, uniform="set")
        for r in range(2):
            body.grid_rowconfigure(r, weight=1, uniform="setrow")
        g = 10

        def put(tile, r, c, cs):
            tile.grid(row=r, column=c, columnspan=cs, sticky="nsew", padx=(0, g), pady=(0, g))
            tile.grid_propagate(False)
            return tile

        # headset: which one, and its address when it needs one
        tile = self.s_headset = put(settings_tile(body, "headset", "the one you wear · Bluetooth ones are found "
                                                                   "by themselves"), 0, 0, 3)
        conn = mirror(ctk.CTkFrame(tile.inner, fg_color=TILE), 3)
        conn.pack(anchor="w")
        self.headset = option_menu(conn, list(LABEL_TO_KIND), lambda _: self._headset_changed(), width=300)
        self.headset.configure(fg_color=FIELD)
        self.headset.set(label(headset))
        self.headset.grid(row=0, column=0)
        self.address = entry(conn, width=230)
        self.address.grid(row=0, column=1, padx=(8, 0))
        self.find_btn = button(conn, "Find", self._find, width=80)
        self.find_btn.grid(row=0, column=2, padx=(8, 0))
        self._headset_changed()

        # start: hands-free start
        tile = self.s_start = put(settings_tile(body, "start", "for hands-free use: a helper turns this on once"),
                                  0, 3, 3)
        self.auto_connect = ctk.CTkSwitch(tile.inner, text="Connect by itself when the app starts", font=font(16),
                                          progress_color=CYAN, command=self._toggle_auto_connect,
                                          switch_width=52, switch_height=26)
        self.auto_connect.pack(anchor="w")
        switch_ready(self.auto_connect)
        if load_settings().get("connect_on_start"):
            self.auto_connect.select()

        # the pages behind settings, as tiles you open
        self.t_lights = put(Tile(body, "lights", lambda: self.show("lights")), 1, 0, 2)
        self.t_lights.show("off", "any brand: Govee, WiZ, LIFX, Hue, Home Assistant")
        self.t_send = put(Tile(body, "send to apps", lambda: self.show("send")), 1, 2, 2)
        self.t_send.show("off", "OSC to TouchDesigner, Unity, Max…")
        put(Tile(body, "log", lambda: self.show("log")), 1, 4, 1).show("", "what happened")
        put(Tile(body, "how to use", lambda: self.show("help")), 1, 5, 1).show("", "5 steps")

    def _toggle_auto_connect(self):
        if not self.testing:
            settings = load_settings()
            settings["connect_on_start"] = bool(self.auto_connect.get())
            save_settings(settings)

    def _setup_steps(self, parent):
        """4 flat cells: done (green), next (cyan), later (grey). Each opens the page where you do it."""
        self.step_cells = []
        for i, (text, page) in enumerate(SETUP):
            go = (lambda p=page: self.show(p)) if page else self._toggle_connect
            cell = button(parent, f"   {i + 1}  {t(text)}   ", go, height=40, width=60)
            cell.pack(side="left", padx=(0, 6))
            self.step_cells.append(cell)

    def _update_steps(self, connected):
        e = self.engine
        quality = e.quality                       # (one copy: the engine thread may clear it any moment)
        if connected and self.current == "brain" and quality:
            self.seen_signal = True
        steady = bool(quality) and sum(q == "steady" for q in quality) >= len(quality) / 2
        kept_jaw, kept_relax = e.kept(self._kind())
        done = [connected, connected and (self.seen_signal or steady), (e.jaw or kept_jaw) is not None,
                (e.relax or kept_relax) is not None]
        busy = self._kb_busy()
        state = tuple(done) + (busy,)
        if state == self._strip_state:
            return
        self._strip_state = state
        if all(done) or busy:
            self.step_strip.grid_remove()           # set up: the strip steps aside
            return
        self.step_strip.grid()
        first = done.index(False)
        for i, (cell, ok) in enumerate(zip(self.step_cells, done)):
            text = f"   {i + 1}  {t(SETUP[i][0])}"
            if ok:
                cell.configure(text=text + f"  · {t('done')}   ", fg_color=BG, hover_color=TILE, text_color=GREEN)
            elif i == first and i > 0:
                cell.configure(text=text + "   ", fg_color=CYAN, hover_color=CYAN_HI, text_color=BG)
            else:
                cell.configure(text=text + "   ", fg_color=TILE, hover_color=TILE_HI, text_color=DIM)

    def _arrange_tools(self, show_connect, show_pause):
        """Connect hides while the brain tile's big Connect shows; Pause while there's nothing to pause."""
        state = (show_connect, show_pause)
        if state == self._tools_state:
            return
        self._tools_state = state
        self.connect_btn.pack(pady=3) if show_connect else self.connect_btn.pack_forget()
        for b in (self.pause_btn, self.mini_btn, self.settings_btn):
            b.pack_forget()
        for i, b in enumerate(([self.pause_btn] if show_pause else []) + [self.mini_btn, self.settings_btn]):
            b.pack(side="left", padx=(0 if i == 0 else 8, 0))

    PROBLEM_WORDS = PROBLEM_WORDS              # (in both languages: lang.py)

    def _show_note(self, text, now):
        """Show what the app just said along the bottom for 6 s; amber when something went wrong."""
        problem = any(w in text.lower() for w in self.PROBLEM_WORDS)
        self.note.configure(text=text, text_color=AMBER if problem else DIM)
        self.note_until = now + (10 if problem else 6)

    def _toggle_pause(self):
        self._set_gestures(not self.engine.gestures_enabled)

    def _set_gestures(self, on):
        """One switch for every gesture (also on the gestures page and the mini bar): a kill switch you
        can always reach."""
        self.engine.gestures_enabled = on
        self.gest_switch.select() if on else self.gest_switch.deselect()
        self.engine.say(t("Gestures on.") if on else t("Gestures paused: nothing fires until you resume."))

    def _show_pause(self):
        paused = not self.engine.gestures_enabled
        if paused == self._pause_state:
            return
        self._pause_state = paused
        self.gest_switch.deselect() if paused else self.gest_switch.select()
        for b in [self.pause_btn] + ([self.m_pause] if self.mini is not None and self.mini.winfo_exists() else []):
            short = b is not self.pause_btn
            b.configure(text=("Resume" if short else "Resume gestures") if paused else
                        ("Pause" if short else "Pause gestures"),
                        fg_color=AMBER if paused else TILE_HI, hover_color=AMBER if paused else LINE,
                        text_color=BG if paused else TEXT)

    # ---------- mini bar ----------
    def _open_mini(self):
        """The live tiles in a slim window that stays on top of every other app while you work; the main
        window steps aside until you open it again (or click a mini tile to open its page)."""
        if self.mini is not None and self.mini.winfo_exists():
            self.mini.lift()
            return
        m = ctk.CTkToplevel(self)
        m.title("NZEUS Mind")
        m.configure(fg_color=BG)
        m.attributes("-topmost", True)
        m.resizable(False, False)
        scale = ctk.ScalingTracker.get_window_scaling(self)
        sw = self.winfo_screenwidth() / scale
        w, h = 860, 112
        m.geometry(f"{w}x{h}+{int(sw - w - 40)}+40")
        row = mirror(ctk.CTkFrame(m, fg_color=BG), 4)
        row.pack(fill="both", expand=True, padx=8, pady=8)
        row.grid_rowconfigure(0, weight=1)
        for c, weight in enumerate((2, 1, 1)):
            row.grid_columnconfigure(c, weight=weight, uniform="mini")
        self.m_gest = Tile(row, "", lambda: self._from_mini("gestures"))
        self.m_relax = Tile(row, "", lambda: self._from_mini("relax"))
        self.m_heart = Tile(row, "", lambda: self._from_mini("heart"), color=HEART)
        for c, t in enumerate((self.m_gest, self.m_relax, self.m_heart)):
            t.grid(row=0, column=c, sticky="nsew", padx=(0, 8))
            t.grid_propagate(False)
            t.name.grid_remove()                       # the small line under the number says what it is
            t.big_font, t.list_font = font(30, "light"), font(13)
            t.value.configure(font=t.big_font)
            t.value.grid_configure(padx=12)
            t.sub.grid_configure(padx=12, pady=(0, 8))
        ctl = ctk.CTkFrame(row, fg_color=BG)
        ctl.grid(row=0, column=3, sticky="ns")
        self.m_pause = button(ctl, "Pause", self._toggle_pause, width=130, height=44)
        self.m_pause.pack(pady=(0, 8))
        button(ctl, "Open", self._close_mini, width=130, height=44).pack()
        m.protocol("WM_DELETE_WINDOW", self._close_mini)
        m.bind("<Escape>", lambda e: self._close_mini())
        self.mini = m
        self._pause_state = None                       # draw the mini bar's pause button too
        self.iconify()

    def _close_mini(self):
        if self.mini is not None and self.mini.winfo_exists():
            self.mini.destroy()
        self.mini = None
        self._pause_state = None
        self.deiconify()
        self.lift()

    def _from_mini(self, page):
        self._close_mini()
        self.show(page)

    def _show_relax(self, connected):
        """The relax corner of the brain tile: a colour square and 'relax 62%'; hidden until connected."""
        e = self.engine
        if not connected:
            state = None
        elif e.relax is None:
            state = ("relax: calibrate", None)
        elif e.relax_score is None or not e.bands:
            state = ("relax --", None)
        else:
            state = (t("relax {n}%", n=f"{e.relax_score * 100:.0f}"), relax_tile_color(e.relax_score))
        if state == self._relax_shown:
            return
        self._relax_shown = state
        if state is None:
            self.relax_box.grid_remove()
            return
        self.relax_box.grid()
        text, col = state
        self.relax_label.configure(text=text, text_color=TEXT if col else DIM)
        self.relax_swatch.delete("all")
        if col:
            self.relax_swatch.create_rectangle(0, 0, 26, 26, fill=col, outline="")
        self.relax_swatch.configure(width=26 if col else 1)

    def _gesture_tile(self, tile, connected, now, mini=False):
        """The last gesture AND what it did ('nod' / '-> play / pause · just now'): cause and effect."""
        e = self.engine
        g, when = e.last_gesture
        if g and now - when < 0.4 and e.board.specs.get(g, "none") != "none":     # only when it did something
            tile.flash()
        if not e.gestures_enabled:
            tile.set_list(False)
            pg = e.pause_gesture()
            tile.show("paused", t("{g} to resume", g=e.board.label(pg)) if pg else "nothing fires · press Resume")
        elif connected and e.fired and now - e.fired[-1][0] < 10:
            ft, gl, what, app = e.fired[-1]
            tile.set_list(False)
            tile.show(gl, (t("→ {what} in {app}", what=what, app=app) if app else t("→ {what}", what=what))
                      + f" · {ago(ft)}")
        else:
            # nothing just fired: show what each gesture does, so you don't have to remember it
            mapped = [t("{g} → {what}", g=lab, what=what) for _, lab, _, _, what in e.board.rows() if what != "off"]
            room = 2 if mini else 5
            lines = mapped[:room] + ([t("+ {n} more", n=len(mapped) - room)] if len(mapped) > room else [])
            tile.set_list(True)
            last = self._last_fired(e) if e.fired else ""
            tile.show("\n".join(lines) or "nothing set yet: pick what each gesture does",
                      "gestures" if mini else (last if connected else ""))

    @staticmethod
    def _last_fired(e):
        """'last: nod → play / pause in Spotify · 20 s ago' (the newest gesture that did something)."""
        ft, gl, what, app = e.fired[-1]
        if app:
            return t("last: {g} → {what} in {app} · {ago}", g=gl, what=what, app=app, ago=ago(ft))
        return t("last: {g} → {what} · {ago}", g=gl, what=what, ago=ago(ft))

    def _gesture_cards(self, connected, now):
        """One card per built-in gesture (+ one for yours): its picture, its name, what it does.
        On = bright; set to nothing = dim "off"; a card floods cyan for a moment when it fires."""
        e = self.engine
        paused = not e.gestures_enabled
        last = ""
        pause_g = e.pause_gesture()
        if paused:
            last = (t("paused · {g} to resume", g=e.board.label(pause_g)) if pause_g else
                    "paused · nothing fires · press Resume gestures")
        elif connected and e.fired:
            last = self._last_fired(e)
        self.t_gest.show("", last)
        rows = e.board.rows()
        built = [(n, lab, what) for n, lab, _, kind, what in rows if kind == "built in"]
        yours = [n for n, _, _, kind, _ in rows if kind != "built in"]
        cards = [(n, lab, what, bool(e.board.last.get(n)) and now - e.board.last[n] < 0.6) for n, lab, what in built]
        if yours:
            mine_on = any(now - e.board.last.get(n, 0) < 0.6 for n in yours)
            cards.append(("yours", t("+{n} yours", n=len(yours)), "taught + combos", mine_on))
        c = self.cards_canvas
        w, h = c.winfo_width(), c.winfo_height()
        key = (w, h, paused, connected, tuple(cards))
        if key == self._cards_drawn or w < 60 or h < 40:
            return
        self._cards_drawn = key
        c.delete("all")
        cols = 3 if len(cards) <= 6 else 4
        rows_n = (len(cards) + cols - 1) // cols
        gap = 8
        cw, ch = (w - gap * (cols - 1)) / cols, (h - gap * (rows_n - 1)) / rows_n
        icon = min(ch * 0.72, cw * 0.38)
        rtl_ = is_rtl()                  # Arabic: the first card on the right, the figure right of its words
        for i, (name, lab, what, fired) in enumerate(cards):
            x0, y0 = (i % cols) * (cw + gap), (i // cols) * (ch + gap)
            if rtl_:
                x0 = w - cw - x0
            on = what != "off" and (not paused or name == pause_g)     # paused: only pause / resume works
            acts = what != "off"
            bg = (CYAN if acts else LINE) if fired else (TILE_HI if on else FIELD)
            fg = (BG if acts else TEXT) if fired else (TEXT if on else LINE)
            c.create_rectangle(x0, y0, x0 + cw, y0 + ch, fill=bg, outline="")
            ix, iy = x0 + ch * 0.14, y0 + (ch - icon) / 2
            if rtl_:
                ix = x0 + cw - ch * 0.14 - icon
            if name == "yours":
                c.create_text(ix + icon / 2, iy + icon / 2, text="+", fill=fg, font=font(int(icon * 0.5), "light"))
            else:
                key = (name, int(icon), fg)
                if key not in self._pictures:
                    from PIL import ImageTk
                    self._pictures[key] = ImageTk.PhotoImage(gesture_picture(name, int(icon), fg))
                c.create_image(ix, iy, image=self._pictures[key], anchor="nw")
            tx = ix + icon + ch * 0.16
            room = x0 + cw - tx - 10
            if rtl_:
                tx = ix - ch * 0.16
                room = tx - x0 - 10
            small = font(max(10, int(icon * 0.16)))       # (floors raised: critique 2026-11-30, too small)
            short = tr({"pause / resume gestures": "resume" if paused else "pause all",
                        "open the keyboard": "keyboard"}.get(what, what))     # (translated before it's cut)
            measure = tkfont.Font(family=small[0], size=small[1]).measure
            while len(short) > 3 and measure(short) > room:                    # cut it to fit the card
                short = short[:-2] + "…"
            # the name sits on the card's middle line, what it does hangs under it: a fixed gap between the
            # two, whatever the font (Arabic's taller letters made them touch, critique 2026-11-30)
            side = "e" if rtl_ else "w"
            mid = y0 + ch * 0.53
            c.create_text(tx, mid - 1, text=lab, anchor="s" + side, fill=fg if fired else (TEXT if on else DIM),
                          font=font(max(11, int(icon * 0.2))))
            c.create_text(tx, mid + 3, text=short, anchor="n" + side,
                          fill=fg if fired else ((CYAN_HI if connected else TEXT) if on else DIM), font=small)

    def _draw_cards(self, c, cards, cols):
        """Big cards on a canvas, like the gestures tile: a solid figure (or none), a name and a line under it.
        cards = [(picture name or None, title, line under it, line in cyan?)]. Redrawn when the canvas resizes."""
        w, h = c.winfo_width(), c.winfo_height()
        if w < 80 or h < 60:
            return
        c.delete("all")
        rows_n = (len(cards) + cols - 1) // cols
        gap = 10
        cw, ch = (w - gap * (cols - 1)) / cols, (h - gap * (rows_n - 1)) / rows_n
        icon = int(min(ch * 0.62, cw * 0.32))
        rtl_ = is_rtl()                  # Arabic: the first card on the right, the figure right of its words
        for i, (pic, title, sub, hot) in enumerate(cards):
            x0, y0 = (i % cols) * (cw + gap), (i // cols) * (ch + gap)
            if rtl_:
                x0 = w - cw - x0
            c.create_rectangle(x0, y0, x0 + cw, y0 + ch, fill=TILE, outline="")
            tx = x0 + cw - 20 if rtl_ else x0 + 20
            if pic:
                key = (pic, icon, TEXT)
                if key not in self._pictures:
                    from PIL import ImageTk
                    self._pictures[key] = ImageTk.PhotoImage(gesture_picture(pic, icon, TEXT))
                px = x0 + cw - 18 - icon if rtl_ else x0 + 18
                c.create_image(px, y0 + (ch - icon) / 2, image=self._pictures[key], anchor="nw")
                tx = px - 18 if rtl_ else px + icon + 18
            room = (tx - x0 if rtl_ else x0 + cw - tx) - 14
            c.create_text(tx, y0 + ch * 0.42, text=title, anchor="se" if rtl_ else "sw", fill=TEXT, width=room,
                          font=font(max(18, min(34, int(ch * 0.13))), "light"))
            c.create_text(tx, y0 + ch * 0.48, text=sub, anchor="ne" if rtl_ else "nw", fill=CYAN_HI if hot else DIM,
                          width=room, font=font(16))

    def _headset_changed(self):
        """Show the address box and Find only when this headset uses them."""
        kind = self._kind()
        how = connection(kind)
        self.address.delete(0, "end")
        self.find_btn.grid() if how == "mac" else self.find_btn.grid_remove()
        if how == "none":
            self.address.grid_remove()
            return
        self.address.grid()
        self.address.configure(placeholder_text=t(ADDRESS_HINT[how]))
        if saved_address(kind):
            self.address.insert(0, saved_address(kind))
        else:
            self.focus()                      # let the grey hint show

    def _kind(self):
        return LABEL_TO_KIND[self.headset.get()]

    # ---------- brain ----------
    def _brain_page(self):
        page = self._new_page("brain", "", "brain")
        body = page.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self.brain_big = tk.Canvas(body, bg=FIELD, highlightthickness=0)
        self.brain_big.grid(row=0, column=0, sticky="nsew")
        ctk.CTkLabel(body, text="Bands are how fast the waves are. alpha (8-13 per second) rises when you relax with "
                                "eyes closed; gamma on a forehead headset is mostly muscle. A sensor dot turns amber or "
                                "red when its signal is noisy: press it on so it touches your skin.",
                     font=font(15), text_color=DIM, wraplength=640, justify="left", anchor="w"
                     ).grid(row=1, column=0, sticky="w", pady=(14, 0))

    def _animate_brain(self):
        """Redraw the brain waves ~30 times a second. The headband's data comes in bursts and the engine
        hands over new waves 10 times a second, so the screen keeps its own clock: it runs at real speed
        and gently follows the newest data. The waves slide smoothly instead of jumping."""
        now = time.time()
        waves_at = self.engine.waves_at           # (one copy: the engine thread may clear it any moment)
        target = waves_at - WAVE_LAG if waves_at else None
        if target is None:
            self.wave_end = None
        elif self.wave_end is None or abs(target - self.wave_end) > 1.0:     # first waves, or a long hiccup
            self.wave_end = target
        else:
            self.wave_end += now - self.wave_frame_at                           # real time passes...
            self.wave_end += 0.05 * (target - self.wave_end)                    # ...nudged toward the data
        self.wave_frame_at = now
        try:
            if self.current == "home":
                self._draw_brain(self.brain_canvas, big=False)
            elif self.current == "brain":
                self._draw_brain(self.brain_big, big=True)
        finally:                                  # one bad frame must never stop the waves for good
            self.after(WAVE_FRAME_MS, self._animate_brain)

    def _draw_brain(self, c, big):
        """Waves, band bars and one dot per sensor; or what to do when there's nothing to show yet."""
        c.delete("all")
        w, h = max(c.winfo_width(), 50), max(c.winfo_height(), 50)
        e = self.engine
        # take one copy of everything first: the engine thread can swap or clear them mid-frame (disconnect)
        waves, bands, quality, waves_at = e.waves, e.bands, e.quality, e.waves_at
        if waves is None or bands is None or waves_at is None:
            if not big and e.state == "disconnected":
                if self._kb_busy():                 # the Connect button steps aside; say where the headset is
                    c.create_text(w / 2, h / 2, text="the keyboard is using the headset", fill=DIM,
                                  font=font(16), width=w - 40)
                return                              # otherwise the tile's Connect button says it
            msg = "connect the headset to see your brain waves" if e.state == "disconnected" else "waiting for signal…"
            y = h / 2 + (80 if not big and e.state == "disconnected" else 0)     # under the Connect button
            c.create_text(w / 2, y, text=msg, fill=DIM, font=font(16 if big else 13))
            return
        bars_h = h * (0.32 if big else 0.30)
        wave_h = h - bars_h - (34 if big else 24)
        names = e.view_names
        n = len(waves)
        lane = wave_h / max(n, 1)
        left = 110 if big else 0                    # the sensor names' column (big page only)
        rtl_ = is_rtl()
        x_lo = 0 if rtl_ else left                  # where the waves and bars start (Arabic: names on the right)
        points = waves.shape[1]
        # each point's time: the newest was taken at waves_at, the rest 1/100 s apart going back
        times = waves_at - (points - 1 - np.arange(points)) / 100.0
        end = self.wave_end if self.wave_end is not None else times[-1]
        xs = x_lo + (w - left) * (times - (end - WAVE_VIEW_S)) / WAVE_VIEW_S
        on_screen = (xs >= x_lo - 2) & (xs <= x_lo + w - left + 2)
        for i, wave in enumerate(waves):
            mid = lane * (i + 0.5)
            scale = lane * 0.42 / max(30.0, float(abs(wave).max()))     # each lane fits its own wave
            pts = np.column_stack([xs[on_screen], mid - wave[on_screen] * scale]).ravel().tolist()
            if len(pts) >= 4:
                c.create_line(*pts, fill=WAVE_COLS[i % 4], width=2 if big else 1.6, smooth=False)
            if big:
                q = (quality or ["steady"] * n)[i]
                dot_x, tx, side = (w - 12, w - 22, "e") if rtl_ else (0, 22, "w")
                c.create_oval(dot_x, mid - 6, dot_x + 12, mid + 6, fill=QUALITY_COL[q], outline="")
                c.create_text(tx, mid - 9, text=names[i] if i < len(names) else f"ch{i + 1}", anchor=side,
                              fill=TEXT, font=font(14))
                c.create_text(tx, mid + 11, text=q, anchor=side, fill=DIM, font=font(13))
        if not big and quality:
            for i, q in enumerate(quality):                      # sensor dots, top right
                x = w - 12 - (len(quality) - 1 - i) * 26
                c.create_oval(x - 9, 2, x + 9, 20, fill=QUALITY_COL[q], outline="")
            # the dots in words, so colour isn't the only clue (and it reads on camera)
            busy = sum(q != "steady" for q in quality)
            c.create_text(w - 12 - (len(quality) - 1) * 26 - 22, 11, anchor="e", font=font(13),
                          text="contact good" if not busy else "1 sensor: press on" if busy == 1 else
                          t("{n} sensors: press on", n=busy), fill=DIM if not busy else AMBER)
        # band bars
        top = h - bars_h
        bw = (w - left) / len(BANDS)
        for k, (name, lo, hi) in enumerate(BANDS):
            share = bands.get(name, 0)
            x0 = x_lo + k * bw + 6
            x1 = x_lo + (k + 1) * bw - 6
            bar_top = top + (bars_h - 22) * (1 - min(1.0, share * 2))    # 50 % fills the bar
            floor = h - 28                           # room under the bars for the names (and their tails)
            bar_top = top + (floor - top) * (1 - min(1.0, share * 2))
            c.create_rectangle(x0, top, x1, floor, fill=TILE, outline="")
            if big:
                c.create_rectangle(x0, bar_top, x1, floor, fill=CYAN, outline="")
            else:                                   # on the wall: slate bars (readable), a cyan live edge
                c.create_rectangle(x0, bar_top, x1, floor, fill=DIM, outline="")
                if share > 0.02:                    # (no cyan line along the floor of an empty bar)
                    c.create_line(x0, bar_top + 1, x1, bar_top + 1, fill=CYAN, width=3)
            c.create_text((x0 + x1) / 2, h - 14, text=t("{band}  {n}%", band=name, n=f"{share * 100:.0f}"),
                          fill=DIM, font=font(13))

    # ---------- gestures ----------
    def _gestures_page(self):
        page = self._new_page("gestures", "", "gestures")
        body = mirror(page.body, 2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(body, fg_color=BG, width=430)
        side.grid(row=0, column=0, sticky="nsw", padx=(0, 40))    # full height: it ends level with the list
        side.pack_propagate(False)        # a FIXED width: a live number changing width shook the page (2026-11-28)

        # two readings, two panels (like tiles on the wall; impeccable 2026-11-28): bite, then your head
        bite = ctk.CTkFrame(side, fg_color=TILE, corner_radius=0)
        bite.pack(fill="x")
        ctk.CTkLabel(bite, text="bite strength", font=font(15), text_color=DIM).pack(anchor="w", padx=16, pady=(14, 6))
        self.bite_canvas = tk.Canvas(bite, height=26, bg=FIELD, highlightthickness=0, width=288)
        self.bite_canvas.pack(fill="x", padx=16)
        self.bite_text = ctk.CTkLabel(bite, text="", font=font(13), text_color=DIM)
        self.bite_text.pack(anchor="w", padx=16, pady=(4, 0))
        self.jaw_cal = button(bite, t("Calibrate bite  {s} s", s=JAW_CAL_SECONDS), self.engine.calibrate_jaw,
                              primary=True)
        self.jaw_cal.pack(fill="x", padx=16, pady=(10, 6))
        marks = mirror(ctk.CTkFrame(bite, fg_color=TILE), 2)
        marks.pack(fill="x", padx=16, pady=(0, 16))
        marks.grid_columnconfigure((0, 1), weight=1, uniform="m")
        button(marks, "Wrong click (F)", lambda: self._mark("false_click")).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        button(marks, "Missed (M)", lambda: self._mark("missed")).grid(row=0, column=1, sticky="ew", padx=(4, 0))

        head = ctk.CTkFrame(side, fg_color=TILE, corner_radius=0)
        ctk.CTkLabel(head, text="your head now", font=font(15), text_color=DIM).pack(anchor="w", padx=16, pady=(14, 6))
        self.head_canvas = tk.Canvas(head, width=288, height=150, bg=FIELD, highlightthickness=0)
        self.head_canvas.pack(fill="both", expand=True, padx=16, pady=(0, 16))   # grows with the window

        # at the bottom, on black: the page's actions. The switch turns off EVERY gesture (the list too), so it
        # sits with the actions, not inside a reading's panel. Packed from the bottom up.
        made = []
        for text, cmd in (("make a combo", self._start_combo), ("teach a head gesture", self._start_teach)):
            b = ctk.CTkButton(side, text=text, command=cmd, corner_radius=0, height=46, font=font(16),
                              fg_color=BG, hover_color=TILE, border_width=2, border_color=CYAN, text_color=CYAN)
            b.pack(side="bottom", fill="x", pady=(10, 0) if text.startswith("make") else (16, 0))
            made.append(b)
            tk.Frame.configure(b, takefocus=1)
            tk.Frame.bind(b, "<Return>", lambda e, b=b: b.invoke())
            tk.Frame.bind(b, "<space>", lambda e, b=b: b.invoke())
            tk.Frame.bind(b, "<FocusIn>", lambda e, b=b: b.configure(fg_color=TILE), "+")
            tk.Frame.bind(b, "<FocusOut>", lambda e, b=b: b.configure(fg_color=BG), "+")
        self.gest_switch = ctk.CTkSwitch(side, text="gestures on", font=font(16), progress_color=CYAN,
                                         command=self._toggle_gestures, switch_width=52, switch_height=26)
        self.gest_switch.select()
        self.gest_switch.pack(side="bottom", anchor="w", pady=(24, 0))
        switch_ready(self.gest_switch)
        head.pack(fill="both", expand=True, pady=(10, 0))         # 10 px: the wall's tile gap
        for w in (self.gest_switch, made[1], made[0]):           # Tab order top to bottom: switch, teach, combo
            w.lift()

        # the list: built in, then yours; built again whenever it changes
        self.gest_list = mirror(ctk.CTkScrollableFrame(body, fg_color=BG, corner_radius=0,
                                                       scrollbar_button_color=BG, scrollbar_button_hover_color=BG), 5)
        self.gest_scroll_shown = False          # the scrollbar only shows when the list is longer than the page
        self.gest_list.grid(row=0, column=1, sticky="nsew")
        self.gest_list.grid_columnconfigure(4, weight=1)        # spare room goes to the far right
        # the list box is never shorter than what you can see, so it ends level with the left column
        self.gest_list._parent_canvas.bind(
            "<Configure>", lambda e: self.gest_list.grid_rowconfigure(0, minsize=max(0, e.height - 2)), add="+")
        self.gest_list.grid_columnconfigure(0, minsize=300)     # names column never shifts the menus
        self.gest_rows = {}
        self._build_gesture_rows()

    def _build_gesture_rows(self):
        for w in self.gest_list.winfo_children():
            w.destroy()
        self.gest_rows = {}
        self.gest_pics = {}                       # name -> (its figure label, shown as on?)
        # ONE graphite box for the whole list: every row shares its columns, so everything lines up
        box = self.gest_box = mirror(ctk.CTkFrame(self.gest_list, fg_color=TILE, corner_radius=0), 4)
        box.grid(row=0, column=0, columnspan=5, sticky="nsew")      # at least as tall as the view (see below)
        box.grid_columnconfigure(3, weight=1)                       # spare room goes to the far right
        r = 0
        rows = self.engine.board.rows()
        for section in ("built in", "yours"):
            items = [x for x in rows if (x[3] == "built in") == (section == "built in")]
            ctk.CTkLabel(box, text=section, font=font(15, "bold"), text_color=DIM, anchor="w"
                         ).grid(row=r, column=0, columnspan=3, sticky="w", padx=18, pady=(16, 4))
            r += 1
            if section == "yours" and not items:
                ctk.CTkLabel(box, text="Your own gestures show up here: teach a head movement, or combine two "
                                       "gestures into one (buttons on the left).",
                             font=font(15), text_color=DIM, anchor="w", justify="left", wraplength=520
                             ).grid(row=r, column=0, columnspan=4, sticky="w", padx=18, pady=(0, 16))
                r += 1
            for name, label_, hint, kind, action in items:
                self._gesture_row(r, name, label_, hint, kind, action)
                r += 1
        ctk.CTkFrame(box, fg_color=TILE, width=1, height=12).grid(row=r, column=0)   # a little room at the bottom
        self._follow_focus(self.gest_list)

    def _follow_focus(self, frame):
        """Tab to a control below (or above) the visible part of a scrolling list scrolls it into view, so the
        keyboard focus never disappears off screen."""
        def walk(w):
            for child in w.winfo_children():
                try:
                    takes = str(tk.Misc.cget(child, "takefocus")) in ("1", "True")
                except Exception:
                    takes = False
                if takes:
                    tk.Misc.bind(child, "<FocusIn>", lambda e, c=child: self._scroll_into_view(frame, c), "+")
                walk(child)
        walk(frame)

    def _scroll_into_view(self, frame, widget):
        canvas = frame._parent_canvas
        frame.update_idletasks()
        total = max(1, frame.winfo_height())
        y = widget.winfo_rooty() - frame.winfo_rooty()
        bottom = y + widget.winfo_height()
        top_frac, bottom_frac = canvas.yview()
        view_top, view_bottom = top_frac * total, bottom_frac * total
        if y < view_top + 10:
            canvas.yview_moveto(max(0.0, (y - 30) / total))
        elif bottom > view_bottom - 10:
            canvas.yview_moveto(min(1.0, (bottom + 30 - (view_bottom - view_top)) / total))

    def _gesture_picture(self, name, on):
        """The gesture's solid figure for its band: white when it does something, slate when it's off."""
        from PIL import Image
        key = ("band", name, on)
        if key not in self._pictures:
            px = int(64 * UI_SCALE)
            img = gesture_picture(name, px * 2, TEXT if on else DIM).resize((px, px), Image.LANCZOS)
            self._pictures[key] = ctk.CTkImage(light_image=img, dark_image=img, size=(px, px))
        return self._pictures[key]

    def _gesture_row(self, r, name, label_, hint, kind, action):
        # a row of the one list box: figure | name + hint | menu + last fired (+ Remove)
        box = self.gest_box
        built = name in {n for n, _, _ in BUILT_IN}
        pic = ctk.CTkLabel(box, text="", width=int(64 * UI_SCALE), height=int(64 * UI_SCALE),
                           image=self._gesture_picture(name, action != "off") if built else None)
        pic.grid(row=r, column=0, padx=(14, 14), pady=6)
        if built:
            self.gest_pics[name] = (pic, action != "off")
        names = ctk.CTkFrame(box, fg_color=TILE)
        names.grid(row=r, column=1, sticky="w", padx=(0, 24))
        top = ctk.CTkFrame(names, fg_color=TILE)
        top.pack(anchor="w")
        title = ctk.CTkLabel(top, text=label_, font=font(28, "light"), text_color=TEXT)
        title.pack(side="left")
        ctk.CTkLabel(names, text=hint, font=font(13), text_color=DIM).pack(anchor="w")

        cell = mirror(ctk.CTkFrame(box, fg_color=TILE), 3)
        cell.grid(row=r, column=2, sticky="w", padx=(0, 14))
        # (narrower on your own rows, so their Remove button fits: 270 + Remove was 36 px too wide, 2026-11-30)
        menu = grouped(option_menu(cell, ACTION_CHOICES, lambda choice, n=name: self._action_chosen(n, choice),
                                   width=270 if kind == "built in" else 240))
        menu.configure(fg_color=FIELD)                       # one shade darker than the band
        menu.set(action)
        menu.grid(row=0, column=0, sticky="w")
        last = ctk.CTkLabel(cell, text="-", font=font(15), text_color=DIM, width=70, anchor="w")
        last.grid(row=0, column=1, sticky="w", padx=(16, 0))
        if kind != "built in":
            rm = button(cell, "Remove", None, width=80, height=40)
            rm.configure(command=lambda n=name, b=rm: self._remove_gesture(n, b))
            rm.grid(row=0, column=2, padx=(4, 0))
        self.gest_rows[name] = (title, menu, last, cell)

    def _action_chosen(self, name, choice):
        """A preset is set at once; record / open / type swap the drop-down for a small editor in the same row."""
        title, menu, last, cell = self.gest_rows[name]
        if choice in PRESET_SPEC:
            self.engine.set_gesture_action(name, PRESET_SPEC[choice])
            menu.set(describe(self.engine.board.specs[name]))
            return
        menu.grid_remove()
        last.grid_remove()                        # (the editor needs its room; "never" comes back after)
        box = ctk.CTkFrame(cell, fg_color=TILE)
        box.grid(row=0, column=0, sticky="w")

        def done(spec=None):
            box.destroy()
            self.unbind("<KeyPress>")
            self.bind("<Key-f>", lambda e: self._mark("false_click"))
            self.bind("<Key-m>", lambda e: self._mark("missed"))
            if spec and not self.engine.set_gesture_action(name, spec):
                spec = None
            menu.set(describe(self.engine.board.specs[name]))
            menu.grid()
            last.grid()

        if choice == RECORD:
            lab = ctk.CTkLabel(box, text="press the keys now…", font=font(16), fg_color=CYAN, text_color=BG,
                               width=220, height=40, corner_radius=0)
            lab.pack(side="left")
            button(box, "Cancel", done, width=80).pack(side="left", padx=(8, 0))
            self.unbind("<Key-f>")
            self.unbind("<Key-m>")

            def key(e):
                spec = keys_from_tk(e.keysym, e.state)
                if spec:
                    done(spec)
            self.bind("<KeyPress>", key)
        else:
            ctk.CTkLabel(box, text="open:" if choice == OPEN else "type:", font=font(15), text_color=DIM
                         ).pack(side="left", padx=(0, 8))
            field = entry(box, width=200, placeholder=t("https://… or notepad") if choice == OPEN else t("On my way!"))
            field.pack(side="left")
            field.focus_set()
            prefix = "open:" if choice == OPEN else "type:"
            save = lambda: done(prefix + field.get().strip()) if field.get().strip() else done()  # noqa: E731
            field.bind("<Return>", lambda e: save())
            button(box, "Save", save, primary=True, width=70).pack(side="left", padx=(8, 0))
            button(box, "Cancel", done, width=80).pack(side="left", padx=(8, 0))

    def _remove_gesture(self, name, btn=None):
        """First press: the button turns amber and asks "Sure?" for 4 s. Second press: removed."""
        if btn is not None and btn.cget("text") != "Sure?":
            btn.configure(text="Sure?", fg_color=AMBER, hover_color=AMBER, text_color=BG)
            btn.after(4000, lambda: btn.winfo_exists() and btn.configure(
                text="Remove", fg_color=TILE_HI, hover_color=LINE, text_color=TEXT))
            return
        self.engine.board.remove(name)
        self.engine.say(t("Removed {name}.", name=name))
        self._build_gesture_rows()

    def _toggle_gestures(self):
        self._set_gestures(bool(self.gest_switch.get()))

    # ---------- teach a head gesture ----------
    def _teach_page(self):
        page = self._new_page("teach", "teach a", "head gesture", back="gestures")
        body = page.body
        body.grid_columnconfigure(0, weight=1)
        steps = mirror(ctk.CTkFrame(body, fg_color=BG), 4)
        steps.grid(row=0, column=0, sticky="ew")
        self.teach_steps = []
        for i, text in enumerate(["   1  name it", "   2  do it 5 times", "   3  test it 10 times",
                                  "   4  pick what it does"]):
            steps.grid_columnconfigure(i, weight=1, uniform="s")
            lab = ctk.CTkLabel(steps, text=text, font=font(16), fg_color=TILE, text_color=DIM, corner_radius=0,
                               height=48, anchor="w")
            lab.grid(row=0, column=i, sticky="ew", padx=(0, 8))
            self.teach_steps.append(lab)
        self.teach_area = ctk.CTkFrame(body, fg_color=BG)
        self.teach_area.grid(row=1, column=0, sticky="nsew", pady=(28, 0))
        body.grid_rowconfigure(1, weight=1)

    def _teach_stage(self, n):
        for i, lab in enumerate(self.teach_steps):
            lab.configure(fg_color=CYAN if i == n else TILE, text_color=BG if i == n else (GREEN if i < n else DIM),
                          text=lab.cget("text"))
        for w in self.teach_area.winfo_children():
            w.destroy()
        return self.teach_area

    def _start_teach(self):
        e = self.engine
        self.show("teach")
        area = self._teach_stage(0)
        if e.state == "disconnected" or not e.has_motion:
            why = "Connect the headset first." if e.state == "disconnected" else \
                t("The {name} has no motion sensor, so it can't learn head gestures.", name=label(e.headset_name))
            ctk.CTkLabel(area, text=why, font=font(28, "light"), text_color=TEXT).pack(anchor="w")
            button(area, "Back to gestures", lambda: self.show("gestures")).pack(anchor="w", pady=(20, 0))
            return
        ctk.CTkLabel(area, text="What will you call it?", font=font(34, "light"), text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(area, text="Pick a movement you can do the same way every time, in one smooth go: a head shake, "
                                "a double nod, turning your head to one side and back. Avoid movements you make "
                                "without thinking.", font=font(16), text_color=DIM, wraplength=640, justify="left"
                     ).pack(anchor="w", pady=(6, 18))
        ctk.CTkLabel(area, text="name", font=font(15), text_color=DIM).pack(anchor="w")
        row = ctk.CTkFrame(area, fg_color=BG)
        row.pack(anchor="w", pady=(4, 0))
        name = entry(row, width=340, placeholder=t("head shake"))
        name.pack(side="left")
        name.focus_set()
        go = lambda: self._teach_record((name.get().strip() or t("head shake")).lower())  # noqa: E731
        name.bind("<Return>", lambda ev: go())
        button(row, "Start", go, primary=True, width=120).pack(side="left", padx=(10, 0))
        self._teach_trace(area)                       # try the movement here first and see how it looks

    def _beep(self, f=880, ms=160):
        if not self.testing:
            import winsound
            threading.Thread(target=winsound.Beep, args=(f, ms), daemon=True).start()

    def _teach_boxes(self, area, n):
        row = ctk.CTkFrame(area, fg_color=BG)
        row.pack(anchor="w", pady=(18, 0))
        boxes = []
        for i in range(n):
            b = ctk.CTkLabel(row, text=str(i + 1), width=64, height=64, font=font(24, "light"), fg_color=TILE,
                             text_color=DIM, corner_radius=0)
            b.pack(side="left", padx=(0, 10))
            boxes.append(b)
        return boxes

    def _teach_trace(self, area):
        """Your head over the last 6 s (sideways in cyan, forward/back in violet): you see what it records."""
        key = ctk.CTkFrame(area, fg_color=BG)
        key.pack(anchor="w", pady=(16, 4))
        ctk.CTkLabel(key, text="your head, last 6 s:", font=font(14), text_color=DIM).pack(side="left")
        ctk.CTkLabel(key, text="sideways", font=font(14), text_color=CYAN).pack(side="left", padx=(10, 0))
        ctk.CTkLabel(key, text="forward / back", font=font(14), text_color=WAVE_COLS[1]).pack(side="left", padx=(10, 0))
        self.trace = tk.Canvas(area, width=740, height=130, bg=FIELD, highlightthickness=0)
        self.trace.pack(anchor="w", fill="both", expand=True, pady=(0, 4))

    def _draw_trace(self, now):
        c = self.trace
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        c.create_line(0, h / 2, w, h / 2, fill=LINE)
        pts = [(t, x, y) for t, x, y in self.head_hist if now - t <= 6]
        if len(pts) < 2:
            return
        span = max(0.3, 1.15 * max(max(abs(p[1]), abs(p[2])) for p in pts))     # fit the biggest movement
        for k, col in ((1, CYAN), (2, WAVE_COLS[1])):
            line = []
            for p in pts:
                line += [w * (1 - (now - p[0]) / 6), h / 2 - p[k] / span * (h / 2 - 6)]
            c.create_line(*line, fill=col, width=2)

    def _teach_record(self, name):
        if name in self.engine.board.names():
            name += " 2"
        e = self.engine
        e.teaching = True                        # nothing is acted on while you practise
        area = self._teach_stage(1)
        ctk.CTkLabel(area, text=t("Do your \"{name}\" once after each beep.", name=name), font=font(34, "light"),
                     text_color=TEXT).pack(anchor="w")
        tip = ctk.CTkLabel(area, text="Sit still between beeps, looking at the screen.", font=font(16),
                           text_color=DIM)
        tip.pack(anchor="w", pady=(6, 0))
        boxes = self._teach_boxes(area, 5)
        self._teach_trace(area)
        tries = []
        rate = e.motion_rate or 52

        def one(i):
            if self.current != "teach":
                e.teaching = False
                return
            if i == 5:
                return learn()
            boxes[i].configure(fg_color=CYAN, text_color=BG, text="now")
            t = time.time()
            self._beep()
            self.after(3200, lambda: collect(i, t))

        def collect(i, t):
            moves = [seg for u, seg in e.moves_since(t) if u <= t + 3.4]
            if moves:
                tries.append(max(moves, key=lambda s: abs(s[:, 3:6]).sum()))
                boxes[i].configure(fg_color=GREEN, text_color=BG, text="yes")
            else:
                boxes[i].configure(fg_color=HEART, text_color=TEXT, text="no")
            self.after(900, lambda: one(i + 1))

        def learn():
            try:
                g = TaughtGesture.learn(name, tries, rate)
            except ValueError as err:
                e.teaching = False
                tip.configure(text=str(err), text_color=AMBER)
                button(area, "Teach it again", lambda: self._teach_record(name), primary=True
                       ).pack(anchor="w", pady=(22, 0))
                return
            self.after(600, lambda: self._teach_test(g))
        self.after(1200, lambda: one(0))

    def _teach_test(self, g):
        e = self.engine
        area = self._teach_stage(2)
        ctk.CTkLabel(area, text=t("Do your \"{name}\" after each beep.", name=g.name), font=font(34, "light"),
                     text_color=TEXT
                     ).pack(anchor="w")
        ctk.CTkLabel(area, text="Between tries, sit still and look at the screen. It also counts any time it fires "
                                "when you didn't.", font=font(16), text_color=DIM).pack(anchor="w", pady=(6, 0))
        boxes = self._teach_boxes(area, 10)
        self._teach_trace(area)
        nums = mirror(ctk.CTkFrame(area, fg_color=BG), 2)
        nums.pack(anchor="w", pady=(22, 0))
        caught_l = ctk.CTkLabel(nums, text="0 / 0", font=font(54, "light", latin=True), text_color=TEXT, fg_color=TILE,
                                width=220, height=110, corner_radius=0)
        caught_l.grid(row=0, column=0)
        ctk.CTkLabel(nums, text="caught", font=font(15), text_color=DIM).grid(row=1, column=0, sticky="w")
        self_l = ctk.CTkLabel(nums, text="0", font=font(54, "light", latin=True), text_color=TEXT, fg_color=TILE,
                              width=220, height=110, corner_radius=0)
        self_l.grid(row=0, column=1, padx=(12, 0))
        ctk.CTkLabel(nums, text="fired by itself", font=font(15), text_color=DIM).grid(row=1, column=1, sticky="w",
                                                                                       padx=(12, 0))
        verdict = ctk.CTkLabel(area, text="", font=font(18), text_color=GREEN)
        verdict.pack(anchor="w", pady=(16, 0))
        state = {"caught": 0, "self": 0, "seen": time.time(), "windows": []}
        rate = e.motion_rate or 52

        def watch():
            # every movement since last look: in a try's window = a catch, outside = fired by itself
            if self.current != "teach" or state.get("done") or not self_l.winfo_exists():   # test over: stop counting
                e.teaching = False
                return
            for u, seg in e.moves_since(state["seen"]):
                state["seen"] = max(state["seen"], u)
                if g.matches(seg, rate) and not any(t <= u <= t + 3.4 for t in state["windows"]):
                    state["self"] += 1
            self_l.configure(text=str(state["self"]), text_color=RED if state["self"] > 1 else TEXT)
            self.after(300, watch)

        def one(i):
            if self.current != "teach":
                return
            if i == 10:
                return finish()
            boxes[i].configure(fg_color=CYAN, text_color=BG, text="now")
            t = time.time()
            state["windows"].append(t)
            self._beep()
            self.after(3400, lambda: check(i, t))

        def check(i, t):
            hit = any(g.matches(seg, rate) for u, seg in e.moves_since(t - 0.1) if u <= t + 3.4)
            state["caught"] += hit
            boxes[i].configure(fg_color=GREEN if hit else HEART, text_color=BG if hit else TEXT,
                               text="yes" if hit else "no")
            caught_l.configure(text=f"{state['caught']} / {i + 1}")
            self.after(1200, lambda: one(i + 1))

        def finish():
            state["done"] = True
            e.teaching = False
            c, s = state["caught"], state["self"]
            if c >= 8 and s <= 1:
                verdict.configure(text="Looks reliable.", text_color=GREEN)
            elif c >= 6 and s <= 2:
                verdict.configure(text="Usable, but it misses some or fired by itself. Teaching it again may help.",
                                  text_color=AMBER)
            else:
                verdict.configure(text="Not reliable enough to use: it missed too many or fired by itself. "
                                       "Try a bigger, more distinct movement.", text_color=RED)
            row = ctk.CTkFrame(area, fg_color=BG)
            row.pack(anchor="w", pady=(16, 0))
            if c >= 6 and s <= 2:
                button(row, "Next: pick what it does", lambda: self._teach_action(g, c), primary=True, width=240
                       ).pack(side="left", padx=(0, 10))
            button(row, "Teach it again", lambda: self._teach_record(g.name)).pack(side="left")
        self.after(300, watch)
        self.after(1200, lambda: one(0))

    def _teach_action(self, g, caught=None):
        if caught is not None:
            g.hint = f"taught · {caught}/10 test"
        area = self._teach_stage(3)
        ctk.CTkLabel(area, text=t("What should \"{name}\" do?", name=g.name), font=font(34, "light"), text_color=TEXT
                     ).pack(anchor="w")
        ctk.CTkLabel(area, text="You can change this any time on the gestures page, including recording a shortcut, "
                                "opening an app or typing text.", font=font(16), text_color=DIM
                     ).pack(anchor="w", pady=(6, 18))
        row = ctk.CTkFrame(area, fg_color=BG)
        row.pack(anchor="w")
        menu = grouped(option_menu(row, PRESETS, width=300))
        menu.set("off")
        menu.pack(side="left")

        def save():
            self.engine.board.add_taught(g, PRESET_SPEC[menu.get()])
            self.engine.say(t("Learned \"{name}\": it will {what}.", name=g.name,
                              what=describe(PRESET_SPEC[menu.get()])))
            self._build_gesture_rows()
            self.show("gestures")
        button(row, "Save gesture", save, primary=True, width=150).pack(side="left", padx=(10, 0))

    # ---------- combo ----------
    def _combo_page(self):
        page = self._new_page("combo", "make a", "combo", back="gestures")
        body = mirror(page.body, 5)
        ctk.CTkLabel(body, text="Two gestures in a row make one more switch. Two deliberate moves rarely happen by "
                                "accident, so combos are very reliable.", font=font(16), text_color=DIM,
                     wraplength=640, justify="left").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 22))
        labels = ["first", "then", "within", "it does"]
        for i, t in enumerate(labels):
            ctk.CTkLabel(body, text=t, font=font(15), text_color=DIM).grid(row=1, column=i, sticky="w")
        self.combo_first = option_menu(body, ["-"], width=240)
        self.combo_second = option_menu(body, ["-"], width=240)
        self.combo_within = option_menu(body, ["1.5 s", "2 s", "3 s"], width=120)
        self.combo_within.set("2 s")
        self.combo_action = grouped(option_menu(body, PRESETS, width=240))
        self.combo_action.set("off")
        for i, w in enumerate((self.combo_first, self.combo_second, self.combo_within, self.combo_action)):
            w.grid(row=2, column=i, sticky="w", padx=(0, 12), pady=(4, 0))
        self.combo_msg = ctk.CTkLabel(body, text="", font=font(15), text_color=AMBER)
        self.combo_msg.grid(row=3, column=0, columnspan=4, sticky="w", pady=(14, 0))
        ctk.CTkLabel(body, text="Tip: if you only want the combo, set its two parts to \"off\" on the gestures "
                                "page, so they don't also act alone.", font=font(15), text_color=DIM
                     ).grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))
        button(body, "Save combo", self._save_combo, primary=True, width=150).grid(row=5, column=0, sticky="w",
                                                                                     pady=(22, 0))
        # the combo you're making, as big cards: first -> then -> what it does
        body.grid_columnconfigure(4, weight=1)
        body.grid_rowconfigure(6, weight=1)
        self.combo_canvas = tk.Canvas(body, bg=BG, highlightthickness=0)
        self.combo_canvas.grid(row=6, column=0, columnspan=5, sticky="nsew", pady=(28, 0))
        self.combo_canvas.bind("<Configure>", lambda e: self._combo_preview())
        for m in (self.combo_first, self.combo_second, self.combo_within, self.combo_action):
            m.configure(command=lambda _: self._combo_preview())

    def _start_combo(self):
        b = self.engine.board
        labels = [b.label(n) for n in b.names() if n not in b.combos]
        self.combo_names = {b.label(n): n for n in b.names() if n not in b.combos}
        for m, default in ((self.combo_first, "nod"), (self.combo_second, "double bite")):
            m.configure(values=labels)
            m.set(default if default in labels else labels[0])
        self.combo_msg.configure(text="")
        self.show("combo")
        self.after(50, self._combo_preview)

    def _combo_preview(self):
        built = {lab: n for n, lab, _ in BUILT_IN}
        first, second = self.combo_first.get(), self.combo_second.get()
        what = self.combo_action.get()
        if first == second:
            self.combo_msg.configure(text="Pick two different gestures.", text_color=AMBER)
        elif what == "off":
            self.combo_msg.configure(text="It does nothing yet: pick what it does under \"it does\" (or keep it off "
                                          "if you only use it in other apps through Send to apps).",
                                     text_color=AMBER)
        else:
            self.combo_msg.configure(text="")
        self._draw_cards(self.combo_canvas, [
            (built.get(first), first, "first", False),
            (built.get(second), second, t("then, within {s}", s=self.combo_within.get()), False),
            (None, what, "it does", what != "off")], 3)

    def _save_combo(self):
        first, second = self.combo_names[self.combo_first.get()], self.combo_names[self.combo_second.get()]
        if first == second:
            self.combo_msg.configure(text="Pick two different gestures.")
            return
        b = self.engine.board
        name = f"{b.label(first)} → {b.label(second)}"
        b.add_combo(Combo(name, first, second, float(self.combo_within.get().split()[0])),
                    PRESET_SPEC[self.combo_action.get()])
        self.engine.say(t("New combo: {name}.", name=name))
        self._build_gesture_rows()
        self.show("gestures")

    # ---------- relax ----------
    def _relax_page(self):
        page = self._new_page("relax", "", "relax")
        body = mirror(page.body, 2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(body, fg_color=BG, width=470)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 40))
        # giant numbers keep the Segoe face in Arabic too: digits read the same, and Dubai's tall line made
        # these pages overflow on the laptop (critique 2026-11-30)
        self.relax_big = ctk.CTkLabel(left, text="--", font=font(130, "light", latin=True), text_color=TEXT)
        self.relax_big.pack(anchor="w")
        self.relax_bar = tk.Canvas(left, width=430, height=30, bg=TILE, highlightthickness=0)
        self.relax_bar.pack(anchor="w", pady=(0, 10))
        self.relax_text = ctk.CTkLabel(left, text="", font=font(16), text_color=DIM, wraplength=430, justify="left")
        self.relax_text.pack(anchor="w")
        total = 2 * RELAX_CAL_SECONDS + 5
        self.relax_cal = button(left, t("Calibrate relax  {s} s", s=total), self.engine.calibrate_relax,
                                primary=True, width=240, height=46)
        self.relax_cal.pack(anchor="w", pady=(22, 0))
        ctk.CTkLabel(left, text=t("Calibrating: about {a} s with eyes open looking at one spot, then {a} s with eyes "
                                  "closed and relaxed, with a few seconds to settle in between ({total} s in all). "
                                  "Two beeps tell you to open your eyes. After that, the number shows how relaxed "
                                  "you are (alpha brain waves).", a=RELAX_CAL_SECONDS, total=total),
                     font=font(16), text_color=DIM, wraplength=430, justify="left").pack(anchor="w", pady=(14, 0))
        ctk.CTkLabel(left, text="Close your eyes and relax for 3 s and the \"eyes closed\" gesture fires (pick what "
                                "it does on the gestures page). Lights can follow this level: settings > lights.",
                     font=font(16), text_color=DIM, wraplength=430, justify="left").pack(anchor="w", pady=(18, 0))
        # the last 2 minutes, filling the right
        self.relax_graph = tk.Canvas(body, bg=FIELD, highlightthickness=0)
        self.relax_graph.grid(row=0, column=1, sticky="nsew")

    def _draw_relax_history(self, now):
        """Your relax level over the last 2 minutes, in the relax colours, with the line above which "eyes
        closed" counts (held 3 s)."""
        c = self.relax_graph
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 80 or h < 60:
            return
        top, bottom, left = 44, h - 30, 16
        c.create_text(left, 14, text="the last 2 minutes", anchor="nw", fill=DIM, font=font(15))
        for v in (0.25, 0.5, 0.75):
            y = bottom - v * (bottom - top)
            c.create_line(left, y, w - 16, y, fill=TILE)
        y_on = bottom - EYES_ON * (bottom - top)
        c.create_line(left, y_on, w - 16, y_on, fill=LINE, dash=(6, 6))
        c.create_text(w - 16, y_on - 6, text="above this for 3 s = eyes closed", anchor="se", fill=DIM,
                      font=font(13), tags="label")
        x0, y0, x1, y1 = c.bbox("label")
        c.create_rectangle(x0 - 6, y0 - 2, x1 + 4, y1 + 2, fill=FIELD, outline="", tags="labelbg")
        c.create_text(left, bottom + 6, text="2 min ago", anchor="nw", fill=DIM, font=font(13))
        c.create_text(w - 16, bottom + 6, text="now", anchor="ne", fill=DIM, font=font(13))
        pts = [(t, v) for t, v in self.relax_hist if now - t <= 120]
        if len(pts) < 2:
            e = self.engine
            msg = ("your relax level draws here as it comes in" if e.relax else
                   "calibrate relax, then your level draws here")
            c.create_text(w / 2, (top + bottom) / 2, text=msg, fill=DIM, font=font(16))
            return
        xy = [(left + (w - 32) * (1 - (now - t) / 120), bottom - v * (bottom - top), v) for t, v in pts]
        for (x1, y1, v1), (x2, y2, _) in zip(xy, xy[1:]):
            c.create_line(x1, y1, x2, y2, fill=lighten(relax_tile_color(v1), 0.35), width=3)
        c.tag_raise("labelbg")
        c.tag_raise("label")

        # ---------- heart ----------
    def _heart_page(self):
        page = self._new_page("heart", "heart", "rate")
        body = mirror(page.body, 2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(body, fg_color=BG)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 40))
        self.heart_big = ctk.CTkLabel(left, text="--", font=font(150, "light", latin=True), text_color=TEXT)
        self.heart_big.pack(anchor="w")
        self.heart_text = ctk.CTkLabel(left, text="", font=font(18), text_color=DIM, wraplength=430, justify="left")
        self.heart_text.pack(anchor="w")
        ctk.CTkLabel(left, text="Read from the light sensor on your forehead: blood flow changes how much light "
                                "bounces back with every heartbeat. Sit still: moving or talking hides the pulse, and "
                                "then it shows -- rather than guess. Needs a headset with a heart sensor "
                                "(Muse S Athena, Muse 2, Muse S). Not a medical device.",
                     font=font(16), text_color=DIM, wraplength=430, justify="left").pack(anchor="w", pady=(18, 0))
        self.pulse_canvas = tk.Canvas(body, bg=TILE, highlightthickness=0)
        self.pulse_canvas.grid(row=0, column=1, sticky="nsew")

        # ---------- keyboard ----------
    def _keyboard_page(self):
        page = self._new_page("keyboard", "hands-free", "keyboard")
        body = mirror(page.body, 2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(body, fg_color=BG)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 40))
        ctk.CTkLabel(left, text="Type Arabic or English into any app with your head and jaw.",
                     font=font(18), text_color=TEXT, wraplength=430, justify="left").pack(anchor="w")
        ctk.CTkLabel(left, text="It types into the app in front: click into your chat or document first.",
                     font=font(16), text_color=DIM, wraplength=430, justify="left").pack(anchor="w", pady=(10, 0))
        self.kb_note = ctk.CTkLabel(left, text="", font=font(16), text_color=DIM, wraplength=430, justify="left")
        self.kb_note.pack(anchor="w", pady=(16, 0))
        self.keyboard_btn = button(left, "Open the keyboard", self._open_keyboard, primary=True, width=240, height=50)
        self.keyboard_btn.pack(anchor="w", pady=(18, 0))
        # how you use it, as cards with the figures
        self.kb_cards = tk.Canvas(body, bg=BG, highlightthickness=0)
        self.kb_cards.grid(row=0, column=1, sticky="nsew")
        cards = [("tilt-left", "tilt left / right", "move along the row", False),
                 ("nod", "nod / look up", "down / up a row", False),
                 ("bite", "bite", "type the key", True),
                 ("bite", "bite on the left only", "delete", False),
                 ("bite", "bite on the right only", "space", False),
                 ("double-bite", "close key, bite twice", "back to this app", False)]
        self.kb_cards.bind("<Configure>", lambda e: self._draw_cards(self.kb_cards, cards, 2))

        # ---------- send to apps ----------
    def _send_page(self):
        """Left: what it is, the switch, where to, and one giant live number (messages a second) with Send a
        test under it. Right: every message it sends, filling the height."""
        page = self._new_page("send", "send to", "apps", back="settings")
        body = mirror(page.body, 2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(body, fg_color=BG)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 40))
        ctk.CTkLabel(left, text="Live signals go to other programs over OSC (TouchDesigner, Unity, Unreal, Max, "
                                "Pure Data, Processing, Resolume…). Point the other program's OSC input at this "
                                "address and port.", font=font(16), text_color=DIM, wraplength=430, justify="left"
                     ).pack(anchor="w")
        s = load_settings().get("osc", {})
        row = mirror(ctk.CTkFrame(left, fg_color=BG), 3)
        row.pack(anchor="w", pady=(22, 0))
        self.osc_switch = ctk.CTkSwitch(row, text="sending", font=font(16), progress_color=CYAN,
                                        command=self._toggle_osc, switch_width=52, switch_height=26)
        self.osc_switch.grid(row=1, column=0, padx=(0, 24))
        switch_ready(self.osc_switch)
        ctk.CTkLabel(row, text="send to (address)", font=font(15), text_color=DIM).grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(row, text="port", font=font(15), text_color=DIM).grid(row=0, column=2, sticky="w", padx=(8, 0))
        self.osc_host = entry(row, width=170)
        self.osc_host.insert(0, s.get("host", DEFAULT_HOST))
        self.osc_host.grid(row=1, column=1)
        self.osc_port = entry(row, width=90)
        self.osc_port.insert(0, str(s.get("port", DEFAULT_PORT)))
        self.osc_port.grid(row=1, column=2, padx=(8, 0))
        # the live proof, big: how many messages a second are going out right now
        self.osc_big = ctk.CTkLabel(left, text="off", font=font(130, "light"), text_color=DIM)
        self.osc_big.pack(anchor="w", pady=(18, 0))
        self.osc_live = ctk.CTkLabel(left, text="", font=font(16), text_color=DIM)
        self.osc_live.pack(anchor="w")
        button(left, "Send a test", self._osc_test, width=150).pack(anchor="w", pady=(18, 0))
        ctk.CTkLabel(left, text="Sends  /nzeus/test 1  so you can check the other program hears it. While "
                                "connected, each signal goes 10 times a second (about 50 messages a second).",
                     font=font(15), text_color=DIM, wraplength=430, justify="left").pack(anchor="w", pady=(10, 0))

        msgs = [("/nzeus/bite", "float", "bite strength (a bite is about 4 and up)"),
                ("/nzeus/click", "int", "count, sent at each double bite"),
                ("/nzeus/gesture", "string", "the gesture's name, sent when one happens (yours and combos too)"),
                ("/nzeus/relax", "float", "0-1 relax level (after calibrating)"),
                ("/nzeus/heart", "float", "heart rate in bpm (when the pulse is clear)"),
                ("/nzeus/bands", "5 floats", "share of delta, theta, alpha, beta, gamma (add up to 1)"),
                ("/nzeus/head", "2 floats", "head tilt sideways and forward (in g: 1 = gravity)"),
                ("/nzeus/battery", "float", "battery %"),
                ("/nzeus/test", "int", "1, when you press Send a test")]
        table = mirror(ctk.CTkFrame(body, fg_color=TILE, corner_radius=0), 3)
        table.grid(row=0, column=1, sticky="nsew")
        table.grid_columnconfigure(2, weight=1)
        for i, (addr, typ, what) in enumerate(msgs):
            table.grid_rowconfigure(i, weight=1)                  # the rows share the height
            ctk.CTkLabel(table, text=addr, font=("Consolas", 15), text_color=CYAN).grid(row=i, column=0, sticky="w",
                                                                                       padx=(18, 24))
            ctk.CTkLabel(table, text=typ, font=font(14), text_color=DIM).grid(row=i, column=1, sticky="w", padx=(0, 24))
            ctk.CTkLabel(table, text=what, font=font(15), text_color=TEXT, wraplength=520, justify="left"
                         ).grid(row=i, column=2, sticky="w", padx=(0, 18))
        if s.get("on"):
            self.osc_switch.select()
            self.after(200, self._toggle_osc)

    # ---------- smart lights ----------
    def _lights_page(self):
        """Left: what it does, the switch, how many lights in one big number, Look again. Right: every light
        found (untick one to leave it alone), then the two that need a setup step: Hue and Home Assistant."""
        page = self._new_page("lights", "smart", "lights", back="settings")
        body = mirror(page.body, 2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(body, fg_color=BG)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 40))
        ctk.CTkLabel(left, text="Your lights fade from red when you're alert to blue when you're relaxed. A "
                                "gesture can also switch them on and off: pick \"lights on / off\" on the "
                                "gestures page.", font=font(16), text_color=DIM, wraplength=430, justify="left"
                     ).pack(anchor="w")
        self.lights_box = ctk.CTkSwitch(left, text="Follow my relax level", font=font(16), progress_color=CYAN,
                                        command=self._toggle_lights, switch_width=52, switch_height=26)
        self.lights_box.pack(anchor="w", pady=(22, 0))
        switch_ready(self.lights_box)
        self.lights_big = ctk.CTkLabel(left, text="--", font=font(130, "light", latin=True), text_color=DIM)
        self.lights_big.pack(anchor="w", pady=(18, 0))
        self.lights_live = ctk.CTkLabel(left, text="", font=font(16), text_color=DIM)
        self.lights_live.pack(anchor="w")
        self.lights_again = button(left, "Look again", self.engine.find_lights, width=150)
        self.lights_again.pack(anchor="w", pady=(18, 0))
        ctk.CTkLabel(left, text="Found by themselves on your Wi-Fi: Govee (turn on LAN Control for each light in "
                                "the Govee Home app), WiZ and LIFX.", font=font(15), text_color=DIM,
                     wraplength=430, justify="left").pack(anchor="w", pady=(10, 0))

        right = mirror(ctk.CTkFrame(body, fg_color=BG), 2)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure((0, 1), weight=1, uniform="lightsetup")
        right.grid_rowconfigure(0, weight=1)
        # every light found, grouped by brand, each with a tick
        self.lights_list = mirror(ctk.CTkScrollableFrame(right, fg_color=TILE, corner_radius=0,
                                                         scrollbar_button_color=TILE_HI,
                                                         scrollbar_button_hover_color=LINE), 3)
        self.lights_list.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 10))
        self.lights_shown = "unset"            # which SmartLights the list was built for

        s = load_settings().get("lights", {})
        # Philips Hue: one button press on the bridge, then Pair
        hue = ctk.CTkFrame(right, fg_color=TILE, corner_radius=0)
        hue.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        ctk.CTkLabel(hue, text="Philips Hue", font=font(28, "light"), text_color=TEXT).pack(anchor="w", padx=18,
                                                                                         pady=(14, 0))
        ctk.CTkLabel(hue, text="Press the round button on your Hue Bridge, then Pair within 30 s.", font=font(15),
                     text_color=DIM, wraplength=380, justify="left").pack(anchor="w", padx=18)
        row = mirror(ctk.CTkFrame(hue, fg_color=TILE), 2)
        row.pack(anchor="w", padx=18, pady=(10, 0))
        self.hue_ip = entry(row, width=200, placeholder=t("bridge address (optional)"))
        self.hue_ip.grid(row=0, column=0)
        if (s.get("hue") or {}).get("ip"):
            self.hue_ip.insert(0, s["hue"]["ip"])
        self.hue_btn = button(row, "Pair", self._hue_pair, width=90)
        self.hue_btn.grid(row=0, column=1, padx=(8, 0))
        self.hue_note = ctk.CTkLabel(hue, text="paired" if (s.get("hue") or {}).get("key") else "not paired",
                                     font=font(15), text_color=DIM, wraplength=380, justify="left")
        self.hue_note.pack(anchor="w", padx=18, pady=(8, 14))

        # Home Assistant: address + token; it also brings in Matter lights
        ha = ctk.CTkFrame(right, fg_color=TILE, corner_radius=0)
        ha.grid(row=1, column=1, sticky="nsew")
        ctk.CTkLabel(ha, text="Home Assistant", font=font(28, "light"), text_color=TEXT).pack(anchor="w", padx=18,
                                                                                           pady=(14, 0))
        ctk.CTkLabel(ha, text="Brings in every light it has, Matter lights too. Make a token in Home Assistant: "
                              "your profile > Security > Long-lived access tokens.", font=font(15), text_color=DIM,
                     wraplength=380, justify="left").pack(anchor="w", padx=18)
        ha_s = s.get("home_assistant") or {}
        for tile in (hue, ha):                 # their text wraps to the tile's width (narrow on a laptop)
            wrap_to(tile)
        self.ha_url = entry(ha, width=330)
        self.ha_url.insert(0, ha_s.get("url") or HA_URL)
        self.ha_url.pack(anchor="w", padx=18, pady=(10, 0))
        row = mirror(ctk.CTkFrame(ha, fg_color=TILE), 2)
        row.pack(anchor="w", padx=18, pady=(8, 0))
        self.ha_token = entry(row, width=232, placeholder=t("token"))
        self.ha_token.configure(show="•")
        if ha_s.get("token"):
            self.ha_token.insert(0, ha_s["token"])
        self.ha_token.grid(row=0, column=0)
        self.ha_btn = button(row, "Connect", self._ha_connect, width=90)
        self.ha_btn.grid(row=0, column=1, padx=(8, 0))
        self.ha_note = ctk.CTkLabel(ha, text="connected" if ha_s.get("token") else "not connected", font=font(15),
                                    text_color=DIM, wraplength=380, justify="left")
        self.ha_note.pack(anchor="w", padx=18, pady=(8, 14))
        self.light_notes = {}                  # filled by the background helpers, shown by _refresh

    def _lights_settings(self, change):
        """Change the lights part of the settings (not while testing: tests never touch your settings)."""
        if self.testing:
            return
        settings = load_settings()
        lights = settings.setdefault("lights", {})
        change(lights)
        save_settings(settings)

    def _build_lights_list(self, lights):
        COLS = 3                               # lights side by side, so a long list doesn't need scrolling
        for c in range(COLS):
            self.lights_list.grid_columnconfigure(c, weight=1, uniform="light")
        for w in self.lights_list.winfo_children():
            w.destroy()
        if lights is None or not lights.found:
            text = ("Looking for lights…" if lights is None else
                    "No lights found yet. Check they're on the same Wi-Fi as this PC, or set up Hue or Home "
                    "Assistant below.")
            ctk.CTkLabel(self.lights_list, text=text, font=font(16), text_color=DIM, wraplength=700,
                         justify="left").grid(row=0, column=0, columnspan=COLS, sticky="w", padx=18, pady=18)
            return
        brand, row, col = None, -1, COLS
        for b, name in lights.found:
            if b != brand:                     # a small heading for each brand, across the whole width
                brand, row, col = b, row + 2, 0
                ctk.CTkLabel(self.lights_list, text=b, font=font(14, "bold"), text_color=DIM
                             ).grid(row=row - 1, column=0, columnspan=COLS, sticky="w", padx=18, pady=(14, 2))
            elif col == COLS:                  # this row is full: the next light starts a new one
                row, col = row + 1, 0
            box = ctk.CTkCheckBox(self.lights_list, text=name, font=font(16), text_color=TEXT, corner_radius=0,
                                  fg_color=CYAN, hover_color=CYAN_HI, border_color=LINE, checkmark_color=BG,
                                  command=lambda b=b, n=name: self._light_used(b, n))
            if lights.used(b, name):
                box.select()
            box.grid(row=row, column=col, sticky="w", padx=18, pady=4)
            box.nzeus_key = (b, name)
            col += 1

    def _light_used(self, brand, name):
        """A light ticked or unticked: the engine's lights and the settings both remember it."""
        from nzeus_mind.lights import key
        lights = self.engine.lights
        k = key(brand, name)
        box = next(w for w in self.lights_list.winfo_children() if getattr(w, "nzeus_key", None) == (brand, name))
        if box.get():
            lights.skip.discard(k)
        else:
            lights.skip.add(k)
        skip = sorted(lights.skip)
        self._lights_settings(lambda s: s.__setitem__("skip", skip))

    def _hue_pair(self):
        ip = self.hue_ip.get().strip()
        self.light_notes["hue"] = ("pairing…", DIM)

        def run():
            from nzeus_mind import hue
            bridges = [ip] if ip else hue.find_bridges()
            if not bridges:
                self.light_notes["hue"] = ("Couldn't find a Hue Bridge. Type its address (the Hue app shows it "
                                           "under Settings > My Hue system) and Pair again.", AMBER)
                return
            try:
                k = hue.pair(bridges[0])
            except hue.PressButton:
                self.light_notes["hue"] = ("Press the round button on the bridge first, then Pair again.", AMBER)
                return
            except Exception as e:
                self.light_notes["hue"] = (t("Couldn't pair: {why}", why=str(e)), AMBER)
                return
            self._lights_settings(lambda s: s.__setitem__("hue", {"ip": bridges[0], "key": k}))
            self.light_notes["hue"] = (t("paired with the bridge at {ip}", ip=bridges[0]), GREEN)
            self.engine.find_lights()
        threading.Thread(target=run, daemon=True).start()

    def _ha_connect(self):
        url, token = self.ha_url.get().strip() or HA_URL, self.ha_token.get().strip()
        if not token:
            self.light_notes["ha"] = ("Paste a token first (see above).", AMBER)
            return
        self.light_notes["ha"] = ("connecting…", DIM)

        def run():
            from nzeus_mind.home_assistant import HomeAssistantLights
            try:
                n = len(HomeAssistantLights.connect(url, token).ids)
            except Exception as e:
                why = str(e)
                self.light_notes["ha"] = (why[:1].upper() + why[1:] + ".", AMBER)   # keeps "Home Assistant"
                return
            self._lights_settings(lambda s: s.__setitem__("home_assistant", {"url": url, "token": token}))
            self.light_notes["ha"] = ("connected · 1 light" if n == 1 else t("connected · {n} lights", n=n), GREEN)
            self.engine.find_lights()
        threading.Thread(target=run, daemon=True).start()

    def _show_lights(self):
        """The lights page, live: the list when what was found changes, the big count, the switch."""
        e = self.engine
        if e.lights_busy and self.lights_shown != "busy":
            self.lights_shown = "busy"         # looking: the list says so
            self._build_lights_list(None)
        elif e.lights is not self.lights_shown and not e.lights_busy:
            self.lights_shown = e.lights
            self._build_lights_list(e.lights)
        n = e.lights.count if e.lights else None
        self.lights_big.configure(text="--" if n is None or e.lights_busy else str(n),
                                  text_color=TEXT if n else DIM)
        self.lights_live.configure(
            text="looking for lights…" if e.lights_busy else
            (t("lights in use · {n} found", n=len(e.lights.found)) if n != len(e.lights.found) else "lights in use")
            if e.lights else "")
        enable(self.lights_again, not e.lights_busy)
        if not e.lights_busy:                  # while looking, the switch keeps what you asked for
            self.lights_box.select() if e.drive_lights else self.lights_box.deselect()
        for k, lab in (("hue", self.hue_note), ("ha", self.ha_note)):
            if k in self.light_notes:
                text, col = self.light_notes.pop(k)
                lab.configure(text=text, text_color=col)

    # ---------- log ----------
    def _log_page(self):
        page = self._new_page("log", "", "log", back="settings")
        body = page.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self.log = ctk.CTkTextbox(body, fg_color=TILE, text_color=TEXT, font=("Consolas", 14), corner_radius=0,
                                  scrollbar_button_color=TILE_HI)
        self.log.grid(row=0, column=0, sticky="nsew")
        self.log.configure(state="disabled")

    # ---------- help ----------
    def _help_page(self):
        page = self._new_page("help", "how to", "use", back="settings")
        body = mirror(page.body, 3)
        steps = [
            ("1", "connect", "Put the headset on (snug, sensors on skin), turn it on, close its phone app. Pick it "
                             "in settings (once) and press Connect. Bluetooth headsets are found by themselves."),
            ("2", "check the signal", "Open brain. Green dots = good contact. Close your eyes: alpha should rise."),
            ("3", "calibrate", "Bite: 5 s, face relaxed (gestures page). Relax: 45 s, eyes open then closed (click "
                               "relax on the brain tile). Both are saved for next time."),
            ("4", "make it do things", "On the gestures page pick what each gesture does: a media key, a shortcut "
                                       "you record, an app or website, text to type, or opening the hands-free "
                                       "keyboard. Teach your own head gestures and combine two into a combo. "
                                       "Closing your eyes for 3 s is a gesture too."),
            ("5", "build with it", "Settings > Send to apps streams every signal to TouchDesigner, Unity, Max and "
                                   "more."),
            ("", "good to know", "Pause gestures (top right) stops every gesture; hands-free, set a gesture or combo "
                                 "to \"pause / resume gestures\". Mini bar keeps the live tiles on top of other "
                                 "windows. Keys: Esc = back · F = that click was wrong · M = a double bite was "
                                 "missed. Not a medical device."),
        ]
        for c in range(3):
            body.grid_columnconfigure(c, weight=1, uniform="help")
        for r in range(2):
            body.grid_rowconfigure(r, weight=1, uniform="helprow")
        for i, (num, title, text) in enumerate(steps):
            card = ctk.CTkFrame(body, fg_color=TILE, corner_radius=0)
            card.grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0, 10), pady=(0, 10))
            card.grid_propagate(False)
            if num:
                ctk.CTkLabel(card, text=num, font=font(46, "light", latin=True), text_color=CYAN).pack(anchor="w", padx=18,
                                                                                         pady=(12, 0))
            ctk.CTkLabel(card, text=title, font=font(28, "light"), text_color=TEXT).pack(anchor="w", padx=18,
                                                                                        pady=(0 if num else 18, 8))
            ctk.CTkLabel(card, text=text, font=font(16), text_color=DIM, wraplength=int(330 * UI_SCALE),
                         justify="left").pack(anchor="w", padx=18)

        # ================= actions =================

    def _find(self, then_connect=False):
        """Search Bluetooth for the chosen headset and fill in its address (in the background:
        Windows refuses a Bluetooth scan from the window's own thread)."""
        kind = self._kind()
        self.find_btn.configure(state="disabled", text="…")
        self.engine.say(t("Searching for a {name} for 8 s (turn it on; close its phone app)...", name=label(kind)))

        def search():
            try:
                found, error = find_bluetooth(kind), None
            except Exception as e:
                found, error = [], e
            self.after(0, lambda: self._found(kind, found, error, then_connect))
        threading.Thread(target=search, daemon=True).start()

    def _found(self, kind, found, error, then_connect=False):
        self.find_btn.configure(state="normal", text="Find")
        if error:
            self.engine.say(t("Bluetooth search failed: {why}", why=str(error)))
        elif not found:
            self.engine.say(t("None found. Is it on, unplugged from USB, and not connected to the phone app?"))
        elif kind == self._kind():
            address = found[0][0]                    # the strongest signal = the closest one
            self.address.delete(0, "end")
            self.address.insert(0, address)
            self._remember()
            text = "Found it: {address} ({n} found, picked the closest)." if len(found) > 1 else "Found it: {address}."
            if not then_connect:
                text += " Now press Connect."
            self.engine.say(t(text, address=address, n=len(found)))
            if then_connect:
                self._toggle_connect()

    def _remember(self):
        """Save the chosen headset and its address for next time (and for the keyboard)."""
        if self.testing:
            return
        settings = load_settings()
        settings["headset"] = self._kind()
        if connection(self._kind()) != "none":
            settings.setdefault("addresses", {})[self._kind()] = self.address.get().strip()
        save_settings(settings)

    def _toggle_connect(self):
        if self.engine.state == "disconnected":
            if connection(self._kind()) == "mac" and not self.address.get().strip() and self._kind() in ADDRESS_NEEDED:
                self._find(then_connect=True)        # no address yet: search first, then connect by itself
                return
            self._remember()
            address = self.address.get().strip() if connection(self._kind()) != "none" else ""
            self.engine.connect(self._kind(), address)
        else:
            self.engine.disconnect()

    def _open_keyboard(self):
        """Open the hands-free keyboard in its own window. A headset talks to one program at a time, so this
        window lets go of it first, by itself: no Disconnect click for someone who can't easily click."""
        if self._kb_busy() or self.kb_opening:
            return
        self.kb_opening = True                       # (the button says "Opening…" until its window is up)
        if self.engine.state != "disconnected":
            self.kb_took = True
            self.engine.disconnect()
            self._keyboard_when_free(time.time())
            return
        self._launch_keyboard()

    def _keyboard_when_free(self, t0):
        if self.engine.state == "disconnected" or time.time() - t0 > 10:
            self.after(1500, self._launch_keyboard)         # give the headset a moment to be free again
        else:
            self.after(200, lambda: self._keyboard_when_free(t0))

    def _launch_keyboard(self):
        self._remember()
        if FROZEN:                           # the .exe starts itself in keyboard mode
            cmd = [sys.executable, "--keyboard", "--headset", self._kind()]
        else:
            cmd = [sys.executable, str(Path(__file__).resolve().parent / "type_hands_free.py"), "--headset", self._kind()]
        self.kb_proc = subprocess.Popen(cmd)
        self.kb_opening = False
        self.engine.say(t("Opening the hands-free keyboard."))

    def _kb_busy(self):
        return self.kb_proc is not None and self.kb_proc.poll() is None

    def _check_keyboard(self):
        """The keyboard closed: take the headset back if it was ours (calibration is kept)."""
        if self.kb_proc is None or self._kb_busy():
            return
        self.kb_proc = None
        if self.kb_took and self.engine.state == "disconnected":
            self.kb_took = False
            self.engine.say(t("Keyboard closed: connecting to the headset again."))
            self.after(1500, self._toggle_connect)      # give the headset a moment to be free again

    def _idle_note(self):
        """Why we're not connected, when there's more to say than 'not connected'."""
        e = self.engine
        if self._kb_busy():
            return ("the keyboard is using the headset · it comes back here when you close the keyboard"
                    if self.kb_took else "the keyboard is using the headset · close it to connect here")
        return ""                                  # (a failed connect shows on the brain tile: _error_note)

    def _error_note(self):
        """Why the last connect failed or dropped, for under the Connect button; '' when it didn't."""
        e = self.engine
        if not e.last_error:
            return ""
        if e.last_error[0] == "lost":
            return "Lost the headset. Is it charged and close to the PC?"
        return "Couldn't connect. Is it on and charged, with its phone app closed?"

    def _toggle_lights(self):
        if not self.engine.set_drive_lights(bool(self.lights_box.get())):
            self.lights_box.deselect()

    def _toggle_osc(self):
        on = bool(self.osc_switch.get())
        host, port = self.osc_host.get().strip() or DEFAULT_HOST, self.osc_port.get().strip() or str(DEFAULT_PORT)
        if not port.isdigit():
            self.engine.say(t("The port must be a number, like 9000."))
            self.osc_switch.deselect()
            return
        if not self.engine.set_osc(on, host, int(port)) and on:
            self.osc_switch.deselect()
        if not self.testing:
            settings = load_settings()
            settings["osc"] = {"on": bool(self.osc_switch.get()), "host": host, "port": int(port)}
            save_settings(settings)

    def _osc_test(self):
        o = self.engine.osc
        if o is None:
            self.engine.say(t("Turn sending on first, then press Send a test."))
            return
        o.send("/nzeus/test", 1)
        self.engine.say(t("Sent /nzeus/test 1 to {target}.", target=f"{o.target[0]}:{o.target[1]}"))

    def _mark(self, what):
        if isinstance(self.focus_get(), tk.Entry):       # typing an "f" or "m" into a box isn't a mark
            return
        if self.engine.state != "disconnected":
            self.engine.mark(what)

    def _close(self):
        self.engine.disconnect()
        self.after(300, self.destroy)

    def _switch_language(self, code):
        """The language button: remember the choice and rebuild the window in that language. The headset
        stays connected (main() hands the same engine to the new window)."""
        if not self.testing:
            settings = load_settings()
            settings["language"] = code
            save_settings(settings)
        self.reload_language = code
        self.reload_headset = self._kind()      # (the new window starts on the same headset)
        if self.mini is not None and self.mini.winfo_exists():
            self.mini.destroy()
        for job in self.tk.call("after", "info"):    # the old window's timers (live update...) stop with it
            self.tk.call("after", "cancel", job)       # (Tcl's own cancel: destroy() tidies up the rest)
        self.destroy()                          # mainloop() returns; main() opens the new window

    # ================= live update, 10 times a second =================

    def _refresh(self):
        e = self.engine
        now = time.time()
        while not e.log.empty():
            line = e.log.get()
            self._show_note(line.split("  ", 1)[-1], now)
            self.log_lines.append(line)
            self.log.configure(state="normal")
            self.log.insert("end", line + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        connected = e.state in ("running", "calibrating")
        if self.note_until and now > self.note_until:
            self.note.configure(text="")
            self.note_until = 0.0

        # header: status line + connect controls
        dot = {"disconnected": DIM, "connecting": AMBER, "running": GREEN, "calibrating": AMBER}[e.state]
        self.status_dot.delete("all")
        self.status_dot.create_oval(1, 1, 11, 11, fill=dot, outline="")
        bits = [t({"disconnected": "not connected", "connecting": "connecting… (up to 20 s)", "running": "connected",
                   "calibrating": "calibrating"}[e.state])]
        if e.state == "disconnected":
            bits.append(t("{headset}  (change in settings)", headset=self.headset.get()))
        if connected:
            bits.append(tr(label(e.headset_name)))
        warn = battery_warning(e.battery)
        if e.battery is not None:
            bits.append(t("battery {n} %" + ("  charge it soon" if warn == "low" else
                                             "  charge it now" if warn == "empty" else ""), n=f"{e.battery:.0f}"))
        self.status.configure(text="   ".join(bits), text_color=AMBER if warn == "low" else RED if warn else DIM)
        paused = connected and not e.gestures_enabled
        if paused != self.pause_shown:            # (a flag: "is it on screen" is also False on other pages)
            self.pause_shown = paused
            self.pause_note.pack(side="left", padx=(22, 0), after=self.status) if paused else self.pause_note.pack_forget()
        self._check_keyboard()
        if e.keyboard_requested:
            e.keyboard_requested = False
            if not self._kb_busy():
                self._open_keyboard()
        self._show_heart(connected, now)
        note = self._idle_note() if e.state == "disconnected" else ""
        if note:
            self.status.configure(text=note, text_color=DIM)
        idle = e.state == "disconnected"
        self.connect_btn.configure(text="Connect" if idle else "Disconnect")
        big_connect = idle and not self._kb_busy()
        self._arrange_tools(not big_connect, connected or not e.gestures_enabled)
        for w in (self.headset, self.address):
            w.configure(state="normal" if idle else "disabled")
        if self.find_btn.cget("text") == "Find":
            self.find_btn.configure(state="normal" if idle else "disabled")

        self._update_steps(connected)
        self._show_pause()
        if self.mini is not None and self.mini.winfo_exists():
            self._gesture_tile(self.m_gest, connected, now, mini=True)
            if not connected or e.relax is None or e.relax_score is None:
                self.m_relax.show("--", "relax" if connected else "relax · not connected", color=TILE)
            else:
                self.m_relax.show(f"{e.relax_score * 100:.0f}%", "relax", color=relax_tile_color(e.relax_score))
            if connected and e.has_heart:
                self.m_heart.show(f"{e.heart:.0f}" if e.heart else "--", "heart bpm",
                                  color=HEART if e.heart else TILE)
            else:
                self.m_heart.show("--", "heart bpm" if not connected else "no heart sensor", color=TILE)

        # banner while calibrating, then the bite calibration's test bite: amber "bite", then green "calibrated"
        step = bite_step(e, time.time())
        if e.state == "calibrating" and e.instruction:
            look = (e.instruction, AMBER, True)
        elif step in ("bite", "done", "missed"):
            look = ({"bite": "Now bite down once", "done": "Bite calibrated ✓",
                     "missed": "No bite seen. Bite a bit harder, or calibrate again."}[step],
                    GREEN if step == "done" else AMBER, False)
        else:
            look = None
        if look != self.banner_look:                  # (only when it changes: a redraw every tick flickers)
            self.banner_look = look
            if look:
                self.banner.configure(text=look[0], fg_color=look[1])
                if look[2]:
                    self.banner_cancel.place(relx=1.0, rely=0.5, x=-16, anchor="e")
                else:
                    self.banner_cancel.place_forget()     # (nothing to cancel during the test bite)
                self.banner.grid(row=0, column=0, columnspan=2, sticky="ew")
            else:
                self.banner.grid_remove()

        # ----- tiles (setup hints until each is ready) -----
        if self.current == "home":                     # (the brain waves draw themselves: _animate_brain)
            self.t_brain.sub.configure(text="")
            idle = e.state == "disconnected" and not self._kb_busy()
            if idle:
                self.brain_connect.place(relx=0.5, rely=0.42, anchor="center")
            else:
                self.brain_connect.place_forget()
            why = self._error_note() if idle else ""
            if why:
                self.brain_error_text.configure(text=why)
                self.brain_error.place(relx=0.5, rely=0.42, anchor="n", y=50)
            else:
                self.brain_error.place_forget()
            self._gesture_cards(connected, now)
            self._show_relax(connected)
            self.t_keys.show("", "open now · bite close twice on it to come back here" if self._kb_busy() else "")
            self._draw_keys()

        self.head_hist.append((now, e.head[0], e.head[1]))
        if connected and e.relax and e.relax_score is not None and e.state != "calibrating" and \
                (not self.relax_hist or now - self.relax_hist[-1][0] >= 0.5):
            self.relax_hist.append((now, e.relax_score))
        # ----- the page that's open -----
        if self.current == "teach" and self.trace is not None and self.trace.winfo_exists():
            self._draw_trace(now)
        if self.current == "gestures":
            self._update_gestures(connected, now)
        elif self.current == "relax":
            self._draw_relax_history(now)
            enable(self.relax_cal, e.state == "running", primary=e.relax is None)
            self.relax_cal.configure(text=t(("Calibrate" if e.relax is None else "Recalibrate") + " relax  {s} s",
                                            s=2 * RELAX_CAL_SECONDS + 5))
            self.relax_bar.delete("all")
            if e.state == "calibrating" and e.cal_what == "relax":
                done = min(1.0, (now - e.cal_start) / e.cal_total)
                self.relax_bar.create_rectangle(0, 0, self.relax_bar.winfo_width() * done, 30, fill=AMBER, outline="")
            if connected and e.relax and e.relax_score is not None and e.state != "calibrating":
                col = relax_tile_color(e.relax_score)
                self.relax_big.configure(text=f"{e.relax_score * 100:.0f}%", text_color=TEXT)
                self.relax_bar.create_rectangle(0, 0, self.relax_bar.winfo_width() * e.relax_score, 30, fill=col,
                                                outline="")
                tip = "" if e.relax_rise >= 1.2 else "  (small: check the band sits snugly behind your ears)"
                if e.relax_failed is not None:            # a new try failed: say so, the earlier one is in use
                    self.relax_text.configure(text=t("The last calibration didn't work ({x}×), so your earlier one is "
                                                     "still in use. Check the band sits snugly behind your ears and "
                                                     "try again.", x=f"{e.relax_failed:.1f}"), text_color=AMBER)
                else:
                    self.relax_text.configure(text=t("your alpha rises {x}× with eyes closed" + tip,
                                                     x=f"{e.relax_rise:.1f}"), text_color=DIM)
            elif e.relax_failed is not None and e.state != "calibrating":
                self.relax_big.configure(text="--", text_color=TEXT)
                self.relax_text.configure(text=t("That calibration didn't work: your alpha didn't rise with eyes "
                                                 "closed ({x}×). Check the band sits snugly behind your ears and "
                                                 "press Calibrate again.", x=f"{e.relax_failed:.1f}"), text_color=AMBER)
            else:
                self.relax_big.configure(text="--", text_color=TEXT)
                self.relax_text.configure(text_color=DIM)
                left_s = f"{max(0, e.cal_total - (now - e.cal_start)):.0f}" if e.state == "calibrating" else ""
                self.relax_text.configure(
                    text=t("calibrating… follow the bar at the top · {n} s left in all", n=left_s)
                    if e.state == "calibrating" else "press Calibrate to start" if connected else
                    "connect the headset first")
        elif self.current == "send":
            o = e.osc
            self.osc_big.configure(text=str(e.osc_rate) if o else "off", text_color=TEXT if o else DIM)
            self.osc_live.configure(
                text=(t("messages a second · {n} sent · {f} failed", n=o.sent, f=o.errors) if o.errors else
                      t("messages a second · {n} sent", n=o.sent)) if o else "turn sending on to stream",
                text_color=DIM)
        elif self.current == "settings":
            state = {"running": "connected", "calibrating": "connected", "connecting": "connecting…"}.get(
                e.state, "not connected")
            self.s_headset.value.configure(
                text=t("{state} · {n}%", state=state, n=f"{e.battery:.0f}") if e.battery is not None else state,
                text_color=TEXT if connected else DIM)
            self.s_start.value.configure(text="on" if self.auto_connect.get() else "off",
                                         text_color=TEXT if self.auto_connect.get() else DIM)
            n = e.lights.count if e.lights else 0
            on_off = "on" if e.drive_lights else "off"
            self.t_lights.show(t(on_off + (" · {n} light" if n == 1 else " · {n} lights"), n=n) if n else on_off,
                               "any brand: Govee, WiZ, LIFX, Hue, Home Assistant")
            self.t_lights.value.configure(text_color=TEXT if e.drive_lights else DIM)
        elif self.current == "lights":
            self._show_lights()
            self.t_send.show(t("on · {port}", port=e.osc.target[1]) if e.osc else "off",
                             "OSC to TouchDesigner, Unity, Max…")
            self.t_send.value.configure(text_color=TEXT if e.osc else DIM)
        elif self.current == "heart":
            self._draw_pulse(connected)
            self.heart_big.configure(text=f"{e.heart:.0f}" if e.heart else "--")
            self.heart_text.configure(
                text="beats per minute" if e.heart else
                "connect the headset first" if not connected else
                "this headset has no heart sensor" if not e.has_heart else
                "looking for a clear pulse: sit still for 10 s")
        elif self.current == "keyboard":
            # the button says what's really happening; the note only says how to come back
            if self.kb_opening:
                enable(self.keyboard_btn, False)
                self.keyboard_btn.configure(text="Opening…")
                self.kb_note.configure(text="")
            elif self._kb_busy():
                enable(self.keyboard_btn, False)
                self.keyboard_btn.configure(text="Keyboard open")
                self.kb_note.configure(text="Bite its close key twice (or press Esc) to come back here.")
            else:
                enable(self.keyboard_btn, True, primary=True)
                self.keyboard_btn.configure(text="Open the keyboard")
                self.kb_note.configure(text="")
        self.after(100, self._refresh)

    def _draw_keys(self):
        """The keyboard tile shows the real keyboard (the same layout the keyboard window uses): its top
        3 rows, with the key the highlight starts on in cyan. It switches Arabic <-> English every 5 s."""
        c = self.keys_canvas
        lang = self.keys_lang or ("ar" if int(time.time() / 5) % 2 == 0 else "en")
        w, h = c.winfo_width(), c.winfo_height()
        if (lang, w, h) == self._keys_drawn or w < 50 or h < 30:
            return
        self._keys_drawn = (lang, w, h)
        c.delete("all")
        gap = 6
        kw = (w - gap * 6) / 7                      # keys stretch to fill the tile
        kh = min(kw, (h - gap * 2) / 3)
        y0 = h - (kh * 3 + gap * 2)                 # sit on the tile's name
        start = (0, 0) if lang == "en" else (0, 6)  # the key the highlight starts on (most-used letter)
        for r, row in enumerate(LAYOUTS[lang][:3]):
            for k, ch in enumerate(row):
                x, y = k * (kw + gap), y0 + r * (kh + gap)
                on = (r, k) == start
                c.create_rectangle(x, y, x + kw, y + kh, fill=LINE if on else TILE_HI, outline="")
                c.create_text(x + kw / 2, y + kh / 2, text=ch, fill=TEXT,
                              font=(font(10)[0], max(9, int(kh * (0.55 if lang == "ar" else 0.42)))))

    def _draw_pulse(self, connected):
        """The heart page shows your actual pulse wave (light bounced off your forehead), not just a number."""
        c = self.pulse_canvas
        c.delete("all")
        wave = self.engine.heart_wave if connected and self.engine.has_heart else None
        if wave is None or len(wave) < 4:
            c.configure(bg=TILE)
            return
        c.configure(bg=HEART if self.engine.heart else TILE)
        w, h = c.winfo_width(), c.winfo_height()
        span = max(1e-6, float(abs(wave).max()))
        step = max(1, len(wave) // 160)
        pts = []
        for j in range(0, len(wave), step):
            pts += [w * j / (len(wave) - 1), h / 2 - wave[j] / span * (h / 2 - 4)]
        c.create_line(*pts, fill=TEXT if self.engine.heart else PULSE_FAINT, width=2, smooth=True)

    def _update_gestures(self, connected, now):
        e = self.engine
        try:
            overflow = self.gest_list.winfo_reqheight() > self.gest_list._parent_canvas.winfo_height() + 4
            if overflow != self.gest_scroll_shown:
                self.gest_scroll_shown = overflow
                self.gest_list._scrollbar.configure(button_color=TILE_HI if overflow else BG,
                                                    button_hover_color=LINE if overflow else BG)
        except (AttributeError, tk.TclError):
            pass
        # the button shows each step of the bite calibration: yellow relax -> yellow bite -> green done
        step = bite_step(e, now)
        if step == "missed":                                  # amber, and you can click it to try again
            self.jaw_cal.configure(state="normal", fg_color=AMBER, text_color=BG,
                                   text="No bite seen: calibrate again")
        elif step:
            left_s = max(0, e.cal_total - (time.time() - e.cal_start)) if step == "relax" else 0
            self.jaw_cal.configure(
                state="disabled", fg_color=GREEN if step == "done" else AMBER, text_color_disabled=BG,
                text={"relax": t("Relax your face and jaw  {s} s", s=f"{left_s:.0f}"), "bite": "Now bite down once",
                      "done": "Calibrated ✓"}[step])
        else:
            enable(self.jaw_cal, e.state == "running", primary=e.jaw is None)
            self.jaw_cal.configure(text=t(("Calibrate" if e.jaw is None else "Recalibrate") + " bite  {s} s",
                                          s=JAW_CAL_SECONDS))
        # bite meter: the line is the click threshold; the bar is full at 3x it
        c = self.bite_canvas
        c.delete("all")
        w = c.winfo_width()
        if step == "relax":
            done = min(1.0, (time.time() - e.cal_start) / e.cal_total)
            c.create_rectangle(0, 0, w * done, 26, fill=AMBER, outline="")
            self.bite_text.configure(text="keep still: this is your resting level")
        elif connected and e.jaw:
            frac = min(1.0, e.strength / (THRESHOLD * 3))
            c.create_rectangle(0, 0, w * frac, 26, fill=RED if e.biting else CYAN, outline="")
            c.create_line(w / 3, 0, w / 3, 26, fill=TEXT, width=2)
            self.bite_text.configure(text="bite until the bar crosses the white line" if step == "bite" else
                                     t("bite {x}× resting · a bite crosses the white line · {n} double bites",
                                       x=f"{e.strength:.1f}", n=e.clicks))
        else:
            self.bite_text.configure(text="calibrate to start" if connected else "connect the headset first")
        # head dot
        h = self.head_canvas
        h.delete("all")
        hw, hh = h.winfo_width(), h.winfo_height()
        h.create_line(hw / 2, 10, hw / 2, hh - 10, fill=LINE)
        h.create_line(10, hh / 2, hw - 10, hh / 2, fill=LINE)
        if connected and e.has_motion:
            x = hw / 2 + max(-1, min(1, e.head[0] / 0.6)) * (hw / 2 - 18)
            y = hh / 2 + max(-1, min(1, e.head[1] / 0.6)) * (hh / 2 - 18)
            h.create_oval(x - 18, y - 18, x + 18, y + 18, fill=CYAN_GLOW, outline="")
            h.create_oval(x - 11, y - 11, x + 11, y + 11, fill=CYAN, outline="")
        else:
            h.create_text(hw / 2, hh / 2 + 24, text="no motion sensor" if connected else "not connected",
                          fill=DIM, font=font(12))
        for name, (title, menu, last, cell) in self.gest_rows.items():
            want = describe(e.board.specs.get(name, "none"))    # the menu always shows what it really does
            if menu.winfo_ismapped() and menu.get() != want:
                menu.set(want)
            if name in self.gest_pics and self.gest_pics[name][1] != (want != "off"):
                self.gest_pics[name][0].configure(image=self._gesture_picture(name, want != "off"))
                self.gest_pics[name] = (self.gest_pics[name][0], want != "off")
            when = e.board.last.get(name)
            fresh = bool(when) and now - when < 3 and e.board.specs.get(name, "none") != "none"
            last.configure(text=ago(when), text_color=CYAN if fresh else DIM)
            title.configure(text_color=CYAN if fresh else TEXT)


def keyboard_mode():
    """NZEUS Mind.exe --keyboard: run the hands-free keyboard. It prints its progress ("looking for the
    headband...") before its window opens, so give it a console window to print into."""
    sys.argv.remove("--keyboard")
    if FROZEN:
        import ctypes
        before = ctypes.windll.user32.GetForegroundWindow()     # the app you were in
        ctypes.windll.kernel32.AllocConsole()
        ctypes.windll.user32.SetForegroundWindow(before)        # the log window must not take the focus from it
        ctypes.windll.kernel32.SetConsoleTitleW("NZEUS Mind - keyboard log")   # starts with NZEUS Mind: never typed into
        sys.stdout = sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)
    import type_hands_free
    try:
        type_hands_free.main()
    except Exception as e:
        print("Problem:", e)
    if FROZEN:                               # leave the last message readable for a moment
        print("This window closes in 8 seconds.")
        time.sleep(8)


def main():
    if "--keyboard" in sys.argv:
        keyboard_mode()
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--headset", default=load_settings().get("headset", "muse-athena"), choices=list(HEADSETS))
    ap.add_argument("--screenshot", help=argparse.SUPPRESS)          # for automatic visual checks
    ap.add_argument("--demo", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--lang", choices=list(LANGUAGES), help=argparse.SUPPRESS)     # (tests: without saving it)
    args = ap.parse_args()
    set_language(args.lang or load_settings().get("language", "en"))
    testing = bool(args.demo or args.screenshot)
    gestures_file = None
    if testing:                              # a throwaway gestures file: tests never touch yours
        import tempfile
        gestures_file = Path(tempfile.mkdtemp()) / "gestures.json"
    app = App(args.headset, gestures_file=gestures_file, testing=testing)
    if not testing and load_settings().get("connect_on_start"):
        app.after(1500, lambda: app.engine.state == "disconnected" and app._toggle_connect())   # hands-free start
    if testing:
        sys.path.insert(0, str(Path(__file__).parent / "tests"))
        import app_selftest
        app_selftest.drive(app, args.screenshot)
    app.mainloop()
    reopen(app, gestures_file, testing)


def reopen(app, gestures_file=None, testing=False, ready=None):
    """The language button closes the window to rebuild it: open it again in the new language with the same
    engine (the headset stays connected), as often as it's pressed. ready(app): called on each new window
    (tests drive it)."""
    while app.reload_language:
        set_language(app.reload_language)
        app = App(app.reload_headset, gestures_file=gestures_file, testing=testing, engine=app.engine,
                  kb_proc=app.kb_proc)
        if ready:
            ready(app)
        app.mainloop()
    return app


if __name__ == "__main__":
    main()
