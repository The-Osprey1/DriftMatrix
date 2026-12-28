"""The Sun and Moon against astropy (see make_sky_reference.py)."""

import json
import math

import pytest

from drive import DATA

SKY = json.loads((DATA / "sky.json").read_text())
PLACES = SKY["places"]
MINUTE = 60


def turn(a, b):
    """The angle between two directions."""
    return abs((a - b + 180) % 360 - 180)


def test_positions(probe):
    # One pixel of sky is about 1.2 degrees high and 1.9 wide.
    worst = dict.fromkeys(["sun height", "sun direction", "moon height", "moon direction", "phase", "lit"], 0)
    for place, moment, sun, sun_az, moon, moon_az, phase, lit in SKY["positions"]:
        got = probe("sky", moment, *PLACES[place])
        off = {"phase": turn(got[4] * 360, phase * 360) / 360, "lit": abs(got[5] - lit)}
        # What is below the ground cannot be seen, but dusk depends on it.
        off["sun height"] = abs(got[0] - sun)
        if moon > -3:
            off["moon height"] = abs(got[2] - moon)
        # Straight overhead every direction is the same.
        if sun < 80:
            off["sun direction"] = turn(got[1], sun_az)
        if -3 < moon < 80:
            off["moon direction"] = turn(got[3], moon_az)
        for key, value in off.items():
            worst[key] = max(worst[key], value)
    print({k: round(v, 4) for k, v in worst.items()})
    assert worst["sun height"] < 0.1 and worst["sun direction"] < 0.1
    assert worst["moon height"] < 0.3 and worst["moon direction"] < 0.5
    assert worst["phase"] < 0.003 and worst["lit"] < 0.02


@pytest.mark.parametrize("which, name, limit", [(0, "sunrise", 3), (1, "sunset", 3), (2, "moonrise", 10), (3, "moonset", 10)])
def test_rising_and_setting(probe, which, name, limit):
    worst, compared = {}, 0
    for place, start, *want in SKY["events"]:
        got = probe("almanac", *PLACES[place], 0, start)[which]
        want = want[which]
        if not got or not want:
            # The engine looks 26 hours ahead, so the last minutes may differ,
            # and beyond the polar circle a body can graze the horizon.
            other = got or want
            assert not other or other - start > 25.8 * 3600 or place == "Longyearbyen", (place, start, got, want)
            continue
        if min(got, want) - start < 600 and abs(got - want) > 80000:
            continue  # asked in the very minute it rose; one of them says tomorrow
        off = abs(got - want) / MINUTE
        compared += 1
        worst[place] = max(worst.get(place, (0,)), (round(off, 1), start))
    print(name, compared, worst)
    assert compared > 200
    # So far north the bodies slide along the horizon rather than cross it.
    assert max(off for place, (off, _) in worst.items() if place != "Longyearbyen") <= limit
    assert worst["Longyearbyen"][0] <= 4 * limit


def test_polar_day_and_night(probe):
    lat, lon = PLACES["Longyearbyen"]
    for date in ((2026, 6, 21), (2026, 12, 21), (2031, 5, 10), (2031, 1, 20)):
        sunrise, sunset, *_ = probe("almanac", lat, lon, 3600, probe("unix", *date))
        assert (sunrise, sunset) == (0, 0), date
    # The first sunset after the summer comes at the end of August.
    assert probe("almanac", lat, lon, 7200, probe("unix", 2026, 8, 24, 12))[1] > 0


@pytest.mark.parametrize("lat", [90, -90])
def test_the_poles_themselves(probe, lat):
    for month in range(1, 13):
        now = probe("unix", 2027, month, 15)
        sun, sun_az, moon, moon_az, phase, lit, _ = probe("sky", now, lat, 0)
        assert abs(sun) < 24.5 and abs(moon) < 30 and 0 <= sun_az <= 360 and 0 <= moon_az <= 360
        assert probe("almanac", lat, 0, 0, now)[:2] == [0, 0]


def test_full_moons(probe):
    fulls = SKY["full_moons"]
    worst = 0
    for before, full in zip(fulls, fulls[1:]):
        got = probe("almanac", 36.62, -121.90, 0, before + 2 * 86400)[4]
        worst = max(worst, abs(got - full) / MINUTE)
        # On the day itself, too.
        assert abs(probe("almanac", 36.62, -121.90, 0, full - 3600)[4] - full) < 20 * MINUTE
    print(f"full moon: {worst:.1f} minutes, {len(fulls) - 1} of them")
    assert worst < 15


def test_eclipses(probe):
    """The slow reddening of the Moon, against its real start, depth and end."""
    seen = []
    for real in SKY["eclipses"]:
        minutes = range(real["deepest"] - 4 * 3600, real["deepest"] + 4 * 3600, MINUTE)
        depth = {t: probe("sky", t, 0, 0)[6] for t in minutes}
        dark = [t for t in minutes if depth[t] > 0]
        assert dark, real
        starts, ends = ((dark[i] - real["partial"][i]) / MINUTE for i in (0, -1))
        seen.append((real["depth"], round(max(depth.values()), 2), starts, ends))
        assert abs(max(depth.values()) - min(1, real["depth"])) < 0.06
        # A shadow that only brushes the edge comes and goes too gently to time.
        assert max(abs(starts), abs(ends)) <= (8 if real["depth"] > 0.2 else 15)
        assert (depth[real["deepest"]] == 1) == bool(real["total"])
    print("real depth, depth, minutes off at the start and end:", seen)


def test_no_eclipse_at_other_full_moons(probe):
    real = [e["deepest"] for e in SKY["eclipses"]]
    for full in SKY["full_moons"]:
        if min(abs(full - e) for e in real) > 86400:
            assert max(probe("sky", full + m * 600, 0, 0)[6] for m in range(-12, 13)) < 0.02, full


def test_phase_names(probe):
    names = {probe("phase", p / 200, (1 - math.cos(p / 100 * math.pi)) / 2) for p in range(200)}
    assert names == {"New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon", "Waning gibbous", "Last quarter", "Waning crescent"}


def test_almanac_follows_the_day(probe):
    """What has passed is replaced, and nothing is ever in the past."""
    lat, lon = PLACES["Monterey"]
    start = probe("unix", 2027, 3, 1)
    for hour in range(0, 24 * 35, 5):
        now = start + hour * 3600
        answer = probe("almanac", lat, lon, -28800, start, *(range(start, now + 1, 5 * 3600)))
        assert all(t > now for t in answer if t), (hour, answer)
        assert answer[0] and answer[1] and answer[4]


def test_almanac_notices_a_move(probe):
    now = probe("unix", 2027, 6, 1)
    there = probe("almanac", *PLACES["Sydney"], 0, now)
    assert probe("moved", now, *PLACES["Monterey"], *PLACES["Sydney"]) == pytest.approx(there, abs=60)


def test_almanac_survives_a_wrong_clock(probe):
    """A clock that was years ahead and is put right."""
    now = probe("unix", 2027, 6, 1)
    wrong = probe("unix", 2036, 2, 1)
    right = probe("almanac", 36.62, -121.90, 0, now)
    assert probe("almanac", 36.62, -121.90, 0, wrong, now) == right
