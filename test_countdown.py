"""Countdown: dates, config, lane, icons and pacing."""

from __future__ import annotations

from datetime import date, datetime
import json

import pytest

import countdown as cd
from panel_scene import encode_icon_gif
from visual_system import BLACK, GUTTER_X, MAX_ICON_BYTES, MAX_PAYLOAD_BYTES, PEARL, read_meter, validate_awtrix_payload


def test_yearly_dates_roll_to_next_year():
    christmas = cd.HOLIDAYS[-1]
    assert christmas.next_date(date(2026, 12, 18)) == date(2026, 12, 25)
    assert christmas.next_date(date(2026, 12, 25)) == date(2026, 12, 25)
    assert christmas.next_date(date(2026, 12, 26)) == date(2027, 12, 25)


def test_one_off_dates_end():
    trip = cd.Event("Trip", 2, 6, 2027)
    assert trip.next_date(date(2027, 2, 6)) == date(2027, 2, 6)
    assert trip.next_date(date(2027, 2, 7)) is None


def test_leap_day_birthdays_fall_on_the_28th():
    assert cd.Event("Leap", 2, 29).next_date(date(2027, 1, 1)) == date(2027, 2, 28)
    assert cd.Event("Leap", 2, 29).next_date(date(2028, 1, 1)) == date(2028, 2, 29)


def test_nearest_inside_its_window_wins_and_your_dates_win_ties():
    today = date(2026, 12, 18)
    found = cd.next_up(cd.HOLIDAYS, today)
    assert (found.event.name, found.days) == ("CHRISTMAS", 7)
    mine = cd.Event("Party", 12, 25, theme="cake")
    assert cd.next_up(cd.HOLIDAYS + (mine,), today).event.name == "Party"
    far = cd.Event("Far", 3, 1, show_days=30)
    assert cd.next_up((far,), today) is None


def test_after_new_year_valentines_waits_for_its_shorter_window():
    assert cd.next_up(cd.HOLIDAYS, date(2027, 1, 2)) is None
    assert cd.next_up(cd.HOLIDAYS, date(2027, 1, 31)).event.name == "VALENTINE'S DAY"


def test_config_events_parse():
    events = cd.parse_events([{"name": " Trip ", "date": "2027-02-06", "theme": "plane"},
                              {"name": "Mom", "date": "03-14", "theme": "cake", "show_days": 21}])
    assert events == (cd.Event("Trip", 2, 6, 2027, "plane"), cd.Event("Mom", 3, 14, None, "cake", 21))
    assert cd.parse_events(None) == ()


@pytest.mark.parametrize("raw", [
    {}, [1], [{"name": "", "date": "03-14"}], [{"name": "x", "date": "3/14"}],
    [{"name": "x", "date": "02-30"}], [{"name": "x", "date": "03-14", "theme": "dragon"}],
    [{"name": "x", "date": "03-14", "show_days": 100}], [{"name": "x", "date": "03-14", "show_days": True}],
])
def test_bad_config_is_refused(raw):
    with pytest.raises(ValueError):
        cd.parse_events(raw)


@pytest.mark.parametrize("days", range(0, cd.MAX_SHOW_DAYS + 1))
def test_every_count_fits_the_lane(days):
    upcoming = cd.Upcoming(cd.Event("x", 1, 1, show_days=cd.MAX_SHOW_DAYS), date(2027, 1, 1), days)
    lane = cd.render_lane(upcoming)
    assert all(lane[y][GUTTER_X] == BLACK for y in range(8))


def test_lane_reads_number_then_word_and_the_rail_fills_toward_the_day():
    assert cd.lane_words(0) == ("TODAY", "")
    assert cd.lane_words(1) == ("1", "DAY")
    assert cd.lane_words(12) == ("12", "DAYS")
    week = cd.render_lane(cd.Upcoming(cd.HOLIDAYS[-1], date(2026, 12, 25), 7))
    day = cd.render_lane(cd.Upcoming(cd.HOLIDAYS[-1], date(2026, 12, 25), 0))
    assert read_meter(week)[0] < read_meter(day)[0] == 23
    assert any(px == PEARL for row in week[1:6] for px in row)


@pytest.mark.parametrize("theme", cd.THEMES)
def test_icons_meet_the_house_budgets(theme):
    frames = cd.ICONS[theme]()
    assert len(encode_icon_gif(frames)) <= MAX_ICON_BYTES
    assert all(frames[i] != frames[(i + 1) % len(frames)] for i in range(len(frames)))
    lit = [px for f in frames for row in f for px in row if px != BLACK]
    assert sum(max(px) >= 174 for px in lit) / len(lit) >= 0.6
    payload = cd.build_payload(cd.Upcoming(cd.Event("x", 1, 1, theme=theme), date(2027, 1, 1), 12))
    validate_awtrix_payload(payload)
    assert len(json.dumps(payload, separators=(",", ":"))) < MAX_PAYLOAD_BYTES


class Clock:
    t = 0.0

    def monotonic(self):
        return self.t


class Panel:
    def __init__(self):
        self.pushes, self.deletes = 0, 0

    def push_app(self, name, payload, **_):
        assert name == "countdown"
        self.pushes += 1

    def delete_pushed_app(self, name):
        self.deletes += 1
        return True


def test_controller_pushes_on_change_and_hides_when_nothing_is_near():
    clock, panel = Clock(), Panel()
    times = iter([datetime(2026, 12, 18, 9), datetime(2026, 12, 18, 10), datetime(2026, 12, 19, 9),
                  datetime(2027, 1, 2, 9)])
    controller = cd.CountdownController(panel, clock=clock, wall_now=lambda: next(times))
    for _ in range(4):
        controller.tick()
        clock.t += 60
    assert panel.pushes == 2 and panel.deletes == 1


def test_quiet_hours_hide_it():
    clock, panel = Clock(), Panel()
    times = iter([datetime(2026, 12, 18, 9), datetime(2026, 12, 18, 22)])
    controller = cd.CountdownController(panel, clock=clock, wall_now=lambda: next(times))
    controller.tick()
    clock.t += 60
    assert controller.tick() is None and panel.deletes == 1


def test_hub_config_reads_both_sections():
    import utility_hub
    config = utility_hub.config_from_mapping({
        "sky_tonight": {"enabled": True},
        "countdown": {"enabled": True, "holidays": False,
                      "events": [{"name": "Trip", "date": "2027-02-06", "theme": "plane"}]},
    })
    assert config.sky_tonight.enabled
    assert config.countdown.enabled and not config.countdown.holidays
    assert config.countdown.events[0].theme == "plane"
    with pytest.raises(ValueError):
        utility_hub.config_from_mapping({"countdown": {"holidays": "yes"}})
