"""Small, time-limited local cache for replaying the last published outfit."""
from __future__ import annotations
from datetime import date, datetime, timezone, timedelta
import json
import math
from pathlib import Path
try:
    from .outfit_advice import OutfitAdvice
except ImportError:
    from outfit_advice import OutfitAdvice

FILENAME = "outfit_replay.json"
MAX_AGE_SECONDS = 900

def save(path: Path, advice: OutfitAdvice, now: datetime | None = None):
    from desk_reminder import atomic_json
    now = now or datetime.now(timezone.utc)
    atomic_json(path, {"version":1, "saved_at":now.isoformat(),
        "forecast_date":advice.forecast_date.isoformat(), "expires_at":advice.expires_at.isoformat(),
        "low_f":advice.low_f, "high_f":advice.high_f, "items":list(advice.items), "reasons":list(advice.reasons)})

def load(path: Path, now: datetime | None = None) -> OutfitAdvice:
    now=now or datetime.now(timezone.utc)
    try:
        with path.open("rb") as stream: data=stream.read(8193)
        if len(data)>8192: raise ValueError("oversized")
        body=json.loads(data)
        if not isinstance(body,dict) or body.get("version") != 1: raise ValueError("invalid")
        saved=datetime.fromisoformat(body["saved_at"]); expires=datetime.fromisoformat(body["expires_at"])
        day=date.fromisoformat(body["forecast_date"])
        if saved.tzinfo is None or expires.tzinfo is None or now.tzinfo is None: raise ValueError("timezone")
        age=(now-saved).total_seconds()
        if not 0 <= age <= MAX_AGE_SECONDS or now >= expires: raise ValueError("stale")
        if now.astimezone(expires.tzinfo).date()+timedelta(days=1) != day: raise ValueError("wrong date")
        items=body["items"]; reasons=body["reasons"]
        if not isinstance(items,list) or not items or len(items)>12 or not all(isinstance(x,str) and 0<len(x)<=60 for x in items): raise ValueError("items")
        if not isinstance(reasons,list) or not all(isinstance(x,str) and len(x)<=200 for x in reasons): raise ValueError("reasons")
        low,high=float(body["low_f"]),float(body["high_f"])
        if not math.isfinite(low) or not math.isfinite(high) or low>high: raise ValueError("temperature")
        return OutfitAdvice(day,expires,low,high,tuple(items),tuple(reasons))
    except (OSError, KeyError, TypeError, ValueError, OverflowError, UnicodeError):
        raise ValueError("Tomorrow's full outfit is unavailable. Wait for the next weather update.") from None
