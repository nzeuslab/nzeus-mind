r"""
NZEUS Mind - the app window.

One window for everything: connect the headset, calibrate, watch your jaw and
relax meters live, choose what a double bite does, and let the lights follow
your relax level. Every session is recorded automatically.

Run:  .venv\Scripts\python.exe nzeus_mind_app.py
      .venv\Scripts\python.exe nzeus_mind_app.py --headset fake   (test without a headset)
      .venv\Scripts\python.exe nzeus_mind_app.py --keyboard       (the hands-free keyboard; the .exe uses this)
"""
import argparse
import subprocess
import sys
import threading
from pathlib import Path

import customtkinter as ctk

from nzeus_mind.actions import CHOICES
from nzeus_mind.colors import relax_color
from nzeus_mind.device import (ADDRESS_HINT, ADDRESS_NEEDED, HEADSETS, battery_warning, connection, find_bluetooth,
                               label, saved_address)
from nzeus_mind.paths import FROZEN, load_settings, save_settings
from nzeus_mind.engine import Engine, JAW_CAL_SECONDS, RELAX_CAL_SECONDS
from nzeus_mind.jaw import THRESHOLD

# NZEUS look: dark tiles with a cyan accent (matches the Stream Deck icons)
BG, CARD, TEXT, DIM = "#0d1117", "#161b22", "#e6edf3", "#8b949e"
CYAN, RED, GREEN, AMBER = "#22d3ee", "#f85149", "#3fb950", "#f0a020"
TRACK = "#21262d"          # empty part of the meters
LABEL_TO_KIND = {label(k): k for k in HEADSETS}     # the drop-down shows names, the code uses short keys


def hex_color(rgb):
    return "#%02x%02x%02x" % rgb


_FAMILY = None


def ui_font(size, weight="normal"):
    """Windows 11 calls its UI font 'Segoe UI Variable Text', Windows 10 'Segoe UI'.
    Asking for a missing font silently gives a typewriter font, so pick one that exists."""
    global _FAMILY
    if _FAMILY is None:
        import tkinter.font
        installed = set(tkinter.font.families())
        _FAMILY = next((f for f in ["Segoe UI Variable Text", "Segoe UI", "Arial"] if f in installed), "TkDefaultFont")
    return (_FAMILY, size, weight)


class App(ctk.CTk):
    def __init__(self, headset):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.engine = Engine()
        self.title("NZEUS Mind")
        self.geometry("960x700")
        self.minsize(900, 660)
        self.configure(fg_color=BG)
        self.grid_columnconfigure((0, 1), weight=1, uniform="cards")
        self.grid_rowconfigure(4, weight=1)

        self._header(headset)
        self._headset_row(headset)
        self._banner()
        self._jaw_card()
        self._relax_card()
        self._log_box()

        self.bind("<Key-f>", lambda e: self.engine.mark("false_click"))
        self.bind("<Key-m>", lambda e: self.engine.mark("missed"))
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(100, self._refresh)

    # ---------- layout ----------

    def _header(self, headset):
        bar = ctk.CTkFrame(self, fg_color=BG)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(18, 6))
        bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(bar, text="NZEUS MIND", font=("Bahnschrift", 26, "bold"), text_color=CYAN).grid(row=0, column=0, sticky="w")
        self.status = ctk.CTkLabel(bar, text="●  Disconnected", font=ui_font(14), text_color=DIM)
        self.status.grid(row=0, column=1, sticky="w", padx=18)
        self.battery = ctk.CTkLabel(bar, text="", font=ui_font(14), text_color=DIM)
        self.battery.grid(row=0, column=2, padx=10)
        self.connect_btn = ctk.CTkButton(bar, text="Connect", width=120, fg_color=CYAN, text_color=BG,
                                         hover_color="#67e8f9", command=self._toggle_connect)
        self.connect_btn.grid(row=0, column=4)

    def _headset_row(self, headset):
        """Which headset + its address (Bluetooth address, COM port or serial number, depending on the headset)."""
        row = ctk.CTkFrame(self, fg_color=BG)
        row.grid(row=1, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 2))
        row.grid_columnconfigure(4, weight=1)
        ctk.CTkLabel(row, text="Headset", font=ui_font(13), text_color=DIM).grid(row=0, column=0, padx=(0, 8))
        self.headset = ctk.CTkOptionMenu(row, values=list(LABEL_TO_KIND), width=230, fg_color="#21262d",
                                         button_color="#30363d", button_hover_color="#3d444d",
                                         dropdown_fg_color=CARD, command=lambda _: self._headset_changed())
        self.headset.set(label(headset))
        self.headset.grid(row=0, column=1)
        self.address = ctk.CTkEntry(row, width=230, fg_color="#21262d", border_color="#30363d", text_color=TEXT)
        self.address.grid(row=0, column=2, padx=(8, 4))
        self.find_btn = ctk.CTkButton(row, text="Find", width=60, fg_color="#21262d", hover_color="#30363d",
                                      command=self._find)
        self.find_btn.grid(row=0, column=3, sticky="w")
        self.keyboard_btn = ctk.CTkButton(row, text="Hands-free keyboard", width=170, fg_color="#21262d",
                                          hover_color="#30363d", command=self._open_keyboard)
        self.keyboard_btn.grid(row=0, column=5, sticky="e")
        self._headset_changed()

    def _kind(self):
        return LABEL_TO_KIND[self.headset.get()]

    def _headset_changed(self):
        """Show the address box only when this headset uses one, with what to type in it."""
        kind = self._kind()
        how = connection(kind)
        self.address.delete(0, "end")
        if how == "mac":
            self.find_btn.grid()
        else:
            self.find_btn.grid_remove()          # only Bluetooth headsets can be searched for
        if how == "none":
            self.address.grid_remove()
            return
        self.address.grid()
        self.address.configure(placeholder_text=ADDRESS_HINT[how])
        if saved_address(kind):
            self.address.insert(0, saved_address(kind))
        else:
            self.focus()                     # let the grey hint show

    def _find(self, then_connect=False):
        """Search for the chosen headset over Bluetooth and put its address in the box.
        The search runs in the background: Windows refuses a Bluetooth scan from the window's own thread."""
        kind = self._kind()
        self.find_btn.configure(state="disabled", text="...")
        self.engine.say(f"Searching for a {label(kind)} for 8 s (turn it on; close its phone app)...")

        def search():
            try:
                found = find_bluetooth(kind)
            except Exception as e:
                found, error = [], e
            else:
                error = None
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
            if then_connect:
                self.engine.say(f"Found it: {address}{more}.")
                self._toggle_connect()
            else:
                self.engine.say(f"Found it: {address}{more}. Now press Connect.")

    def _remember(self):
        """Save the chosen headset and its address for next time (and for the keyboard)."""
        settings = load_settings()
        settings["headset"] = self._kind()
        if connection(self._kind()) != "none":
            settings.setdefault("addresses", {})[self._kind()] = self.address.get().strip()
        save_settings(settings)

    def _banner(self):
        self.banner = ctk.CTkLabel(self, text="Turn on the headset, put it on, then press Connect.",
                                   font=ui_font(16), text_color=TEXT, fg_color=CARD,
                                   corner_radius=10, height=44)
        self.banner.grid(row=2, column=0, columnspan=2, sticky="ew", padx=20, pady=6)

    def _card(self, column, title):
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        card.grid(row=3, column=column, sticky="nsew", padx=(20 if column == 0 else 8, 8 if column == 0 else 20), pady=8)
        card.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(card, fg_color=CARD)
        top.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 4))
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(top, text=title, font=("Bahnschrift", 18, "bold"), text_color=TEXT).grid(row=0, column=0, sticky="w")
        switch = ctk.CTkSwitch(top, text="", width=46, progress_color=CYAN)
        switch.select()
        switch.grid(row=0, column=1, sticky="e")
        return card, switch

    def _jaw_card(self):
        card, self.jaw_switch = self._card(0, "JAW SWITCH")
        self.jaw_switch.configure(command=lambda: setattr(self.engine, "jaw_enabled", bool(self.jaw_switch.get())))
        ctk.CTkLabel(card, text="Double bite (two quick bites, then pause) = click",
                     font=ui_font(12), text_color=DIM).grid(row=1, column=0, sticky="w", padx=18)
        self.jaw_cal = ctk.CTkButton(card, text=f"Calibrate  ({JAW_CAL_SECONDS} s)", command=self.engine.calibrate_jaw,
                                     fg_color="#21262d", hover_color="#30363d", state="disabled")
        self.jaw_cal.grid(row=2, column=0, sticky="w", padx=18, pady=10)
        self.bite_bar = ctk.CTkProgressBar(card, height=18, progress_color=CYAN, fg_color="#21262d")
        self.bite_bar.set(0)
        self.bite_bar.grid(row=3, column=0, sticky="ew", padx=18)
        self.bite_text = ctk.CTkLabel(card, text="bite strength  -", font=ui_font(12), text_color=DIM)
        self.bite_text.grid(row=4, column=0, sticky="w", padx=18)
        self.clicks = ctk.CTkLabel(card, text="0", font=("Bahnschrift", 44, "bold"), text_color=TEXT)
        self.clicks.grid(row=5, column=0, sticky="w", padx=18, pady=(6, 0))
        ctk.CTkLabel(card, text="clicks", font=ui_font(12), text_color=DIM).grid(row=6, column=0, sticky="w", padx=18)

        row = ctk.CTkFrame(card, fg_color=CARD)
        row.grid(row=7, column=0, sticky="ew", padx=18, pady=(12, 4))
        ctk.CTkLabel(row, text="Click does:", text_color=TEXT).pack(side="left")
        self.action = ctk.CTkComboBox(row, values=CHOICES + ["beep"], width=200, command=self.engine.set_action,
                                      fg_color="#21262d", border_color="#30363d", button_color="#30363d",
                                      button_hover_color="#3d444d", dropdown_fg_color=CARD)
        # default: Govee lights if this network has any, otherwise play/pause (works for everyone)
        self.engine.set_action("auto")
        self.action.set("lights" if self.engine.action.label == "Toggle lights" else "play-pause")
        self.action.pack(side="left", padx=8)
        self.action.bind("<Return>", lambda e: self.engine.set_action(self.action.get()))

        fb = ctk.CTkFrame(card, fg_color=CARD)
        fb.grid(row=8, column=0, sticky="w", padx=18, pady=(6, 16))
        ctk.CTkButton(fb, text="Wrong click  (F)", width=130, fg_color="#21262d", hover_color="#30363d",
                      command=lambda: self.engine.mark("false_click")).pack(side="left")
        ctk.CTkButton(fb, text="Missed  (M)", width=110, fg_color="#21262d", hover_color="#30363d",
                      command=lambda: self.engine.mark("missed")).pack(side="left", padx=8)

    def _relax_card(self):
        card, self.relax_switch = self._card(1, "RELAX")
        self.relax_switch.configure(command=lambda: setattr(self.engine, "relax_enabled", bool(self.relax_switch.get())))
        ctk.CTkLabel(card, text="Alpha brain waves: higher = more relaxed",
                     font=ui_font(12), text_color=DIM).grid(row=1, column=0, sticky="w", padx=18)
        total = 2 * RELAX_CAL_SECONDS + 5
        self.relax_cal = ctk.CTkButton(card, text=f"Calibrate  ({total} s)", command=self.engine.calibrate_relax,
                                       fg_color="#21262d", hover_color="#30363d", state="disabled")
        self.relax_cal.grid(row=2, column=0, sticky="w", padx=18, pady=10)
        self.relax_bar = ctk.CTkProgressBar(card, height=18, fg_color="#21262d", progress_color=AMBER)
        self.relax_bar.set(0)
        self.relax_bar.grid(row=3, column=0, sticky="ew", padx=18)
        self.relax_text = ctk.CTkLabel(card, text="not calibrated", font=ui_font(12), text_color=DIM)
        self.relax_text.grid(row=4, column=0, sticky="w", padx=18)
        self.relax_pct = ctk.CTkLabel(card, text="-", font=("Bahnschrift", 44, "bold"), text_color=TEXT)
        self.relax_pct.grid(row=5, column=0, sticky="w", padx=18, pady=(6, 0))
        ctk.CTkLabel(card, text="relaxed", font=ui_font(12), text_color=DIM).grid(row=6, column=0, sticky="w", padx=18)
        self.lights_box = ctk.CTkCheckBox(card, text="Lights follow my relax level", fg_color=CYAN,
                                          command=self._toggle_lights)
        self.lights_box.grid(row=7, column=0, sticky="w", padx=18, pady=(12, 16))

    def _log_box(self):
        self.log = ctk.CTkTextbox(self, height=120, fg_color=CARD, text_color=DIM, font=("Consolas", 12),
                                  corner_radius=12)
        self.log.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=20, pady=(6, 18))
        self.log.configure(state="disabled")

    # ---------- actions ----------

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
            self.engine.say("Disconnect first: the headset can only talk to one program at a time.")
            return
        self._remember()
        if FROZEN:                           # the .exe starts itself in keyboard mode
            cmd = [sys.executable, "--keyboard", "--headset", self._kind()]
        else:
            cmd = [sys.executable, str(Path(__file__).resolve().parent / "type_hands_free.py"), "--headset", self._kind()]
        subprocess.Popen(cmd)
        self.engine.say("Opening the hands-free keyboard (it connects to the headset by itself).")

    def _toggle_lights(self):
        if not self.engine.set_drive_lights(bool(self.lights_box.get())):
            self.lights_box.deselect()

    def _close(self):
        self.engine.disconnect()
        self.after(300, self.destroy)

    # ---------- live update, 10 times a second ----------

    def _refresh(self):
        e = self.engine
        while not e.log.empty():
            self.log.configure(state="normal")
            self.log.insert("end", e.log.get() + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")

        connected = e.state in ("running", "calibrating")
        colors = {"disconnected": DIM, "connecting": AMBER, "running": GREEN, "calibrating": AMBER}
        self.status.configure(text=f"●  {e.state.capitalize()}", text_color=colors[e.state])
        self.connect_btn.configure(text="Disconnect" if e.state != "disconnected" else "Connect")
        self.headset.configure(state="disabled" if e.state != "disconnected" else "normal")
        self.address.configure(state="disabled" if e.state != "disconnected" else "normal")
        if self.find_btn.cget("text") == "Find":
            self.find_btn.configure(state="disabled" if e.state != "disconnected" else "normal")
        self.keyboard_btn.configure(state="disabled" if e.state != "disconnected" else "normal")
        warn = battery_warning(e.battery)                  # amber when low, red when almost empty
        self.battery.configure(text=(f"battery {e.battery:.0f} %" + ("  - charge it!" if warn else ""))
                               if e.battery is not None else "",
                               text_color={"low": AMBER, "empty": RED}.get(warn, DIM))
        busy = e.state != "running"
        self.jaw_cal.configure(state="disabled" if busy else "normal")
        self.relax_cal.configure(state="disabled" if busy else "normal")

        if e.state == "calibrating":
            self.banner.configure(text=e.instruction, text_color=BG, fg_color=AMBER, font=ui_font(18, "bold"))
        elif e.state == "running" and (e.jaw is None or e.relax is None):
            todo = " and ".join(n for n, ok in (("Jaw switch", e.jaw), ("Relax", e.relax)) if ok is None)
            self.banner.configure(text=f"Connected. Press Calibrate on: {todo}.", text_color=TEXT,
                                  fg_color=CARD, font=ui_font(16))
        elif e.state == "running":
            self.banner.configure(text="All set. Double bite to click, relax to turn the meter blue.",
                                  text_color=TEXT, fg_color=CARD, font=ui_font(16))
        elif e.state == "connecting":
            self.banner.configure(text="Connecting... (up to 20 s)", text_color=TEXT, fg_color=CARD,
                                  font=ui_font(16))
        else:
            self.banner.configure(text="Turn on the headset, put it on, then press Connect.", text_color=TEXT,
                                  fg_color=CARD, font=ui_font(16))

        # Jaw meter: bar is full at 3x the trigger line
        if connected and e.jaw:
            self.bite_bar.set(min(1.0, e.strength / (THRESHOLD * 3)))
            self.bite_bar.configure(progress_color=RED if e.biting else CYAN)
            self.bite_text.configure(text=f"bite strength x{e.strength:4.1f}   (click line x{THRESHOLD:g})"
                                          + ("   BITE" if e.biting else ""))
        else:
            self.bite_bar.set(0)
            self.bite_bar.configure(progress_color=TRACK)       # hide the dot an empty bar still draws
            self.bite_text.configure(text="calibrate to start" if connected else "bite strength  -")
        self.clicks.configure(text=str(e.clicks))

        # Relax meter: bar and number take the same colour the lights get
        if connected and e.relax and e.relax_score is not None:
            rgb = relax_color(e.relax_score)
            self.relax_bar.set(e.relax_score)
            self.relax_bar.configure(progress_color=hex_color(rgb))
            self.relax_pct.configure(text=f"{e.relax_score * 100:.0f}%", text_color=hex_color(rgb))
            self.relax_text.configure(text=f"alpha rises x{e.relax_rise:.1f} with eyes closed")
        else:
            self.relax_bar.set(0)
            self.relax_bar.configure(progress_color=TRACK)
            self.relax_pct.configure(text="-", text_color=TEXT)
            self.relax_text.configure(text="calibrate to start" if connected else "not calibrated")

        self.after(100, self._refresh)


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
    import time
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
    args = ap.parse_args()
    app = App(args.headset)
    if args.demo or args.screenshot:
        sys.path.insert(0, str(Path(__file__).parent / "tests"))
        import app_selftest
        app_selftest.drive(app, args.screenshot)
    app.mainloop()


if __name__ == "__main__":
    main()
