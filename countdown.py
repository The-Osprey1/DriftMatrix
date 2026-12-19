"""Countdown for AWTRIX -- how many days until something you are waiting for.

A pushed page that appears once a date comes within its window (30 days by
default) and leaves the day after.  When several dates are close, the nearest
one wins.

    icon   what the day is: a tree with a light chasing through it, a
           firework, a beating heart, a flickering pumpkin, a birthday cake
           with a live flame, a plane flying through clouds, or a gift
    lane   "12 DAYS", "1 DAY", "TODAY": the number in PEARL, the word in the
           day's own colour
    rail   fills as the day approaches, in the same colour

Holidays come built in and can be switched off; your own dates (birthdays,
trips) go in the ``countdown`` section of the Hub config:

    "countdown": {"enabled": true, "holidays": true,
                  "events": [{"name": "Trip", "date": "2027-02-06", "theme": "plane"},
                             {"name": "Mom", "date": "03-14", "theme": "cake", "show_days": 21}]}

A "MM-DD" date repeats every year; a full "YYYY-MM-DD" date happens once.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time as wall_time, timedelta
import logging
import time
from typing import Any, Callable, Iterable, Mapping, Sequence

from panel_client import is_quiet_time
from panel_scene import PresenceScene, encode_icon_gif, lane_payload, run_scene
from visual_system import (
    BLACK, GUTTER_X, HEIGHT, LANE_WIDTH, LANE_X0, PEARL, RGB, TEXT_BUDGET, Frame,
    draw_comet, draw_rich_rail, draw_text, gamma_lerp, measure_text, new_frame, put_pixel, scale_color,
)

APP_NAME = "countdown"
DEFAULT_SHOW_DAYS = 30
MAX_SHOW_DAYS = 99  # two digits is all the lane holds
THEMES = ("tree", "fireworks", "heart", "pumpkin", "cake", "plane", "gift")


# ---------------------------------------------------------------- Dates

@dataclass(frozen=True)
class Event:
    name: str
    month: int
    day: int
    year: int | None = None          # None: every year
    theme: str = "gift"
    show_days: int = DEFAULT_SHOW_DAYS
    holiday: bool = False

    def next_date(self, today: date) -> date | None:
        """The next time this event happens, today included."""
        if self.year is not None:
            when = _safe_date(self.year, self.month, self.day)
            return when if when >= today else None
        for year in (today.year, today.year + 1):
            when = _safe_date(year, self.month, self.day)
            if when >= today:
                return when
        return None


def _safe_date(year: int, month: int, day: int) -> date:
    """February 29 falls on the 28th in other years."""
    try:
        return date(year, month, day)
    except ValueError:
        if month == 2 and day == 29:
            return date(year, 2, 28)
        raise


HOLIDAYS = (
    Event("NEW YEAR", 1, 1, theme="fireworks", holiday=True),
    Event("VALENTINE'S DAY", 2, 14, theme="heart", show_days=14, holiday=True),
    Event("INDEPENDENCE DAY", 7, 4, theme="fireworks", show_days=14, holiday=True),
    Event("HALLOWEEN", 10, 31, theme="pumpkin", holiday=True),
    Event("CHRISTMAS", 12, 25, theme="tree", holiday=True),
)


@dataclass(frozen=True)
class Upcoming:
    event: Event
    when: date
    days: int

    @property
    def fraction(self) -> float:
        """How far through the waiting window we are; 1.0 on the day."""
        return max(0.0, min(1.0, 1.0 - self.days / max(1, self.event.show_days)))


def next_up(events: Iterable[Event], today: date) -> Upcoming | None:
    """The nearest event inside its own window; your own dates win a tie."""
    best: Upcoming | None = None
    for event in events:
        when = event.next_date(today)
        if when is None:
            continue
        days = (when - today).days
        if days > event.show_days:
            continue
        candidate = Upcoming(event, when, days)
        if best is None or (days, event.holiday) < (best.days, best.event.holiday):
            best = candidate
    return best


def parse_events(raw: Any) -> tuple[Event, ...]:
    """Validate the config's ``events`` list."""
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ValueError("countdown.events must be a list")
    events = []
    for i, item in enumerate(raw):
        where = f"countdown.events[{i}]"
        if not isinstance(item, Mapping):
            raise ValueError(f"{where} must be an object")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{where}.name must be a non-empty string")
        text = item.get("date")
        if not isinstance(text, str):
            raise ValueError(f"{where}.date must be 'MM-DD' or 'YYYY-MM-DD'")
        parts = text.split("-")
        try:
            if len(parts) == 2:
                year, month, day = None, int(parts[0]), int(parts[1])
                _safe_date(2024, month, day)
            elif len(parts) == 3:
                year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
                date(year, month, day)
            else:
                raise ValueError
        except ValueError:
            raise ValueError(f"{where}.date must be 'MM-DD' or 'YYYY-MM-DD'") from None
        theme = item.get("theme", "gift")
        if theme not in THEMES:
            raise ValueError(f"{where}.theme must be one of {', '.join(THEMES)}")
        show_days = item.get("show_days", DEFAULT_SHOW_DAYS)
        if isinstance(show_days, bool) or not isinstance(show_days, int) or not 1 <= show_days <= MAX_SHOW_DAYS:
            raise ValueError(f"{where}.show_days must be a whole number from 1 to {MAX_SHOW_DAYS}")
        events.append(Event(name.strip(), month, day, year, theme, show_days))
    return tuple(events)


# ---------------------------------------------------------------- Lane

COLORS: dict[str, RGB] = {
    "tree": (60, 220, 110),
    "fireworks": (255, 92, 168),
    "heart": (255, 70, 110),
    "pumpkin": (255, 140, 30),
    "cake": (255, 140, 200),
    "plane": (110, 190, 255),
    "gift": (60, 220, 230),
}
WORD_GAP = 1  # the number and its word sit close, so "12 DAYS" fits 23px


def lane_words(days: int) -> tuple[str, str]:
    if days == 0:
        return "TODAY", ""
    return str(days), "DAY" if days == 1 else "DAYS"


def render_lane(upcoming: Upcoming) -> Frame:
    color = COLORS[upcoming.event.theme]
    frame = new_frame()
    draw_rich_rail(frame, upcoming.fraction, ((0.0, scale_color(color, 0.45)), (1.0, color)))
    number, word = lane_words(upcoming.days)
    width = measure_text(number) + (WORD_GAP + measure_text(word) if word else 0)
    if width > TEXT_BUDGET:
        raise ValueError(f"{number} {word} is {width}px; the lane holds {TEXT_BUDGET}px")
    x = LANE_X0 + (LANE_WIDTH - width) // 2
    x += draw_text(frame, number, x, 1, PEARL)
    if word:
        draw_text(frame, word, x + WORD_GAP, 1, gamma_lerp(color, PEARL, 0.35))
    for y in range(HEIGHT):
        frame[y][GUTTER_X] = BLACK
    return frame


# ---------------------------------------------------------------- Icons
#
# Shaded to the Now Playing standard (lit edge, body, shadow) with motion
# that means something: lights chasing, a flame flickering, a plane moving
# through cloud.

def _paint(pattern: Sequence[str], palette: Mapping[str, RGB]) -> Frame:
    frame = new_frame()
    for y, row in enumerate(pattern):
        for x, ch in enumerate(row):
            if ch in palette:
                put_pixel(frame, x, y, palette[ch])
    return frame


TREE = (
    "...SS...",
    "...LG...",
    "..LGGD..",
    "..LGGD..",
    ".LGGGGD.",
    "LGGGGGGD",
    "...TT...",
    "........",
)
TREE_PALETTE = {"L": (120, 240, 130), "G": (30, 176, 72), "D": (14, 104, 44),
                "T": (150, 92, 48), "S": (255, 214, 80)}
TREE_LIGHTS = [(4, 1), (3, 2), (4, 3), (2, 4), (5, 4), (1, 5), (4, 5), (6, 5)]
LIGHT_COLORS = ((255, 70, 80), (255, 200, 60), (120, 200, 255))


def tree_frames() -> list[Frame]:
    """A light runs down the garland; the star on top breathes."""
    frames = []
    for t in range(8):
        frame = _paint(TREE, TREE_PALETTE)
        star = scale_color(TREE_PALETTE["S"], (1.0, 0.8, 0.65, 0.8)[t % 4])
        put_pixel(frame, 3, 0, star)
        put_pixel(frame, 4, 0, star)
        for i, (x, y) in enumerate(TREE_LIGHTS):
            put_pixel(frame, x, y, scale_color(LIGHT_COLORS[i % 3], 0.75))
        draw_comet(frame, TREE_LIGHTS, t, [LIGHT_COLORS[i % 3] for i in range(len(TREE_LIGHTS))],
                   trail=(1.0, 0.5))
        frames.append(frame)
    return frames


BURSTS = (((255, 92, 168), (3, 3)), ((255, 210, 90), (5, 4)))


def fireworks_frames() -> list[Frame]:
    """A rocket climbs, bursts into a ring that spreads and fades, then a
    second, golden one follows half a beat behind."""
    frames = []
    for t in range(12):
        frame = new_frame()
        for k, (color, (cx, cy)) in enumerate(BURSTS):
            age = (t - 6 * k) % 12
            if age < 3:                       # rising, with a short spark trail
                y = 7 - 2 * age
                put_pixel(frame, cx, max(cy, y), PEARL)
                if y + 1 <= 7:
                    put_pixel(frame, cx, min(7, y + 1), scale_color(color, 0.5))
            elif age < 9:
                r = min(3, age - 2)
                fade = (1.0, 1.0, 0.95, 0.85, 0.75, 0.7)[age - 3]
                for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r), (r - 1, r - 1), (1 - r, r - 1),
                               (r - 1, 1 - r), (1 - r, 1 - r)):
                    x, y = cx + dx, cy + dy + (age - 6 if age > 6 else 0)
                    if 0 <= x < 8 and 0 <= y < 8 and (dx, dy) != (0, 0):
                        put_pixel(frame, x, y, scale_color(color if age > 3 else PEARL, fade))
        frames.append(frame)
    return frames


HEART = (
    "........",
    ".LH.LH..",
    "LHHHHHD.",
    "HHHHHHD.",
    ".HHHHD..",
    "..HHD...",
    "...D....",
    "........",
)


def heart_frames() -> list[Frame]:
    """Lub-dub: two quick beats, then a rest."""
    frames = []
    for k in (1.0, 0.72, 0.92, 0.66, 0.58, 0.62):
        palette = {"L": (255, 168, 190), "H": scale_color((240, 40, 84), 0.6 + 0.4 * k),
                   "D": scale_color((150, 20, 50), 0.6 + 0.4 * k)}
        frames.append(_paint(HEART, palette))
    return frames


PUMPKIN = (
    "....S...",
    "..LOOR..",
    ".LOOOOR.",
    "LOEOOEOR",
    "LOOOOOOR",
    "LOMMMMOR",
    ".LOOOOR.",
    "..RRRR..",
)


def pumpkin_frames() -> list[Frame]:
    """A carved face lit from inside by a candle that will not sit still."""
    frames = []
    for k in (1.0, 0.7, 0.9, 0.6, 0.85, 0.75):
        palette = {"L": (255, 176, 70), "O": (240, 120, 20), "R": (160, 70, 10),
                   "S": (70, 170, 60), "E": scale_color((255, 230, 90), k),
                   "M": scale_color((255, 210, 70), k)}
        frames.append(_paint(PUMPKIN, palette))
    return frames


CAKE = (
    "........",
    "...C....",
    ".IIIIII.",
    ".PIPPIP.",
    ".PPPPPD.",
    ".BBBBBD.",
    ".PPPPPD.",
    "WWWWWWWW",
)
CAKE_PALETTE = {"C": (140, 200, 255), "I": PEARL, "P": (255, 140, 200), "D": (190, 80, 140),
                "B": (255, 214, 80), "W": (150, 160, 180)}
FLAMES = (((3, 0), (255, 210, 80)), ((3, 0), (255, 150, 40)), ((4, 0), (255, 200, 70)),
          ((3, 0), (255, 240, 150)), ((2, 0), (255, 180, 60)), ((3, 0), (255, 220, 110)))


def cake_frames() -> list[Frame]:
    """A layered cake whose single candle flame dances."""
    frames = []
    for (x, y), color in FLAMES:
        frame = _paint(CAKE, CAKE_PALETTE)
        put_pixel(frame, x, y, color)
        frames.append(frame)
    return frames


PLANE = (
    "...NN...",
    "...PS...",
    "..LPSD..",
    "LLLPSDDD",
    "...PS...",
    "...PS...",
    "..LPSD..",
    "........",
)
PLANE_PALETTE = {"N": (200, 225, 255), "P": PEARL, "S": (180, 196, 220),
                 "L": (225, 235, 250), "D": (120, 140, 175)}
CLOUD: RGB = (80, 120, 180)
CLOUD_LANES = ((0, 0, 3), (7, 4, 2), (1, 9, 2), (6, 2, 3))  # column, phase, length


def plane_frames() -> list[Frame]:
    """Seen from above, the plane holds still while cloud streams past
    beneath it: flying, not sliding."""
    frames = []
    for t in range(12):
        frame = new_frame()
        for x, phase, length in CLOUD_LANES:
            head = (t + phase) % 12
            for i in range(length):
                y = head - i
                if 0 <= y < 8:
                    put_pixel(frame, x, y, scale_color(CLOUD, 1.0 - 0.3 * i))
        painted = _paint(PLANE, PLANE_PALETTE)
        for y in range(8):
            for x in range(8):
                if painted[y][x] != BLACK:
                    frame[y][x] = painted[y][x]
        frames.append(frame)
    return frames


GIFT = (
    ".BB..BB.",
    "..BBBB..",
    "LLLRRLLD",
    "XXXRRXXD",
    "XXXRRXXD",
    "XXXRRXXD",
    "XXXRRXXD",
    "DDDRRDDD",
)
GIFT_PALETTE = {"B": (255, 214, 80), "R": (255, 190, 60), "L": (140, 245, 250),
                "X": (30, 190, 205), "D": (10, 110, 125)}
RIBBON_PATH = [(3, y) for y in range(1, 8)]


def gift_frames() -> list[Frame]:
    """A glint slides down the ribbon, then the box waits a beat."""
    frames = []
    for t in range(10):
        frame = _paint(GIFT, GIFT_PALETTE)
        draw_comet(frame, RIBBON_PATH, t, [GIFT_PALETTE["R"]] * len(RIBBON_PATH))
        frames.append(frame)
    return frames


ICONS: dict[str, Callable[[], list[Frame]]] = {
    "tree": tree_frames,
    "fireworks": fireworks_frames,
    "heart": heart_frames,
    "pumpkin": pumpkin_frames,
    "cake": cake_frames,
    "plane": plane_frames,
    "gift": gift_frames,
}


def build_payload(upcoming: Upcoming) -> dict[str, Any]:
    return lane_payload(render_lane(upcoming), encode_icon_gif(ICONS[upcoming.event.theme]()),
                        duration_ms=8_000, lifetime_ms=15 * 60_000)


# ---------------------------------------------------------------- Controller

@dataclass(frozen=True)
class CountdownConfig:
    events: tuple[Event, ...] = ()
    holidays: bool = True
    check_seconds: float = 60.0
    keepalive_seconds: float = 240.0
    quiet_start_minute: int = 21 * 60 + 30
    quiet_end_minute: int = 7 * 60

    def all_events(self) -> tuple[Event, ...]:
        return self.events + (HOLIDAYS if self.holidays else ())


class CountdownController:
    def __init__(self, panel: Any, config: CountdownConfig | None = None, *,
                 clock: Any = time, wall_now: Callable[[], datetime] | None = None,
                 logger: logging.Logger | None = None) -> None:
        self.panel = panel
        self.config = config or CountdownConfig()
        self.clock = clock
        self.wall_now = wall_now or datetime.now
        self.logger = logger or logging.getLogger("awtrix.countdown")
        self.scene = PresenceScene(panel, APP_NAME, self.config.keepalive_seconds, clock, self.logger)
        self.next_check_at = 0.0

    def tick(self) -> Upcoming | None:
        now = self.clock.monotonic()
        if now < self.next_check_at:
            return None
        self.next_check_at = now + self.config.check_seconds
        moment = self.wall_now()
        if is_quiet_time(moment, wall_time(*divmod(self.config.quiet_start_minute, 60)),
                         wall_time(*divmod(self.config.quiet_end_minute, 60))):
            self.scene.hide()
            return None
        upcoming = next_up(self.config.all_events(), moment.date())
        if upcoming is None:
            self.scene.hide()
            return None
        self.scene.show((upcoming.event.name, upcoming.when, upcoming.days),
                        lambda _rev: build_payload(upcoming))
        return upcoming


if __name__ == "__main__":
    run_scene("Countdown: days until the dates you are waiting for",
              lambda p: CountdownController(p), CountdownConfig().check_seconds)
