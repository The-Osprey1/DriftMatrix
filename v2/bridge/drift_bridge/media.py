"""The song that is playing, from whichever player Windows says is in front.

Works with anything that shows up in Windows' own media controls: Spotify,
browsers, the Windows players. Only in the session of the person signed in.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from drift_bridge import Missing, colours, signals

PAUSE_GRACE = 2.5    # players say "stopped" for a moment between two songs
SKIP_GRACE = 1.5     # someone skipping through a list wants the song they stop at
COVER_SETTLES = 6    # the picture can arrive after the title, or be the last song's at first
WINDOWS_TIMEOUT = 4  # a player that has crashed can leave Windows waiting for ever


@dataclass(frozen=True)
class Song:
    title: str
    artist: str = ""
    position: float | None = None
    length: float = 0
    colours: tuple[str, str] | None = None


def tidy(title: str, artist: str) -> tuple[str, str]:
    """Drops what video sites add around the names: "Band - Topic" as the
    artist, and the artist once more in front of the title."""
    title, artist = title.strip(), re.sub(r"\s+- Topic$", "", artist.strip())
    if artist:
        title = re.sub(rf"^{re.escape(artist)}\s+[-\u2013\u2014]\s+(?=\S)", "", title, flags=re.IGNORECASE)
    return title, artist


def place(timeline: object, rate: float | None, now: datetime) -> tuple[float | None, float]:
    """Position and length in seconds. Players report the position only now
    and then, so it is carried forward from when it was true."""
    start = timeline.start_time.total_seconds()
    length = timeline.end_time.total_seconds() - start
    if length <= 0:
        return None, 0
    position = timeline.position.total_seconds() - start
    updated = timeline.last_updated_time
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    position += max(0.0, (now - updated).total_seconds()) * max(0.0, 1.0 if rate is None else rate)
    return min(max(position, 0.0), length), length


class Steady:
    """Turns a look a second at the player into a fact that does not flicker."""

    def __init__(self) -> None:
        self._shown: tuple[str, str] | None = None
        self._waiting: tuple[str, str] | None = None
        self._since: float | None = None

    def see(self, song: Song | None, now: float) -> dict[str, dict | None]:
        name = (song.title, song.artist) if song else None
        if self._shown and name != self._shown:
            if self._since is None or name != self._waiting:
                self._waiting, self._since = name, now
            if now - self._since < (SKIP_GRACE if name else PAUSE_GRACE):
                return {}  # nothing new to say yet
        self._shown, self._since = name, None
        if song is None:
            return {"media": None}
        return {"media": signals.media(song.title, song.artist, song.position, song.length, song.colours)}


class Media:
    every = 1.0
    tells = ("media",)

    def __init__(self) -> None:
        try:
            import PIL.Image  # noqa: F401  (colours needs it)
            from winrt.windows.media import control
            from winrt.windows.storage import streams
        except ImportError:
            raise Missing("The song that is playing needs Windows and two packages: "
                          'pip install "winrt-Windows.Media.Control[all]" pillow') from None
        self._control, self._streams = control, streams
        self._loop = asyncio.new_event_loop()
        self._manager = None
        self._steady = Steady()
        self._covered: tuple[str, str] | None = None
        self._cover_since = 0.0
        self._colours: tuple[str, str] | None = None

    def read(self) -> dict[str, dict | None]:
        try:
            song = self._loop.run_until_complete(self._look())
        except Exception:
            self._manager = None  # ask Windows for a new one next time
            raise
        return self._steady.see(song, time.monotonic())

    async def _look(self) -> Song | None:
        async with asyncio.timeout(WINDOWS_TIMEOUT):
            if self._manager is None:
                self._manager = await self._control.GlobalSystemMediaTransportControlsSessionManager.request_async()
            session = self._playing(self._manager)
            if session is None:
                return None
            about = await session.try_get_media_properties_async()
        title, artist = tidy(about.title or about.subtitle or "", about.artist or about.album_artist or "")
        if not (title or artist) or not self._is_playing(session):  # it may have stopped meanwhile
            return None
        pair = await self._cover((title, artist), about.thumbnail)
        rate = session.get_playback_info().playback_rate
        position, length = place(session.get_timeline_properties(), rate, datetime.now(timezone.utc))
        return Song(title, artist, position, length, pair)

    def _is_playing(self, session: object) -> bool:
        playing = self._control.GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING
        try:
            return session.get_playback_info().playback_status == playing
        except OSError:  # one broken player must not hide the others
            return False

    def _playing(self, manager: object) -> object | None:
        """The player Windows puts first, or else the one that spoke last."""
        current = manager.get_current_session()
        if current is not None and self._is_playing(current):
            return current
        others = [s for s in manager.get_sessions() if self._is_playing(s)]
        return max(others, key=lambda s: s.get_timeline_properties().last_updated_time, default=None)

    async def _cover(self, name: tuple[str, str], picture: object | None) -> tuple[str, str] | None:
        now = time.monotonic()
        if name != self._covered:
            self._covered, self._cover_since, self._colours = name, now, None
        if picture is not None and now - self._cover_since < COVER_SETTLES:
            try:
                async with asyncio.timeout(WINDOWS_TIMEOUT):
                    self._colours = colours.of_cover(await self._bytes(picture))
            except OSError:  # a timeout is one too; the song matters more than its picture
                pass
        return self._colours

    async def _bytes(self, picture: object) -> bytes:
        stream = await picture.open_read_async()
        try:
            room = self._streams.Buffer(stream.size)
            return bytes(await stream.read_async(room, stream.size, self._streams.InputStreamOptions.READ_AHEAD))
        finally:
            stream.close()
