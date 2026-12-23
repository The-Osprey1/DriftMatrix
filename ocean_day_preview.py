"""Preview Ocean through one real day at the clock's location, offline.

Runs the actual minified Berry source with float32 maths and a clock that
reads the chosen date and time, so the sun table, golden hour, dusk and the
descent at sunset are the ones the panel will show. Writes an animated GIF of
labelled scenes plus a contact sheet. Never contacts the clock.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ocean_currents_soak import CheckedPanel
from ocean_preview import Shared
from ocean_sun import RISE_BASE, SET_BASE, STANDARD_OFFSET, table
from weather.berry_lite import Program
from weather.minify_ax import minify
from weather.moon_panel_sim import R

SOURCE = Path(__file__).with_name("ocean-v5.7.ax")
STANDARD = timezone(timedelta(minutes=STANDARD_OFFSET))
SCALE = 12
STEP_MS = 40


class Day:
    """One Ocean page whose clock starts at a given standard-time minute."""

    def __init__(self, source, day, minute, alt=None):
        start = datetime(day.year, day.month, day.day, tzinfo=STANDARD) + timedelta(minutes=minute)
        self.epoch = int(start.timestamp() * 1000)
        self.hour = int(minute // 60)
        self.ms = 0
        self.screen = CheckedPanel()
        self.page = Program(minify(source), real_type=R, resize_fill=0xA5).run({
            "now_ms": lambda: self.ms,
            "epoch_ms": lambda: self.epoch + self.ms,
            "hour": lambda: self.hour,
            "shared": Shared(),
            "pixel": self.screen.pixel,
            "line": self.screen.line,
        })
        self.page.on_show()
        if alt is not None:
            self.page.alt = alt
        self.page.loop()

    def frame(self, step=STEP_MS):
        before = self.ms
        self.ms += step
        if self.ms // 1000 != before // 1000:
            self.page.loop()
        self.screen.clear()
        self.page.draw()
        return list(self.screen.px)


def sun_minutes(day):
    """Sunrise and sunset in standard minutes, as the panel's table gives them."""
    data, n = table(), day.timetuple().tm_yday - 1
    return RISE_BASE + data[n // 7 * 2], SET_BASE + data[n // 7 * 2 + 1]


def panel_k(epoch, day):
    """The script's k for an epoch: float32 minutes, so it moves in steps."""
    minutes = int(float(np.float32(np.float32(epoch) / np.float32(60000.0)))) - 480
    rise, fall = sun_minutes(day)
    u = minutes % 1440
    return min(u - rise, fall - u)


def crossing(day, minute, limit):
    """Standard minute, a few seconds before k first reaches limit (rising)
    or falls below it, searching forward from minute."""
    start = datetime(day.year, day.month, day.day, tzinfo=STANDARD) + timedelta(minutes=minute)
    epoch = int(start.timestamp() * 1000)
    first = panel_k(epoch, day) >= limit
    for second in range(0, 4 * 3600):
        if (panel_k(epoch + second * 1000, day) >= limit) != first:
            return minute + (second - 3) / 60
    raise ValueError("no crossing")


def clock_label(day, minute):
    local = datetime(day.year, day.month, day.day, tzinfo=STANDARD) + timedelta(minutes=minute)
    return local.strftime("%I:%M %p").lstrip("0")


def scenes(day):
    rise, fall = sun_minutes(day)
    return [
        (rise - 30, 5, "Before dawn: violet twilight", False),
        (crossing(day, rise - 12, -8), 7, "Sunrise: rising into the shallows", False),
        (rise + 20, 6, "Golden morning: low light from the east", False),
        (crossing(day, rise + 45, 50), 10, "Golden hour ends: the sea turns to day", False),
        (720, 6, "Midday: light straight down", False),
        (720, 6, "Midday at the shipwreck", True),
        (fall - 30, 6, "Golden evening: low light from the west", False),
        (crossing(day, fall + 3, -8), 7, "Sunset: sinking into the twilight", False),
        (fall + 25, 5, "Dusk: violet twilight, plankton glowing", False),
        (fall + 180, 6, "Night: the deep", False),
    ]


def led(px):
    out = Image.new("RGB", (32 * SCALE, 8 * SCALE), (6, 6, 8))
    draw = ImageDraw.Draw(out)
    for y in range(8):
        for x in range(32):
            c = px[y * 32 + x]
            box = [x * SCALE + 1, y * SCALE + 1, (x + 1) * SCALE - 2, (y + 1) * SCALE - 2]
            draw.rectangle(box, fill=((c >> 16) & 255, (c >> 8) & 255, c & 255))
    return out


def font(size):
    for name in ("DejaVuSans.ttf", "C:/Windows/Fonts/segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def render(source, day, out_dir):
    version = re.search(r"# @version (\S+)", source)[1]
    out_dir.mkdir(parents=True, exist_ok=True)
    text, small = font(15), font(12)
    frames, stills = [], []
    for minute, seconds, caption, alt in scenes(day):
        run = Day(source, day, minute, alt)
        count = seconds * 1000 // STEP_MS
        for i in range(count):
            px = run.frame()
            card = Image.new("RGB", (32 * SCALE, 8 * SCALE + 44), (14, 17, 22))
            card.paste(led(px), (0, 0))
            draw = ImageDraw.Draw(card)
            now = minute + run.ms / 60000
            draw.text((8, 8 * SCALE + 5), f"{clock_label(day, now)}  {caption}", font=text, fill=(232, 236, 242))
            draw.text((8, 8 * SCALE + 25), f"{day:%b %d}, clock's location, Ocean {version} preview",
                      font=small, fill=(140, 152, 168))
            frames.append(card)
            if i == count * 3 // 4:
                stills.append(card)
    gif = out_dir / f"ocean-{version}-day.gif"
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=STEP_MS, loop=0)
    sheet = Image.new("RGB", (stills[0].width * 2 + 8, (stills[0].height + 8) * ((len(stills) + 1) // 2)), (0, 0, 0))
    for i, still in enumerate(stills):
        sheet.paste(still, ((i % 2) * (still.width + 8), (i // 2) * (still.height + 8)))
    sheet.save(out_dir / f"ocean-{version}-day.png")
    return gif


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, default=date(2026, 12, 21))
    args = parser.parse_args()
    print(render(SOURCE.read_text(encoding="utf-8"), args.date, args.out))
