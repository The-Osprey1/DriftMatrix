"""Tomorrow's daytime clothing advice; deterministic, no network or panel writes."""
from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from io import BytesIO
import math
from typing import Mapping
from zoneinfo import ZoneInfo

try:
    from .outfit_settings import OutfitSettings
except ImportError:
    from outfit_settings import OutfitSettings

APP_NAME = "tomorrowwear"
HOURS = range(7, 21)
HOURLY_FIELDS = ("apparent_temperature", "precipitation_probability", "precipitation",
                 "weather_code", "wind_speed_10m", "wind_gusts_10m", "uv_index")
WET_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}
SNOW_CODES = {71, 73, 75, 77, 85, 86}
ICE_CODES = {56, 57, 66, 67}


@dataclass(frozen=True)
class OutfitAdvice:
    forecast_date: date
    expires_at: datetime
    low_f: float
    high_f: float
    items: tuple[str, ...]
    reasons: tuple[str, ...]

    @property
    def icon_kind(self) -> str:
        """Show the most weather-specific recommended item, then the warmest layer."""
        items = set(self.items)
        for kind, matches in (
            ("boots", {"GRIP BOOTS"}),
            ("raincoat", {"RAIN SHELL"}),
            ("umbrella", {"UMBRELLA"}),
            ("coat", {"WINTER COAT", "COAT", "WARM COAT FOR COLD HOURS"}),
            ("jacket", {"LIGHT JACKET", "JACKET FOR COOL HOURS", "LIGHT LAYER", "WIND SHELL"}),
        ):
            if items & matches:
                return kind
        return "tee"

    @property
    def text(self) -> str:
        """Lead with the most useful layer or weather protection, then the outfit.

        A 23-pixel lane fits only a few letters. Short, plain phrases reduce the
        time spent watching the ticker without dropping any recommended item.
        """
        labels = {
            "WARM COAT FOR COLD HOURS": "WARM COAT COLD HOURS",
            "JACKET FOR COOL HOURS": "JACKET COOL HOURS",
        }
        priority = {
            "GRIP BOOTS": 0, "RAIN SHELL": 0, "UMBRELLA": 0,
            "WINTER COAT": 1, "COAT": 1, "WARM COAT FOR COLD HOURS": 1,
            "LIGHT JACKET": 1, "JACKET FOR COOL HOURS": 1, "WIND SHELL": 1,
            "LIGHT LAYER": 1,
        }
        ordered = sorted(enumerate(self.items), key=lambda pair: (priority.get(pair[1], 2), pair[0]))
        return "TMRW  " + "  ".join(labels.get(item, item) for _, item in ordered)


def _number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("missing forecast value")
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError("invalid forecast value")
    return float(value)


def parse_outfit(payload: Mapping, now: datetime | None = None, settings: OutfitSettings | None = None) -> OutfitAdvice:
    """Require a complete 07:00-20:00 forecast for tomorrow in the location's zone.

    Unknown/null data is unavailable, never interpreted as dry, calm or warm.
    Only tomorrow's hours are validated: absent unrelated nighttime data is fine.
    Temperature thresholds are practical defaults, not personalized comfort limits.
    """
    settings = settings or OutfitSettings()
    hours = settings.hours
    if not isinstance(payload, Mapping):
        raise ValueError("forecast must be an object")
    zone = ZoneInfo(payload["timezone"])
    local_now = datetime.now(zone) if now is None else now.astimezone(zone) if now.tzinfo else now.replace(tzinfo=zone)
    tomorrow = local_now.date() + timedelta(days=1)
    hourly = payload["hourly"]
    units = payload["hourly_units"]
    if not isinstance(hourly, Mapping) or not isinstance(units, Mapping):
        raise ValueError("hourly forecast and units must be objects")
    expected = {"apparent_temperature": "°F", "wind_speed_10m": "mp/h",
                "wind_gusts_10m": "mp/h", "precipitation": "mm",
                "precipitation_probability": "%"}
    if any(units.get(key) != value for key, value in expected.items()):
        raise ValueError("unexpected forecast units")
    times = hourly["time"]
    if not isinstance(times, list) or any(not isinstance(hourly[k], list) or len(hourly[k]) != len(times) for k in HOURLY_FIELDS):
        raise ValueError("hourly arrays must match")
    rows = {}
    limits = ((-150, 180), (0, 100), (0, 1000), (0, 99), (0, 300), (0, 300), (0, 30))
    for index, stamp in enumerate(times):
        dt = datetime.fromisoformat(stamp)
        dt = dt.replace(tzinfo=zone) if dt.tzinfo is None else dt.astimezone(zone)
        if dt.date() != tomorrow or dt.hour not in hours:
            continue
        if dt.minute or dt.second or dt.microsecond or dt.hour in rows:
            raise ValueError("ambiguous hourly forecast")
        values = tuple(_number(hourly[key][index], *bounds) for key, bounds in zip(HOURLY_FIELDS, limits))
        if not values[3].is_integer():
            raise ValueError("invalid weather code")
        rows[dt.hour] = values
    if set(rows) != set(hours):
        raise ValueError("tomorrow daytime forecast is incomplete")
    values = list(rows.values())
    low, high = min(r[0] for r in values), max(r[0] for r in values)
    actual_low, actual_high = low, high
    low += settings.adjustment_f
    high += settings.adjustment_f
    codes = {int(r[3]) for r in values}
    wet = any(r[1] >= 45 or r[2] >= 0.1 or int(r[3]) in WET_CODES for r in values)
    windy = any(r[4] >= 20 or r[5] >= 30 for r in values)
    snow, ice = bool(codes & SNOW_CODES), bool(codes & ICE_CODES)
    if high < 40:
        items = ["WARM LAYERS", "WINTER COAT", "HAT/GLOVES"]
    elif high < 55:
        items = ["SWEATER", "PANTS", "COAT"]
    elif high < 65:
        items = ["LONG SLEEVES", "PANTS", "LIGHT JACKET"]
    elif high < 75:
        items = ["TEE", "PANTS"]
    else:
        items = ["TEE", "SHORTS" if low >= 65 and not (wet or snow or ice) else "PANTS"]
    reasons = [f"Feels like {actual_low:.0f}-{actual_high:.0f} F ({settings.start_hour:02}:00-{settings.end_hour:02}:00)."]
    if high >= 55 and low < 40:
        items.append("WARM COAT FOR COLD HOURS")
    elif high >= 65 and low < 55:
        items.append("JACKET FOR COOL HOURS")
    elif high >= 65 and low < 65:
        items.append("LIGHT LAYER")
    if high - low >= 15:
        reasons.append("Temperature swings: use removable layers.")
    if snow or ice:
        items.append("GRIP BOOTS")
        reasons.append("Snow or freezing precipitation forecast.")
    elif wet:
        items.append("RAIN SHELL" if windy else "UMBRELLA")
        reasons.append("Rain forecast or at least a 45% chance; take rain protection.")
    elif windy:
        items.append("WIND SHELL")
        reasons.append("Wind reaches 20 mph or gusts reach 30 mph.")
    if max(r[6] for r in values) >= 3 and not (snow or ice):
        items.append("SUN HAT")
        reasons.append("UV reaches 3 or higher during the day.")
    return OutfitAdvice(tomorrow, datetime.combine(tomorrow, time.min, zone), actual_low, actual_high, tuple(items), tuple(reasons))


def optional_outfit(payload, now=None, settings=None):
    """A missing/invalid outlook must not break the existing current-weather page."""
    try:
        return parse_outfit(payload, now, settings)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


# Draw the garment at its actual size, with a clear bottom rail. The four
# fabric tones are shadow, body, lit edge and trim, all visible at brightness 1.
ICON_ART = {
    "tee": (
        ("........", ".hh..hb.", "hhbttbbb", "hbbsbbss", "..hbbs..", "..bbbs..", "..ssss..", "........"),
        ((42, 118, 186), (59, 195, 226), (141, 235, 255), (232, 249, 255))),
    "jacket": (
        ("..h..h..", ".hbtths.", "hbbtsbbs", "h.btsb.s", "b.btsb.s", "s.htsh.s", "..ssss..", "........"),
        ((28, 175, 129), (69, 212, 139), (153, 249, 181), (255, 242, 197))),
    "coat": (
        ("..h..h..", ".hhsshb.", "hbbhhbbs", "hbbtsbbs", "b.bbss.s", "s.btss.s", ".bbssbs.", "........"),
        ((179, 75, 41), (240, 139, 59), (255, 201, 129), (255, 249, 208))),
    "raincoat": (
        ("..hhhh..", "..h..s..", ".hhttbs.", "hhbsbbbs", "b.bshb.s", "t.bshb.t", ".bbssbs.", "........"),
        ((222, 119, 29), (255, 197, 34), (255, 238, 128), (225, 255, 251))),
    "umbrella": (
        ("...t....", "..hhh...", ".hhbbbs.", "hbbhbsss", "b..t...s", ".h.t....", "..tt....", "........"),
        ((80, 84, 196), (62, 170, 245), (159, 223, 255), (255, 231, 175))),
    "boots": (
        ("........", "hh..hh..", "sb..sb..", "st..st..", "sbh.sbh.", "bbb.bbb.", "sss.sss.", "........"),
        ((178, 81, 58), (228, 149, 83), (255, 211, 144), (255, 246, 218))),
}


@lru_cache(maxsize=len(ICON_ART))
def outfit_icon(kind: str) -> str:
    from PIL import Image
    rows, colors = ICON_ART[kind]
    palette = dict(zip(".sbht", ((0, 0, 0), *colors)))
    image = Image.new("RGB", (8, 8))
    image.putdata([palette[p] for row in rows for p in row])
    stream = BytesIO()
    image.save(stream, format="GIF")
    return base64.b64encode(stream.getvalue()).decode("ascii")


def build_payload(advice: OutfitAdvice, now: datetime | None = None) -> dict:
    now = datetime.now(advice.expires_at.tzinfo) if now is None else now
    if now.tzinfo is None:
        now = now.replace(tzinfo=advice.expires_at.tzinfo)
    remaining = int((advice.expires_at.timestamp() - now.timestamp()) * 1000)
    if remaining <= 0 or now.astimezone(advice.expires_at.tzinfo).date() + timedelta(days=1) != advice.forecast_date:
        raise ValueError("outfit forecast is no longer tomorrow")
    return {"text": advice.text, "textCase": "asTyped", "font": "small",
            "textColor": "#EEE3CE", "textCenter": False, "icon": outfit_icon(advice.icon_kind),
            "iconMode": "fixed", "iconOffsetX": 0,
            "scroll": {"mode": "loop", "direction": "left", "entry": "inline",
                       "whenFits": "static", "speed": 100, "gap": 12, "holdMs": 1600},
            "backgroundColor": "#000000", "repeat": 1,
            "lifetimeMs": min(900_000, remaining), "lifetimeExpiry": "remove"}
