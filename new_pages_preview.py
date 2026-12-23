"""Animated preview sheet for Countdown.

Never touches the panel.  Each row is one state at true 32x8, enlarged as
round LEDs and played on the 120 ms beat.

    python new_pages_preview.py --out %TEMP%\\new_pages
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw

import countdown as cd
from panel_scene import composite
from visual_system import BLACK, Frame

BEATS = 60          # 7.2 s at 120 ms
LED = 14
PAD = 12
CAPTION = 210


def rows() -> list[tuple[str, list[Frame], list[Frame]]]:
    out = []
    today = date(2026, 12, 18)
    found = cd.next_up(cd.HOLIDAYS, today)
    cases = [(found, "real: today")] if found else []
    cases += [
        (cd.Upcoming(cd.HOLIDAYS[0], date(2027, 1, 1), 14), "sample"),
        (cd.Upcoming(cd.Event("Trip", 2, 6, 2027, "plane", 60), date(2027, 2, 6), 12), "sample"),
        (cd.Upcoming(cd.Event("Mom", 3, 14, None, "cake"), date(2027, 3, 14), 1), "sample"),
        (cd.Upcoming(cd.HOLIDAYS[1], date(2027, 2, 14), 0), "sample"),
        (cd.Upcoming(cd.HOLIDAYS[3], date(2027, 10, 31), 30), "sample"),
        (cd.Upcoming(cd.Event("Anniversary", 5, 2), date(2027, 5, 2), 3), "sample"),
    ]
    for upcoming, note in cases:
        lane = cd.render_lane(upcoming)
        number, word = cd.lane_words(upcoming.days)
        out.append((f"Countdown  {upcoming.event.name}: {number} {word}  ({note})",
                    cd.ICONS[upcoming.event.theme](), [lane]))
    return out


def render(out_dir: Path) -> Path:
    sheet = rows()
    width = PAD * 2 + 32 * LED + CAPTION + 160
    height = PAD + len(sheet) * (8 * LED + PAD)
    images = []
    for beat in range(BEATS):
        image = Image.new("RGB", (width, height), (10, 11, 14))
        draw = ImageDraw.Draw(image)
        for r, (caption, icons, lanes) in enumerate(sheet):
            frame = composite(icons[beat % len(icons)], lanes[beat % len(lanes)])
            top = PAD + r * (8 * LED + PAD)
            for y in range(8):
                for x in range(32):
                    color = frame[y][x]
                    x0, y0 = PAD + x * LED, top + y * LED
                    draw.ellipse((x0 + 2, y0 + 2, x0 + LED - 2, y0 + LED - 2),
                                 fill=color if color != BLACK else (24, 26, 30))
            draw.text((PAD * 2 + 32 * LED, top + 4 * LED - 6), caption, fill=(220, 220, 220))
        images.append(image)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "countdown_preview.gif"
    images[0].save(path, save_all=True, append_images=images[1:], duration=120, loop=0, optimize=True)
    images[0].save(out_dir / "countdown_preview.png")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path)
    print(render(parser.parse_args().out))
