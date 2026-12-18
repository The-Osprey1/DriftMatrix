"""Animated preview sheet for Sky Tonight and Countdown.

Never touches the panel.  Each row is one state at true 32x8, enlarged as
round LEDs and played on the 120 ms beat.  Sky Tonight's text is firmware-
rendered on the panel; here it is drawn in the house 3x5 font and, when it
does not fit, scrolled one pixel per beat after a short hold -- judge layout
and colour here, and exact glyphs and scroll speed on the panel.

    python new_pages_preview.py --out %TEMP%\\new_pages
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw

import countdown as cd
import sky_tonight as st
from panel_scene import composite
from visual_system import (
    BLACK, GUTTER_X, HEIGHT, LANE_WIDTH, LANE_X0, PEARL, TRACK_TINT, Frame, draw_text, measure_text,
    new_frame, put_pixel, scale_color,
)

BEATS = 60          # 7.2 s at 120 ms
LED = 14
PAD = 12
CAPTION = 210
HOLD = 8


def ticker_lanes(subject: st.Subject) -> list[Frame]:
    color = st.COLORS[subject.kind]
    width = measure_text(subject.text)
    fill = max(1, round(subject.fraction * LANE_WIDTH))
    lanes = []
    for beat in range(BEATS):
        frame = new_frame()
        for i in range(LANE_WIDTH):
            put_pixel(frame, LANE_X0 + i, 7, PEARL if i == fill - 1 else
                      (color if i < fill - 1 else scale_color(color, TRACK_TINT)))
        if width <= LANE_WIDTH:
            x = LANE_X0 + (LANE_WIDTH - width) // 2
        else:
            span = width + 8
            x = LANE_X0 - max(0, (beat % (span + HOLD)) - HOLD)
        scratch = new_frame()
        for dx in (0, width + 8) if width > LANE_WIDTH else (0,):
            draw_text(scratch, subject.text, x + dx, 1, PEARL)
        for y in range(1, 6):
            for xx in range(LANE_X0, LANE_X0 + LANE_WIDTH):
                if scratch[y][xx] != BLACK:
                    frame[y][xx] = scratch[y][xx]
        for y in range(HEIGHT):
            frame[y][GUTTER_X] = BLACK
        lanes.append(frame)
    return lanes


def rows() -> list[tuple[str, list[Frame], list[Frame]]]:
    out = []
    tonight = datetime(2026, 12, 18, 18, 30, tzinfo=timezone(timedelta(hours=-8)))
    real = st.subjects_tonight(tonight)
    samples = real + [
        st.Subject("JUPITER", "JUPITER EAST", 0.35),
        st.Subject("VENUS", "VENUS WEST", 0.2),
        st.Subject("MARS", "MARS SOUTHEAST", 0.5),
        st.Subject("MERCURY", "MERCURY WEST", 0.12),
        st.Subject("SHOWER", "GEMINIDS PEAK", 1.0),
    ]
    for i, subject in enumerate(samples):
        note = "real: Dec 18, 6:30 PM" if i < len(real) else "sample"
        out.append((f"Sky Tonight  {subject.text}  ({note})", st.ICONS[subject.kind](), ticker_lanes(subject)))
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
    path = out_dir / "sky_tonight_countdown_preview.gif"
    images[0].save(path, save_all=True, append_images=images[1:], duration=120, loop=0, optimize=True)
    images[0].save(out_dir / "sky_tonight_countdown_preview.png")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path)
    print(render(parser.parse_args().out))
