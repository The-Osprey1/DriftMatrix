"""One short-lived, panel-local signal from the hub to the PC Stats worker."""
from __future__ import annotations

from display_policy import publish_time, recent


# A normal refresh arrives by 15s. Let PC Stats resume before game0's 30s
# hardware lifetime runs out, even if the hub dies without clearing its signal.
FRESH_SECONDS = 25
_FILE = "gaming.json"


def publish(panel_url: str | None, *, pushed_at: float | None) -> None:
    """Store only the last successful push time. None means the game ended."""
    publish_time(panel_url, _FILE, pushed_at)


def is_gaming(panel_url: str, *, now: float | None = None) -> bool:
    return recent(panel_url, _FILE, FRESH_SECONDS, now=now)
