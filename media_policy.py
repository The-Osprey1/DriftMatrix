"""Choose when a new track may take the foreground on an adaptive renderer."""

from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime, time as wall_time
from enum import IntEnum
import time
from typing import Callable, Mapping
from zoneinfo import ZoneInfo

from display_policy import attention_active, yield_to_cue
from gaming_context import is_gaming
from panel_client import is_quiet_time
from runtime_paths import current_data_dir, data_directory


class Presentation(IntEnum):
    PASSIVE = 0   # ordinary rotation, no interruption
    NORMAL = 1    # the renderer can bring a new identity forward once
    GAME = 2      # passive, shorter visit for short titles
    HOLD = 3      # keep the page out of rotation until the cue or skip ends


SETTLE_SECONDS = 1.5


class MediaPolicy:
    """Sample the latest context when the clock reads the state, including idle.

    The first identity after idle can appear immediately. A subsequent change
    must be stable across polls. Never buffer old tracks for later playback.
    The bridge serializes calls and supplies its stale-checked snapshot.
    """

    def __init__(self, panel_url: str, *, timezone_name: str | None = None,
                 quiet_hours: Mapping[str, str] | None = None,
                 monotonic: Callable[[], float] = time.monotonic,
                 wall_now: Callable[[], datetime] | None = None):
        self.panel_url = panel_url
        # HTTP worker threads do not inherit the service's ContextVar.
        self._directory = current_data_dir()
        zone = ZoneInfo(timezone_name) if timezone_name else None
        self._now = wall_now or (lambda: datetime.now(zone))
        self._clock = monotonic
        self._start = wall_time.fromisoformat(quiet_hours["start"]) if quiet_hours else wall_time(21, 30)
        self._end = wall_time.fromisoformat(quiet_hours["end"]) if quiet_hours else wall_time(7)
        self._identity = ""
        self._settled_at = 0.0

    def __call__(self, identity: str) -> Presentation:
        now = self._clock()
        if identity != self._identity:
            self._settled_at = now + SETTLE_SECONDS if identity and self._identity else now
            self._identity = identity
        if identity and now < self._settled_at:
            return Presentation.HOLD

        scope = data_directory(self._directory) if self._directory is not None else nullcontext()
        with scope:
            if yield_to_cue(self.panel_url):
                return Presentation.HOLD
            if is_quiet_time(self._now(), self._start, self._end) or attention_active(self.panel_url):
                return Presentation.PASSIVE
            if is_gaming(self.panel_url):
                return Presentation.GAME
        return Presentation.NORMAL
