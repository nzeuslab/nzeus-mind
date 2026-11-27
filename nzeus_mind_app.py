r"""
NZEUS Mind - the app window.

A wall of live tiles, one per signal: brain, gestures, relax, heart, keyboard, send to apps, log, help.
Each tile shows its live value and opens its own page when clicked (Esc or "tiles" goes back).
Until you're set up, the tiles say what to do next (connect, calibrate).

Two layouts to choose from (the last one used is remembered; each has a button to switch):
      tiles   = the wall of live tiles (default)
      sidebar = a menu down the left, one page at a time, plus an always-on-top mini bar

Run:  .venv\Scripts\python.exe nzeus_mind_app.py                    (add --layout sidebar to try the other one)
      .venv\Scripts\python.exe nzeus_mind_app.py --headset fake   (test without a headset)
      .venv\Scripts\python.exe nzeus_mind_app.py --keyboard       (the hands-free keyboard; the .exe uses this)
"""
import argparse
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

import customtkinter as ctk

from nzeus_mind.actions import describe, keys_from_tk
from nzeus_mind.brain import BANDS
from nzeus_mind.colors import relax_color
from nzeus_mind.custom_gestures import Combo, TaughtGesture
from nzeus_mind.device import (ADDRESS_HINT, ADDRESS_NEEDED, HEADSETS, battery_warning, connection, find_bluetooth,
                               label, saved_address)
from nzeus_mind.engine import JAW_CAL_SECONDS, RELAX_CAL_SECONDS, Engine
from nzeus_mind.jaw import THRESHOLD
from nzeus_mind.osc import DEFAULT_HOST, DEFAULT_PORT
from nzeus_mind.paths import FROZEN, load_settings, save_settings

# ---- the look: black ground, flat tiles, cyan = live / selected (NZEUS identity, Windows tile grammar) ----
BG = "#000000"
TILE = "#161b22"          # a resting tile
TILE_HI = "#202833"       # a tile under the mouse
SIDE = "#11161d"          # the sidebar layout's menu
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
WAVE_COLS = [CYAN, "#a78bfa", GREEN, AMBER]
QUALITY_COL = {"steady": GREEN, "busy": AMBER, "noisy": RED, "flat": RED}
LABEL_TO_KIND = {label(k): k for k in HEADSETS}     # the drop-down shows names, the code uses short keys

# what a gesture can do (shown in each gesture's drop-down; the last three ask for more)
PRESETS = ["play / pause", "next track", "previous track", "mute", "lights on / off", "beep", "nothing"]
PRESET_SPEC = {"play / pause": "play-pause", "next track": "next-track", "previous track": "prev-track",
               "mute": "mute", "lights on / off": "lights", "beep": "beep", "nothing": "none"}
RECORD, OPEN, TYPE = "record a shortcut…", "open an app or website…", "type text…"
ACTION_CHOICES = PRESETS + [RECORD, OPEN, TYPE]

_FONTS = {}
UI_SCALE = 1.0          # set at start from the screen: a small laptop screen gets slightly smaller text


def font(size, kind="text"):
    """kind: 'light' for the big tile numbers and page titles, 'text', or 'bold'.
    Windows 11 names its fonts 'Segoe UI Variable ...', Windows 10 'Segoe UI ...': use what exists."""
    if not _FONTS:
        import tkinter.font
        have = set(tkinter.font.families())

        def pick(*names):
            return next((n for n in names if n in have), "TkDefaultFont")
        _FONTS["light"] = pick("Segoe UI Variable Display Light", "Segoe UI Light", "Segoe UI")
        _FONTS["text"] = pick("Segoe UI Variable Text", "Segoe UI", "Arial")
        _FONTS["bold"] = pick("Segoe UI Variable Text Semibold", "Segoe UI Semibold", "Segoe UI")
    if size <= 17:
        size += 2                         # small text 2 pt bigger (owner: "some text is small")
    return (_FONTS[kind], max(9, round(size * UI_SCALE)))


def hex_color(rgb):
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)


def ago(t):
    """'just now', '20 s ago', '3 min ago' or '-'."""
    if not t:
        return "-"
    s = time.time() - t
    return "just now" if s < 3 else f"{s:.0f} s ago" if s < 60 else f"{s / 60:.0f} min ago"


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


def button(parent, text, command, primary=False, **kw):
    b = ctk.CTkButton(parent, text=text, command=command, corner_radius=0, height=kw.pop("height", 40),
                      font=font(15, "bold" if primary else "text"), border_width=0,
                      fg_color=CYAN if primary else TILE_HI, hover_color=CYAN_HI if primary else LINE,
                      text_color=BG if primary else TEXT, **kw)
    return keyboard_ready(b, lambda: b.invoke())


def enable(btn, on, primary=False):
    """A disabled button must look disabled: grey, not a bright button you can't press."""
    if on:
        btn.configure(state="normal", fg_color=CYAN if primary else TILE_HI, text_color=BG if primary else TEXT)
    else:
        btn.configure(state="disabled", fg_color=TILE, text_color_disabled=DIM)


def option_menu(parent, values, command=None, width=260):
    m = ctk.CTkOptionMenu(parent, values=values, command=command, width=width, height=40, corner_radius=0,
                          font=font(15), dropdown_font=font(15), fg_color=TILE, button_color=TILE_HI,
                          button_hover_color=LINE, dropdown_fg_color=TILE, dropdown_hover_color=TILE_HI,
                          text_color=TEXT)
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


def back_arrow(parent, command):
    """'tiles' with a drawn arrow: the way back to the tile wall (Esc does the same). A big target
    (140 x 48) that Tab can reach, for people who can't aim a mouse precisely."""
    row = ctk.CTkFrame(parent, fg_color=BG, corner_radius=0, width=140, height=48, border_width=0,
                       cursor="hand2")
    row.grid_propagate(False)
    row.pack_propagate(False)
    c = tk.Canvas(row, width=22, height=22, bg=BG, highlightthickness=0, cursor="hand2")
    c.create_line(18, 11, 5, 11, fill=DIM, width=2)
    c.create_line(10, 5, 4, 11, 10, 17, fill=DIM, width=2)
    c.pack(side="left", padx=(14, 0))
    lab = ctk.CTkLabel(row, text="tiles", font=font(17), text_color=DIM, cursor="hand2")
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


class Tile(ctk.CTkFrame):
    """One live tile: a big value, a name and a small line under it. Click (or Enter when focused) opens its page."""

    def __init__(self, parent, name, on_open, color=TILE):
        super().__init__(parent, fg_color=color, corner_radius=0, border_width=2, border_color=color)
        self.color = color
        self.flash_until = 0.0
        self.hovered = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.value = ctk.CTkLabel(self, text="", font=font(46, "light"), text_color=TEXT, anchor="sw")
        self.value.grid(row=1, column=0, sticky="sw", padx=16)
        self.name = ctk.CTkLabel(self, text=name, font=font(17), text_color=TEXT, anchor="w")
        self.name.grid(row=2, column=0, sticky="w", padx=16)
        self.sub = ctk.CTkLabel(self, text="", font=font(13), text_color=DIM, anchor="w")
        self.sub.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 12))
        self.configure(cursor="hand2")
        self.bind_all_children(on_open)
        tk.Frame.configure(self, takefocus=1)
        tk.Frame.bind(self, "<Return>", lambda e: on_open())
        tk.Frame.bind(self, "<space>", lambda e: on_open())
        tk.Frame.bind(self, "<FocusIn>", lambda e: self._hover(True))
        tk.Frame.bind(self, "<FocusOut>", lambda e: self._hover(False))

    def bind_all_children(self, on_open, widget=None):
        widget = widget or self
        widget.bind("<Button-1>", lambda e: on_open())
        widget.bind("<Enter>", lambda e: self._hover(True))
        widget.bind("<Leave>", lambda e: self._hover(False))
        for child in widget.winfo_children():
            self.bind_all_children(on_open, child)

    def _hover(self, on):
        self.hovered = on
        self.configure(border_color=CYAN if on else self._face())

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
        if not self.hovered:
            self.configure(border_color=face)
        self.value.configure(text=value, text_color=BG if on_cyan else TEXT)
        self.name.configure(text_color=BG if on_cyan else TEXT)
        self.sub.configure(text=sub, text_color=BG if on_cyan else (TEXT if self.color not in (TILE,) else DIM))


class App(ctk.CTk):
    def __init__(self, headset, gestures_file=None, testing=False, layout="tiles"):
        super().__init__()
        self.layout = layout if layout in ("tiles", "sidebar") else "tiles"
        self.home_key = "home" if self.layout == "tiles" else "connect"
        self.mini = None                          # the always-on-top mini bar (sidebar layout), when open
        ctk.set_appearance_mode("dark")
        self.testing = testing                    # screenshot runs never change your saved settings
        self.engine = Engine(gestures_file)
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
        side = 1 if self.layout == "sidebar" else 0     # the pages sit right of the menu in the sidebar layout
        self.grid_columnconfigure(side, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # calibration banner: shown above every page while you're asked to do something
        self.banner = ctk.CTkLabel(self, text="", font=font(20, "bold"), fg_color=AMBER, text_color=BG,
                                   corner_radius=0, height=52)
        self.pages = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.pages.grid(row=1, column=side, sticky="nsew")
        self.pages.grid_columnconfigure(0, weight=1)
        self.pages.grid_rowconfigure(0, weight=1)
        self.page = {}
        self.current = "home"
        self.log_lines = []
        from collections import deque
        self.head_hist = deque(maxlen=90)          # (time, sideways, forward) for the teach trace
        self.trace = None

        if self.layout == "tiles":
            self._home(headset)
        else:
            self._sidebar()
            self._connect_page(headset)
        self._brain_page()
        self._gestures_page()
        self._teach_page()
        self._combo_page()
        self._relax_page()
        self._heart_page()
        self._keyboard_page()
        self._send_page()
        self._log_page()
        self._help_page()
        self.show(self.home_key)

        self.bind("<Escape>", lambda e: self.show(self.home_key))
        self.bind("<Key-f>", lambda e: self._mark("false_click"))
        self.bind("<Key-m>", lambda e: self._mark("missed"))
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._refresh)

    # ================= pages =================

    def _new_page(self, key, title=None, accent=None):
        """A page: the back arrow and a big two-colour title, then its own content frame."""
        page = ctk.CTkFrame(self.pages, fg_color=BG, corner_radius=0)
        page.grid(row=0, column=0, sticky="nsew")
        page.grid_columnconfigure(0, weight=1)
        self.page[key] = page
        if title is None:
            return page
        if self.layout == "sidebar":
            text = f"{title} {accent or ''}".strip()
            ctk.CTkLabel(page, text=text[:1].upper() + text[1:], font=("Bahnschrift", round(40 * UI_SCALE), "bold"),
                         text_color=TEXT).grid(row=1, column=0, sticky="w", padx=44, pady=(34, 22))
            body = ctk.CTkFrame(page, fg_color=BG)
            body.grid(row=2, column=0, sticky="nsew", padx=48, pady=(0, 32))
            page.grid_rowconfigure(2, weight=1)
            page.body = body
            return page
        back_arrow(page, lambda: self.show("home")).grid(row=0, column=0, sticky="w", padx=34, pady=(18, 0))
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
        if key == "home":
            key = self.home_key
        self.current = key
        self.page[key].tkraise()
        self.focus_set()
        for k, b in getattr(self, "nav", {}).items():          # sidebar: light up the open page
            on = k == key or (k == "gestures" and key in ("teach", "combo"))
            b.configure(fg_color=TILE_HI if on else SIDE, text_color=TEXT if on else DIM,
                        font=font(16, "bold" if on else "text"))

    # ---------- home: the tile wall ----------
    def _home(self, headset):
        page = self._new_page("home")
        page.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(page, fg_color=BG)
        top.grid(row=0, column=0, sticky="ew", padx=44, pady=(22, 18))
        top.grid_columnconfigure(1, weight=1)
        name = ctk.CTkFrame(top, fg_color=BG)
        name.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(name, text="nzeus", font=font(76, "light"), text_color=TEXT).pack(side="left")
        ctk.CTkLabel(name, text=" mind", font=font(76, "light"), text_color=CYAN).pack(side="left")
        status = ctk.CTkFrame(top, fg_color=BG)
        status.grid(row=1, column=0, sticky="w", padx=(4, 0))
        self._status_line(status)
        conn = ctk.CTkFrame(top, fg_color=BG)
        conn.grid(row=0, column=2, rowspan=2, sticky="se")
        self._connect_controls(conn, headset)

        # the tile wall: 6 columns x 3 rows; rows are kept square-ish as the window resizes
        wall = ctk.CTkFrame(page, fg_color=BG)
        wall.grid(row=1, column=0, sticky="nsew", padx=(44, 34), pady=(0, 18))
        for c in range(6):
            wall.grid_columnconfigure(c, weight=1, uniform="tile")
        for r in range(3):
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
        self.brain_canvas.grid(row=0, column=0, sticky="nsew", padx=14, pady=(14, 4))
        self.brain_canvas.bind("<Button-1>", lambda e: self.show("brain"))
        # while disconnected, the biggest tile holds the one thing to do first
        self.brain_connect = button(self.t_brain, "Connect the headset", self._toggle_connect, primary=True,
                                    width=260, height=56)
        self.t_gest = place(Tile(wall, "gestures", lambda: self.show("gestures")), 0, 3, 1, 2)
        self.t_relax = place(Tile(wall, "relax", lambda: self.show("relax")), 0, 5)
        self.t_heart = place(Tile(wall, "heart bpm", lambda: self.show("heart"), color=HEART), 1, 3)
        self.pulse_canvas = tk.Canvas(self.t_heart, bg=HEART, highlightthickness=0, height=60, cursor="hand2")
        self.pulse_canvas.grid(row=0, column=0, sticky="sew", padx=12, pady=(14, 0))
        self.pulse_canvas.bind("<Button-1>", lambda e: self.show("heart"))
        self.t_keys = place(Tile(wall, "hands-free keyboard", lambda: self.show("keyboard")), 1, 4, 1, 2)
        self.t_send = place(Tile(wall, "send to apps", lambda: self.show("send")), 2, 0)
        self.t_log = place(Tile(wall, "log", lambda: self.show("log")), 2, 1, 1, 3)
        self.t_log.value.configure(font=font(14), justify="left", anchor="nw", text_color=DIM, wraplength=560)
        self.t_log.value.grid_configure(row=0, sticky="nw", pady=(14, 0))
        self.t_help = place(Tile(wall, "how to use", lambda: self.show("help")), 2, 4, 1, 2)

    def _status_line(self, parent, bg=BG):
        self.status_dot = tk.Canvas(parent, width=12, height=12, bg=bg, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(0, 8))
        self.status = ctk.CTkLabel(parent, text="", font=font(16), text_color=DIM)
        self.status.pack(side="left")

    def _connect_controls(self, conn, headset):
        """Headset, its address (only when it needs one), Find, Connect: in one row."""
        self.headset = option_menu(conn, list(LABEL_TO_KIND), lambda _: self._headset_changed(), width=250)
        self.headset.set(label(headset))
        self.headset.grid(row=0, column=0)
        self.address = entry(conn, width=210)
        self.address.grid(row=0, column=1, padx=(8, 0))
        self.find_btn = button(conn, "Find", self._find, width=70)
        self.find_btn.grid(row=0, column=2, padx=(8, 0))
        self.connect_btn = button(conn, "Connect", self._toggle_connect, primary=True, width=130)
        self.connect_btn.grid(row=0, column=3, padx=(8, 0))
        self._headset_changed()

    # ---------- sidebar layout ----------
    def _sidebar(self):
        """The menu down the left: name, one entry per page, the headset's status, the mini bar."""
        bar = ctk.CTkFrame(self, fg_color=SIDE, corner_radius=0, width=250)
        bar.grid(row=1, column=0, sticky="nsw")
        bar.grid_propagate(False)
        bar.pack_propagate(False)
        ctk.CTkLabel(bar, text="NZEUS MIND", font=("Bahnschrift", round(26 * UI_SCALE), "bold"),
                     text_color=CYAN).pack(anchor="w", padx=22, pady=(26, 28))
        self.nav = {}
        for key, text in (("connect", "Connect"), ("brain", "Brain"), ("gestures", "Gestures"), ("relax", "Relax"),
                          ("heart", "Heart rate"), ("keyboard", "Keyboard"), ("send", "Send to apps"),
                          ("log", "Log"), ("help", "How to use")):
            b = ctk.CTkButton(bar, text=text, anchor="w", height=46, corner_radius=10, fg_color=SIDE,
                              hover_color=TILE_HI, text_color=DIM, font=font(16),
                              command=lambda k=key: self.show(k))
            b.pack(fill="x", padx=10, pady=2)
            keyboard_ready(b, lambda k=key: self.show(k))
            self.nav[key] = b
        bottom = ctk.CTkFrame(bar, fg_color=SIDE)
        bottom.pack(side="bottom", fill="x", padx=18, pady=18)
        st = ctk.CTkFrame(bottom, fg_color=SIDE)
        st.pack(fill="x", pady=(0, 10))
        self.side_dot = tk.Canvas(st, width=12, height=12, bg=SIDE, highlightthickness=0)
        self.side_dot.pack(side="left", padx=(4, 10), anchor="n", pady=(8, 0))
        self.side_status = ctk.CTkLabel(st, text="", font=font(14), text_color=DIM, justify="left", anchor="w")
        self.side_status.pack(side="left")
        self.mini_btn = button(bottom, "Mini bar (always on top)", self._open_mini)
        self.mini_btn.pack(fill="x", pady=(0, 8))
        button(bottom, "Switch to tiles", lambda: self._switch_layout("tiles")).pack(fill="x")

    def _connect_page(self, headset):
        page = self._new_page("connect", "connect", None)
        body = page.body
        ctk.CTkLabel(body, text="Put the headset on (snug, sensors on skin), turn it on, close its phone app, then "
                                "pick it here and press Connect. Bluetooth headsets are found by themselves.",
                     font=font(16), text_color=DIM, wraplength=640, justify="left").pack(anchor="w")
        conn = ctk.CTkFrame(body, fg_color=BG)
        conn.pack(anchor="w", pady=(22, 0))
        self._connect_controls(conn, headset)
        st = ctk.CTkFrame(body, fg_color=BG)
        st.pack(anchor="w", pady=(18, 0))
        self._status_line(st)
        ctk.CTkLabel(body, text="Next steps", font=font(15, "bold"), text_color=DIM).pack(anchor="w", pady=(36, 6))
        grid = ctk.CTkFrame(body, fg_color=BG)
        grid.pack(anchor="w")
        self.next_steps = []
        for i in range(4):
            mark = ctk.CTkLabel(grid, text="", font=font(15, "bold"), width=60, anchor="w")
            mark.grid(row=i, column=0, sticky="w", pady=3)
            what = ctk.CTkLabel(grid, text="", font=font(17), text_color=TEXT, anchor="w")
            what.grid(row=i, column=1, sticky="w", pady=3)
            self.next_steps.append((mark, what))

    def _open_mini(self):
        """A slim always-on-top bar with the live numbers; the main window steps aside until you open it again."""
        if self.mini is not None and self.mini.winfo_exists():
            self.mini.lift()
            return
        m = ctk.CTkToplevel(self)
        m.title("NZEUS Mind")
        m.configure(fg_color=TILE)
        m.attributes("-topmost", True)
        m.resizable(False, False)
        scale = ctk.ScalingTracker.get_window_scaling(self)
        sw = self.winfo_screenwidth() / scale
        m.geometry(f"700x70+{int(sw - 740)}+40")
        row = ctk.CTkFrame(m, fg_color=TILE)
        row.pack(fill="both", expand=True, padx=16)
        self.mini_vals = {}
        ctk.CTkLabel(row, text="NZ", font=("Bahnschrift", round(26 * UI_SCALE), "bold"), text_color=CYAN
                     ).pack(side="left", padx=(0, 22))
        for key, unit in (("clicks", "clicks"), ("relax", "relaxed"), ("bpm", "bpm"), ("gesture", "last")):
            v = ctk.CTkLabel(row, text="-", font=("Bahnschrift", round(26 * UI_SCALE), "bold"), text_color=TEXT)
            v.pack(side="left")
            ctk.CTkLabel(row, text=unit, font=font(13), text_color=DIM).pack(side="left", padx=(8, 22))
            self.mini_vals[key] = v
        open_b = button(row, "Open", lambda: (self.deiconify(), self.lift(), m.destroy()), width=80, height=36)
        open_b.pack(side="right")
        m.protocol("WM_DELETE_WINDOW", lambda: (self.deiconify(), m.destroy()))
        self.mini = m
        self.iconify()

    def _switch_layout(self, layout):
        """Remember the other layout and reopen the app in it."""
        if not self.testing:
            settings = load_settings()
            settings["layout"] = layout
            save_settings(settings)
        args = [a for a in sys.argv[1:] if not a.startswith("--layout")]
        cmd = [sys.executable] + ([] if FROZEN else [str(Path(__file__).resolve())]) + args + ["--layout", layout]
        self.engine.disconnect()
        subprocess.Popen(cmd)
        self.after(300, self.destroy)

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
        self.address.configure(placeholder_text=ADDRESS_HINT[how])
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

    def _draw_brain(self, c, big):
        """Waves, band bars and one dot per sensor; or what to do when there's nothing to show yet."""
        c.delete("all")
        w, h = max(c.winfo_width(), 50), max(c.winfo_height(), 50)
        e = self.engine
        if e.waves is None or e.bands is None:
            msg = "connect the headset to see your brain waves" if e.state == "disconnected" else "waiting for signal…"
            y = h / 2 + (56 if not big and e.state == "disconnected" else 0)     # under the Connect button
            c.create_text(w / 2, y, text=msg, fill=DIM, font=font(16 if big else 13))
            return
        bars_h = h * (0.32 if big else 0.30)
        wave_h = h - bars_h - (34 if big else 24)
        names = e.view_names
        n = len(e.waves)
        lane = wave_h / max(n, 1)
        left = 110 if big else 0
        for i, wave in enumerate(e.waves):
            mid = lane * (i + 0.5)
            scale = lane * 0.42 / max(30.0, float(abs(wave).max()))     # each lane fits its own wave
            pts = []
            for j, v in enumerate(wave):
                pts += [left + (w - left) * j / (len(wave) - 1), mid - v * scale]
            c.create_line(*pts, fill=WAVE_COLS[i % 4], width=2 if big else 1.6, smooth=False)
            if big:
                q = (e.quality or ["steady"] * n)[i]
                c.create_oval(0, mid - 6, 12, mid + 6, fill=QUALITY_COL[q], outline="")
                c.create_text(22, mid - 9, text=names[i] if i < len(names) else f"ch{i + 1}", anchor="w",
                              fill=TEXT, font=font(14))
                c.create_text(22, mid + 11, text=q, anchor="w", fill=DIM, font=font(12))
        if not big and e.quality:
            for i, q in enumerate(e.quality):                    # sensor dots, top right
                x = w - 12 - (len(e.quality) - 1 - i) * 20
                c.create_oval(x - 6, 2, x + 6, 14, fill=QUALITY_COL[q], outline="")
        # band bars
        top = h - bars_h
        bw = (w - left) / len(BANDS)
        for k, (name, lo, hi) in enumerate(BANDS):
            share = e.bands.get(name, 0)
            x0 = left + k * bw + 6
            x1 = left + (k + 1) * bw - 6
            bar_top = top + (bars_h - 22) * (1 - min(1.0, share * 2))    # 50 % fills the bar
            c.create_rectangle(x0, top, x1, h - 22, fill=TILE, outline="")
            c.create_rectangle(x0, bar_top, x1, h - 22, fill=CYAN, outline="")
            txt = f"{name}  {share * 100:.0f}%" if big else name
            c.create_text((x0 + x1) / 2, h - 10, text=txt, fill=DIM, font=font(13 if big else 11))

    # ---------- gestures ----------
    def _gestures_page(self):
        page = self._new_page("gestures", "", "gestures")
        body = page.body
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(body, fg_color=BG, width=320)
        side.grid(row=0, column=0, sticky="nw", padx=(0, 40))

        bite = ctk.CTkFrame(side, fg_color=TILE, corner_radius=0)
        bite.pack(fill="x")
        ctk.CTkLabel(bite, text="bite strength", font=font(15), text_color=DIM).pack(anchor="w", padx=16, pady=(14, 6))
        self.bite_canvas = tk.Canvas(bite, height=26, bg=FIELD, highlightthickness=0, width=288)
        self.bite_canvas.pack(fill="x", padx=16)
        self.bite_text = ctk.CTkLabel(bite, text="", font=font(13), text_color=DIM)
        self.bite_text.pack(anchor="w", padx=16, pady=(4, 0))
        self.jaw_cal = button(bite, f"Calibrate bite  {JAW_CAL_SECONDS} s", self.engine.calibrate_jaw, primary=True)
        self.jaw_cal.pack(fill="x", padx=16, pady=(10, 6))
        marks = ctk.CTkFrame(bite, fg_color=TILE)
        marks.pack(fill="x", padx=16, pady=(0, 16))
        marks.grid_columnconfigure((0, 1), weight=1, uniform="m")
        button(marks, "Wrong click (F)", lambda: self._mark("false_click")).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        button(marks, "Missed (M)", lambda: self._mark("missed")).grid(row=0, column=1, sticky="ew", padx=(4, 0))

        head = ctk.CTkFrame(side, fg_color=TILE, corner_radius=0)
        head.pack(fill="x", pady=(12, 0))
        ctk.CTkLabel(head, text="your head now", font=font(15), text_color=DIM).pack(anchor="w", padx=16, pady=(14, 6))
        self.head_canvas = tk.Canvas(head, width=288, height=200, bg=FIELD, highlightthickness=0)
        self.head_canvas.pack(padx=16, pady=(0, 16))

        self.gest_switch = ctk.CTkSwitch(side, text="gestures on", font=font(16), progress_color=CYAN,
                                         command=self._toggle_gestures, switch_width=52, switch_height=26)
        self.gest_switch.select()
        self.gest_switch.pack(anchor="w", pady=(16, 0))
        switch_ready(self.gest_switch)

        # the list: built in, then yours; built again whenever it changes
        self.gest_list = ctk.CTkScrollableFrame(body, fg_color=BG, corner_radius=0,
                                                scrollbar_button_color=BG, scrollbar_button_hover_color=BG)
        self.gest_scroll_shown = False          # the scrollbar only shows when the list is longer than the page
        self.gest_list.grid(row=0, column=1, sticky="nsew")
        self.gest_list.grid_columnconfigure(4, weight=1)        # spare room goes to the far right
        self.gest_list.grid_columnconfigure(0, minsize=300)     # names column never shifts the menus
        self.gest_rows = {}
        self._build_gesture_rows()

    def _build_gesture_rows(self):
        for w in self.gest_list.winfo_children():
            w.destroy()
        self.gest_rows = {}
        r = 0
        rows = self.engine.board.rows()
        for section in ("built in", "yours"):
            items = [x for x in rows if (x[3] == "built in") == (section == "built in")]
            if section == "yours" and not items:
                ctk.CTkLabel(self.gest_list, text="Your own gestures show up here: teach a head movement, or "
                                                  "combine two gestures into one.",
                             font=font(15), text_color=DIM, anchor="w", justify="left", wraplength=520
                             ).grid(row=r + 1, column=0, columnspan=3, sticky="w", pady=(6, 0))
            ctk.CTkLabel(self.gest_list, text=section, font=font(15, "bold"), text_color=DIM, anchor="w"
                         ).grid(row=r, column=0, sticky="w", pady=(10 if r else 0, 2))
            r += 2
            for name, label_, hint, kind, action in items:
                self._gesture_row(r, name, label_, hint, kind, action)
                r += 1
        add = ctk.CTkFrame(self.gest_list, fg_color=BG)
        add.grid(row=r, column=0, columnspan=3, sticky="w", pady=(18, 0))
        for text, cmd in (("teach a head gesture", self._start_teach), ("make a combo", self._start_combo)):
            b = ctk.CTkButton(add, text=text, command=cmd, corner_radius=0, height=46, width=250, font=font(16),
                              fg_color=BG, hover_color=TILE, border_width=2, border_color=CYAN, text_color=CYAN)
            b.pack(side="left", padx=(0, 12))
            tk.Frame.configure(b, takefocus=1)
            tk.Frame.bind(b, "<Return>", lambda e, b=b: b.invoke())
            tk.Frame.bind(b, "<space>", lambda e, b=b: b.invoke())
            tk.Frame.bind(b, "<FocusIn>", lambda e, b=b: b.configure(fg_color=TILE), "+")
            tk.Frame.bind(b, "<FocusOut>", lambda e, b=b: b.configure(fg_color=BG), "+")

    def _gesture_row(self, r, name, label_, hint, kind, action):
        names = ctk.CTkFrame(self.gest_list, fg_color=BG)
        names.grid(row=r, column=0, sticky="w", pady=10, padx=(0, 24))
        top = ctk.CTkFrame(names, fg_color=BG)
        top.pack(anchor="w")
        title = ctk.CTkLabel(top, text=label_, font=font(28, "light"), text_color=TEXT)
        title.pack(side="left")
        ctk.CTkLabel(names, text=hint, font=font(13), text_color=DIM).pack(anchor="w")

        cell = ctk.CTkFrame(self.gest_list, fg_color=BG)
        cell.grid(row=r, column=1, sticky="w", pady=10)
        menu = option_menu(cell, ACTION_CHOICES, lambda choice, n=name: self._action_chosen(n, choice), width=360)
        menu.set(action)
        menu.grid(row=0, column=0, sticky="w")
        last = ctk.CTkLabel(cell, text="-", font=font(15), text_color=DIM, width=70, anchor="w")
        last.grid(row=0, column=1, sticky="w", padx=(16, 0))
        if kind != "built in":
            button(cell, "Remove", lambda n=name: self._remove_gesture(n), width=80, height=34
                   ).grid(row=0, column=2, padx=(4, 0))
        self.gest_rows[name] = (title, menu, last, cell)

    def _action_chosen(self, name, choice):
        """A preset is set at once; record / open / type swap the drop-down for a small editor in the same row."""
        title, menu, last, cell = self.gest_rows[name]
        if choice in PRESET_SPEC:
            self.engine.set_gesture_action(name, PRESET_SPEC[choice])
            menu.set(describe(self.engine.board.specs[name]))
            return
        menu.grid_remove()
        box = ctk.CTkFrame(cell, fg_color=BG)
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

        if choice == RECORD:
            lab = ctk.CTkLabel(box, text="press the keys now…", font=font(16), fg_color=CYAN, text_color=BG,
                               width=300, height=40, corner_radius=0)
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
            field = entry(box, width=300, placeholder="https://… or notepad" if choice == OPEN else "On my way!")
            field.pack(side="left")
            field.focus_set()
            prefix = "open:" if choice == OPEN else "type:"
            save = lambda: done(prefix + field.get().strip()) if field.get().strip() else done()  # noqa: E731
            field.bind("<Return>", lambda e: save())
            button(box, "Save", save, primary=True, width=70).pack(side="left", padx=(8, 0))
            button(box, "Cancel", done, width=80).pack(side="left", padx=(8, 0))

    def _remove_gesture(self, name):
        self.engine.board.remove(name)
        self.engine.say(f"Removed {name}.")
        self._build_gesture_rows()

    def _toggle_gestures(self):
        self.engine.gestures_enabled = bool(self.gest_switch.get())

    # ---------- teach a head gesture ----------
    def _teach_page(self):
        page = self._new_page("teach", "teach a", "head gesture")
        body = page.body
        body.grid_columnconfigure(0, weight=1)
        steps = ctk.CTkFrame(body, fg_color=BG)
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
                f"The {label(e.headset_name)} has no motion sensor, so it can't learn head gestures."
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
        name = entry(row, width=340, placeholder="head shake")
        name.pack(side="left")
        name.focus_set()
        go = lambda: self._teach_record((name.get().strip() or "head shake").lower())  # noqa: E731
        name.bind("<Return>", lambda ev: go())
        button(row, "Start", go, primary=True, width=120).pack(side="left", padx=(10, 0))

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
        self.trace.pack(anchor="w")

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
        ctk.CTkLabel(area, text=f"Do your \"{name}\" once after each beep.", font=font(34, "light"),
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
        ctk.CTkLabel(area, text=f"Do your \"{g.name}\" after each beep.", font=font(34, "light"), text_color=TEXT
                     ).pack(anchor="w")
        ctk.CTkLabel(area, text="Between tries, sit still and look at the screen. It also counts any time it fires "
                                "when you didn't.", font=font(16), text_color=DIM).pack(anchor="w", pady=(6, 0))
        boxes = self._teach_boxes(area, 10)
        self._teach_trace(area)
        nums = ctk.CTkFrame(area, fg_color=BG)
        nums.pack(anchor="w", pady=(22, 0))
        caught_l = ctk.CTkLabel(nums, text="0 / 0", font=font(54, "light"), text_color=TEXT, fg_color=TILE,
                                width=220, height=110, corner_radius=0)
        caught_l.grid(row=0, column=0)
        ctk.CTkLabel(nums, text="caught", font=font(15), text_color=DIM).grid(row=1, column=0, sticky="w")
        self_l = ctk.CTkLabel(nums, text="0", font=font(54, "light"), text_color=TEXT, fg_color=TILE,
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
        ctk.CTkLabel(area, text=f"What should \"{g.name}\" do?", font=font(34, "light"), text_color=TEXT
                     ).pack(anchor="w")
        ctk.CTkLabel(area, text="You can change this any time on the gestures page, including recording a shortcut, "
                                "opening an app or typing text.", font=font(16), text_color=DIM
                     ).pack(anchor="w", pady=(6, 18))
        row = ctk.CTkFrame(area, fg_color=BG)
        row.pack(anchor="w")
        menu = option_menu(row, PRESETS, width=300)
        menu.set("nothing")
        menu.pack(side="left")

        def save():
            self.engine.board.add_taught(g, PRESET_SPEC[menu.get()])
            self.engine.say(f"Learned \"{g.name}\": it will {describe(PRESET_SPEC[menu.get()])}.")
            self._build_gesture_rows()
            self.show("gestures")
        button(row, "Save gesture", save, primary=True, width=150).pack(side="left", padx=(10, 0))

    # ---------- combo ----------
    def _combo_page(self):
        page = self._new_page("combo", "make a", "combo")
        body = page.body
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
        self.combo_action = option_menu(body, PRESETS, width=240)
        self.combo_action.set("nothing")
        for i, w in enumerate((self.combo_first, self.combo_second, self.combo_within, self.combo_action)):
            w.grid(row=2, column=i, sticky="w", padx=(0, 12), pady=(4, 0))
        self.combo_msg = ctk.CTkLabel(body, text="", font=font(15), text_color=AMBER)
        self.combo_msg.grid(row=3, column=0, columnspan=4, sticky="w", pady=(14, 0))
        ctk.CTkLabel(body, text="Tip: if you only want the combo, set its two parts to \"nothing\" on the gestures "
                                "page, so they don't also act alone.", font=font(15), text_color=DIM
                     ).grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))
        button(body, "Save combo", self._save_combo, primary=True, width=150).grid(row=5, column=0, sticky="w",
                                                                                     pady=(22, 0))

    def _start_combo(self):
        b = self.engine.board
        labels = [b.label(n) for n in b.names() if n not in b.combos]
        self.combo_names = {b.label(n): n for n in b.names() if n not in b.combos}
        for m, default in ((self.combo_first, "nod"), (self.combo_second, "double bite")):
            m.configure(values=labels)
            m.set(default if default in labels else labels[0])
        self.combo_msg.configure(text="")
        self.show("combo")

    def _save_combo(self):
        first, second = self.combo_names[self.combo_first.get()], self.combo_names[self.combo_second.get()]
        if first == second:
            self.combo_msg.configure(text="Pick two different gestures.")
            return
        b = self.engine.board
        name = f"{b.label(first)} → {b.label(second)}"
        b.add_combo(Combo(name, first, second, float(self.combo_within.get().split()[0])),
                    PRESET_SPEC[self.combo_action.get()])
        self.engine.say(f"New combo: {name}.")
        self._build_gesture_rows()
        self.show("gestures")

    # ---------- relax ----------
    def _relax_page(self):
        page = self._new_page("relax", "", "relax")
        body = page.body
        body.grid_columnconfigure(0, weight=1)
        self.relax_big = ctk.CTkLabel(body, text="--", font=font(130, "light"), text_color=TEXT)
        self.relax_big.grid(row=0, column=0, sticky="w")
        self.relax_bar = tk.Canvas(body, height=30, bg=TILE, highlightthickness=0)
        self.relax_bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.relax_text = ctk.CTkLabel(body, text="", font=font(16), text_color=DIM)
        self.relax_text.grid(row=2, column=0, sticky="w")
        total = 2 * RELAX_CAL_SECONDS + 5
        self.relax_cal = button(body, f"Calibrate relax  {total} s", self.engine.calibrate_relax, primary=True,
                                width=240, height=46)
        self.relax_cal.grid(row=3, column=0, sticky="w", pady=(22, 0))
        ctk.CTkLabel(body, text=f"Calibrating: about {RELAX_CAL_SECONDS} s with eyes open looking at one spot, then "
                                f"{RELAX_CAL_SECONDS} s with eyes closed and relaxed. Two beeps tell you to open your "
                                "eyes. After that, the number shows how relaxed you are (alpha brain waves).",
                     font=font(16), text_color=DIM, wraplength=640, justify="left"
                     ).grid(row=4, column=0, sticky="w", pady=(14, 0))
        self.lights_box = ctk.CTkSwitch(body, text="Govee lights follow my relax level (red = alert, blue = relaxed)",
                                        font=font(16), progress_color=CYAN, command=self._toggle_lights,
                                        switch_width=52, switch_height=26)
        self.lights_box.grid(row=5, column=0, sticky="w", pady=(24, 0))
        switch_ready(self.lights_box)

    # ---------- heart ----------
    def _heart_page(self):
        page = self._new_page("heart", "heart", "rate")
        body = page.body
        self.heart_big = ctk.CTkLabel(body, text="--", font=font(150, "light"), text_color=TEXT)
        self.heart_big.grid(row=0, column=0, sticky="w")
        self.heart_text = ctk.CTkLabel(body, text="", font=font(18), text_color=DIM)
        self.heart_text.grid(row=1, column=0, sticky="w")
        ctk.CTkLabel(body, text="Read from the light sensor on your forehead: blood flow changes how much light "
                                "bounces back with every heartbeat. Sit still: moving or talking hides the pulse, and "
                                "then it shows -- rather than guess. Needs a headset with a heart sensor "
                                "(Muse S Athena, Muse 2, Muse S). Not a medical device.",
                     font=font(16), text_color=DIM, wraplength=640, justify="left"
                     ).grid(row=2, column=0, sticky="w", pady=(18, 0))

    # ---------- keyboard ----------
    def _keyboard_page(self):
        page = self._new_page("keyboard", "hands-free", "keyboard")
        body = page.body
        ctk.CTkLabel(body, text="Type Arabic or English into any app with your head and jaw: tilt to move, nod or "
                                "look up for rows, bite to type. The EN / عربي key switches language. It opens in "
                                "its own window and types into whichever app you click.",
                     font=font(18), text_color=TEXT, wraplength=640, justify="left").grid(row=0, column=0, sticky="w")
        self.kb_note = ctk.CTkLabel(body, text="", font=font(16), text_color=AMBER)
        self.kb_note.grid(row=1, column=0, sticky="w", pady=(16, 0))
        self.keyboard_btn = button(body, "Open the keyboard", self._open_keyboard, primary=True, width=240, height=50)
        self.keyboard_btn.grid(row=2, column=0, sticky="w", pady=(18, 0))

    # ---------- send to apps ----------
    def _send_page(self):
        page = self._new_page("send", "send to", "apps")
        body = page.body
        ctk.CTkLabel(body, text="Live signals go to other programs over OSC (TouchDesigner, Unity, Unreal, Max, "
                                "Pure Data, Processing, Resolume…). Point the other program's OSC input at this "
                                "address and port.", font=font(16), text_color=DIM, wraplength=640, justify="left"
                     ).grid(row=0, column=0, columnspan=4, sticky="w")
        s = load_settings().get("osc", {})
        row = ctk.CTkFrame(body, fg_color=BG)
        row.grid(row=1, column=0, columnspan=4, sticky="w", pady=(18, 0))
        self.osc_switch = ctk.CTkSwitch(row, text="sending", font=font(16), progress_color=CYAN,
                                        command=self._toggle_osc, switch_width=52, switch_height=26)
        self.osc_switch.grid(row=1, column=0, padx=(0, 24))
        switch_ready(self.osc_switch)
        ctk.CTkLabel(row, text="send to (address)", font=font(15), text_color=DIM).grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(row, text="port", font=font(15), text_color=DIM).grid(row=0, column=2, sticky="w", padx=(8, 0))
        self.osc_host = entry(row, width=200)
        self.osc_host.insert(0, s.get("host", DEFAULT_HOST))
        self.osc_host.grid(row=1, column=1)
        self.osc_port = entry(row, width=100)
        self.osc_port.insert(0, str(s.get("port", DEFAULT_PORT)))
        self.osc_port.grid(row=1, column=2, padx=(8, 0))
        msgs = [("/nzeus/bite", "float", "bite strength (a bite is about 4 and up)"),
                ("/nzeus/click", "int", "count, sent at each double bite"),
                ("/nzeus/gesture", "string", "the gesture's name, sent when one happens (yours and combos too)"),
                ("/nzeus/relax", "float", "0-1 relax level (after calibrating)"),
                ("/nzeus/heart", "float", "heart rate in bpm (when the pulse is clear)"),
                ("/nzeus/bands", "5 floats", "share of delta, theta, alpha, beta, gamma (add up to 1)"),
                ("/nzeus/head", "2 floats", "head tilt sideways and forward (g)"),
                ("/nzeus/battery", "float", "battery %")]
        table = ctk.CTkFrame(body, fg_color=TILE, corner_radius=0)
        table.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(24, 0))
        for i, (addr, typ, what) in enumerate(msgs):
            ctk.CTkLabel(table, text=addr, font=("Consolas", 15), text_color=CYAN).grid(row=i, column=0, sticky="w",
                                                                                       padx=(18, 24), pady=6)
            ctk.CTkLabel(table, text=typ, font=font(14), text_color=DIM).grid(row=i, column=1, sticky="w", padx=(0, 24))
            ctk.CTkLabel(table, text=what, font=font(15), text_color=TEXT).grid(row=i, column=2, sticky="w")
        ctk.CTkLabel(body, text="10 times a second while connected. Check it arrives: run  python -m nzeus_mind.osc  "
                                "in the project folder.", font=font(15), text_color=DIM
                     ).grid(row=3, column=0, columnspan=4, sticky="w", pady=(14, 0))
        if s.get("on"):
            self.osc_switch.select()
            self.after(200, self._toggle_osc)

    # ---------- log ----------
    def _log_page(self):
        page = self._new_page("log", "", "log")
        body = page.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self.log = ctk.CTkTextbox(body, fg_color=TILE, text_color=TEXT, font=("Consolas", 14), corner_radius=0,
                                  scrollbar_button_color=TILE_HI)
        self.log.grid(row=0, column=0, sticky="nsew")
        self.log.configure(state="disabled")

    # ---------- help ----------
    def _help_page(self):
        page = self._new_page("help", "how to", "use")
        body = page.body
        steps = [
            ("1  connect", "Put the headset on (snug, sensors on skin), turn it on, close its phone app. Pick it at "
                           "the top and press Connect. Bluetooth headsets are found by themselves."),
            ("2  check the signal", "Open brain. Green dots = good contact. Close your eyes: alpha should rise."),
            ("3  calibrate", "Gestures: calibrate the bite (5 s, face relaxed). Relax: 45 s, eyes open then closed."),
            ("4  make it do things", "On the gestures page pick what each gesture does: a media key, a shortcut you "
                                     "record, an app or website, or text to type. Teach your own head gestures and "
                                     "combine two into a combo."),
            ("5  build with it", "Send to apps streams every signal to TouchDesigner, Unity, Max and more."),
        ]
        for i, (title, text) in enumerate(steps):
            ctk.CTkLabel(body, text=title, font=font(26, "light"), text_color=CYAN).grid(row=i, column=0, sticky="nw",
                                                                                      pady=8, padx=(0, 28))
            ctk.CTkLabel(body, text=text, font=font(16), text_color=TEXT, wraplength=640, justify="left", anchor="w"
                         ).grid(row=i, column=1, sticky="w", pady=8)
        button(body, f"Try the {'sidebar' if self.layout == 'tiles' else 'tiles'} layout",
               lambda: self._switch_layout("sidebar" if self.layout == "tiles" else "tiles")
               ).grid(row=len(steps) + 1, column=0, sticky="w", pady=(22, 0))
        ctk.CTkLabel(body, text="Keys: Esc = back to tiles · F = that click was wrong · M = a double bite was missed. "
                                "Full guide: github.com/nzeuslab/nzeus-mind. Not a medical device.",
                     font=font(15), text_color=DIM).grid(row=len(steps), column=0, columnspan=2, sticky="w",
                                                        pady=(18, 0))

    # ================= actions =================

    def _find(self, then_connect=False):
        """Search Bluetooth for the chosen headset and fill in its address (in the background:
        Windows refuses a Bluetooth scan from the window's own thread)."""
        kind = self._kind()
        self.find_btn.configure(state="disabled", text="…")
        self.engine.say(f"Searching for a {label(kind)} for 8 s (turn it on; close its phone app)...")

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
            self.engine.say(f"Bluetooth search failed: {error}")
        elif not found:
            self.engine.say("None found. Is it on, unplugged from USB, and not connected to the phone app?")
        elif kind == self._kind():
            address = found[0][0]                    # the strongest signal = the closest one
            self.address.delete(0, "end")
            self.address.insert(0, address)
            self._remember()
            more = f" ({len(found)} found, picked the closest)" if len(found) > 1 else ""
            self.engine.say(f"Found it: {address}{more}." + ("" if then_connect else " Now press Connect."))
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
        """Open the hands-free keyboard in its own window. A headset talks to one program at a time,
        so this window lets go of it first."""
        if self.engine.state != "disconnected":
            self.kb_note.configure(text="Disconnect first (top of the tiles page): the headset talks to one "
                                        "program at a time, and the keyboard connects by itself.")
            return
        self._remember()
        if FROZEN:                           # the .exe starts itself in keyboard mode
            cmd = [sys.executable, "--keyboard", "--headset", self._kind()]
        else:
            cmd = [sys.executable, str(Path(__file__).resolve().parent / "type_hands_free.py"), "--headset", self._kind()]
        subprocess.Popen(cmd)
        self.kb_note.configure(text="Opening… it connects to the headset by itself (about 15 s).", text_color=GREEN)
        self.engine.say("Opening the hands-free keyboard (it connects to the headset by itself).")

    def _toggle_lights(self):
        if not self.engine.set_drive_lights(bool(self.lights_box.get())):
            self.lights_box.deselect()

    def _toggle_osc(self):
        on = bool(self.osc_switch.get())
        host, port = self.osc_host.get().strip() or DEFAULT_HOST, self.osc_port.get().strip() or str(DEFAULT_PORT)
        if not port.isdigit():
            self.engine.say("The port must be a number, like 9000.")
            self.osc_switch.deselect()
            return
        if not self.engine.set_osc(on, host, int(port)) and on:
            self.osc_switch.deselect()
        if not self.testing:
            settings = load_settings()
            settings["osc"] = {"on": bool(self.osc_switch.get()), "host": host, "port": int(port)}
            save_settings(settings)

    def _mark(self, what):
        if isinstance(self.focus_get(), tk.Entry):       # typing an "f" or "m" into a box isn't a mark
            return
        if self.engine.state != "disconnected":
            self.engine.mark(what)

    def _close(self):
        self.engine.disconnect()
        self.after(300, self.destroy)

    # ================= live update, 10 times a second =================

    def _refresh(self):
        e = self.engine
        now = time.time()
        while not e.log.empty():
            line = e.log.get()
            self.log_lines.append(line)
            self.log.configure(state="normal")
            self.log.insert("end", line + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        connected = e.state in ("running", "calibrating")

        # header: status line + connect controls
        dot = {"disconnected": DIM, "connecting": AMBER, "running": GREEN, "calibrating": AMBER}[e.state]
        self.status_dot.delete("all")
        self.status_dot.create_oval(1, 1, 11, 11, fill=dot, outline="")
        bits = [{"disconnected": "not connected", "connecting": "connecting… (up to 20 s)", "running": "connected",
                 "calibrating": "calibrating"}[e.state]]
        if connected:
            bits.append(label(e.headset_name))
        warn = battery_warning(e.battery)
        if e.battery is not None:
            bits.append(f"battery {e.battery:.0f} %" + ("  charge it soon" if warn == "low" else
                                                         "  charge it now" if warn == "empty" else ""))
        self.status.configure(text="   ".join(bits), text_color=AMBER if warn == "low" else RED if warn else DIM)
        idle = e.state == "disconnected"
        self.connect_btn.configure(text="Connect" if idle else "Disconnect")
        for w in (self.headset, self.address):
            w.configure(state="normal" if idle else "disabled")
        if self.find_btn.cget("text") == "Find":
            self.find_btn.configure(state="normal" if idle else "disabled")

        if self.layout == "sidebar":
            self.side_dot.delete("all")
            self.side_dot.create_oval(1, 1, 11, 11, fill=dot, outline="")
            self.side_status.configure(text=(label(e.headset_name) + (f"\nbattery {e.battery:.0f} %" if e.battery
                                                                       is not None else "")) if connected
                                       else "not connected", text_color=GREEN if connected else DIM)
            if self.current == "connect":
                steps = [("Connect the headset", connected),
                         ("Check the signal: open Brain, dots should be green", connected and bool(e.quality)
                          and all(q == "steady" for q in e.quality)),
                         ("Calibrate the bite: open Gestures", e.jaw is not None),
                         ("Calibrate relax: open Relax", e.relax is not None)]
                first_open = next((i for i, (_, ok) in enumerate(steps) if not ok), None)
                for i, ((mark, what), (t, ok)) in enumerate(zip(self.next_steps, steps)):
                    mark.configure(text="done" if ok else "next" if i == first_open else "",
                                   text_color=GREEN if ok else CYAN)
                    what.configure(text=t, text_color=DIM if ok else TEXT)
            if self.mini is not None and self.mini.winfo_exists():
                g, t = e.last_gesture
                self.mini_vals["clicks"].configure(text=str(e.clicks))
                self.mini_vals["relax"].configure(
                    text=f"{e.relax_score * 100:.0f}%" if e.relax_score is not None else "-",
                    text_color=hex_color(relax_color(e.relax_score)) if e.relax_score is not None else TEXT)
                self.mini_vals["bpm"].configure(text=f"{e.heart:.0f}" if e.heart else "--", text_color=RED)
                self.mini_vals["gesture"].configure(text=e.board.label(g) if g else "-",
                                                    text_color=CYAN if g and now - t < 2 else TEXT)

        # banner while calibrating
        if e.state == "calibrating" and e.instruction:
            self.banner.configure(text=e.instruction)
            self.banner.grid(row=0, column=0, columnspan=2, sticky="ew")
        else:
            self.banner.grid_remove()

        # ----- tiles (setup hints until each is ready) -----
        if self.current == "home":
            self._draw_brain(self.brain_canvas, big=False)
            self.t_brain.sub.configure(text="")
            if e.state == "disconnected":
                self.brain_connect.place(relx=0.5, rely=0.42, anchor="center")
            else:
                self.brain_connect.place_forget()
            g, t = e.last_gesture
            if g and now - t < 0.4:
                self.t_gest.flash()
            if not connected:
                self.t_gest.show(str(len(e.board.rows())), "set up · they work once you connect")
            elif e.jaw is None:
                self.t_gest.show("calibrate bite", "click here · 5 s, face relaxed · head gestures already work")
            else:
                self.t_gest.show(e.board.label(g) if g else "ready",
                                 (f"last gesture · {ago(t)}" if g else "do one: nod, tilt, double bite") +
                                 f" · {len(e.board.rows())} set up")
            if not connected:
                self.t_relax.show("", "after you connect", color=TILE)
            elif e.relax is None or e.relax_score is None:
                self.t_relax.show("calibrate", "click here · 45 s", color=TILE)
            else:
                self.t_relax.show(f"{e.relax_score * 100:.0f}%", "", color=hex_color(relax_color(e.relax_score)))
            self._draw_pulse(connected)
            if not connected:
                self.t_heart.show("", "after you connect", color=TILE)
            elif not e.has_heart:
                self.t_heart.show("--", "no heart sensor", color=TILE)
            else:
                self.t_heart.show(f"{e.heart:.0f}" if e.heart else "--",
                                  "" if e.heart or not connected else "sit still", color=HEART)
            self.t_keys.show("ع / EN", "disconnect, then open it" if connected else "opens in its own window")
            self.t_send.show("on" if e.osc else "off",
                             f"OSC :{e.osc.target[1]} · {e.osc_rate:.0f} msg/s" if e.osc else "OSC to other apps")
            self.t_log.show("\n".join(x[10:] for x in self.log_lines[-3:]), "")
            self.t_help.show("start here" if not connected else "guide", "connect, check, calibrate, use")

        self.head_hist.append((now, e.head[0], e.head[1]))
        # ----- the page that's open -----
        if self.current == "teach" and self.trace is not None and self.trace.winfo_exists():
            self._draw_trace(now)
        if self.current == "brain":
            self._draw_brain(self.brain_big, big=True)
        elif self.current == "gestures":
            self._update_gestures(connected, now)
        elif self.current == "relax":
            enable(self.relax_cal, e.state == "running", primary=True)
            self.relax_bar.delete("all")
            if e.state == "calibrating" and e.cal_what == "relax":
                done = min(1.0, (now - e.cal_start) / e.cal_total)
                self.relax_bar.create_rectangle(0, 0, self.relax_bar.winfo_width() * done, 30, fill=AMBER, outline="")
            if connected and e.relax and e.relax_score is not None and e.state != "calibrating":
                col = hex_color(relax_color(e.relax_score))
                self.relax_big.configure(text=f"{e.relax_score * 100:.0f}%", text_color=TEXT)
                self.relax_bar.create_rectangle(0, 0, self.relax_bar.winfo_width() * e.relax_score, 30, fill=col,
                                                outline="")
                tip = "" if e.relax_rise >= 1.2 else "  (small: check the band sits snugly behind your ears)"
                self.relax_text.configure(text=f"your alpha rises x{e.relax_rise:.1f} with eyes closed{tip}")
            else:
                self.relax_big.configure(text="--", text_color=TEXT)
                self.relax_text.configure(text=f"calibrating… follow the bar at the top · {max(0, e.cal_total - (now - e.cal_start)):.0f} s left in all" if e.state == "calibrating"
                                          else "press Calibrate to start" if connected else "connect the headset first")
        elif self.current == "heart":
            self.heart_big.configure(text=f"{e.heart:.0f}" if e.heart else "--")
            self.heart_text.configure(
                text="beats per minute" if e.heart else
                "connect the headset first" if not connected else
                "this headset has no heart sensor" if not e.has_heart else
                "looking for a clear pulse: sit still for 10 s")
        elif self.current == "keyboard":
            enable(self.keyboard_btn, not connected, primary=True)
            if connected:
                self.kb_note.configure(text="Disconnect first (" + ("top right of the tiles" if self.layout == "tiles"
                                                                    else "on the Connect page") + "): the headset "
                                            "talks to one program at a time, and the keyboard connects by itself.",
                                       text_color=AMBER)
            elif "Disconnect first" in self.kb_note.cget("text"):
                self.kb_note.configure(text="")
        self.after(100, self._refresh)

    def _draw_pulse(self, connected):
        """The heart tile shows your actual pulse wave (light bounced off your forehead), not just a number."""
        c = self.pulse_canvas
        c.delete("all")
        c.configure(bg=self.t_heart.color if time.time() >= self.t_heart.flash_until else CYAN)
        wave = self.engine.heart_wave if connected and self.engine.has_heart else None
        if wave is None or len(wave) < 4:
            return
        w, h = c.winfo_width(), c.winfo_height()
        span = max(1e-6, float(abs(wave).max()))
        step = max(1, len(wave) // 160)
        pts = []
        for j in range(0, len(wave), step):
            pts += [w * j / (len(wave) - 1), h / 2 - wave[j] / span * (h / 2 - 4)]
        c.create_line(*pts, fill=TEXT if self.engine.heart else "#e9a3a3", width=2, smooth=True)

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
        enable(self.jaw_cal, e.state == "running", primary=True)
        # bite meter: the line is the click threshold; the bar is full at 3x it
        c = self.bite_canvas
        c.delete("all")
        w = c.winfo_width()
        if connected and e.jaw:
            frac = min(1.0, e.strength / (THRESHOLD * 3))
            c.create_rectangle(0, 0, w * frac, 26, fill=RED if e.biting else CYAN, outline="")
            c.create_line(w / 3, 0, w / 3, 26, fill=TEXT, width=2)
            self.bite_text.configure(text=f"x{e.strength:.1f}  (a bite crosses the line)  ·  {e.clicks} double bites")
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
            h.create_oval(x - 18, y - 18, x + 18, y + 18, fill="#0e3a44", outline="")
            h.create_oval(x - 11, y - 11, x + 11, y + 11, fill=CYAN, outline="")
        else:
            h.create_text(hw / 2, hh / 2 + 24, text="no motion sensor" if connected else "not connected",
                          fill=DIM, font=font(12))
        for name, (title, menu, last, cell) in self.gest_rows.items():
            t = e.board.last.get(name)
            fresh = bool(t) and now - t < 3
            last.configure(text=ago(t), text_color=CYAN if fresh else DIM)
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
    ap.add_argument("--layout", choices=["tiles", "sidebar"], default=load_settings().get("layout", "tiles"))
    ap.add_argument("--screenshot", help=argparse.SUPPRESS)          # for automatic visual checks
    ap.add_argument("--demo", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    testing = bool(args.demo or args.screenshot)
    gestures_file = None
    if testing:                              # a throwaway gestures file: tests never touch yours
        import tempfile
        gestures_file = Path(tempfile.mkdtemp()) / "gestures.json"
    app = App(args.headset, gestures_file=gestures_file, testing=testing, layout=args.layout)
    if testing:
        sys.path.insert(0, str(Path(__file__).parent / "tests"))
        import app_selftest
        app_selftest.drive(app, args.screenshot)
    app.mainloop()


if __name__ == "__main__":
    main()
