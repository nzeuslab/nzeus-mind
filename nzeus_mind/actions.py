"""
Actions: what a trigger (like a double bite) should DO.

    act = make_action("auto")              # smart lights if any are found, otherwise play/pause
    act = make_action("lights")            # toggle all smart lights (any brand, see lights.py)
    act = make_action("play-pause")        # media key: pause / play music or video
    act = make_action("keys:ctrl+alt+f9")  # any keyboard shortcut (OBS, Discord, games...)
    act.run()                              # returns a short text saying what happened

Keyboard shortcuts work with almost any app, so they're the most universal choice.
"""
from pynput.keyboard import Controller, Key

MEDIA = {
    "play-pause": Key.media_play_pause,
    "next-track": Key.media_next,
    "prev-track": Key.media_previous,
    "mute": Key.media_volume_mute,
}

# Names you can use in "keys:..." shortcuts, besides single letters/digits
KEY_NAMES = {"ctrl": Key.ctrl, "alt": Key.alt, "shift": Key.shift, "win": Key.cmd,
             "enter": Key.enter, "space": Key.space, "tab": Key.tab, "esc": Key.esc,
             "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
             **{f"f{i}": getattr(Key, f"f{i}") for i in range(1, 21)}}

# Shown in the app's drop-down list
CHOICES = ["play-pause", "lights", "next-track", "mute", "keys:ctrl+alt+f9"]

_keyboard = Controller()


def parse_keys(combo):
    """'ctrl+alt+f9' -> [Key.ctrl, Key.alt, Key.f9]"""
    keys = []
    for name in combo.lower().split("+"):
        name = name.strip()
        if name in KEY_NAMES:
            keys.append(KEY_NAMES[name])
        elif len(name) == 1:
            keys.append(name)
        else:
            raise ValueError(f"Unknown key '{name}'. Use letters, digits, f1-f20 or: {', '.join(KEY_NAMES)}")
    return keys


class Action:
    def __init__(self, label, func):
        self.label = label
        self.func = func

    def run(self):
        return self.func()


def make_action(spec):
    """Build an Action from a short text like 'lights' or 'keys:ctrl+alt+f9'."""
    if spec == "auto":
        # the default: lights if this network has smart lights, otherwise the media key (works for everyone)
        try:
            return make_action("lights")
        except Exception:
            return make_action("play-pause")

    if spec == "lights":
        from nzeus_mind.lights import SmartLights
        from nzeus_mind.paths import load_settings
        lights = SmartLights(load_settings().get("lights", {}))      # every brand the app knows
        if not lights.count:
            raise RuntimeError("no lights found")
        return Action("Toggle lights", lambda: f"lights {'ON' if lights.toggle() else 'OFF'}")

    if spec in MEDIA:
        key = MEDIA[spec]

        def press_media():
            _keyboard.tap(key)
            return spec
        return Action(spec.replace("-", " ").capitalize(), press_media)

    if spec.startswith("keys:"):
        keys = parse_keys(spec[5:])

        def press_combo():
            for k in keys:              # hold the keys down in order...
                _keyboard.press(k)
            for k in reversed(keys):    # ...then let go in reverse order, like fingers do
                _keyboard.release(k)
            return f"pressed {spec[5:]}"
        return Action(f"Press {spec[5:]}", press_combo)

    if spec == "beep":
        import winsound
        return Action("Beep", lambda: winsound.Beep(1200, 120) or "beep")

    if spec.startswith("open:"):
        # an app, file, folder or website: Windows opens it the same way as a double-click would
        target = spec[5:].strip()
        if not target:
            raise ValueError("Say what to open, e.g. open:https://youtube.com or open:notepad")

        def open_it():
            import os
            import subprocess
            if "://" in target or os.path.exists(target):
                os.startfile(target)
            else:
                subprocess.Popen(target, shell=True)        # a program name like notepad or calc
            return f"opened {target}"
        return Action(f"Open {target}", open_it)

    if spec.startswith("type:"):
        text = spec[5:]
        if not text:
            raise ValueError("Say what to type, e.g. type:On my way!")

        def type_it():
            from nzeus_mind.typer import type_text
            type_text(text)                                 # into whichever app is in front
            return f"typed {text!r}"
        return Action(f"Type \"{text}\"", type_it)

    if spec in ("none", "pause", "keyboard"):
        return None                                         # nothing, or one the app handles (pause, keyboard)

    raise ValueError(f"Unknown action '{spec}'. Try: {', '.join(CHOICES)}")


def describe(spec):
    """A short friendly name for an action, for the screen: 'keys:ctrl+right' -> 'shortcut: ctrl + right'."""
    if not spec or spec == "none":
        return "off"
    if spec.startswith("keys:"):
        return "shortcut: " + " + ".join(spec[5:].split("+"))
    if spec.startswith("open:"):
        return "open: " + spec[5:]
    if spec.startswith("type:"):
        return f"type: \"{spec[5:]}\""
    return {"play-pause": "play / pause", "next-track": "next track", "prev-track": "previous track",
            "mute": "mute", "lights": "lights on / off", "beep": "beep",
            "pause": "pause / resume gestures", "keyboard": "open the keyboard"}.get(spec, spec)


def keys_from_tk(keysym, state):
    """Turn a key pressed in the window (Tk's name + modifier state) into a 'keys:...' spec.
    Returns None while only a modifier (ctrl, shift...) is held."""
    name = keysym.lower()
    if name.startswith(("control", "shift", "alt", "win", "super", "meta")):
        return None
    name = {"return": "enter", "escape": "esc", "prior": "page_up", "next": "page_down"}.get(name, name)
    if name not in KEY_NAMES and len(name) != 1:
        return None
    mods = [m for m, bit in (("ctrl", 0x4), ("shift", 0x1), ("alt", 0x20000)) if state & bit]
    return "keys:" + "+".join(mods + [name])
