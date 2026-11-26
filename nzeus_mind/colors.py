"""
Turn a 0-1 score into a light colour by blending between colour stops.

    relax_color(0.0) -> red (alert)   relax_color(1.0) -> deep blue (relaxed)
"""

# (score, (red, green, blue)). Red -> blue is the most dramatic change on camera (2026-11-26).
RELAX_STOPS = [
    (0.0, (255, 0, 0)),        # red: alert / busy brain
    (0.5, (190, 0, 210)),      # purple: settling down
    (1.0, (0, 40, 255)),       # deep blue: relaxed
]


def blend(score, stops=RELAX_STOPS):
    """Colour for a score, mixed smoothly between the two nearest stops."""
    score = min(1.0, max(0.0, score))
    for (s1, c1), (s2, c2) in zip(stops, stops[1:]):
        if score <= s2:
            k = (score - s1) / (s2 - s1)
            return tuple(round(a + k * (b - a)) for a, b in zip(c1, c2))
    return stops[-1][1]


def relax_color(score):
    return blend(score, RELAX_STOPS)
