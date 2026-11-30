"""
Your own gestures: head movements you teach the app, and combos of two gestures.

TEACHING A HEAD GESTURE (a shake, a double nod, a head turn...):
    1. MotionEvents cuts the motion sensor's stream into separate movements: a movement starts when
       the head turns faster than START_DPS and ends after QUIET_S of stillness.
    2. You do the gesture 5 times; each movement is squeezed to the same length (POINTS samples)
       and kept as an example ("template").
    3. A new movement counts as your gesture when it is close enough to one of the examples.
       "Close enough" is learned from the examples themselves: how different your 5 tries were
       from each other, plus some room. A movement that is much longer or shorter never counts.
    4. The test step (10 tries) shows how many it catches and how often it fires by itself.

COMBO: two gestures in a row, the second within `within` seconds of the first (e.g. nod, then a
double bite). Two deliberate moves rarely happen by accident, so combos are very reliable.
"""
from collections import deque

import numpy as np

from nzeus_mind.lang import t

START_DPS = 45          # head turning faster than this (degrees per second) starts a movement
END_DPS = 20            # ...and slower than this...
QUIET_S = 0.3           # ...for this long ends it
PRE_S = 0.15            # keep a little from just before the start
MIN_S, MAX_S = 0.15, 3.0
POINTS = 32             # every movement is resampled to this many points
MIN_THRESHOLD, MAX_THRESHOLD = 0.35, 0.9   # how loose a learned gesture may be (tested on his recording)
ACC_SCALE, GYRO_SCALE = 0.3, 100.0     # g and deg/s that count as "one unit" when comparing


def features(seg):
    """seg = (samples x 6): accel x,y,z (g) + gyro x,y,z (deg/s). Returns a fixed-size, scaled vector."""
    seg = np.asarray(seg, dtype=float)
    acc = seg[:, :3] - seg[:3, :3].mean(axis=0)            # change from where the head started
    gyr = seg[:, 3:6]
    x = np.hstack([acc / ACC_SCALE, gyr / GYRO_SCALE])
    old = np.linspace(0, 1, len(x))
    new = np.linspace(0, 1, POINTS)
    return np.array([np.interp(new, old, x[:, c]) for c in range(6)])


def distance(a, b):
    return float(np.sqrt(((a - b) ** 2).mean()))


class MotionEvents:
    """Feed motion samples in; get whole movements out."""

    def __init__(self, rate):
        self.rate = rate
        self.pre = deque(maxlen=max(1, int(PRE_S * rate)))
        self.cur = None                   # samples of the movement in progress
        self.quiet = 0

    def feed(self, motion):
        """motion = (6 x n) from one poll. Returns a list of finished movements, each (samples x 6)."""
        done = []
        if motion is None:
            return done
        for s in np.asarray(motion).T:
            speed = float(np.linalg.norm(s[3:6]))
            if self.cur is None:
                if speed > START_DPS:
                    self.cur = list(self.pre) + [s]
                    self.quiet = 0
                self.pre.append(s)
                continue
            self.cur.append(s)
            self.quiet = self.quiet + 1 if speed < END_DPS else 0
            if self.quiet >= QUIET_S * self.rate or len(self.cur) > MAX_S * self.rate:
                seg = np.array(self.cur[: len(self.cur) - self.quiet + 2])
                if MIN_S * self.rate <= len(seg) <= MAX_S * self.rate:
                    done.append(seg)
                self.cur = None
                self.pre.clear()
        return done


class TaughtGesture:
    def __init__(self, name, templates, threshold, durations, hint=""):
        self.name = name
        self.templates = [np.asarray(t) for t in templates]
        self.threshold = float(threshold)
        self.durations = list(durations)
        self.hint = hint

    @classmethod
    def learn(cls, name, segments, rate, hint=""):
        """Build a gesture from your tries (each a (samples x 6) movement). Needs at least 3."""
        if len(segments) < 3:
            raise ValueError(t("Only {n} movements were seen; do the gesture clearly after each beep.",
                               n=len(segments)))
        temps = [features(s) for s in segments]
        # how far each try is from its closest sibling = how much your tries naturally vary
        nearest = np.array([min(distance(t, u) for j, u in enumerate(temps) if j != i)
                            for i, t in enumerate(temps)])
        # an odd try (a different movement caught by mistake) is dropped
        keep = nearest <= max(2 * np.median(nearest), MIN_THRESHOLD)
        if keep.sum() < 3:
            raise ValueError(t("Your tries were too different from each other. Do it the same way each time, "
                               "in one smooth movement."))
        temps = [t for t, k in zip(temps, keep) if k]
        segments = [s for s, k in zip(segments, keep) if k]
        threshold = max(MIN_THRESHOLD, 1.5 * float(nearest[keep].max()))
        if threshold > MAX_THRESHOLD:
            # a loose rule would match almost any movement (found on his recording: a learned "tilt"
            # fired 150 times in 23 minutes), so refuse it instead of saving something that misfires
            raise ValueError(t("Your tries were too different from each other. Do it the same way each time, "
                               "in one smooth movement (a held tilt is two movements: use the built-in tilt)."))
        return cls(name, temps, threshold, [len(s) / rate for s in segments], hint)

    def score(self, seg, rate):
        """Distance to the closest example (smaller = more alike); inf if the length is way off."""
        dur = len(seg) / rate
        if not (0.5 * min(self.durations) <= dur <= 2.0 * max(self.durations)):
            return float("inf")
        f = features(seg)
        return min(distance(f, t) for t in self.templates)

    def matches(self, seg, rate):
        return self.score(seg, rate) <= self.threshold

    def to_dict(self):
        return {"templates": [t.round(4).tolist() for t in self.templates], "threshold": self.threshold,
                "durations": self.durations, "hint": self.hint}

    @classmethod
    def from_dict(cls, name, d):
        return cls(name, d["templates"], d["threshold"], d["durations"], d.get("hint", ""))


class Combo:
    def __init__(self, name, first, second, within=2.0):
        self.name, self.first, self.second, self.within = name, first, second, float(within)
        self._first_at = None

    def see(self, gesture, now):
        """Tell the combo a gesture happened. Returns True when the combo completes."""
        if self._first_at is not None and now - self._first_at > self.within:
            self._first_at = None                          # the first part was too long ago
        if gesture == self.second and self._first_at is not None:
            self._first_at = None
            return True
        if gesture == self.first:
            self._first_at = now
        return False

    def to_dict(self):
        return {"first": self.first, "second": self.second, "within": self.within}

    @classmethod
    def from_dict(cls, name, d):
        return cls(name, d["first"], d["second"], d.get("within", 2.0))
