"""
Where on the screen are you looking? From an ordinary webcam.

    gaze = GazeTracker()          # opens the camera, tracks your face in the background
    gaze.start()
    ... show a dot, wait, then:  gaze.add_sample((0.5, 0.5))   # "I'm looking at the middle now"
    gaze.fit()                    # after a handful of dots: learn YOUR eyes
    x, y = gaze.point()           # 0..1 across and down the area you calibrated (None = no face / eyes shut)
    gaze.stop()

How: Google's MediaPipe finds 478 points on your face in each camera picture, including the centre of each
iris, and how your head is turned and where it is. From those, gaze_model() works the way the real thing
does: the iris position gives the angle of the eye inside the head, the head's own turn is added, and that
gives a line of sight in the room. Where the line hits the screen is the point. A short calibration (look
at dots; then keep looking at one dot while turning the head) finds the 11 numbers that are different for
every face, seat and camera (MODEL_START).

Why not a plain straight-line fit from the numbers to the screen? That was the first version. Measured on
real runs (2026-11-30): it only knows the head position it was calibrated in. After sitting a little
differently the whole screen slid 4-6 cm, and adding the head numbers to it made it worse (wild when the
head left the range it had seen). The line-of-sight version, calibrated in one sitting and used in the
next, was typically 2.5-5 cm off with almost no sideways slide.

Honest limits (same runs, MX Brio at 1920x1080, dim room):
  - steady: staring at one dot, the point wobbles only 15-25 px from picture to picture
  - sideways is good (about 2 cm); up-down is the weak direction (2-3 cm, and it still slides a little
    when the head tips), because the eyelids cover the top and bottom of the iris. So keys must be TALL
  - a sharper camera mode helps a little (1080p was about 20 % better than 720p; 4K was too slow in dim light)
  - a slow slide that is left over is taken out with recentre()
  - the range came out squeezed (about x0.8: edge keys could not be reached). The eyes moved about 20 %
    less per centimetre in the check dots than in the first dots, in all three runs, and no change to the
    formula fixed it. What did: two stages. The eye numbers come from everything; the LAST step (hit point
    -> screen, 6 numbers) is then solved again from the most recent round of dots only. Tested by using 6
    check dots and testing on the other 6: typical miss 182 -> 101 px, right key (3 x 8) 50 % -> 75 %
  - it gets better with more samples from different ways of sitting: a calibration learned in one sitting
    and used in the next was as good as a fresh one. So save() / load() keep the samples between sessions
    (numbers only), and each new round of dots is added to them
The CAMERA must not move after calibration: if it does, calibrate again.

Nothing leaves the PC, and no pictures are saved: each frame is turned into ~25 numbers and thrown away.
The model file (models/face_landmarker.task, from Google) is loaded from disk.
"""
import hashlib
import math
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
if getattr(sys, "frozen", False):
    # The portable app can run from a read-only directory. Cache Google's model per user.
    MODEL_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "NZEUS Eye Keyboard" / "models"
MODEL = MODEL_DIR / "face_landmarker.task"
MODEL_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/"
             "float16/1/face_landmarker.task")


def model_is_ready(path=MODEL):
    try:
        with Path(path).open("rb") as file:
            return hashlib.file_digest(file, "sha256").hexdigest() == MODEL_SHA256
    except FileNotFoundError:
        return False


def fetch_model(path=MODEL):
    """Cache the pinned Google model only after the complete download verifies."""
    import urllib.request
    path = Path(path)
    if model_is_ready(path):
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as temp:
        part = Path(temp.name)
    try:
        with urllib.request.urlopen(MODEL_URL, timeout=20) as response, part.open("wb") as sink:
            shutil.copyfileobj(response, sink)
        if not model_is_ready(part):
            raise OSError("The downloaded face model did not match Google's expected file. Please retry.")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
    return path


def create_face_landmarker(mp, model_path):
    """Open the same video-mode face tracker for the webcam and the packaged runtime check."""
    vision = mp.tasks.vision
    return vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=Path(model_path).read_bytes()),
        running_mode=vision.RunningMode.VIDEO, num_faces=1,
        output_face_blendshapes=True, output_facial_transformation_matrixes=True))


# MediaPipe face-mesh point numbers (the person's own left / right)
R_OUTER, R_INNER, R_TOP, R_BOTTOM, R_IRIS = 33, 133, 159, 145, 468
L_INNER, L_OUTER, L_TOP, L_BOTTOM, L_IRIS = 362, 263, 386, 374, 473
LOOK_SHAPES = ["eyeLookDownLeft", "eyeLookDownRight", "eyeLookInLeft", "eyeLookInRight",
               "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight"]
# Blinks seen by the camera (the "click" for gaze typing).
# "How shut the eyes look" (0..1) is NOT only blinking: seen from a camera above the screen, looking at the
# bottom of the screen also half-closes them. So a blink is a quick RISE above what is normal for where you
# are looking (a slow average, _shut_base), not a fixed level. With a fixed level (the first version) the
# bottom row of keys counted as "eyes shut": the dot froze there and practice keys in that row were missed
# by up to 900 px.
BLINK_RISE = 0.25         # this much more shut than normal: a blink has begun
BLINK_FALL = 0.12         # ...back to within this of normal: it is over
BLINK_SOFT = 0.10         # lids this far off normal: the picture is not used for the gaze point (lids distort it)
BLINK_SHUT = 0.85         # this shut, whatever is normal: the iris can't be seen at all
BLINK_MAX_S = 0.8         # shut for longer than this is not a blink (a new place to look, or eyes resting).
                          # (Ordinary blinks measure 0.35-0.4 s this way, deliberate ones longer:
                          # 0.45 was too tight and would have thrown picks away.)
GAP_S = 0.6               # two blinks at most this far apart = a double blink
# The 11 numbers of gaze_model(), as fitted on two full runs on one setup. A new calibration starts from
# these and is pulled gently back towards them (PRIOR) wherever its own dots can't tell (for example, dots
# with a still head can't separate "eyes a bit to the left" from "screen a bit to the left").
MODEL_START = np.array([5.8, 0.56, -12.4, 2.66, 0.64,          # eye: sideways gain + middle; up-down gains + middle
                        -0.010, 0.001, 0.26,                    # hit point (cm) -> screen x (0..1)
                        -0.003, -0.010, 0.34])                  # hit point (cm) -> screen y (0..1)
PRIOR = 1.0               # (tested 0.001 to 10 on the two runs: 1 was the safest)
KEEP = 4000               # samples remembered between sessions (about 3 minutes of looking at dots)
VIEW_TOL = 0.2            # remembered samples only count while the face is the same size in the picture, within
                          # this (0.2 = 20 %). Zooming or moving the camera changes it far more (it halved when
                          # the camera was zoomed in), and old samples mixed with new ones wreck the fit: 6 of 12 keys
# camera modes to try, sharpest first (width, height). A mode is used if it gives 15+ pictures a second.
# (4K is not in the list: the MX Brio answered a 4K request with 1080p anyway, and every mode tried costs
# about 8 seconds of start-up, because this camera is slow to change settings.)
MODES = [(1920, 1080), (1280, 720)]
LOW = (1280, 720)         # compare=True: also track a copy shrunk to this

def _eye(lm, outer, inner, top, bottom, iris):
    """One eye, as 3 numbers that don't care how big the face is in the picture:
    iris position along the eye (0 = outer corner, 1 = inner), above / below the corner line, and how open."""
    a, b = np.array([lm[outer].x, lm[outer].y]), np.array([lm[inner].x, lm[inner].y])
    c = np.array([lm[iris].x, lm[iris].y])
    ab = b - a
    w2 = float(ab @ ab) + 1e-12
    along = float((c - a) @ ab) / w2
    across = float(ab[0] * (c - a)[1] - ab[1] * (c - a)[0]) / w2
    lid = math.hypot(lm[top].x - lm[bottom].x, lm[top].y - lm[bottom].y) / math.sqrt(w2)
    return along, across, lid


def _head(matrix):
    """Head turn (yaw, pitch, roll in radians) and position (x, y, z) from MediaPipe's 4x4 face matrix."""
    m = np.asarray(matrix, dtype=float).reshape(4, 4)
    r = m[:3, :3]
    pitch = math.atan2(-r[2, 1], r[2, 2])
    yaw = math.asin(max(-1.0, min(1.0, r[2, 0])))
    roll = math.atan2(-r[1, 0], r[0, 0])
    return [yaw, pitch, roll, m[0, 3] / 10, m[1, 3] / 10, m[2, 3] / 100]


def _features(res):
    """One tracked picture -> (the ~23 numbers, how shut the eyes are). (None, None) = no face."""
    if not res.face_landmarks:
        return None, None
    shapes = {c.category_name: c.score for c in res.face_blendshapes[0]}
    shut = max(shapes.get("eyeBlinkLeft", 0.0), shapes.get("eyeBlinkRight", 0.0))
    lm = res.face_landmarks[0]
    feats = list(_eye(lm, R_OUTER, R_INNER, R_TOP, R_BOTTOM, R_IRIS))
    feats += list(_eye(lm, L_OUTER, L_INNER, L_TOP, L_BOTTOM, L_IRIS))
    feats += [shapes.get(n, 0.0) for n in LOOK_SHAPES]
    feats += _head(res.facial_transformation_matrixes[0])
    # both eyes together. (The two "up/down" numbers have opposite signs, because each eye is measured from
    # its outer corner: so they are subtracted, not added.)
    gx, gy = (feats[0] + (1 - feats[3])) / 2, (feats[1] - feats[4]) / 2
    feats += [gx * gx, gy * gy, gx * gy]                      # a little bend, for the screen edges
    return np.array(feats, dtype=float), shut


def _rot(yaw, pitch, roll):
    """The head's turn as 3x3 matrices, rebuilt from the three angles _head() stores (one per row given)."""
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    n = len(yaw)
    rx, ry, rz = np.zeros((n, 3, 3)), np.zeros((n, 3, 3)), np.zeros((n, 3, 3))
    rx[:, 0, 0], rx[:, 1, 1], rx[:, 1, 2], rx[:, 2, 1], rx[:, 2, 2] = 1, cp, -sp, sp, cp
    ry[:, 1, 1], ry[:, 0, 0], ry[:, 0, 2], ry[:, 2, 0], ry[:, 2, 2] = 1, cy, sy, -sy, cy
    rz[:, 2, 2], rz[:, 0, 0], rz[:, 0, 1], rz[:, 1, 0], rz[:, 1, 1] = 1, cr, -sr, sr, cr
    return np.transpose(rx @ ry @ rz, (0, 2, 1))


def gaze_model(theta, F):
    """Where each row of feature numbers F looks on the screen (x, y, each 0..1), for the 11 numbers theta.
    1. the angle of the eyes inside the head, from where the iris sits (sideways) and from the iris height
       and how open the lids are (up-down)
    2. turn that by how the head is turned: a line of sight in the room, starting at the head
    3. follow the line to the camera's plane (the screen is roughly there) and map the hit point to the screen"""
    kx, cx, k_iris, k_lid, cy = theta[:5]
    to_screen = theta[5:11].reshape(2, 3)
    gx = (F[:, 0] + (1 - F[:, 3])) / 2                          # iris sideways, both eyes together
    gy = (F[:, 1] - F[:, 4]) / 2                                # iris up/down
    lid = (F[:, 2] + F[:, 5]) / 2                               # how open the eyes are
    side = kx * (gx - cx)
    up = k_iris * gy + k_lid * (lid - 0.6) - cy
    eye = np.stack([np.sin(side) * np.cos(up), np.sin(up), np.cos(side) * np.cos(up)], axis=1)
    line = np.einsum("nij,nj->ni", _rot(F[:, 14], F[:, 15], F[:, 16]), eye)
    head = np.stack([F[:, 17] * 10, F[:, 18] * 10, F[:, 19] * 100], axis=1)      # cm, the camera is at 0,0,0
    reach = -head[:, 2] / np.where(np.abs(line[:, 2]) < 1e-3, 1e-3, line[:, 2])
    hit = head[:, :2] + reach[:, None] * line[:, :2]
    return np.c_[hit, np.ones(len(hit))] @ to_screen.T


def fit_model(F, Y, start=MODEL_START, rounds=60):
    """Find the 11 numbers that make gaze_model(F) land on the targets Y. (Levenberg-Marquardt: try a step,
    keep it if the miss got smaller, otherwise take a more careful one.)"""
    theta, damp = np.array(start, dtype=float), 1e-2

    def miss(t):
        return np.r_[(gaze_model(t, F) - Y).ravel(), np.sqrt(PRIOR) * (t - start) / np.maximum(np.abs(start), 0.01)]

    r = miss(theta)
    for _ in range(rounds):
        J = np.empty((len(r), len(theta)))
        for j in range(len(theta)):                             # how the miss changes with each number
            d = np.zeros(len(theta))
            d[j] = 1e-5 * max(1.0, abs(theta[j]))
            J[:, j] = (miss(theta + d) - r) / d[j]
        H = J.T @ J
        step = np.linalg.solve(H + damp * np.diag(np.diag(H) + 1e-9), -J.T @ r)
        r2 = miss(theta + step)
        if r2 @ r2 < r @ r:
            theta, r, damp = theta + step, r2, damp * 0.5
        else:
            damp *= 4
    return theta


class Stare:
    """Keeps the point still while you look at one place, and jumps when you look somewhere else.
    While you stare it gives the middle (median) of the last WINDOW seconds, so one odd picture doesn't
    move it. NEED pictures in a row further than JUMP away mean you looked elsewhere: it starts again there.
    (The first version used a "1 euro" filter. It glided between places, so the dot crossed the keys in
    between and lit them one after another: on a recorded run, more key flips than with no smoothing.)"""

    def __init__(self, window=0.6, jump=(0.06, 0.11), need=2):
        self.window, self.jump, self.need = window, jump, need
        self.buf, self.away, self.value, self.last_t = [], [], None, None

    def __call__(self, p, t):
        if t == self.last_t:                                    # the same picture as last time
            return self.value
        self.last_t = t
        if self.buf and (abs(p[0] - self.value[0]) > self.jump[0] or abs(p[1] - self.value[1]) > self.jump[1]):
            self.away.append((t, p))
            if len(self.away) >= self.need:                     # you looked elsewhere: start from those pictures
                self.buf, self.away = self.away, []
        else:
            self.away = []
            self.buf.append((t, p))
        self.buf = [b for b in self.buf if t - b[0] <= self.window] or self.buf[-1:]
        pts = np.array([b[1] for b in self.buf])
        self.value = (float(np.median(pts[:, 0])), float(np.median(pts[:, 1])))
        return self.value


class GazeTracker:
    def __init__(self, camera=0, model=MODEL, compare=False):
        self.camera, self.model, self.compare = camera, Path(model), compare
        self.mode = None                  # (width, height, pictures a second) the camera ended up in
        self.latest = None                # (time, feature numbers) from the newest frame with open eyes
        self.latest_low = None            # compare=True: the same, tracked on the shrunk copy
        self.status = "starting"          # "starting", "tracking", "no face", "eyes shut", "no camera", or an error
        self.fps = 0.0
        self.light = 0.0                  # average picture brightness 0-255 (under ~40 = too dark to track well)
        self.eyes_shut = 0.0              # how shut the eyelids are, 0-1 (the camera's own view of a blink)
        self._samples = []                # (features, (x, y)) collected during calibration
        self._recent = []                 # the same, from the most recent round of dots only (the last step)
        self._fit = None                  # the 11 numbers of gaze_model() once calibrated
        self._offset = np.zeros(2)        # a slow slide taken out by recentre()
        self._last_sample = 0.0           # time of the last frame used as a sample (each frame counts once)
        self.forgot = 0                   # how many remembered samples the last fit() dropped (camera view changed)
        self._stare = Stare()
        self.blinks = []                  # (start, end) of the last few blinks
        self.all_blinks = []              # every blink of the session (for looking at afterwards)
        self.closing = False              # eyes are shut right now
        self._shut_since = None
        self._shut_base = 0.1             # how shut the eyes normally look where you are looking (slow average)
        self._used_blink = 0.0            # end time of the last blink that was part of a reported double blink
        self._stop = threading.Event()
        self._thread = None

    # ----- the camera loop (background thread) -----
    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    def _open(self, cv2):
        """Open the camera in its sharpest mode that still gives 15+ pictures a second."""
        best = None
        for w, h in MODES:
            cap = cv2.VideoCapture(self.camera, cv2.CAP_DSHOW)
            if not cap.isOpened():
                return None
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # compressed: needed above 720p
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)                 # always the newest picture, not a queued old one
            for _ in range(8):                                  # let it settle
                cap.read()
            t0, n, frame = time.time(), 0, None
            while n < 15 and time.time() - t0 < 2.0 and not self._stop.is_set():
                ok, f = cap.read()
                if ok:
                    n, frame = n + 1, f
            fps = n / max(1e-3, time.time() - t0)
            got = (frame.shape[1], frame.shape[0]) if frame is not None else (0, 0)
            if got == (w, h) and fps >= 15:
                self.mode = (w, h, round(fps, 1))
                return cap
            if frame is not None and (best is None or fps > best[2]):
                best = (got[0], got[1], fps)
            cap.release()
        if best is None:
            return None
        cap = cv2.VideoCapture(self.camera, cv2.CAP_DSHOW)      # nothing reached 15: take the quickest seen
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, best[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, best[1])
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.mode = (best[0], best[1], round(best[2], 1))
        return cap

    def _run(self):
        try:
            import cv2
            import mediapipe as mp
        except ImportError as e:
            self.status = f"missing package: {e.name} (pip install mediapipe)"
            return
        if not self.model.exists():
            self.status = f"missing model file: {self.model.name}"
            return
        cap = self._open(cv2)
        if cap is None:
            self.status = "no camera"
            return
        t0 = time.time()
        frames, tick = 0, t0
        low = None
        try:
            with create_face_landmarker(mp, self.model) as landmarker:
                if self.compare and self.mode[:2] != LOW:
                    low = create_face_landmarker(mp, self.model)
                while not self._stop.is_set():
                    ok, frame = cap.read()
                    if not ok:
                        self.status = "no camera"
                        time.sleep(0.2)
                        continue
                    now = time.time()
                    frames += 1
                    if now - tick >= 1.0:
                        self.fps, frames, tick = frames / (now - tick), 0, now
                        self.light = float(frame[::16, ::16].mean())
                    stamp = int((now - t0) * 1000)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    feats, shut = _features(landmarker.detect_for_video(
                        mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), stamp))
                    if low is not None:                         # the same picture, shrunk: for comparing
                        small = cv2.resize(rgb, LOW, interpolation=cv2.INTER_AREA)
                        f_low, _ = _features(low.detect_for_video(
                            mp.Image(image_format=mp.ImageFormat.SRGB, data=small), stamp))
                        self.latest_low = None if f_low is None else (now, f_low)
                    if shut is None:
                        self.status = "no face"
                        self._shut_since, self.closing = None, False
                        continue
                    self.eyes_shut = shut
                    clean = self._blink_step(shut, now)
                    if clean is None:
                        self.status = "eyes shut"               # really shut, and for a while
                        continue
                    self.status = "tracking"
                    if clean:
                        self.latest = (now, feats)              # a clean picture: use it for the gaze point
        except Exception as e:                                  # never take the app down with the camera
            self.status = f"camera problem: {e}"
        finally:
            if low is not None:
                low.close()
            cap.release()

    # ----- blinks -----
    def _blink_step(self, shut, now):
        """Take one picture's "how shut" number. Returns True if the picture is clean enough to use for the
        gaze point, False if the lids are moving (a blink, or just before / after one), None if the eyes have
        really been shut for a while. Finished blinks are added to self.blinks."""
        rise = shut - self._shut_base                           # more shut than normal for where you look?
        if self._shut_since is None:
            if rise > BLINK_RISE or shut > BLINK_SHUT:
                self._shut_since, self.closing = now, True
        elif now - self._shut_since > BLINK_MAX_S and shut <= BLINK_SHUT:
            self._shut_since, self.closing = None, False        # too long for a blink: you are looking
            self._shut_base = shut                              # somewhere new. This is normal now
        elif rise < BLINK_FALL and shut <= BLINK_SHUT:
            if now - self._shut_since <= BLINK_MAX_S:
                self.blinks = self.blinks[-9:] + [(self._shut_since, now)]
                self.all_blinks.append((self._shut_since, now))
            self._shut_since, self.closing = None, False
        if self._shut_since is None:
            self._shut_base += 0.15 * (shut - self._shut_base)  # follows slowly (about 0.3 s)
            return abs(shut - self._shut_base) < BLINK_SOFT
        if shut > BLINK_SHUT and now - self._shut_since > BLINK_MAX_S:
            return None
        return False

    def double_blink(self):
        """A double blink that hasn't been reported yet: returns when its FIRST blink began (so the caller
        can ask what you were looking at just before), else None. Each blink is used once."""
        b = self.blinks
        if len(b) >= 2 and b[-1][1] > self._used_blink and b[-2][1] > self._used_blink \
                and b[-1][0] - b[-2][1] <= GAP_S:
            self._used_blink = b[-1][1]
            return b[-2][0]
        return None

    def last_blink(self):
        """When the newest blink ended (0 = none yet)."""
        return self.blinks[-1][1] if self.blinks else 0.0

    # ----- calibration -----
    def fresh(self, max_age=0.25):
        """The newest feature numbers, or None if there's no recent frame with open eyes."""
        if self.latest is None or time.time() - self.latest[0] > max_age:
            return None
        return self.latest[1]

    def head(self):
        """How the head is turned right now: (sideways, up-down) in radians. Sideways grows when you turn
        to your right, up-down grows when you tip your face up. None = no fresh picture."""
        f = self.fresh()
        return None if f is None else (float(f[14]), float(f[15]))

    def add_sample(self, target, recent=False):
        """You're looking at target = (x, y), each 0..1, right now. Returns True if a frame was there to use.
        recent=True: this is part of the newest round of dots (see new_round)."""
        f = self.fresh()
        if f is None or self.latest[0] == self._last_sample:
            return False
        self._last_sample = self.latest[0]
        sample = (f.copy(), (float(target[0]), float(target[1])))
        self._samples.append(sample)
        if recent:
            self._recent.append(sample)
        return True

    def new_round(self):
        """A new round of dots spread over the screen is starting: the next fit() takes its last step
        (stretch and shift on the screen) from this round alone."""
        self._recent = []

    def clear(self):
        self._samples, self._recent, self._fit, self._offset = [], [], None, np.zeros(2)

    def _view(self):
        """How far the head seems to be in the newest 200 samples (it stands for 'how big the face is in
        the picture', which only changes much when the camera is zoomed or moved)."""
        return float(np.median([s[0][19] for s in self._samples[-200:]]))

    def view_changed(self):
        """True if the picture coming in now doesn't match the remembered samples (camera zoomed or moved)."""
        f = self.fresh()
        if f is None or len(self._samples) < 30:
            return False
        return abs(f[19] / self._view() - 1) > VIEW_TOL

    def _drop_other_views(self):
        """Forget samples taken with a different camera view than the newest ones."""
        self.forgot = 0
        if len(self._samples) < 200:
            return
        now = self._view()
        keep = [abs(s[0][19] / now - 1) <= VIEW_TOL for s in self._samples]
        if not all(keep):
            self.forgot = len(keep) - sum(keep)
            self._samples = [s for s, k in zip(self._samples, keep) if k]
            self._recent = [s for s in self._recent if abs(s[0][19] / now - 1) <= VIEW_TOL]

    def recentre(self, target, seen):
        """You looked at target while the tracker said `seen` (a list of raw_point() values): from now on,
        shift every point by the difference. Returns the shift, or None if there was too little to go on."""
        if len(seen) < 5:
            return None
        self._offset = self._offset + np.median(np.array(seen), axis=0) - np.array(target, dtype=float)
        self._stare = Stare()
        return float(self._offset[0]), float(self._offset[1])

    def nudge(self, dx, dy):
        """Shift every later point by (-dx, -dy) (0..1 units). For small corrections learned while typing:
        when you pick a key, the point should have been on its middle."""
        self._offset = self._offset + np.array([dx, dy], dtype=float)
        st = self._stare                                        # keep the steady point in step with the shift
        st.buf = [(t, (p[0] - dx, p[1] - dy)) for t, p in st.buf]
        if st.value is not None:
            st.value = (st.value[0] - dx, st.value[1] - dy)

    def fit(self):
        """Learn YOUR numbers from the samples. Returns the typical miss ON those samples (0..1 units), or None."""
        self._drop_other_views()
        if len(self._samples) < 30:
            return None
        F = np.array([s[0] for s in self._samples])
        Y = np.array([s[1] for s in self._samples])
        theta = fit_model(F, Y)
        if len(self._recent) >= 100:                            # stage 2: the last step from the newest round
            RF = np.array([s[0] for s in self._recent])
            RY = np.array([s[1] for s in self._recent])
            if RY[:, 0].std() > 0.15 and RY[:, 1].std() > 0.15:     # ...if its dots really cover the screen
                plain = theta.copy()
                plain[5:11] = [1, 0, 0, 0, 1, 0]
                hit = gaze_model(plain, RF)                      # where each line of sight lands, in cm
                W = np.linalg.lstsq(np.c_[hit, np.ones(len(hit))], RY, rcond=None)[0]
                theta[5:11] = W.T.ravel()
        self._fit = theta
        self._offset = np.zeros(2)
        self._stare = Stare()
        return float(np.median(np.linalg.norm(gaze_model(self._fit, F) - Y, axis=1)))

    @property
    def calibrated(self):
        return self._fit is not None

    def save(self, path):
        """Remember the calibration samples (numbers only, no pictures) for next time."""
        if not self._samples:
            return
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        keep = self._samples[-KEEP:]
        np.savez_compressed(path, F=np.array([s[0] for s in keep]), Y=np.array([s[1] for s in keep]),
                            RF=np.array([s[0] for s in self._recent]).reshape(-1, 23),
                            RY=np.array([s[1] for s in self._recent]).reshape(-1, 2))

    def load(self, path):
        """Bring back the samples from save() and fit them. Returns how many there were (0 = none)."""
        try:
            d = np.load(path)
            F, Y = d["F"], d["Y"]
        except (OSError, ValueError, KeyError):
            return 0
        if F.ndim != 2 or F.shape[1] != 23 or len(F) < 30:
            return 0
        self._samples = [(f, (float(y[0]), float(y[1]))) for f, y in zip(F, Y)]
        if "RF" in d and len(d["RF"]):
            self._recent = [(f, (float(y[0]), float(y[1]))) for f, y in zip(d["RF"], d["RY"])]
        self.fit()
        return len(self._samples)

    # ----- where you look -----
    def raw_point(self, features=None):
        """(x, y) straight from the newest frame, no smoothing. None without a calibration or a fresh frame."""
        f = self.fresh() if features is None else features
        if f is None or self._fit is None:
            return None
        x, y = gaze_model(self._fit, f[None, :])[0] - self._offset
        return float(x), float(y)

    def point(self):
        """Smoothed (x, y), 0..1 over the calibrated area (can run a little outside). None = can't see your eyes."""
        p = self.raw_point()
        if p is None:                                           # blinking: stay where you were for a moment
            held = self.latest is not None and time.time() - self.latest[0] < 1.0
            return self._stare.value if held else None
        return self._stare(p, self.latest[0])
