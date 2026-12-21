"""Sky Tonight: planet positions, showers, the page and its pacing."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json

import pytest

import sky_tonight as st
from panel_scene import encode_icon_gif
from visual_system import BLACK, MAX_ICON_BYTES, MAX_PAYLOAD_BYTES, validate_awtrix_payload

PACIFIC = timezone(timedelta(hours=-8))

# Reference positions from PyEphem 4.2.1 (no refraction), azimuth then altitude.
REFERENCE = {
    datetime(2026, 12, 19, 2, 30, tzinfo=timezone.utc): {
        "MERCURY": (259.15, -28.11), "VENUS": (298.55, -53.63), "MARS": (34.74, -37.82),
        "JUPITER": (44.21, -30.43), "SATURN": (178.75, 56.98)},
    datetime(2025, 3, 1, 3, 0, tzinfo=timezone.utc): {
        "MERCURY": (269.0, -0.59), "VENUS": (272.93, 14.61), "MARS": (106.42, 68.96),
        "JUPITER": (233.19, 71.66), "SATURN": (267.91, -6.67)},
}


@pytest.mark.parametrize("moment", list(REFERENCE))
def test_planets_land_within_half_a_degree(moment):
    for p in st.planet_positions(moment):
        az, alt = REFERENCE[moment][p.name]
        assert abs(p.altitude_deg - alt) < 0.5, p.name
        assert abs((p.azimuth_deg - az + 180) % 360 - 180) < 0.5, p.name


def test_naive_times_are_refused():
    with pytest.raises(ValueError):
        st.planet_positions(datetime(2026, 12, 18, 18, 30))


def test_march_2025_parade_lists_the_bright_planets_brightest_first():
    evening = datetime(2025, 2, 28, 19, 0, tzinfo=PACIFIC)
    names = [s.kind for s in st.subjects_tonight(evening)]
    assert names == ["VENUS", "JUPITER", "MARS"]


def test_tonight_has_saturn_in_the_south():
    subjects = st.subjects_tonight(datetime(2026, 12, 18, 18, 30, tzinfo=PACIFIC))
    assert subjects[0].text == "SATURN SOUTH"
    assert 0.6 < subjects[0].fraction < 0.7


@pytest.mark.parametrize("day,expected", [
    (date(2026, 12, 13), ("GEMINIDS", -1)),
    (date(2026, 12, 14), ("GEMINIDS", 0)),
    (date(2026, 12, 15), ("GEMINIDS", 1)),
    (date(2026, 12, 16), None),
    (date(2027, 1, 2), ("QUADRANTIDS", -1)),
    (date(2026, 12, 31), None),
])
def test_shower_window(day, expected):
    found = st.active_shower(day)
    assert (None if found is None else (found[0].name, found[1])) == expected


def test_shower_leads_and_says_when():
    subjects = st.subjects_tonight(datetime(2026, 12, 14, 19, 0, tzinfo=PACIFIC))
    assert subjects[0] == st.Subject("SHOWER", "GEMINIDS PEAK", 1.0)
    early = st.subjects_tonight(datetime(2026, 12, 13, 19, 0, tzinfo=PACIFIC))
    assert early[0].text == "GEMINIDS TOMORROW"


@pytest.mark.parametrize("az,word", [(0, "NORTH"), (22, "NORTH"), (23, "NORTHEAST"), (90, "EAST"),
                                     (180, "SOUTH"), (250, "WEST"), (315, "NORTHWEST"), (359, "NORTH")])
def test_compass_words_are_spelt_out(az, word):
    assert st.compass_word(az) == word


@pytest.mark.parametrize("kind", list(st.ICONS))
def test_icons_meet_the_house_budgets(kind):
    frames = st.ICONS[kind]()
    assert len(encode_icon_gif(frames)) <= MAX_ICON_BYTES
    assert all(frames[i] != frames[(i + 1) % len(frames)] for i in range(len(frames)))
    lit = [px for f in frames for row in f for px in row if px != BLACK]
    assert sum(max(px) >= 174 for px in lit) / len(lit) >= 0.6


@pytest.mark.parametrize("kind", list(st.ICONS))
def test_payload_fits_and_rail_carries_the_page_colour(kind):
    payload = st.build_payload(st.Subject(kind, "ETA AQUARIIDS TOMORROW", 0.5))
    validate_awtrix_payload(payload)
    assert len(json.dumps(payload, separators=(",", ":"))) < MAX_PAYLOAD_BYTES
    assert payload["scroll"]["whenFits"] == "static"


class Clock:
    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t


class Panel:
    def __init__(self):
        self.pushes = []
        self.deletes = 0

    def push_app(self, name, payload, **_):
        self.pushes.append((name, payload["text"]))

    def delete_pushed_app(self, name):
        self.deletes += 1
        return True


def run(moments):
    clock, panel = Clock(), Panel()
    times = iter(moments)
    controller = st.SkyTonightController(panel, clock=clock, wall_now=lambda: next(times))
    results = []
    for _ in moments:
        results.append(controller.tick())
        clock.t += 60
    return panel, results


def test_daylight_shows_nothing():
    panel, results = run([datetime(2026, 12, 18, 13, 0, tzinfo=PACIFIC)])
    assert results == [None] and panel.pushes == []


def test_evening_pushes_once_then_waits_for_a_change():
    evening = datetime(2026, 12, 18, 18, 30, tzinfo=PACIFIC)
    panel, _ = run([evening, evening + timedelta(seconds=60), evening + timedelta(seconds=120)])
    assert panel.pushes == [("skytonight", "SATURN SOUTH")]


def test_quiet_hours_remove_the_page():
    evening = datetime(2026, 12, 18, 18, 30, tzinfo=PACIFIC)
    panel, _ = run([evening, datetime(2026, 12, 18, 21, 45, tzinfo=PACIFIC)])
    assert len(panel.pushes) == 1 and panel.deletes == 1


def test_rotation_steps_through_subjects():
    subjects = [st.Subject("VENUS", "VENUS WEST", 0.2), st.Subject("MARS", "MARS EAST", 0.5)]
    t0 = datetime(2025, 2, 28, 19, 0, tzinfo=PACIFIC)
    first = st.choose(subjects, t0, 300)
    later = st.choose(subjects, t0 + timedelta(seconds=300), 300)
    assert {first.kind, later.kind} == {"VENUS", "MARS"}
    assert st.choose([], t0, 300) is None
