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


# ---- found by review ---------------------------------------------------------

NIGHT = [*HOME[:3], f"now {NOW + 12 * 3600}"]  # 22:40, in the usual quiet hours


def message(text, sender="Ana"):
    return {"type": "message", "from": sender, "text": text}


def captions(show):
    return [i.words for i in show.info]


def test_without_the_time_it_shows_no_date_and_is_not_dark(play):
    show = play("set offset 0", "lux 500", "now 20", "run 90", "info", "notice Join DriftMatrix", "run 10", "info")
    assert show.info[0].words == "finding the time" and show.info[0].small == "HELLO"
    assert show.info[0].level > 0.8 and show.info[1].level > 0.8


def test_the_clock_being_set_does_not_disturb_a_dive(play):
    show = play("set quiet 0", "now 20", "run 5", "hold", "run 60", f"now {NOW}", "run 5", "info")
    assert show.info[0].story == "focus" and show.info[0].words == "24 min"


def test_two_messages_are_both_read(play):
    show = play(*HOME, message("first"), "run 24", message("second", "Bob"), "run 1", "info", "run 10", "info", "run 14", "info", "run 14", "info")
    assert captions(show)[:3] == ["first", "second", "second"]
    assert show.info[3].story == "idle"


def test_a_message_waits_for_the_light(play):
    show = play(*NIGHT, "run 60", message("Are you up?"), "run 400", "info", "press", "run 6", "info", "run 40", "info")
    dark, woken, after = show.info
    assert dark.level == 0
    assert woken.level > 0.03 and woken.words == "Are you up?"
    assert after.level == 0 and after.story == "idle"


def test_a_message_from_the_night_is_there_in_the_morning(play):
    morning = 9 * 3600  # 07:40
    show = play(*NIGHT, "run 60", message("Milk, please"), f"run {morning} 1", "info")
    assert show.info[0].story in ("message", "idle")  # it came up at seven
    show = play(*NIGHT, "run 60", message("Milk, please"), f"run {8 * 3600 + 19 * 60 + 10} 1", "info")
    assert show.info[0].words == "Milk, please" and show.info[0].level > 0


def test_a_warning_says_its_piece_and_steps_back(play):
    song = STORIES[1][0] | {"length": 3000}
    show = play(*HOME, song, STORIES[5][0], "run 60", "info", "run 150", "info")
    assert [i.story for i in show.info] == ["alert", "media"]
    danger = STORIES[5][0] | {"level": "danger"}
    assert play(*HOME, song, danger, "run 600", "info").info[0].story == "alert"


def test_a_long_warning_names_the_day(play):
    def small(hours):
        alert = {"type": "alert", "level": "warning", "text": "Flood Warning", "until": NOW + hours * 3600}
        return play(*HOME, alert, "run 6", "info").info[0].small
    assert small(7) == "UNTIL 5:40 PM"
    assert small(3 * 24 + 7) == "UNTIL THURSDAY"
    assert small(9 * 24) == "UNTIL 6 JAN"


def test_a_refined_quake_is_the_same_quake(play):
    quake = STORIES[4][0]
    show = play(*HOME, quake | {"at": NOW}, "run 6", "press", quake | {"at": NOW + 0.4}, "run 6", "info", quake | {"at": NOW + 200}, "run 200", "info")
    assert show.info[0].story == "idle"


@pytest.mark.parametrize("gesture", ["press", "turn 1"])
def test_the_song_comes_back(play, gesture):
    song = {"type": "media", "playing": True, "title": "Song one", "artist": "A", "position": 0, "length": 900}
    show = play(*HOME, "set wander 0", song, "run 6", gesture, "run 5", "info", "run 80", "info", song | {"title": "Song two"}, "run 6", "info")
    assert "Song" not in show.info[0].words
    assert captions(show)[1:] == ["Song one", "Song two"]


def test_ready_means_ready(play):
    rest = {"type": "focus", "minutes": 1, "rest": True}
    show = play(*HOME, rest, "run 70", "info", "hold", "run 5", "info")
    assert show.info[0].words == "dive again?"
    assert show.info[1].story == "focus" and show.info[1].words == "25 min"


def test_down_is_down_in_a_dive(play):
    show = play(*HOME, "hold", "run 1300 4", "info", "turn 1", "run 6", "info", "turn -1", "run 6", "info")
    deep, down, up = [i.camera for i in show.info]
    assert down >= deep > up


def test_still_turns_long_words_like_pages(play):
    text = "Please pick up the kids at school at four, not at three as we said"
    show = play(*HOME, "set still 1", message(text), "run 6", *["shot", "run 1"] * 12)
    assert len(set(show.frames[i][23 * drive.WIDTH * 3 + 12 : 24 * drive.WIDTH * 3] for i in range(12))) >= 3


def test_every_plain_character_has_a_drawing():
    import build_art
    for font in ("small", "body"):
        _, glyphs = build_art.parse_font(build_art.FONTS / f"{font}.font")
        drawn = {code for code, *_ in glyphs}
        lacking = [chr(c) for c in range(32, 127) if c not in drawn and not (font == "small" and chr(c).islower())]
        assert not lacking


def test_the_southern_sky_is_the_other_way_round(play):
    """At first quarter the Moon is lit on the right in the north, on the left in the south."""
    def halves(lat):
        show = play(f"set lat {lat}", "set lon 0", "set offset 0", "set quiet 0", "now 1797552000", "view -128")
        f = show.frames[0]
        light = [sum(sum(drive.pixel(f, x, y)) for y in range(32) for x in side) for side in (range(80, 104), range(104, 128))]
        return light
    north, south = halves(50), halves(-50)
    assert (north[0] < north[1]) != (south[0] < south[1])


# ---- found by the second review ----------------------------------------------

DIVE = {"type": "focus", "minutes": 25}


def rain_words(play, rains, hour=0):
    """What the pages about the sky say of the rain."""
    send = {"type": "weather", "temp": 55, "sky": "cloudy", "cloud": 0.8, "temps": HOURS["temps"]} | ({} if rains is None else {"rains": rains})
    show = play(*HOME, send, "place 1", "run 8", *["info", "press", "run 2"] * 5)
    return {i.words for i in show.info if i.small == "RAIN"}


def test_a_chance_of_rain_is_never_called_none(play):
    assert rain_words(play, [44] * 24) == {"44% this hour"}
    assert rain_words(play, [5] * 6 + [30] + [5] * 17) == {"30% at 4:00 PM"}
    assert rain_words(play, [10, 50, 90] + [0] * 21) == {"50% at 11:00 AM"}  # when it starts matters more than its worst hour
    assert rain_words(play, [3] * 24) == {"unlikely"}


def test_rain_that_nobody_forecast_is_not_mentioned(play):
    assert rain_words(play, None) == set()
    assert rain_words(play, [0] * 3 + [None] * 21) == set()
    assert rain_words(play, [None] * 3 + [70] * 21) == {"70% at 1:00 PM"}


def test_a_message_waits_for_the_end_of_a_dive(play):
    show = play(*HOME, DIVE, "run 1000", "info", message("Tea is ready"), "run 20", "info", "run 486", "info", "run 24", "info", "run 90", "info")
    before, during, done, told, after = show.info
    assert before.story == during.story == "focus" and during.camera >= before.camera
    assert done.words == "take a breath"
    assert told.words == "Tea is ready"
    assert after.story == "idle"


def test_a_message_is_told_during_a_rest(play):
    assert play(*HOME, DIVE | {"rest": True}, "run 60", message("Tea is ready"), "run 12", "info").info[0].words == "Tea is ready"


def test_a_warning_still_interrupts_a_dive(play):
    assert play(*HOME, DIVE, "run 600", STORIES[5][0], "run 12", "info").info[0].story == "alert"


def test_the_chosen_place_comes_back_after_a_message(play):
    show = play(*HOME, "turn 2", "run 12", "info", message("Hello"), "run 12", "info", "run 28", "info")
    chosen, told, after = show.info
    assert chosen.place == after.place != told.place


def test_the_first_touch_at_night_only_wakes_it(play):
    show = play(*NIGHT, "run 60", "info", "hold", "run 6", "info", "hold", "run 6", "info")
    assert [i.story for i in show.info] == ["idle", "idle", "focus"]
    assert show.info[1].level > 0.03
