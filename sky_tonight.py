"""Sky Tonight for AWTRIX -- what is worth looking up at this evening.

A pushed page that exists only after dark and before the blackout.  It names
one thing at a time and where to find it:

    icon   the object itself, shaded and moving: Jupiter's turning bands,
           Saturn's ring glint, Mars's drifting markings, Venus's breathing
           glow, Mercury low in the twilight, or meteors streaking
    text   "JUPITER EAST", "GEMINIDS PEAK" -- firmware text, scrolling only
           when it does not fit
    rail   how high it stands, 0..90 degrees (for a shower, how strong it is)

Everything is computed on the PC with no network: the planets come from
low-precision orbital elements (Paul Schlyter, "How to compute planetary
positions"), good to well under a degree, and the showers from a fixed table
of their usual peak nights.  The Moon has its own resident scene, and the
space station has ISS Watch, so neither is repeated here.

When several things are up, the page steps to the next one every few minutes,
brightest first, so it re-pushes only when the reading changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time as wall_time, timedelta, timezone
import logging
import math
import time
from typing import Any, Callable, Sequence

from meridian_preview import solar_altitude
from panel_client import is_quiet_time
from panel_scene import PresenceScene, encode_icon_gif, rail_row, run_scene, ticker_payload
from visual_system import (
    BLACK, PEARL, RGB, Frame, LANE_WIDTH, TRACK_TINT, draw_comet, new_frame, put_pixel, scale_color,
)

APP_NAME = "skytonight"
HOME_LAT = 33.87529
HOME_LON = -117.56644

# Sun at least 6 degrees down (end of civil twilight): the bright planets are
# easy to pick out, and Mercury has not yet set.
DARK_SUN_ALTITUDE = -6.0
# Below 10 degrees a planet is in haze and behind rooftops.
MIN_ALTITUDE_DEG = 10.0
# Fainter than this is not "look up and see it" from a suburb.
MAX_MAGNITUDE = 1.5
# One subject holds the page this long before the next takes over.
ROTATE_SECONDS = 300


# ---------------------------------------------------------------- Planets

@dataclass(frozen=True)
class Elements:
    """Orbital elements at d = 0 and their rate per day (degrees, AU)."""
    N: tuple[float, float]
    i: tuple[float, float]
    w: tuple[float, float]
    a: float
    e: tuple[float, float]
    M: tuple[float, float]
    mag0: float
    phase_k: float


# Schlyter's elements, mean equinox of date.  Perturbations of Jupiter and
# Saturn (a few tenths of a degree) are left out: "east, about a third of the
# way up" does not need them.
SUN = Elements(N=(0.0, 0.0), i=(0.0, 0.0), w=(282.9404, 4.70935e-5), a=1.0,
               e=(0.016709, -1.151e-9), M=(356.0470, 0.9856002585), mag0=0.0, phase_k=0.0)
PLANETS: dict[str, Elements] = {
    "MERCURY": Elements(N=(48.3313, 3.24587e-5), i=(7.0047, 5.00e-8), w=(29.1241, 1.01444e-5),
                        a=0.387098, e=(0.205635, 5.59e-10), M=(168.6562, 4.0923344368),
                        mag0=-0.36, phase_k=0.027),
    "VENUS": Elements(N=(76.6799, 2.46590e-5), i=(3.3946, 2.75e-8), w=(54.8910, 1.38374e-5),
                      a=0.723330, e=(0.006773, -1.302e-9), M=(48.0052, 1.6021302244),
                      mag0=-4.34, phase_k=0.013),
    "MARS": Elements(N=(49.5574, 2.11081e-5), i=(1.8497, -1.78e-8), w=(286.5016, 2.92961e-5),
                     a=1.523688, e=(0.093405, 2.516e-9), M=(18.6021, 0.5240207766),
                     mag0=-1.51, phase_k=0.016),
    "JUPITER": Elements(N=(100.4542, 2.76854e-5), i=(1.3030, -1.557e-7), w=(273.8777, 1.64505e-5),
                        a=5.20256, e=(0.048498, 4.469e-9), M=(19.8950, 0.0830853001),
                        mag0=-9.25, phase_k=0.014),
    "SATURN": Elements(N=(113.6634, 2.38980e-5), i=(2.4886, -1.081e-7), w=(339.3939, 2.97661e-5),
                       a=9.55475, e=(0.055546, -9.499e-9), M=(316.9670, 0.0334442282),
                       mag0=-9.0, phase_k=0.044),
}


@dataclass(frozen=True)
class SkyPosition:
    name: str
    azimuth_deg: float
    altitude_deg: float
    magnitude: float


def _day_number(moment_utc: datetime) -> float:
    """Days since 2000 Jan 0.0 UT, Schlyter's time scale."""
    epoch = datetime(1999, 12, 31, tzinfo=timezone.utc)
    return (moment_utc - epoch).total_seconds() / 86400.0


def _at(pair: tuple[float, float], d: float) -> float:
    return pair[0] + pair[1] * d


def _heliocentric(el: Elements, d: float) -> tuple[float, float, float, float, float]:
    """Ecliptic x, y, z (AU), distance r and true longitude (deg) about the Sun."""
    N, i, w = (math.radians(_at(el.N, d)), math.radians(_at(el.i, d)), _at(el.w, d))
    e = _at(el.e, d)
    M = math.radians(_at(el.M, d) % 360.0)
    E = M + e * math.sin(M) * (1.0 + e * math.cos(M))
    for _ in range(8):
        E -= (E - e * math.sin(E) - M) / (1.0 - e * math.cos(E))
    xv = el.a * (math.cos(E) - e)
    yv = el.a * math.sqrt(1.0 - e * e) * math.sin(E)
    v = math.degrees(math.atan2(yv, xv))
    r = math.hypot(xv, yv)
    lon = math.radians(v + w)
    x = r * (math.cos(N) * math.cos(lon) - math.sin(N) * math.sin(lon) * math.cos(i))
    y = r * (math.sin(N) * math.cos(lon) + math.cos(N) * math.sin(lon) * math.cos(i))
    z = r * math.sin(lon) * math.sin(i)
    return x, y, z, r, (v + w) % 360.0


def _horizontal(ra: float, dec: float, d: float, lat: float, lon: float) -> tuple[float, float]:
    """Azimuth (0 = north, clockwise) and altitude in degrees."""
    gmst = (280.46061837 + 360.98564736629 * (d - 1.5)) % 360.0  # d - 1.5 = days from J2000.0
    ha = math.radians(gmst + lon - ra)
    dec_r, lat_r = math.radians(dec), math.radians(lat)
    x = math.cos(ha) * math.cos(dec_r)
    y = math.sin(ha) * math.cos(dec_r)
    z = math.sin(dec_r)
    xh = x * math.sin(lat_r) - z * math.cos(lat_r)
    zh = x * math.cos(lat_r) + z * math.sin(lat_r)
    azimuth = (math.degrees(math.atan2(y, xh)) + 180.0) % 360.0
    altitude = math.degrees(math.asin(max(-1.0, min(1.0, zh))))
    return azimuth, altitude


def planet_positions(moment: datetime, lat: float = HOME_LAT, lon: float = HOME_LON) -> list[SkyPosition]:
    """Where each naked-eye planet stands at ``moment`` (timezone-aware)."""
    if moment.tzinfo is None:
        raise ValueError("moment must be timezone-aware")
    d = _day_number(moment.astimezone(timezone.utc))
    ecl = math.radians(23.4393 - 3.563e-7 * d)
    _, _, _, rs, sun_lon = _heliocentric(SUN, d)
    xs, ys = rs * math.cos(math.radians(sun_lon)), rs * math.sin(math.radians(sun_lon))
    out = []
    for name, el in PLANETS.items():
        xh, yh, zh, r, _ = _heliocentric(el, d)
        xg, yg, zg = xh + xs, yh + ys, zh
        geo = math.sqrt(xg * xg + yg * yg + zg * zg)
        xe, ye, ze = xg, yg * math.cos(ecl) - zg * math.sin(ecl), yg * math.sin(ecl) + zg * math.cos(ecl)
        ra = math.degrees(math.atan2(ye, xe)) % 360.0
        dec = math.degrees(math.atan2(ze, math.hypot(xe, ye)))
        cos_phase = (r * r + geo * geo - rs * rs) / (2.0 * r * geo)
        phase = math.degrees(math.acos(max(-1.0, min(1.0, cos_phase))))
        magnitude = el.mag0 + 5.0 * math.log10(r * geo) + el.phase_k * phase
        if name == "MERCURY":
            magnitude += 2.2e-13 * phase ** 6
        elif name == "VENUS":
            magnitude += 4.2e-7 * phase ** 3
        azimuth, altitude = _horizontal(ra, dec, d, lat, lon)
        out.append(SkyPosition(name, azimuth, altitude, magnitude))
    return out


# ---------------------------------------------------------------- Showers

@dataclass(frozen=True)
class Shower:
    name: str
    month: int
    day: int
    rate_per_hour: int


# Usual peak nights (they drift by a day from year to year) and typical
# hourly rates under a dark sky.  Only showers worth going outside for.
SHOWERS = (
    Shower("QUADRANTIDS", 1, 3, 110),
    Shower("LYRIDS", 4, 22, 18),
    Shower("ETA AQUARIIDS", 5, 6, 50),
    Shower("PERSEIDS", 8, 12, 100),
    Shower("ORIONIDS", 10, 21, 20),
    Shower("LEONIDS", 11, 17, 15),
    Shower("GEMINIDS", 12, 14, 150),
)
SHOWER_WINDOW_DAYS = 1
STRONGEST_RATE = 150


def active_shower(day: date) -> tuple[Shower, int] | None:
    """The shower near its peak on the evening of ``day``, and days from peak."""
    for shower in SHOWERS:
        for year in (day.year - 1, day.year, day.year + 1):
            offset = (day - date(year, shower.month, shower.day)).days
            if abs(offset) <= SHOWER_WINDOW_DAYS:
                return shower, offset
    return None


# ---------------------------------------------------------------- Subjects

COMPASS_WORDS = ("NORTH", "NORTHEAST", "EAST", "SOUTHEAST", "SOUTH", "SOUTHWEST", "WEST", "NORTHWEST")


def compass_word(azimuth_deg: float) -> str:
    return COMPASS_WORDS[int(((azimuth_deg % 360.0) + 22.5) // 45) % 8]


@dataclass(frozen=True)
class Subject:
    kind: str          # a planet's name, or "SHOWER"
    text: str          # what the page says
    fraction: float    # rail, 0..1


def subjects_tonight(moment: datetime, lat: float = HOME_LAT, lon: float = HOME_LON) -> list[Subject]:
    """Everything worth showing right now, most worth it first."""
    out = []
    found = active_shower(moment.date())
    if found is not None:
        shower, offset = found
        when = "PEAK" if offset == 0 else ("TOMORROW" if offset < 0 else "FADING")
        out.append(Subject("SHOWER", f"{shower.name} {when}", min(1.0, shower.rate_per_hour / STRONGEST_RATE)))
    # Saturn's rings add up to ~0.7 magnitude that the formula leaves out,
    # and even edge-on it is never fainter than about +1.5: always bright enough.
    planets = [p for p in planet_positions(moment, lat, lon)
               if p.altitude_deg >= MIN_ALTITUDE_DEG and (p.magnitude <= MAX_MAGNITUDE or p.name == "SATURN")]
    for p in sorted(planets, key=lambda p: p.magnitude):
        out.append(Subject(p.name, f"{p.name} {compass_word(p.azimuth_deg)}", min(1.0, p.altitude_deg / 90.0)))
    return out


# ---------------------------------------------------------------- Icons
#
# The Now Playing standard: a lit edge, a body and a shadow on every object,
# one palette carried into the rail, and motion that means something -- a
# planet turning, light running along a ring, meteors falling.

DISC = (
    "..XXXX..",
    ".XXXXXX.",
    ".XXXXXX.",
    ".XXXXXX.",
    ".XXXXXX.",
    "..XXXX..",
)
DISC_TOP = 1


def _disc_cells() -> list[tuple[int, int]]:
    return [(x, y + DISC_TOP) for y, row in enumerate(DISC) for x, ch in enumerate(row) if ch == "X"]


def _shade(x: int, y: int, body: RGB, lit: RGB, shadow: RGB) -> RGB:
    """Sunlight from the upper left: a lit rim, a body, a shadowed limb."""
    row = DISC[y - DISC_TOP]
    left, right = row.index("X"), row.rindex("X")
    if x == right or y == DISC_TOP + len(DISC) - 1:
        return shadow
    if x == left or y == DISC_TOP:
        return lit
    return body


JUPITER_CREAM: RGB = (255, 226, 178)
JUPITER_BAND: RGB = (196, 120, 62)
JUPITER_SPOT: RGB = (255, 84, 52)
MOON_WHITE: RGB = (220, 228, 255)


def jupiter_frames() -> list[Frame]:
    """Banded disc turning: the Great Red Spot crosses, slips behind the
    limb, and comes round again; two moons hold station beside it."""
    frames = []
    for t in range(7):
        frame = new_frame()
        for x, y in _disc_cells():
            band = y in (3, 5)
            body = JUPITER_BAND if band else JUPITER_CREAM
            put_pixel(frame, x, y, _shade(x, y, body, PEARL if not band else (232, 160, 96),
                                          scale_color(body, 0.55)))
        spot_x = 1 + t
        if spot_x <= 6:
            put_pixel(frame, spot_x, 5, JUPITER_SPOT if spot_x < 6 else scale_color(JUPITER_SPOT, 0.6))
        put_pixel(frame, 0, 3, MOON_WHITE)
        put_pixel(frame, 7, 5, scale_color(MOON_WHITE, 0.8))
        frames.append(frame)
    return frames


SATURN_BODY: RGB = (240, 200, 120)
SATURN_RING: RGB = (214, 186, 140)


def saturn_frames() -> list[Frame]:
    """A smaller globe crossed by its ring; a glint runs along the ring."""
    globe = ("..SSSS..", ".SSSSSS.", "........", ".SSSSSS.", "..SSSS..")
    ring_path = [(x, 4) for x in range(8)]
    frames = []
    for t in range(11):  # the glint's run plus one bare beat
        frame = new_frame()
        for y, row in enumerate(globe):
            for x, ch in enumerate(row):
                if ch == "S":
                    yy = y + 2
                    if yy == 5:
                        color = scale_color(SATURN_BODY, 0.5)   # the ring's shadow on the globe
                    elif x in (1, 2) and yy <= 3:
                        color = PEARL
                    elif x == 6:
                        color = scale_color(SATURN_BODY, 0.6)
                    else:
                        color = SATURN_BODY
                    put_pixel(frame, x, yy, color)
        base = [SATURN_RING] * len(ring_path)
        for i, (x, y) in enumerate(ring_path):
            put_pixel(frame, x, y, base[i] if 1 <= x <= 6 else scale_color(SATURN_RING, 0.75))
        draw_comet(frame, ring_path, t, base)
        frames.append(frame)
    return frames


MARS_BODY: RGB = (240, 98, 48)
MARS_DARK: RGB = (110, 30, 18)


def mars_frames() -> list[Frame]:
    """A rust disc with a white polar cap; dark markings drift across as it turns."""
    marks = ((0, 3), (1, 3), (1, 4), (3, 4), (4, 4), (4, 5))
    frames = []
    for t in range(6):
        frame = new_frame()
        for x, y in _disc_cells():
            put_pixel(frame, x, y, _shade(x, y, MARS_BODY, (255, 150, 96), scale_color(MARS_BODY, 0.75)))
        for x in (3, 4):
            put_pixel(frame, x, 1, PEARL)
        for mx, my in marks:
            x = 1 + (mx + t) % 6
            if frame[my][x] != BLACK:
                put_pixel(frame, x, my, MARS_DARK)
        frames.append(frame)
    return frames


VENUS_GOLD: RGB = (255, 230, 150)
VENUS_HALO: RGB = (255, 196, 92)


def venus_frames() -> list[Frame]:
    """The brightest point in the sky: a pearl core whose golden glow breathes."""
    core = ((3, 3), (4, 3), (3, 4), (4, 4))
    inner = ((3, 2), (4, 2), (2, 3), (5, 3), (2, 4), (5, 4), (3, 5), (4, 5))
    rays = ((3, 0), (4, 0), (0, 3), (0, 4), (7, 3), (7, 4), (3, 7), (4, 7))
    breath = (0.45, 0.6, 0.8, 1.0, 0.8, 0.6)
    frames = []
    for t, k in enumerate(breath):
        frame = new_frame()
        for x, y in core:
            put_pixel(frame, x, y, PEARL)
        for x, y in inner:
            put_pixel(frame, x, y, VENUS_GOLD)
        for x, y in ((2, 2), (5, 2), (2, 5), (5, 5)):
            put_pixel(frame, x, y, scale_color(VENUS_HALO, 0.35 + 0.4 * k))
        for x, y in rays:
            put_pixel(frame, x, y, scale_color(VENUS_HALO, k))
        frames.append(frame)
    return frames


MERCURY_GREY: RGB = (205, 200, 196)
TWILIGHT: tuple[RGB, ...] = ((255, 120, 40), (214, 84, 52), (120, 50, 70))


def mercury_frames() -> list[Frame]:
    """A small half-lit world hanging over the last of the sunset glow."""
    frames = []
    for t in range(4):
        frame = new_frame()
        for x, y in ((3, 2), (4, 2), (2, 3), (3, 3), (4, 3), (5, 3), (2, 4), (3, 4), (4, 4), (5, 4), (3, 5), (4, 5)):
            lit = x <= 3
            put_pixel(frame, x, y, (PEARL if (x, y) in ((3, 2), (2, 3)) else MERCURY_GREY) if lit
                      else scale_color(MERCURY_GREY, 0.4))
        glow = (0.7, 0.85, 1.0, 0.85)[t]
        for x in range(8):
            put_pixel(frame, x, 7, scale_color(TWILIGHT[min(2, abs(x - 3) // 2)], glow))
        frames.append(frame)
    return frames


STAR: RGB = (190, 205, 255)
METEOR_BASE: RGB = (120, 170, 255)


def meteor_frames() -> list[Frame]:
    """Two meteors fall on staggered paths across a still starfield."""
    stars = ((1, 1), (6, 0), (7, 5), (2, 6))
    paths = ([(7 - i, i) for i in range(8)], [(5 - i, 2 + i) for i in range(6)])
    starts = (0, 5)
    frames = []
    for t in range(12):
        frame = new_frame()
        for x, y in stars:
            put_pixel(frame, x, y, scale_color(STAR, 0.7))
        for path, start in zip(paths, starts):
            head = (t - start) % 12
            draw_comet(frame, path, head, [METEOR_BASE] * len(path), trail=(1.0, 0.65, 0.35, 0.15))
        frames.append(frame)
    return frames


ICONS: dict[str, Callable[[], list[Frame]]] = {
    "JUPITER": jupiter_frames,
    "SATURN": saturn_frames,
    "MARS": mars_frames,
    "VENUS": venus_frames,
    "MERCURY": mercury_frames,
    "SHOWER": meteor_frames,
}
COLORS: dict[str, RGB] = {
    "JUPITER": JUPITER_CREAM,
    "SATURN": SATURN_BODY,
    "MARS": MARS_BODY,
    "VENUS": VENUS_GOLD,
    "MERCURY": MERCURY_GREY,
    "SHOWER": METEOR_BASE,
}


def build_payload(subject: Subject, revision: int = 0) -> dict[str, Any]:
    color = COLORS[subject.kind]
    fill = max(1, round(subject.fraction * LANE_WIDTH))
    rail = rail_row(fill - 1, color, scale_color(color, TRACK_TINT))
    rail[fill - 1] = PEARL
    return ticker_payload(subject.text, PEARL, encode_icon_gif(ICONS[subject.kind]()),
                          rail=rail, duration_ms=10_000, lifetime_ms=15 * 60_000, revision=revision)


# ---------------------------------------------------------------- Controller

@dataclass(frozen=True)
class SkyTonightConfig:
    check_seconds: float = 60.0
    rotate_seconds: float = ROTATE_SECONDS
    # Keep-alive well inside the page lifetime, as the companion does.
    keepalive_seconds: float = 240.0
    quiet_start_minute: int = 21 * 60 + 30
    quiet_end_minute: int = 7 * 60
    lat: float = HOME_LAT
    lon: float = HOME_LON


def sky_is_dark(moment: datetime, lat: float = HOME_LAT, lon: float = HOME_LON) -> bool:
    minute = moment.hour * 60 + moment.minute + moment.second / 60
    return solar_altitude(moment.date(), minute, lat, lon) <= DARK_SUN_ALTITUDE


def choose(subjects: Sequence[Subject], moment: datetime, rotate_seconds: float) -> Subject | None:
    if not subjects:
        return None
    slot = int(moment.timestamp() // max(1.0, rotate_seconds))
    return subjects[slot % len(subjects)]


class SkyTonightController:
    def __init__(self, panel: Any, config: SkyTonightConfig | None = None, *,
                 clock: Any = time, wall_now: Callable[[], datetime] | None = None,
                 logger: logging.Logger | None = None) -> None:
        self.panel = panel
        self.config = config or SkyTonightConfig()
        self.clock = clock
        self.wall_now = wall_now or (lambda: datetime.now().astimezone())
        self.logger = logger or logging.getLogger("awtrix.sky_tonight")
        self.scene = PresenceScene(panel, APP_NAME, self.config.keepalive_seconds, clock, self.logger)
        self.next_check_at = 0.0

    def tick(self) -> Subject | None:
        now = self.clock.monotonic()
        if now < self.next_check_at:
            return None
        self.next_check_at = now + self.config.check_seconds
        moment = self.wall_now()
        if moment.tzinfo is None:
            moment = moment.astimezone()
        quiet = is_quiet_time(moment, wall_time(*divmod(self.config.quiet_start_minute, 60)),
                              wall_time(*divmod(self.config.quiet_end_minute, 60)))
        if quiet or not sky_is_dark(moment, self.config.lat, self.config.lon):
            self.scene.hide()
            return None
        subject = choose(subjects_tonight(moment, self.config.lat, self.config.lon),
                         moment, self.config.rotate_seconds)
        if subject is None:
            self.scene.hide()
            return None
        # The key is what the page shows: a planet crossing from SOUTHEAST to
        # SOUTH, or a rail step, re-pushes; nothing else does.
        fill = round(subject.fraction * LANE_WIDTH)
        self.scene.show((subject.text, fill), lambda rev: build_payload(subject, rev))
        return subject


if __name__ == "__main__":
    run_scene("Sky Tonight: planets and meteor showers after dark",
              lambda p: SkyTonightController(p), SkyTonightConfig().check_seconds)
