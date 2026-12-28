"""What a person would see: which story is on, where the camera goes, and
whether the time can be read. 1798483200 is 10:40 in Monterey, 28 December."""

import drive
import pytest

NOW = 1798483200
HOME = ["set lat 36.62", "set lon -121.9", "set offset -28800", "set quiet 0", f"now {NOW}"]
HOURS = {"temps": [50 + abs(12 - h) for h in range(24)], "rains": [0] * 24}

STORIES = [
    ({"type": "message", "from": "Ana", "text": "Dinner at seven?"}, "message", "Dinner at seven?"),
    ({"type": "media", "playing": True, "title": "Clair de lune", "artist": "Debussy", "position": 9, "length": 301}, "media", "Clair de lune"),
    ({"type": "event", "title": "Dentist", "minutes": 4}, "event", "Dentist"),
    ({"type": "focus", "minutes": 25}, "focus", ""),
    ({"type": "quake", "magnitude": 5.1, "away": 12, "place": "Pacific Grove"}, "quake", "Pacific Grove"),
    ({"type": "alert", "level": "warning", "text": "High Wind Warning", "minutes": 60}, "alert", "High Wind Warning"),
]


def lit(frame):
    return sum(max(frame[i : i + 3]) > 60 for i in range(0, len(frame), 3))


def changed(a, b):
    return sum(a[i : i + 3] != b[i : i + 3] for i in range(0, len(a), 3))


@pytest.mark.parametrize("signal, story, words", STORIES, ids=[s[1] for s in STORIES])
def test_a_fact_becomes_its_story(play, signal, story, words):
    show = play(*HOME, signal, "run 6", "info", "shot")
    assert not show.refused
    assert show.info[0].story == story
    assert words in show.info[0].words
    assert lit(show.frames[0]) > 100


def test_the_most_urgent_story_wins(play):
    signals = [s[0] for s in STORIES]
    assert play(*HOME, *signals, "run 6", "info").info[0].story == "alert"
    # Said "seen", the warning steps back and the next one has its turn.
    assert play(*HOME, *signals, "run 6", "press", "run 6", "info").info[0].story == "quake"


def test_a_message_leaves_by_itself(play):
    show = play(*HOME, STORIES[0][0], "run 6", "run 120", "info")
    assert show.info[0].story == "idle" and "Dinner" not in show.info[0].words


def test_the_knob_visits_every_place(play):
    steps = [c for place in range(5) for c in (f"place {place}", "run 12", "info")]
    show = play(*HOME, *steps)
    assert [i.place for i in show.info] == drive.Info.PLACES
    heights = [i.camera for i in show.info]
    assert heights == sorted(heights) and len(set(heights)) == 5


def test_the_camera_never_jumps(play):
    show = play(*HOME, "place 0", "run 12", "turn 4", *["run 0.05", "info"] * 200)
    heights = [i.camera for i in show.info]
    assert max(abs(b - a) for a, b in zip(heights, heights[1:])) < 12


def test_hold_starts_and_stops_a_dive(play):
    show = play(*HOME, "hold", "run 8", "info", "run 1200 2", "info", "hold", "run 8", "info")
    begin, late, over = show.info
    assert begin.story == late.story == "focus" and over.story == "idle"
    assert late.camera > begin.camera + 40, "the dive goes down as the minutes pass"


def test_quiet_hours_are_dark_until_touched(play):
    night = [*HOME[:3], f"now {NOW + 14 * 3600}"]  # 00:40
    show = play(*night, "run 60", "info", "press", "run 2", "info", STORIES[5][0], "run 60", "info")
    assert show.info[0].level == 0
    assert 0 < show.info[1].level < 0.3
    assert show.info[2].level == 0, "a warning may wait for the morning"


def test_danger_lights_the_night(play):
    night = [*HOME[:3], f"now {NOW + 14 * 3600}", "run 60"]
    danger = {"type": "alert", "level": "danger", "text": "Tsunami Warning", "minutes": 60}
    assert play(*night, danger, "run 6", "info").info[0].level > 0.2


def test_still_is_calmer(play):
    watch = ["set wander 0", "run 10", *["run 0.5", "shot"] * 9]
    still, moving = play(*HOME, "set still 1", *watch).frames, play(*HOME, *watch).frames
    stir = [sum(changed(a, b) for a, b in zip(f, f[1:])) for f in (still, moving)]
    assert stir[0] < stir[1] * 0.75


def test_the_same_day_gives_the_same_pictures(play):
    script = [*HOME, {"type": "weather", "temp": 61, "sky": "rain", "cloud": 0.9, "rain": 0.6, "wind": 12, **HOURS}, "run 30", "film 1 10"]
    assert play(*script).frames == play(*script).frames


def test_an_old_song_is_taken_down(play):
    song = {"type": "media", "playing": True, "title": "Short", "position": 0, "length": 20}
    show = play(*HOME, song, "run 5", "info", "run 200", "info")
    assert show.info[0].story == "media" and show.info[1].story == "idle"


@pytest.mark.parametrize("place", range(5))
def test_every_place_at_noon_and_midnight_has_something_to_see(play, place):
    for hours in (1, 14):
        show = play(*HOME[:4], f"now {NOW + hours * 3600}", f"place {place}", "run 12", "shot")
        assert lit(show.frames[0]) > 60
