"""Pack Ocean's sun table: sunrise and sunset for each week of the year.

Ocean (since 5.6) follows the real day at the clock's location without trigonometry
on the panel. Each entry holds sunrise and sunset in minutes of the
location's standard time (no daylight saving: the panel reads UTC from
epoch_ms() and adds a fixed offset), one byte each, offset by RISE_BASE and
SET_BASE. Entry w is taken mid-week (day of year 4 + 7w) and serves days
1 + 7w to 7 + 7w, within five minutes. Run this after changing the location.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import re

from meridian_preview import LATITUDE, LONGITUDE, _horizon_crossing

SOURCE = Path(__file__).with_name("ocean-v5.7.ax")
STANDARD_OFFSET = round(LONGITUDE / 15) * 60  # minutes; -480 at the clock
RISE_BASE = 270
SET_BASE = 990
OFFSET = 60  # where the table starts inside Ocean's stroke table (408 in 5.6)
WEEKS = 53  # entry w covers days 7w..7w+6 of the year (0-based)


def crossings(day, latitude=LATITUDE, longitude=LONGITUDE):
    """Sunrise and sunset in minutes of local standard time."""
    noon = 720.0 - 4.0 * longitude
    rise = _horizon_crossing(day, latitude, longitude, True, noon - 360.0)
    fall = _horizon_crossing(day, latitude, longitude, False, noon + 360.0)
    return rise + STANDARD_OFFSET, fall + STANDARD_OFFSET


def table(year=2027, latitude=LATITUDE, longitude=LONGITUDE):
    out = bytearray()
    for week in range(WEEKS):
        rise, fall = crossings(date(year, 1, 4) + timedelta(days=7 * week),
                               latitude, longitude)
        pair = round(rise) - RISE_BASE, round(fall) - SET_BASE
        if not all(0 <= value <= 255 for value in pair):
            raise ValueError("Sun times fall outside one byte; move the bases")
        out += bytes(pair)
    return bytes(out)


def build(source=SOURCE):
    text = source.read_text(encoding="utf-8")
    line = f'var sun="{table().hex().upper()}"'
    return re.sub(r'var sun="[0-9A-F]*"', line, text, count=1)


if __name__ == "__main__":
    SOURCE.write_text(build(), encoding="utf-8", newline="\n")
