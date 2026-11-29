"""
Head gestures as switches: tilt left, tilt right, nod (down and back up), look up (tip your head back).

Read from the accelerometer, which feels which way gravity pulls: tilting or nodding the head changes
that direction. The thresholds are the ones tested on his head in the signal test (2026-11-26,
see signal_test.py Live). On the Muse S Athena: accelerometer axis 1 = sideways (right = +),
axis 0 = forward/back (down = +).

"Straight" is learned by itself: it slowly follows where your head rests (so sitting back or leaning
in doesn't count as a gesture), but it stops moving while a gesture is happening.
"""
import numpy as np

TILT_ON_G, TILT_OFF_G = 0.35, 0.15      # head tilt sideways (g = gravity units)
NOD_ON_G, NOD_OFF_G = 0.30, 0.12        # nod down
UP_ON_G = 0.25                          # head tipped back
COOLDOWN = 1.0                          # seconds before the same gesture can fire again
FOLLOW = 0.02                           # how fast "straight" follows a resting head (per update, ~10/s)
# "Straight" is only learned once the headband is worn and has been still for SETTLE_S: right after
# connecting it may still be in your hand or on the desk, and putting it on must not count as a gesture.
SETTLE_S = 1.0                          # still for this long = this is straight
STILL_G = 0.06                          # "still" = gravity moves less than this
WORN_Z = 0.5                            # worn = gravity mostly through the top of the head (his sessions:
                                        # 0.8-1.0 on the head, -1 lying on the desk)

NAMES = {"tilt-left": "Tilt left", "tilt-right": "Tilt right", "nod": "Nod", "look-up": "Look up"}


# "eyes closed": the one switch that is a real brain signal (alpha waves rise when you close your eyes and
# relax). Uses the calibrated relax level (0..1).
EYES_ON = 0.7                           # this relaxed...
EYES_HOLD = 3.0                         # ...for this long = fire once
EYES_OFF = 0.4                          # below this again (eyes open) = ready for the next one


class EyesClosed:
    """update(relax level, time) -> True once when you've kept your eyes closed and relaxed for EYES_HOLD s."""

    def __init__(self):
        self.since = None                # when the level went above EYES_ON
        self.armed = True                # False after firing, until you open your eyes again

    def update(self, level, now):
        if level is None:
            return False
        if level < EYES_OFF:
            self.armed, self.since = True, None
            return False
        if not self.armed or level < EYES_ON:
            self.since = None
            return False
        if self.since is None:
            self.since = now
        if now - self.since >= EYES_HOLD:
            self.armed, self.since = False, None
            return True
        return False


class HeadGestures:
    def __init__(self, side_axis=1, nod_axis=0):
        self.side_axis, self.nod_axis = side_axis, nod_axis
        self.g0 = None                   # the head's "straight" gravity direction (None = not learned yet)
        self.still_ref, self.still_since = None, None   # for learning straight: where and since when still
        self.on = {"tilt": False, "nod": False, "up": False}
        self.last = {}                   # gesture -> time it last fired
        self.head = (0.0, 0.0)           # (sideways, forward) in g, for drawing a dot

    def update(self, motion, now):
        """motion = accel x,y,z (+ gyro) as (rows x samples) from the newest poll. Returns gestures fired."""
        if motion is None or motion.shape[1] == 0:
            return []
        acc = motion[:3].mean(axis=1)
        if self.g0 is None:
            self.head = (0.0, 0.0)
            # wait until the band is worn and has been still for SETTLE_S, then call that "straight"
            up = 3 - self.side_axis - self.nod_axis             # the axis through the top of the head
            if acc[up] < WORN_Z or self.still_ref is None or np.abs(acc - self.still_ref).max() > STILL_G:
                self.still_ref, self.still_since = acc.copy(), now
            elif now - self.still_since >= SETTLE_S:
                self.g0, self.still_ref = acc.copy(), None
            return []
        d = acc - self.g0
        tx, ty = float(d[self.side_axis]), float(d[self.nod_axis])
        self.head = (tx, ty)
        fired = []

        def fire(name):
            if now - self.last.get(name, -9) >= COOLDOWN:
                self.last[name] = now
                fired.append(name)

        if not self.on["tilt"] and abs(tx) > TILT_ON_G:
            self.on["tilt"] = True
            fire("tilt-left" if tx < 0 else "tilt-right")
        elif self.on["tilt"] and abs(tx) < TILT_OFF_G:
            self.on["tilt"] = False
        if not self.on["nod"] and ty > NOD_ON_G and abs(tx) < TILT_OFF_G * 1.5:
            self.on["nod"] = True
            fire("nod")
        elif self.on["nod"] and ty < NOD_OFF_G:
            self.on["nod"] = False
        if not self.on["up"] and ty < -UP_ON_G and abs(tx) < TILT_OFF_G * 1.5:
            self.on["up"] = True
            fire("look-up")
        elif self.on["up"] and ty > -NOD_OFF_G:
            self.on["up"] = False

        # follow a resting head slowly, never during a gesture
        if not any(self.on.values()) and abs(tx) < TILT_OFF_G and abs(ty) < NOD_OFF_G:
            self.g0 = (1 - FOLLOW) * self.g0 + FOLLOW * acc
        return fired
