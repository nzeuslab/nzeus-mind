"""
All gestures in one place: the 5 built-in ones, the head gestures you taught, and combos.
For each: what it does (an action), when it last happened and how often. Saved between sessions
in GESTURES_FILE (next to the app's settings), so your gestures are still there next time.

    board = GestureBoard()
    board.set_action("nod", "keys:right")
    fired = board.happened("nod", now)       # -> ["nod"] (+ any combo it completes)
"""
import json

from nzeus_mind.actions import describe, make_action
from nzeus_mind.custom_gestures import Combo, TaughtGesture
from nzeus_mind.lang import t
from nzeus_mind.paths import GESTURES_FILE

# name, what it's called on screen, how to do it
BUILT_IN = [
    ("double-bite", "double bite", "two quick bites, mouth closed"),
    ("tilt-left", "tilt left", "ear to shoulder"),
    ("tilt-right", "tilt right", "ear to shoulder"),
    ("nod", "nod", "down and back up"),
    ("look-up", "look up", "tip your head back"),
    ("eyes-closed", "eyes closed", "close your eyes and relax for 3 s"),
]
DEFAULTS = {"double-bite": "play-pause"}       # head gestures start as "off": no surprises


class GestureBoard:
    def __init__(self, path=GESTURES_FILE):
        self.path = path
        self.specs = {name: DEFAULTS.get(name, "none") for name, _, _ in BUILT_IN}
        self.taught = {}                       # name -> TaughtGesture
        self.combos = {}                       # name -> Combo
        self.last = {}                         # name -> time it last happened
        self.count = {}                        # name -> how many times this session
        self.actions = {}
        self.load()

    # ----- the list the gestures page shows -----
    def rows(self):
        """(name, label, hint, kind, action text) for every gesture, built-in first."""
        out = [(n, label, hint, "built in", describe(self.specs[n])) for n, label, hint in BUILT_IN]
        for n, g in self.taught.items():
            out.append((n, n, g.hint or "taught by you", "taught", describe(self.specs.get(n))))
        for n, c in self.combos.items():
            out.append((n, n, t("{a}, then {b} within {s} s", a=self.label(c.first), b=self.label(c.second),
                                s=f"{c.within:g}"),
                        "combo", describe(self.specs.get(n))))
        return out

    def label(self, name):
        return next((label for n, label, _ in BUILT_IN if n == name), name)

    def names(self):
        return [r[0] for r in self.rows()]

    # ----- changing things -----
    def set_action(self, name, spec):
        """Raises ValueError for an action that can't work (the caller shows the message)."""
        self.actions[name] = make_action(spec) if spec not in ("", "none") else None
        self.specs[name] = spec or "none"
        self.save()

    def add_taught(self, gesture, spec="none"):
        self.taught[gesture.name] = gesture
        self.set_action(gesture.name, spec)

    def add_combo(self, combo, spec="none"):
        self.combos[combo.name] = combo
        self.set_action(combo.name, spec)

    def remove(self, name):
        self.taught.pop(name, None)
        self.combos.pop(name, None)
        if name not in dict((n, 1) for n, _, _ in BUILT_IN):
            self.specs.pop(name, None)
            self.actions.pop(name, None)
        self.save()

    # ----- a gesture happened -----
    def happened(self, name, now):
        """Record a gesture; returns it plus every combo it completed (each to be acted on)."""
        fired = [name]
        for c in self.combos.values():
            if c.see(name, now):
                fired.append(c.name)
        for n in fired:
            self.last[n] = now
            self.count[n] = self.count.get(n, 0) + 1
        return fired

    def action(self, name):
        """The Action to run for a gesture, or None. Built lazily: some actions look for lights on the network."""
        if name not in self.actions:
            try:
                spec = self.specs.get(name, "none")
                self.actions[name] = make_action(spec) if spec not in ("", "none") else None
            except Exception:
                self.actions[name] = None
        return self.actions[name]

    # ----- saving -----
    def save(self):
        data = {"actions": self.specs,
                "taught": {n: g.to_dict() for n, g in self.taught.items()},
                "combos": {n: c.to_dict() for n, c in self.combos.items()}}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(data, indent=1), encoding="utf-8")
        except OSError:
            pass

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self.specs.update(data.get("actions", {}))
        for n, d in data.get("taught", {}).items():
            self.taught[n] = TaughtGesture.from_dict(n, d)
        for n, d in data.get("combos", {}).items():
            self.combos[n] = Combo.from_dict(n, d)
