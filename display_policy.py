"""Shared display etiquette for Utility Hub and the independent PC Stats worker."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import time
from typing import Any, Callable, Mapping

from desk_reminder import atomic_json
from panel_client import ActivationOutcome, MutationPriority, PanelClient
from runtime_paths import current_data_dir
from service_runtime import scope_directory


# Let the foreground cue finish before PC Stats can ask to come forward.
CUE_SECONDS = 10
_CUE_FILE = "foreground.json"
_ATTENTION_FILE = "attention.json"
_ATTENTION_SECONDS = 30
_FOREGROUND = frozenset({"networksentinel", "nextup", "focus", "deskreminder", "onair0", "quake0"})
_OPTIONAL = frozenset({"notify0", "ghsentinel", "iss0"})
_GLANCES = _OPTIONAL | {"planes0", "companion0", "commute0", "miku0", "countdown"}


def _path(panel_url: str | None, filename: str) -> Path | None:
    directory = current_data_dir()
    if directory is None or not panel_url:
        return None
    return scope_directory(panel_url, directory) / filename


def publish_time(panel_url: str | None, filename: str, timestamp: float | None) -> None:
    """Publish just a timestamp. A filesystem problem must never fail a panel write."""
    try:
        path = _path(panel_url, filename)
        if path is not None:
            if timestamp is None:
                path.unlink(missing_ok=True)
            else:
                atomic_json(path, timestamp)
    except (OSError, ValueError):
        pass


def recent(panel_url: str, filename: str, lifetime: float, *, now: float | None = None) -> bool:
    """Treat missing, corrupt, expired and future signals as inactive."""
    try:
        path = _path(panel_url, filename)
        if path is None:
            return False
        with path.open("rb") as handle:
            raw = handle.read(65)
        if len(raw) > 64:
            return False
        timestamp = json.loads(raw)
        moment = time.time() if now is None else now
        return (type(timestamp) in (float, int) and timestamp > 0
                and 0 <= moment - timestamp < lifetime)
    except (OSError, ValueError):
        return False


def protect_cue(panel_url: str) -> None:
    """Reserve reading time only after the panel accepted an activation."""
    publish_time(panel_url, _CUE_FILE, time.time())


def attention_active(panel_url: str) -> bool:
    return recent(panel_url, _ATTENTION_FILE, _ATTENTION_SECONDS)


class AttentionSignal:
    """Share a focus session or live call without recording which or who."""

    def __init__(self, panel_url: str, active: Callable[[], bool]):
        self.panel_url = panel_url
        self.active = active
        self._last: float | None = None
        self._initialized = False

    def tick(self) -> None:
        if self.active():
            now = time.time()
            if self._last is None or not 0 <= now - self._last < 10:
                publish_time(self.panel_url, _ATTENTION_FILE, now)
                self._last = now
        elif self._last is not None or not self._initialized:
            publish_time(self.panel_url, _ATTENTION_FILE, None)
            self._last = None
        self._initialized = True


def yield_to_cue(panel_url: str) -> bool:
    return recent(panel_url, _CUE_FILE, CUE_SECONDS)


def _short_visit(payload: Mapping[str, Any] | None, limit_ms: int):
    # Preserve scrolling copy, artwork, lifetime and the caller's cached payload.
    if payload is None or payload.get("text"):
        return payload
    duration = payload.get("durationMs")
    if type(duration) is int and duration > limit_ms:
        return {**payload, "durationMs": limit_ms}
    return payload


class HubPanelClient(PanelClient):
    """Keep the firmware's Time slots in charge of returning to the clock."""

    busy: Callable[[], bool] = staticmethod(lambda: False)

    def push_app(self, name: str, payload: Mapping[str, Any], *,
                 static_payload: Mapping[str, Any] | None = None) -> Any:
        if name in _GLANCES:
            hour = self.clock.wall_now().hour
            if self.busy():
                limit_ms = 4_000
            elif 7 <= hour < 10 and name != "commute0":
                limit_ms = 4_000
            elif hour >= 17 or hour < 7:
                limit_ms = 5_000
            else:
                limit_ms = 6_000
            payload = _short_visit(payload, limit_ms)
            static_payload = _short_visit(static_payload, limit_ms)
        return super().push_app(name, payload, static_payload=static_payload)

    push = push_app

    def activate_app(self, name: str, *, priority: MutationPriority = MutationPriority.ROUTINE,
                     fast: bool = True, at: datetime | None = None,
                     ignore_quiet_hours: bool = False) -> ActivationOutcome:
        # Optional pages still get their normal turn, without replaying old alerts.
        if name in _OPTIONAL and self.busy():
            return ActivationOutcome(False, "busy", MutationPriority(priority))
        return super().activate_app(name, priority=priority, fast=fast, at=at,
                                    ignore_quiet_hours=ignore_quiet_hours)

    activate = activate_app

    def _activation_sent(self, name: str) -> None:
        if name in _FOREGROUND:
            protect_cue(self.base_url)
