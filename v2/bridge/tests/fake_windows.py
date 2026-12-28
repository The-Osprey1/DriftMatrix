"""The few corners of Windows this package touches, as plain objects.

The names and shapes follow the type stubs inside the winrt 3.2.1 packages, so
a misspelt call fails here. How a real Windows behaves is not tested by this.
"""

from __future__ import annotations

import enum
import sys
from datetime import datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace


class Status(enum.IntEnum):
    CLOSED, OPENED, CHANGING, STOPPED, PLAYING, PAUSED = range(6)


class Picture:
    def __init__(self, data: bytes) -> None:
        self.data, self.opened = data, 0

    async def open_read_async(self):
        self.opened += 1

        async def read_async(buffer, count, options):
            buffer[:] = self.data[:count]
            return buffer

        return SimpleNamespace(size=len(self.data), read_async=read_async, close=lambda: None)


class Session:
    def __init__(self, title="", artist="", *, status=Status.PLAYING, position=0.0, end=0.0, ago=0.0, rate=None,
                 picture=None, broken=False, **more) -> None:
        about = dict(title=title, artist=artist, subtitle="", album_artist="", thumbnail=picture) | more
        self.about, self.status, self.position, self.end = SimpleNamespace(**about), status, position, end
        self.ago, self.rate, self.broken = ago, rate, broken

    def get_playback_info(self):
        if self.broken:
            raise OSError(-2147023174, "The RPC server is unavailable")
        return SimpleNamespace(playback_status=self.status, playback_rate=self.rate)

    def get_timeline_properties(self):
        return SimpleNamespace(
            start_time=timedelta(0), end_time=timedelta(seconds=self.end), position=timedelta(seconds=self.position),
            last_updated_time=datetime.now(timezone.utc) - timedelta(seconds=self.ago))

    async def try_get_media_properties_async(self):
        return self.about


class Windows:
    """What is playing and what has arrived, for a test to change."""

    def __init__(self) -> None:
        self.current: Session | None = None
        self.sessions: list[Session] = []
        self.toasts: list = []
        self.allowed = True
        self.managers = 0
        self.unavailable = False

    async def request_async(self):
        self.managers += 1
        if self.unavailable:
            raise OSError("not now")
        return SimpleNamespace(get_current_session=lambda: self.current, get_sessions=lambda: self.sessions)

    async def get_notifications_async(self, kinds):
        assert kinds == 1
        return self.toasts

    def install(self, monkeypatch) -> None:
        modules = {
            "winrt": {}, "winrt.windows": {}, "winrt.windows.media": {}, "winrt.windows.storage": {}, "winrt.windows.ui": {},
            "winrt.windows.media.control": {
                "GlobalSystemMediaTransportControlsSessionManager": SimpleNamespace(request_async=self.request_async),
                "GlobalSystemMediaTransportControlsSessionPlaybackStatus": Status},
            "winrt.windows.storage.streams": {
                "Buffer": bytearray, "InputStreamOptions": SimpleNamespace(READ_AHEAD=2)},
            "winrt.windows.ui.notifications": {"NotificationKinds": SimpleNamespace(TOAST=1)},
            "winrt.windows.ui.notifications.management": {
                "UserNotificationListenerAccessStatus": SimpleNamespace(ALLOWED=1),
                "UserNotificationListener": SimpleNamespace(current=SimpleNamespace(
                    get_access_status=lambda: 1 if self.allowed else 2,
                    get_notifications_async=self.get_notifications_async))},
        }
        for name, holds in modules.items():
            module = ModuleType(name)
            vars(module).update(holds)
            monkeypatch.setitem(sys.modules, name, module)
            parent, _, child = name.rpartition(".")
            if parent:
                setattr(sys.modules[parent], child, module)


def toast(number: int, app: str, created: datetime, *lines: str, secret: bool = False):
    """A notification. With `secret`, looking at its words fails the test."""

    class Notification:
        @property
        def visual(self):
            assert not secret, "the words of an app that was not named were read"
            words = [SimpleNamespace(text=line) for line in lines]
            return SimpleNamespace(bindings=[SimpleNamespace(get_text_elements=lambda: words)])

    return SimpleNamespace(id=number, creation_time=created, notification=Notification(),
                           app_info=SimpleNamespace(display_info=SimpleNamespace(display_name=app)))
