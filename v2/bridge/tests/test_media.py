from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fake_windows import Picture, Session, Status, Windows
from test_colours import COVERS

from drift_bridge import Missing, media
from drift_bridge.media import Song, Steady, place, tidy


@pytest.mark.parametrize("title, artist, clean", [
    ("Daft Punk - One More Time", "Daft Punk", ("One More Time", "Daft Punk")),
    ("DAFT PUNK \u2013 Aerodynamic", "Daft Punk", ("Aerodynamic", "Daft Punk")),
    ("Harder Better", "Daft Punk - Topic", ("Harder Better", "Daft Punk")),
    ("Daft Punk", "Daft Punk", ("Daft Punk", "Daft Punk")),
    ("Daft Punk - ", "Daft Punk", ("Daft Punk -", "Daft Punk")),
    ("Anti-Hero", "Anti", ("Anti-Hero", "Anti")),
    ("A lecture - part 2", "", ("A lecture - part 2", "")),
])
def test_names_are_not_said_twice(title, artist, clean):
    assert tidy(title, artist) == clean


NOW = datetime(2027, 1, 4, 12, tzinfo=timezone.utc)


def timeline(position, end, ago, start=0, naive=False):
    updated = NOW - timedelta(seconds=ago)
    return SimpleNamespace(start_time=timedelta(seconds=start), end_time=timedelta(seconds=end),
                           position=timedelta(seconds=position),
                           last_updated_time=updated.replace(tzinfo=None) if naive else updated)


@pytest.mark.parametrize("line, rate, expected", [
    (timeline(60, 200, 0), 1.0, (60, 200)),
    (timeline(60, 200, 30), None, (90, 200)),          # said half a minute ago
    (timeline(60, 200, 30, naive=True), 1.0, (90, 200)),
    (timeline(60, 200, 30), 1.5, (105, 200)),
    (timeline(60, 200, 30), 0.0, (60, 200)),
    (timeline(190, 200, 30), 1.0, (200, 200)),         # never past the end
    (timeline(60, 200, -5), 1.0, (60, 200)),           # a clock a little ahead
    (timeline(70, 210, 0, start=10), 1.0, (60, 200)),
    (timeline(0, 0, 0), 1.0, (None, 0)),               # a live stream
])
def test_the_place_in_the_song_is_carried_forward(line, rate, expected):
    assert place(line, rate, NOW) == expected


def titles(steps):
    """Feeds (time, title or None) to Steady; returns what it said and when."""
    steady, said = Steady(), []
    for at, title in steps:
        fact = steady.see(Song(title, "A", 1, 100) if title else None, at)
        if fact:
            said.append((at, fact["media"] and fact["media"]["title"]))
    return said


def test_the_first_song_shows_at_once():
    assert titles([(0, None), (1, "one")]) == [(0, None), (1, "one")]


def test_skipping_through_a_list_shows_only_where_it_stops():
    said = titles([(0, "one"), (1, "two"), (2, "three"), (3, "four"), (4, "four"), (5, "four")])
    assert [title for _, title in said] == ["one", "four"]


def test_the_silence_between_two_songs_is_not_a_stop():
    said = titles([(0, "one"), (1, None), (2, None), (3, "two"), (4, "two"), (5, "two")])
    assert [title for _, title in said] == ["one", "two"]


def test_a_real_stop_is_one():
    said = titles([(0, "one"), (1, None), (2, None), (3, None), (4, None)])
    assert [title for _, title in said] == ["one", None]


@pytest.fixture
def windows(monkeypatch):
    found = Windows()
    found.install(monkeypatch)
    return found


def test_the_player_in_front_wins_then_the_latest(windows):
    source = media.Media()
    windows.sessions = [Session("Old", ago=500), Session("New", ago=5), Session("Gone", broken=True),
                        Session("Quiet", status=Status.PAUSED, ago=0)]
    windows.current = Session("Front")
    assert source.read()["media"]["title"] == "Front"

    source = media.Media()
    windows.current = windows.sessions[3]
    assert source.read()["media"]["title"] == "New"


def test_a_whole_song(windows):
    picture = Picture(COVERS["two bold colours"])
    windows.current = Session("Daft Punk - One More Time", "Daft Punk", position=30, end=320, ago=2, picture=picture)
    fact = media.Media().read()["media"]
    assert fact.pop("position") == pytest.approx(32, abs=0.5)
    assert len(fact.pop("colours")) == 2
    assert fact == {"type": "media", "playing": True, "title": "One More Time", "artist": "Daft Punk", "length": 320}


def test_missing_names_are_looked_for_elsewhere(windows):
    windows.current = Session("", "", subtitle="Episode 4", album_artist="A Podcast")
    fact = media.Media().read()["media"]
    assert (fact["title"], fact["artist"]) == ("Episode 4", "A Podcast")
    windows.current = Session("", "")
    assert media.Media().read() == {"media": None}


def test_the_picture_is_looked_at_only_while_it_may_still_change(windows, monkeypatch):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(media.time, "monotonic", lambda: clock.now)
    source, picture = media.Media(), Picture(COVERS["one colour only"])
    windows.current = Session("Song", "A", picture=Picture(b"not here yet"))
    assert "colours" not in source.read()["media"]
    windows.current = Session("Song", "A", picture=picture)
    for _ in range(30):
        clock.now += 1
        fact = source.read()["media"]
    assert len(fact["colours"]) == 2 and picture.opened == 5


def test_windows_may_be_unwell_for_a_moment(windows):
    source = media.Media()
    windows.unavailable = True
    with pytest.raises(OSError):
        source.read()
    windows.unavailable = False
    windows.current = Session("Back")
    assert source.read()["media"]["title"] == "Back"


def test_a_player_that_hangs_does_not_hang_us(windows, monkeypatch):
    import asyncio

    monkeypatch.setattr(media, "WINDOWS_TIMEOUT", 0.05)
    windows.current = Session("Stuck")
    windows.current.try_get_media_properties_async = lambda: asyncio.sleep(60)
    with pytest.raises(TimeoutError):
        media.Media().read()


def test_without_windows_it_says_what_to_install():
    with pytest.raises(Missing, match="pip install"):
        media.Media()
