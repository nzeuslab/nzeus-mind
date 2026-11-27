"""
Types into whatever app is in front (WhatsApp, Word, a browser, Notepad...), like an on-screen keyboard.

    typer = AppTyper(own_pids={os.getpid()})
    typer.sync("سلام")      # types what's new since last time (and backspaces what was removed)
    typer.enter()           # presses Enter (sends the message in chat apps)

How: Windows' SendInput with "Unicode" key presses, so any character (Arabic too) arrives as typed,
whatever keyboard language Windows is set to. Only the DIFFERENCE is sent each time: the keyboard keeps
the whole message, and sync() compares it with what was already typed. One function handles letters,
delete, space and whole suggested words, and nothing gets typed twice.

Nothing is typed into NZEUS Mind's own windows: if one of them is in front, the text waits and is typed
as soon as you click into another app.
"""
import ctypes
import os
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK_BACK, VK_RETURN = 0x08, 0x0D
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):      # only here so INPUT has the size Windows expects
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]


def _key(vk=0, scan=0, flags=0):
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
    return inp


def _send(inputs):
    arr = (INPUT * len(inputs))(*inputs)
    return user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)) == len(inputs)


def press_vk(vk, times=1):
    """Press and release a normal key (Backspace, Enter) `times` times."""
    return _send([k for _ in range(times) for k in (_key(vk=vk), _key(vk=vk, flags=KEYEVENTF_KEYUP))])


def type_text(text):
    """Type text as Unicode key presses (each UTF-16 unit is one press, so every script works)."""
    units = text.encode("utf-16-le")
    codes = [int.from_bytes(units[i:i + 2], "little") for i in range(0, len(units), 2)]
    if not codes:
        return True
    keys = []
    for c in codes:
        keys += [_key(scan=c, flags=KEYEVENTF_UNICODE), _key(scan=c, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)]
    return _send(keys)


def foreground():
    """(window handle, process id, title) of the window in front."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None, 0, ""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return hwnd, pid.value, buf.value


def diff(old, new):
    """How to turn `old` into `new` by typing at the end: (backspaces, text to type)."""
    same = 0
    for a, b in zip(old, new):
        if a != b:
            break
        same += 1
    return len(old) - same, new[same:]


class AppTyper:
    def __init__(self, own_pids=(), own_titles=("NZEUS Mind",)):
        self.sent = ""                      # what has been typed into the app since the last Enter
        self.own_pids = set(own_pids)
        self.own_titles = tuple(own_titles)
        # tests set this so a test run can only ever type into the test's own text box, never into
        # a chat you happen to click while it runs
        self.only_into = os.environ.get("NZEUS_TYPE_ONLY_INTO", "")

    def target(self):
        """Title of the app that would receive the typing, or None if it's one of ours / nothing."""
        hwnd, pid, title = foreground()
        if not hwnd or pid in self.own_pids or title.startswith(self.own_titles):
            return None
        if self.only_into and title != self.only_into:
            return None
        return title or "(untitled window)"

    def sync(self, text):
        """Make the app's text match `text`. Returns True if the app is up to date."""
        if text == self.sent:
            return True
        if self.target() is None:
            return False                    # wait: typed as soon as another app is in front
        back, add = diff(self.sent, text)
        ok = (press_vk(VK_BACK, back) if back else True) and type_text(add)
        if ok:
            self.sent = text
        return ok

    def enter(self):
        """Press Enter (sends the message in chat apps) and start a new message."""
        if self.target() is None:
            return False
        if press_vk(VK_RETURN):
            self.sent = ""
            return True
        return False
