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
until the intended app is in front. After typing starts, the message stays with that window
and focused control until Enter succeeds.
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


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                *[(name, wintypes.HWND) for name in ("hwndActive", "hwndFocus", "hwndCapture",
                                                    "hwndMenuOwner", "hwndMoveSize", "hwndCaret")],
                ("rcCaret", wintypes.RECT)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GUITHREADINFO)]
user32.GetGUIThreadInfo.restype = wintypes.BOOL


def _key(vk=0, scan=0, flags=0):
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
    return inp


def _send(inputs):
    arr = (INPUT * len(inputs))(*inputs)
    return user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)) == len(inputs)


def press_vk(vk, times=1):
    """Press and release a normal key (Backspace, Enter) `times` times."""
    return _send(_virtual_keys(vk, times))


def _virtual_keys(vk, times=1):
    return [k for _ in range(times) for k in (_key(vk=vk), _key(vk=vk, flags=KEYEVENTF_KEYUP))]


def type_text(text):
    """Type text as Unicode key presses (each UTF-16 unit is one press, so every script works)."""
    return not text or _send(_unicode_keys(text))


def _unicode_keys(text):
    units = text.encode("utf-16-le")
    codes = [int.from_bytes(units[i:i + 2], "little") for i in range(0, len(units), 2)]
    keys = []
    for c in codes:
        keys += [_key(scan=c, flags=KEYEVENTF_UNICODE), _key(scan=c, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)]
    return keys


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


def focused_control(hwnd):
    """Return the focused Windows control if it still belongs to this foreground window."""
    info = GUITHREADINFO()
    info.cbSize = ctypes.sizeof(info)
    if user32.GetGUIThreadInfo(0, ctypes.byref(info)) and info.hwndActive == hwnd:
        return info.hwndFocus
    return None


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
        self._destination = None
        self.input_failed = False
        self.own_pids = set(own_pids)
        self.own_titles = tuple(own_titles)
        # tests set this so a test run can only ever type into the test's own text box, never into
        # a chat you happen to click while it runs
        self.only_into = os.environ.get("NZEUS_TYPE_ONLY_INTO", "")

    def target(self):
        """Title of the app that would receive the typing, or None if it's one of ours / nothing."""
        dest = self._current_destination()
        if self._accepts(dest):
            return dest[2] or "(untitled window)"
        return None

    @property
    def waiting_for_original(self):
        return self._destination is not None and not self.target()

    def _current_destination(self):
        hwnd, pid, title = foreground()
        if not hwnd or pid in self.own_pids or title.startswith(self.own_titles):
            return None
        if self.only_into and title != self.only_into:
            return None
        # the focused text box, when Windows can tell (some apps, like UWP ones, don't say: None still types)
        return hwnd, pid, title, focused_control(hwnd)

    @staticmethod
    def _key(dest):
        """Which window and text box a message belongs to. NOT the title: many apps change their title while
        you type (Notepad adds "*", a chat app shows "(1)" when a message arrives), and that must not freeze
        the message (2026-11-30)."""
        return None if dest is None else (dest[0], dest[1], dest[3])

    def _accepts(self, dest):
        return dest is not None and not self.input_failed and \
            (self._destination is None or self._key(dest) == self._key(self._destination))

    def sync(self, text):
        """Make the app's text match `text`. Returns True if the app is up to date."""
        dest = self._current_destination()
        if not self._accepts(dest):
            return False
        if text == self.sent:
            return True
        back, add = diff(self.sent, text)
        keys = _virtual_keys(VK_BACK, back) + _unicode_keys(add)
        if self._key(self._current_destination()) != self._key(dest):     # focus moved this very moment
            return False
        self._destination = dest
        if not _send(keys):
            # Windows may have delivered only part of the batch. Retrying could corrupt the text.
            self.input_failed = True
            return False
        self.sent = text
        return True

    def enter(self):
        """Press Enter (sends the message in chat apps) and start a new message."""
        dest = self._current_destination()
        if self._destination is None or not self._accepts(dest):
            return False
        if press_vk(VK_RETURN):
            self.sent = ""
            self._destination = None
            return True
        self.input_failed = True
        return False
