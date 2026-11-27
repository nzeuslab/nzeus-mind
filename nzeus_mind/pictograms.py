"""
Solid pictures of each gesture (like the figures on road and airport signs): a filled head and shoulders,
with the eyes and mouth cut out, plus an arrow for the movement. Drawn with Pillow 4x bigger and shrunk,
so the edges are smooth at any size.

    img = gesture_picture("tilt-left", 120, "#ffffff")     # a PIL image with a see-through background
    ("bite" = the teeth without the x2: one bite, for the keyboard's how-to cards)
"""
import math

from PIL import Image, ImageDraw, ImageFont

CLEAR = (0, 0, 0, 0)          # drawing with this cuts a hole (eyes, mouth)
SUPER = 4                     # draw 4x bigger, then shrink: smooth edges


def _font(px):
    for name in ("seguisb.ttf", "segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            pass
    return ImageFont.load_default()


def _arrow_head(d, tip, angle, size, col):
    """A filled triangle pointing along angle (radians) with its point at tip."""
    a1, a2 = angle + math.radians(150), angle - math.radians(150)
    d.polygon([tip, (tip[0] + size * math.cos(a1), tip[1] + size * math.sin(a1)),
               (tip[0] + size * math.cos(a2), tip[1] + size * math.sin(a2))], fill=col)


def _arrow(d, pts, width, col, both=False):
    """A thick line through pts with a head at the end (and at the start when both=True)."""
    d.line(pts, fill=col, width=int(width), joint="curve")
    for (x1, y1), (x2, y2) in ([(pts[-2], pts[-1])] + ([(pts[1], pts[0])] if both else [])):
        _arrow_head(d, (x2, y2), math.atan2(y2 - y1, x2 - x1), width * 2.6, col)


def gesture_picture(name, size, color):
    """The picture for a built-in gesture, size x size pixels, in one colour on a see-through background."""
    B = size * SUPER
    img = Image.new("RGBA", (B, B), CLEAR)
    d = ImageDraw.Draw(img)
    u = lambda v: v * B                                     # noqa: E731  (0..1 -> pixels)
    side = {"tilt-left": -1, "tilt-right": 1}.get(name, 0)
    arrow_right = name in ("nod", "look-up")
    cx = 0.42 if arrow_right else 0.5                       # move the person over when an arrow sits beside them
    stroke = u(0.055)

    # shoulders (a dome cut by the bottom edge)
    d.ellipse((u(cx - 0.36), u(0.80), u(cx + 0.36), u(1.36)), fill=color)

    # head + neck on their own layer, so they can lean from the shoulders (ear to shoulder)
    head = Image.new("RGBA", (B, B), CLEAR)
    h = ImageDraw.Draw(head)
    h.rectangle((u(cx - 0.075), u(0.6), u(cx + 0.075), u(0.88)), fill=color)
    hx, hy, rx, ry = u(cx), u(0.40), u(0.19), u(0.235)
    h.ellipse((hx - rx, hy - ry, hx + rx, hy + ry), fill=color)
    eye_dy = {"nod": 0.035, "look-up": -0.05}.get(name, 0.0)
    ex, ey, er = u(0.078), u(0.385 + eye_dy), u(0.03)
    for s in (-1, 1):
        x = hx + s * ex
        if name == "eyes-closed":                           # closed eyes: two curved lids
            h.arc((x - er * 2.0, ey - er * 2.0, x + er * 2.0, ey + er * 1.2), start=15, end=165, fill=CLEAR,
                  width=int(u(0.028)))
        else:
            h.ellipse((x - er, ey - er, x + er, ey + er), fill=CLEAR)
    if name in ("double-bite", "bite"):                     # clenched teeth: a mouth with a bite line and gaps
        mx0, mx1, my0, my1 = hx - u(0.1), hx + u(0.1), u(0.47), u(0.555)
        h.rounded_rectangle((mx0, my0, mx1, my1), radius=u(0.02), fill=CLEAR)
        tw = (mx1 - mx0) / 4
        for row_top, row_bot in ((my0 + u(0.01), (my0 + my1) / 2 - u(0.006)), ((my0 + my1) / 2 + u(0.006), my1 - u(0.01))):
            for k in range(4):
                h.rounded_rectangle((mx0 + k * tw + u(0.006), row_top, mx0 + (k + 1) * tw - u(0.006), row_bot),
                                    radius=u(0.008), fill=color)
    if side:
        head = head.rotate(-side * 22, center=(u(cx), u(0.86)), resample=Image.BICUBIC)
    img.alpha_composite(head)
    d = ImageDraw.Draw(img)

    # the movement
    if side:                                                # a curved arrow round the head, the way it leans
        r = u(0.78)                                          # outside the head, which reaches ~0.72 from the pivot
        px, py = u(cx), u(0.86)                              # the lean turns round the base of the neck
        start, end = -90 - side * 12, -90 + side * 32
        pts = [(px + r * math.cos(math.radians(a)), py + r * math.sin(math.radians(a)))
               for a in [start + (end - start) * i / 12 for i in range(13)]]
        _arrow(d, pts, stroke, color)
    elif name == "nod":                                     # down and back up
        x = u(0.86)
        _arrow(d, [(x, u(0.2)), (x, u(0.62))], stroke, color, both=True)
    elif name == "look-up":
        x = u(0.86)
        _arrow(d, [(x, u(0.62)), (x, u(0.16))], stroke, color)
    elif name == "double-bite":
        d.text((u(0.80), u(0.10)), "×2", fill=color, font=_font(int(u(0.2))), anchor="mm")

    return img.resize((size, size), Image.LANCZOS)
