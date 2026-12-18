"""Receive-throughput semantics and exact 32x8 artwork, without I/O."""
from dataclasses import dataclass
import math

import visual_system as visual

DEFAULT_FULL_SCALE_MIB_S = 100.0
DEFAULT_REFRESH_DELTA_MIB_S = 3.0
MAX_SAMPLE_MIB_S = 10_000.0


@dataclass(frozen=True)
class NetworkReading:
    text: str
    unit: str
    # Quantized to the visible label, expressed in the sampler's base unit.
    mib_s: float | None
    rail_fill: int


def reading(value, full_scale_mib_s=DEFAULT_FULL_SCALE_MIB_S):
    if (isinstance(full_scale_mib_s, bool) or not isinstance(full_scale_mib_s, (int, float))
            or not math.isfinite(full_scale_mib_s) or not 0 < full_scale_mib_s <= MAX_SAMPLE_MIB_S):
        raise ValueError('Network full scale must be positive and at most 10000 MiB/s')
    try:
        rate = float(value) if not isinstance(value, bool) else math.nan
    except (TypeError, ValueError, OverflowError):
        rate = math.nan
    if not math.isfinite(rate):
        return NetworkReading('--', 'MiB/s', None, 0)
    rate = max(0.0, rate)
    # One decimal below 100 and whole numbers above, so the value and its
    # unit fit one line of the 3x5 font together ("125 MB", not 3x3 type).
    if rate < 99.95:
        text, unit, factor = f'{rate:.1f}', 'MiB/s', 1
    elif rate < 999.5:
        text, unit, factor = f'{rate:.0f}', 'MiB/s', 1
    else:
        text, unit, factor = f'{rate / 1024:.2f}', 'GiB/s', 1024
    if len(text) > 6:
        text = '999+'
        visible_rate = 999.0 * factor
    else:
        visible_rate = float(text) * factor
    fraction = min(1.0, rate / full_scale_mib_s)
    fill = 0 if rate == 0 else max(1, min(23, round(fraction * 23)))
    return NetworkReading(text, unit, visible_rate, fill)


SHORT_UNITS = {'MiB/s': 'MB', 'GiB/s': 'GB'}


def render_lane(model: NetworkReading):
    """Value in white and its unit in grey on one 3x5 line, with one rail.

    Until 2026-10-31 this was two lines of 3x3 type (value over MiB/s).
    """
    frame = visual.render_glance_lane(
        model.text, meter=model.rail_fill / 23 if model.rail_fill else None, level='info')
    unit = SHORT_UNITS.get(model.unit, model.unit)
    width = visual.measure_text(model.text) + 1 + visual.measure_text(unit)
    if width <= visual.LANE_WIDTH:
        for y in range(1, 6):
            for x in range(visual.LANE_X0, visual.LANE_X0 + visual.LANE_WIDTH):
                frame[y][x] = visual.BLACK
        x = visual.LANE_X0 + (visual.LANE_WIDTH - width) // 2
        x += visual.draw_text(frame, model.text, x, 1, visual.PEARL) + 1
        visual.draw_text(frame, unit, x, 1, visual.MIST)
    return frame


def draw_receive_icon(frame, phase):
    """A two-tone download arrow. Its light lands in the slot on beat six."""
    edge, shade = (62, 176, 239), (62, 105, 212)
    for x in range(8):
        frame[7][x] = shade if 0 < x < 7 else visual.BLACK
    for y in (4, 5, 6):
        frame[y][0], frame[y][7] = edge, shade
    for x in range(1, 7):
        frame[6][x] = edge
    frame[4][0], frame[4][7] = visual.ICE, edge

    # Leave a dark row between the tip and the tray, even in safety mode.
    for y, (left, right) in enumerate(((3, 4), (3, 4), (1, 6), (2, 5), (3, 4))):
        for x in range(left, right + 1):
            frame[y][x] = visual.MINT if x <= 3 else (45, 199, 188)
    for x in range(2, 6):
        frame[6][x] = visual.GOLD
    step = int(phase) % 6
    if step < 5:
        for x in (3, 4):
            frame[step][x] = visual.PEARL
            if step:
                frame[step - 1][x] = (119, 243, 227)
    else:
        frame[6][3] = frame[6][4] = visual.PEARL
