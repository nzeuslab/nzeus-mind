"""
Right-to-left: makes the whole window read right to left while Arabic is on, without changing how each
page is built.

    import nzeus_mind.rtl                  # once, before the window is made (it hooks into tkinter)
    mirror(frame, 3)                       # this frame's 3 grid columns swap sides in Arabic

How (only while Arabic is on; English is never touched):
  * every text a label, button, menu or drawing shows is looked up in the Arabic table (lang.tr) and
    marked as right-to-left (bidi_line below), wrapping long text into lines first;
  * pack / grid / place swap left and right (side, sticky, anchor, padx), and frames marked with
    mirror() swap their columns, so the first column ends up on the right.
Why the text needs help: Tk on Windows treats every line as left-to-right. Arabic words come out right,
but numbers, %, English names and a full stop at the end land on the wrong side.
"""
import re
import tkinter as tk

import customtkinter as ctk

from nzeus_mind.lang import is_rtl, tr

# ---------------- the reading order of one line ----------------
_ARABIC = re.compile("[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
RLM = "‏"          # "right-to-left mark": invisible; tells Windows this line reads right to left


def bidi_line(line):
    """A line with Arabic in it, wrapped in two invisible right-to-left marks. Windows then orders the whole
    line right to left by itself: English names, numbers, % and brackets land on the right side
    (tested 2026-11-30: without the marks, '1  التوصيل' showed the 1 on the wrong end, '97%' lost its %)."""
    if not _ARABIC.search(line):
        return line                                  # no Arabic in it: an English line stays as it is
    return RLM + line + RLM


# Tk on Windows draws a long line in pieces of about 100 characters, and in Arabic the pieces land in the
# wrong order (tested 2026-11-30: a 95-character line was fine, 130 came out scrambled). So no line is
# ever longer than this; a longer one wraps at a space.
MAX_LINE = 90


def _wrap(text, measure=None, width=0):
    """Break text into lines no wider than width (pixels) and no longer than MAX_LINE characters, at spaces."""
    lines = []
    for para in text.split("\n"):
        if len(para) <= MAX_LINE and (measure is None or width <= 0 or measure(para) <= width):
            lines.append(para)                       # fits: kept exactly, spaces at its ends too (" mind")
            continue
        line = ""
        for word in para.split(" "):
            test = word if not line else line + " " + word
            too_wide = measure is not None and width > 0 and measure(test) > width
            if line and (too_wide or len(test) > MAX_LINE):
                lines.append(line)
                line = word
            else:
                line = test
        lines.append(line)
    return lines


def visual(text, measure=None, width=0):
    """A whole text (translated already) as Tk should draw it: wrapped first, then each line marked."""
    if not text:
        return text
    return "\n".join(bidi_line(line) for line in _wrap(text, measure, width))   # (English lines get no marks)


# ---------------- swapping left and right ----------------
SIDE = {"left": "right", "right": "left"}
ANCHOR = {"w": "e", "e": "w", "nw": "ne", "ne": "nw", "sw": "se", "se": "sw"}
JUSTIFY = {"left": "right", "right": "left"}


def _sticky(s):
    return "".join({"w": "e", "e": "w"}.get(c, c) for c in str(s))


def _pad(p):
    if isinstance(p, (tuple, list)) and len(p) == 2:
        return (p[1], p[0])
    if isinstance(p, str) and len(p.split()) == 2:
        return " ".join(reversed(p.split()))
    return p


def mirror(widget, columns):
    """In Arabic, this widget's grid columns swap sides (column 0 becomes the last). Call it right after
    making the widget, before anything is put in its grid."""
    widget._nz_cols = columns
    return widget


def _inside_menu(master):
    """customtkinter's drop-down menu lays out its own insides (words, then the arrow at the right edge it
    draws itself). Swapping those sides put the words over the arrow (critique 2026-11-30), so they're left
    alone; the app right-aligns the words instead (option_menu, anchor "e")."""
    return isinstance(master, (ctk.CTkOptionMenu, ctk.CTkComboBox))


def _columns(master):
    n = getattr(master, "_nz_cols", None)
    if n:
        return n
    if isinstance(master, (ctk.CTkSwitch, ctk.CTkCheckBox)):
        return 3                                     # their box and their words swap sides
    return None


_grid, _pack, _place = tk.Grid.grid_configure, tk.Pack.pack_configure, tk.Place.place_configure
_colconf = tk.Misc.grid_columnconfigure


def grid(self, cnf={}, **kw):
    if is_rtl() and not _inside_menu(self.master):
        kw = {**cnf, **kw}
        cnf = {}
        if "sticky" in kw:
            kw["sticky"] = _sticky(kw["sticky"])
        if "padx" in kw:
            kw["padx"] = _pad(kw["padx"])
        n = _columns(kw.get("in_") or self.master)
        if n and "column" in kw:
            kw["column"] = n - int(kw["column"]) - int(kw.get("columnspan", 1))
    return _grid(self, cnf, **kw)


def pack(self, cnf={}, **kw):
    if is_rtl() and not _inside_menu(self.master):
        kw = {**cnf, **kw}
        cnf = {}
        if "side" in kw:
            kw["side"] = SIDE.get(kw["side"], kw["side"])
        if "anchor" in kw:
            kw["anchor"] = ANCHOR.get(kw["anchor"], kw["anchor"])
        if "padx" in kw:
            kw["padx"] = _pad(kw["padx"])
    return _pack(self, cnf, **kw)


def place(self, cnf={}, **kw):
    if is_rtl() and "relx" in kw and not _inside_menu(self.master):   # (customtkinter's own places: no relx)
        kw = {**cnf, **kw}
        cnf = {}
        kw["relx"] = 1 - float(kw["relx"])
        if "x" in kw:
            kw["x"] = -kw["x"]
        if "anchor" in kw:
            kw["anchor"] = ANCHOR.get(kw["anchor"], kw["anchor"])
    return _place(self, cnf, **kw)


def columnconfigure(self, index, cnf={}, **kw):
    n = getattr(self, "_nz_cols", None)
    if is_rtl() and n:
        if isinstance(index, (tuple, list)):
            index = tuple(n - 1 - int(i) for i in index)
        elif isinstance(index, int) or str(index).isdigit():
            index = n - 1 - int(index)
    return _colconf(self, index, cnf, **kw)


_scroll_grid = ctk.CTkScrollableFrame._create_grid


def scroll_grid(self):
    """A scrolling list: in Arabic its scrollbar sits on the left."""
    if is_rtl():
        mirror(self._parent_frame, 2)
    return _scroll_grid(self)


ctk.CTkScrollableFrame._create_grid = scroll_grid
tk.Grid.grid = tk.Grid.grid_configure = grid
tk.Pack.pack = tk.Pack.pack_configure = pack
tk.Place.place = tk.Place.place_configure = place
tk.Misc.grid_columnconfigure = tk.Misc.columnconfigure = columnconfigure


# ---------------- texts: labels (inside every customtkinter widget), drawings, menus ----------------
_label_init, _label_conf = tk.Label.__init__, tk.Label.configure


def _measure(widget, font):
    return lambda s: int(widget.tk.call("font", "measure", font, s))


def _draw(label):
    """Put the label's text on screen: translated, wrapped by us (Tk would wrap it in the wrong order),
    each line in reading order."""
    font = label.cget("font")
    _label_conf(label, text=visual(label._nz_text, _measure(label, font), label._nz_wrap), wraplength=0)


def _flip_text_options(kw):
    if "anchor" in kw:
        kw["anchor"] = ANCHOR.get(kw["anchor"], kw["anchor"])
    if "justify" in kw:
        kw["justify"] = JUSTIFY.get(kw["justify"], kw["justify"])
    return kw


def label_init(self, master=None, cnf={}, **kw):
    if not is_rtl():
        return _label_init(self, master, cnf, **kw)
    kw = {**cnf, **kw} if _inside_menu(master) else _flip_text_options({**cnf, **kw})
    self._nz_text = tr(str(kw.pop("text", "")))
    self._nz_wrap = int(float(kw.pop("wraplength", 0) or 0))
    kw.setdefault("justify", "right")
    _label_init(self, master, **kw)
    _draw(self)


def label_configure(self, cnf=None, **kw):
    if not is_rtl() or isinstance(cnf, str) or (cnf is None and not kw) or not hasattr(self, "_nz_text"):
        return _label_conf(self, cnf, **kw)
    kw = {**(cnf or {}), **kw}
    if not _inside_menu(self.master):
        kw = _flip_text_options(kw)
    redraw = "font" in kw
    if "text" in kw:
        self._nz_text = tr(str(kw.pop("text")))
        redraw = True
    if "wraplength" in kw:
        self._nz_wrap = int(float(kw.pop("wraplength") or 0))
        redraw = True
    result = _label_conf(self, **kw) if kw else None
    if redraw:
        _draw(self)
    return result


tk.Label.__init__ = label_init
tk.Label.configure = tk.Label.config = label_configure

_create_text = tk.Canvas.create_text


def create_text(self, *args, **kw):
    if is_rtl() and kw.get("text"):
        width = kw.get("width") or 0
        font = kw.get("font", "TkDefaultFont")
        kw["text"] = visual(tr(str(kw["text"])), _measure(self, font), float(width))
        if "\n" in kw["text"]:
            kw.setdefault("justify", "right")
    return _create_text(self, *args, **kw)


tk.Canvas.create_text = create_text

_add_command, _insert_command = tk.Menu.add_command, tk.Menu.insert_command


def add_command(self, cnf={}, **kw):
    if is_rtl() and "label" in kw:
        kw["label"] = visual(tr(str(kw["label"])))
    return _add_command(self, cnf, **kw)


def insert_command(self, index, cnf={}, **kw):
    if is_rtl() and "label" in kw:
        kw["label"] = visual(tr(str(kw["label"])))
    return _insert_command(self, index, cnf, **kw)


tk.Menu.add_command, tk.Menu.insert_command = add_command, insert_command
