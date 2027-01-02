"""Dates, weekdays, clocks and offsets, against Python's own calendar."""

import random
from datetime import datetime, timedelta, timezone

import pytest

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def expect(moment, offset):
    t = EPOCH + timedelta(seconds=moment + offset)
    return [t.year, t.month, t.day, t.hour, t.minute, t.second, (t.weekday() + 1) % 7]


@pytest.mark.parametrize("offset", [0, -28800, 3600, 19800, 20700, -12600, 45900, 50400, -43200])
def test_every_kind_of_moment(probe, offset):
    dice = random.Random(offset)
    edges = [0, -1, 1, 86399, 86400, -86400, -86401]
    for year in (1970, 1999, 2000, 2023, 2024, 2025, 2028, 2032, 2100):
        for month, day in ((1, 1), (2, 28), (3, 1), (12, 31)):
            midnight = int((datetime(year, month, day, tzinfo=timezone.utc) - EPOCH).total_seconds())
            edges += [midnight - 1, midnight, midnight + 86399, midnight - offset, midnight - offset - 1]
    for moment in edges + [dice.randrange(0, 4_200_000_000) for _ in range(150)]:
        assert probe("civil", moment, offset) == expect(moment, offset), (moment, offset)


def test_there_and_back(probe):
    day = datetime(2024, 1, 1, tzinfo=timezone.utc)
    while day.year < 2030:
        assert probe("unix", day.year, day.month, day.day) == day.timestamp()
        day += timedelta(days=1)


def test_leap_days(probe):
    assert probe("civil", probe("unix", 2028, 2, 29, 12), 0)[:3] == [2028, 2, 29]
    assert probe("civil", probe("unix", 2028, 2, 28) + 86400, 0)[:3] == [2028, 2, 29]
    assert probe("civil", probe("unix", 2027, 2, 28) + 86400, 0)[:3] == [2027, 3, 1]
    assert probe("civil", probe("unix", 2100, 2, 28) + 86400, 0)[:3] == [2100, 3, 1]


def test_fractions_of_a_second(probe):
    assert probe("civil", 1798484399.999, 0)[3:6] == [18, 59, 59]
    assert probe("civil", -0.25, 0)[:6] == [1969, 12, 31, 23, 59, 59]


def test_clock_faces(probe):
    midnight = probe("unix", 2026, 12, 28)
    for minute, plain, round_the_clock in (
        (0, "12:00 AM", "00:00"),
        (59, "12:59 AM", "00:59"),
        (60, "1:00 AM", "01:00"),
        (719, "11:59 AM", "11:59"),
        (720, "12:00 PM", "12:00"),
        (1009, "4:49 PM", "16:49"),
        (1439, "11:59 PM", "23:59"),
    ):
        at = midnight + minute * 60
        assert probe("clock", at, 0, 0, 1) == [len(plain), plain]
        assert probe("clock", at, 0, 0, 0)[1] == plain[:-3]
        assert probe("clock", at, 0, 1, 1) == [5, round_the_clock]


def test_daylight_saving_jumps(probe):
    """The clock goes from 1:59 to 3:00 in March and from 1:59 back to 1:00 in
    November. The offset comes from the zone; the arithmetic only adds it."""
    spring = probe("unix", 2027, 3, 14, 10)  # 2:00 in the morning in California
    assert probe("clock", spring - 1, -28800, 0, 1)[1] == "1:59 AM"
    assert probe("clock", spring, -25200, 0, 1)[1] == "3:00 AM"
    autumn = probe("unix", 2026, 11, 1, 9)
    assert probe("clock", autumn - 1, -25200, 0, 1)[1] == "1:59 AM"
    assert probe("clock", autumn, -28800, 0, 1)[1] == "1:00 AM"


def test_times_in_answers(probe):
    def read(text):
        return probe("iso", text.encode())

    at = probe("unix", 2026, 12, 28, 16)
    assert read("2026-12-28T16:00:00+00:00") == at
    assert read("2026-12-28T16:00:00Z") == at
    assert read("2026-12-28 16:00") == at
    assert read("2026-12-28T16:00:00.123Z") == at
    assert read("2026-12-28T08:00:00-08:00") == at
    assert read("2026-12-28T21:30:00+05:30") == at
    assert read("2028-02-29T00:00:00Z") == probe("unix", 2028, 2, 29)
    for wrong in ("", "soon", "2026-12-28", "2026-13-01T00:00", "2026-00-10T00:00", "2026-02-30T00:00", "2027-02-29T00:00",
                  "2026-12-28T24:00", "2026-12-28T10:60", "2026-12-28T10:00:", "2026-12-28T10:00:5", "20261228T1000000000",
                  "2026-12-28T10:00:00+xx:00"):  # fmt: skip
        assert read(wrong) == 0, wrong
