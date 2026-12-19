"""Side-by-side animated preview of Moon 3.0 and Moon 3.1. No device access.

Both scripts run minified in Berry Lite with 40 ms draws, sampled every
120 ms for one 11-second visit. Phases are illustrative, chosen to show
each change; the font is the project's model of the panel font.

    python moon_v31_preview.py --out figures/moon-v31
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from moon_review import MoonPreview
from weather.minify_ax import minify

ROOT = Path(__file__).resolve().parent
OLD = ROOT / "weather" / "moon-panel-v3.0.ax"
NEW = ROOT / "weather" / "moon-panel-v3.1.ax"
SCALE = 12
# title, illumination, waxing, hour, minute, (month, day), visit slot
STATES = [
    ("Waxing gibbous 59%, 19:00", 59, True, 19, 0, (12, 18), 1),
    ("Waning gibbous 59%, 19:00", 59, False, 19, 0, (12, 18), 1),
    ("Waxing crescent 8%, 20:45, sky deepening", 8, True, 20, 45, (12, 18), 1),
    ("Full moon on a shower peak (Jan 3)", 100, False, 18, 30, (1, 3), 2),
]


def scene(source, pct, waxing, hour, minute, date, slot):
    s = MoonPreview(source)
    s.month, s.day = date
    s.clock.hour, s.clock.minute = hour, minute
    s.clock.now_ms = slot * 13_000
    s.page.on_show()
    s.page.compute_phase()
    s.page.loop()
    s.phase(pct, waxing=waxing)
    return s


def panel(s):
    return s.image().resize((32 * SCALE, 8 * SCALE), Image.Resampling.NEAREST)


def render(out: Path) -> list[Image.Image]:
    out.mkdir(parents=True, exist_ok=True)
    old_src = minify(OLD.read_text(encoding="utf-8"))
    new_src = minify(NEW.read_text(encoding="utf-8"))
    rows = [(t, scene(old_src, *a), scene(new_src, *a)) for t, *a in STATES]
    font = ImageFont.load_default()
    w, h = 32 * SCALE, 8 * SCALE
    width, row_h = 40 + 2 * w + 30, h + 34
    frames = []
    for tick in range(int(11_000 / 120)):
        board = Image.new("RGB", (width, 50 + len(rows) * row_h + 20), (12, 16, 21))
        d = ImageDraw.Draw(board)
        d.text((20, 10), "Moon 3.0 (on the clock)", fill=(171, 187, 205), font=font)
        d.text((50 + w, 10), "Moon 3.1 (proposed)", fill=(165, 231, 207), font=font)
        d.text((width - 90, 10), f"{tick * 0.12:5.2f} s", fill=(171, 187, 205), font=font)
        for i, (title, old, new) in enumerate(rows):
            for _ in range(3):
                old.step(40)
                new.step(40)
            y = 40 + i * row_h
            d.text((20, y), title, fill=(171, 187, 205), font=font)
            board.paste(panel(old), (20, y + 14))
            board.paste(panel(new), (50 + w, y + 14))
        frames.append(board)
    frames[0].save(out / "moon-v31.gif", save_all=True, append_images=frames[1:],
                   duration=120, loop=0)
    frames[int(7_000 / 120)].save(out / "moon-v31-hold.png")
    frames[int(1_500 / 120)].save(out / "moon-v31-opening.png")
    return frames


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    render(parser.parse_args().out)
