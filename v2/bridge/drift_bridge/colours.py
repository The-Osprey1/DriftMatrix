"""Finds two colours of a cover that look good as light on dark water.

A cover is paint; the display is light. Black, grey and brown mud have no
light in them, so the choice is made among the hues that are really there,
and each is then lifted to full brightness.
"""

from __future__ import annotations

import colorsys
from io import BytesIO
from typing import Iterable

Rgb = tuple[int, int, int]

BINS = 24                 # one for every 15 degrees of hue
APART = 40 / 360          # hues closer than this look like one colour on the lamps
LEAST_CHROMA = 38         # below this a dot is grey, or a trace of compression
LEAST_SHARE = 0.004       # a small red logo counts; a few stray dots do not
LEAST_LIGHT = 0.2         # pure blue is nearly dark on lamps, so it gets some white


def _between(a: float, b: float) -> float:
    d = abs(a - b) % 1
    return min(d, 1 - d)


def _light(rgb: Iterable[float]) -> float:
    r, g, b = (c ** 2.2 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _glow(hue: float, saturation: float) -> str:
    """The hue at full brightness, neither neon nor pastel."""
    s = min(0.88, max(0.55, saturation))
    while _light(colorsys.hsv_to_rgb(hue, s, 1)) < LEAST_LIGHT:
        s -= 0.02
    return "#" + "".join(f"{round(c * 255):02X}" for c in colorsys.hsv_to_rgb(hue, s, 1))


def pick(dots: Iterable[Rgb]) -> tuple[str, str] | None:
    """The two colours, or None when the cover has none to offer."""
    weight, mass, total = [0.0] * BINS, [[0.0, 0.0, 0.0] for _ in range(BINS)], 0
    for dot in dots:
        total += 1
        chroma = max(dot) - min(dot)
        if chroma < LEAST_CHROMA:
            continue
        at = int(colorsys.rgb_to_hsv(*(c / 255 for c in dot))[0] * BINS) % BINS
        weight[at] += chroma / 255
        for i in range(3):
            mass[at][i] += dot[i] * chroma
    # A hue on the edge between two bins must not lose to a smaller one inside a bin.
    smooth = [weight[i] + (weight[i - 1] + weight[(i + 1) % BINS]) / 2 for i in range(BINS)]
    enough = LEAST_SHARE * total

    def colour(i: int) -> tuple[float, float]:
        summed = [sum(mass[j % BINS][c] for j in (i - 1, i, i + 1)) for c in range(3)]
        top = max(summed)
        hue, saturation, _ = colorsys.rgb_to_hsv(*(c / top for c in summed))
        return hue, saturation

    first = max(range(BINS), key=smooth.__getitem__)
    if not total or smooth[first] < enough:
        return None
    hue, saturation = colour(first)
    rest = [i for i in range(BINS) if smooth[i] >= enough and _between(colour(i)[0], hue) >= APART]
    if rest:
        other, its_saturation = colour(max(rest, key=smooth.__getitem__))
    else:  # one colour only: a neighbour of it that is not a sour yellow-green
        other, its_saturation = (hue + (-45 if 20 / 360 < hue < 110 / 360 else 45) / 360) % 1, saturation
    return _glow(hue, saturation), _glow(other, its_saturation)


def of_cover(picture: bytes) -> tuple[str, str] | None:
    """The two colours of a picture file; None when it cannot be read."""
    from PIL import Image

    try:
        with Image.open(BytesIO(picture)) as image:
            small = image.convert("RGBA").resize((48, 48), Image.Resampling.BOX)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    raw = small.tobytes()
    return pick(tuple(raw[i:i + 3]) for i in range(0, len(raw), 4) if raw[i + 3] > 127)
