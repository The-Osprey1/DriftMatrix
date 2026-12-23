"""Validated local preferences for tomorrow's outfit page."""
from __future__ import annotations
from dataclasses import asdict, dataclass
import json
from pathlib import Path

FILENAME = "outfit_settings.json"

@dataclass(frozen=True)
class OutfitSettings:
    start_hour: int = 7
    end_hour: int = 20
    comfort: str = "normal"
    pace: str = "normal"

    def __post_init__(self):
        if type(self.start_hour) is not int or type(self.end_hour) is not int or not 0 <= self.start_hour <= self.end_hour <= 23:
            raise ValueError("Choose outdoor hours between 0 and 23, with start no later than end.")
        if self.comfort not in ("cool", "normal", "warm"):
            raise ValueError("Choose a valid temperature comfort setting.")
        if self.pace not in ("relaxed", "normal", "quick"):
            raise ValueError("Choose a valid reading pace.")

    @property
    def hours(self):
        return range(self.start_hour, self.end_hour + 1)

    @property
    def adjustment_f(self):
        # A person who tends to feel cold gets clothing for cooler conditions.
        return {"cool": -5, "normal": 0, "warm": 5}[self.comfort]

    @property
    def card_ms(self):
        return {"relaxed": 4000, "normal": 3000, "quick": 2000}[self.pace]


def load(path: Path) -> OutfitSettings:
    try:
        with path.open("rb") as f:
            raw = f.read(4097)
        if len(raw) > 4096:
            raise ValueError("Settings are too large")
        value = json.loads(raw)
        if not isinstance(value, dict) or type(value.get("schema_version")) is not int or value.get("schema_version") != 1:
            raise ValueError("Unsupported settings")
        keys = {"schema_version", "start_hour", "end_hour", "comfort", "pace"}
        if set(value) != keys:
            raise ValueError("Invalid settings")
        return OutfitSettings(**{k:v for k,v in value.items() if k != "schema_version"})
    except (OSError, ValueError, TypeError, UnicodeError):
        return OutfitSettings()


def save(path: Path, settings: OutfitSettings):
    from desk_reminder import atomic_json
    if not isinstance(settings, OutfitSettings):
        raise ValueError("Invalid settings")
    atomic_json(path, {"schema_version": 1, **asdict(settings)})
