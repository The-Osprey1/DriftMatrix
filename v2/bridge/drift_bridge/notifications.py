"""New notifications, only from the apps the person named.

An app's name is looked at first. The words of a notification are not even
read unless that name is on the list.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from typing import Callable, Iterable

from drift_bridge import Missing, Trouble, signals

FRESH = 120  # seconds; after sleep or a restart, old ones are not news


@dataclass(frozen=True)
class Toast:
    id: int
    app: str
    created: float
    words: Callable[[], list[str]]


def is_named(app: str, names: Iterable[str]) -> bool:
    """Whole words only: "Teams" is Microsoft Teams, but "Mail" is not Hotmail."""
    return any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", app, re.IGNORECASE) for name in names)


def as_message(app: str, words: list[str]) -> dict | None:
    """Apps put the sender or the subject on the first line."""
    lines = [line for line in (" ".join(w.split()) for w in words) if line]
    if not lines:
        return None
    sender, text = (lines[0], " ".join(lines[1:])) if len(lines) > 1 else (app, lines[0])
    message = signals.message(text, sender)
    return message if message["text"] else None


class Inbox:
    """Tells each notification once."""

    def __init__(self, names: Iterable[str]) -> None:
        self._names = tuple(names)
        self._seen: dict[int, float] | None = None

    def look(self, toasts: Iterable[Toast], now: float) -> dict[str, dict | None]:
        toasts = [t for t in toasts if is_named(t.app, self._names) and now - t.created < FRESH]
        first, seen = self._seen is None, self._seen or {}
        fresh = [t for t in toasts if t.id not in seen]
        self._seen = {i: at for i, at in (seen | {t.id: t.created for t in toasts}).items() if now - at < FRESH}
        if first or not fresh:  # what was already waiting at the start is not news
            return {}
        newest = max(fresh, key=lambda t: t.created)
        return {"message": as_message(newest.app, newest.words())}


class Notifications:
    every = 5.0
    tells = ()

    def __init__(self, names: Iterable[str]) -> None:
        try:
            from winrt.windows.ui import notifications
            from winrt.windows.ui.notifications import management
        except ImportError:
            raise Missing("Notifications need Windows and one package: "
                          'pip install "winrt-Windows.UI.Notifications.Management[all]"') from None
        self._notifications, self._management = notifications, management
        self._loop = asyncio.new_event_loop()
        self._inbox = Inbox(names)

    def read(self) -> dict[str, dict | None]:
        return self._inbox.look(self._loop.run_until_complete(self._toasts()), time.time())

    async def _toasts(self) -> list[Toast]:
        listener = self._management.UserNotificationListener.current
        if listener.get_access_status() != self._management.UserNotificationListenerAccessStatus.ALLOWED:
            raise Trouble("Windows does not let apps read notifications. Turn it on in Settings, "
                          "Privacy & security, Notifications.")
        async with asyncio.timeout(5):
            found = await listener.get_notifications_async(self._notifications.NotificationKinds.TOAST)
        return [Toast(n.id, _app(n), n.creation_time.timestamp(), lambda n=n: _words(n)) for n in found]


def _app(notification: object) -> str:
    try:
        return notification.app_info.display_info.display_name
    except (AttributeError, OSError):  # an app that was removed has no name any more
        return ""


def _words(notification: object) -> list[str]:
    for binding in notification.notification.visual.bindings:
        if words := [t.text for t in binding.get_text_elements()]:
            return words
    return []
