"""What the public services say, turned into signals.

tides.json is a real answer for Monterey. The Weather Service, Open-Meteo and
USGS answers were written from their public documentation, field by field,
because those services could not be asked from where this was written.
"""

import copy
import json

import pytest

from drive import DATA

NOW = 1798483200  # 10:40 in the morning of 28 December 2026 in California
HOME = (36.62, -121.90)
HOUR = 3600
UNKNOWN = 255  # no chance of rain was given for that hour


def answer(name):
    return json.loads((DATA / f"{name}.json").read_text("utf-8"))


def text(value):
    return json.dumps(value, ensure_ascii=False).encode()


def nothing_changed(probe, ask):
    """Runs a question that must be refused, and checks that it left no trace."""
    before = probe("signals", NOW)
    got = ask()
    assert (got[0] if isinstance(got, list) else got) == 0
    assert probe("signals", NOW) == before


# ---- The forecast ----


def test_forecast(probe):
    assert probe("forecast", NOW, text(answer("forecast"))) == [1, -28800]
    got, sent = probe("signals", NOW)["weather"], answer("forecast")
    assert got["ok"] and got["at"] == sent["current"]["time"]
    assert (got["temp"], got["cloud"], got["wind"], got["sky"]) == (55.8, 0.61, 7.4, 1)
    first = sent["hourly"]["time"].index(NOW // HOUR * HOUR)
    assert got["has_hours"] and got["hours_from"] == NOW // HOUR * HOUR
    assert got["temps"] == pytest.approx([t for t in sent["hourly"]["temperature_2m"][first : first + 24]], abs=0.51)
    # Open-Meteo gives the chance for the hour before each time, so the one for this hour stands an hour later.
    assert got["rains"] == sent["hourly"]["precipitation_probability"][first + 1 : first + 25]


@pytest.mark.parametrize("code, sky, rain", [
    (0, 0, 0), (3, 1, 0), (45, 5, 0), (48, 5, 0), (51, 2, 0.3), (53, 2, 0.6), (55, 2, 1), (57, 2, 1), (61, 2, 0.3), (63, 2, 0.6), (65, 2, 1),
    (67, 2, 1), (71, 4, 0.3), (73, 4, 0.6), (75, 4, 1), (77, 4, 0.6), (80, 2, 0.3), (81, 2, 0.6), (82, 2, 1), (85, 4, 0.3), (86, 4, 1),
    (95, 3, 0.6), (96, 3, 0.6), (99, 3, 1),
])  # fmt: skip
def test_every_weather_code(probe, code, sky, rain):
    sent = answer("forecast")
    sent["current"].update(weather_code=code, cloud_cover=0 if code == 0 else 100)
    assert probe("forecast", NOW, text(sent))[0]
    got = probe("signals", NOW)["weather"]
    assert (got["sky"], got["rain"]) == (sky, pytest.approx(rain))


def test_forecast_that_makes_no_sense(probe):
    probe("forecast", NOW, text(answer("forecast")))
    good = answer("forecast")
    spoiled = {
        "kelvin": ("temperature_2m", 286.2),
        "no temperature": ("temperature_2m", None),
        "words": ("temperature_2m", "mild"),
        "no code": ("weather_code", None),
        "unknown code": ("weather_code", 1234),
        "from yesterday": ("time", good["current"]["time"] - 86400),
    }
    for name, (key, value) in spoiled.items():
        bad = copy.deepcopy(good)
        bad["current"][key] = value
        nothing_changed(probe, lambda: probe("forecast", NOW, text(bad)))
        del bad["current"][key]
        if key != "time":
            nothing_changed(probe, lambda: probe("forecast", NOW, text(bad)))
    for bad in (b"", b"null", b"[]", b"{}", b"<html>502 Bad Gateway</html>", b'{"error":true,"reason":"Daily API request limit exceeded."}', text(good)[:-3]):
        nothing_changed(probe, lambda: probe("forecast", NOW, bad))


def test_forecast_with_holes(probe):
    """The weather now is kept when the hours cannot be trusted."""
    def hours(change):
        sent = answer("forecast")
        change(sent["hourly"])
        assert probe("forecast", NOW, text(sent))[0]
        return probe("signals", NOW)["weather"]

    first = 10  # the entry for this hour
    assert hours(lambda h: None)["has_hours"]
    assert not hours(lambda h: h["temperature_2m"].__setitem__(first + 5, None))["has_hours"]
    assert not hours(lambda h: h.pop("temperature_2m"))["has_hours"]
    assert not hours(lambda h: h.pop("time"))["has_hours"]
    assert not hours(lambda h: h.__setitem__("temperature_2m", h["temperature_2m"][: first + 23]))["has_hours"]
    # A day or more ago: nothing in it is still to come.
    assert not hours(lambda h: h.__setitem__("time", [t - 3 * 86400 for t in h["time"]]))["has_hours"]
    # Times as words, because the question was asked without timeformat=unixtime.
    assert not hours(lambda h: h.__setitem__("time", ["2026-12-28T00:00"] * 48))["has_hours"]
    # No chance of rain is known for this place: that is not a reason to drop the rest, or to promise a dry day.
    for change in (lambda h: h.pop("precipitation_probability"), lambda h: h.__setitem__("precipitation_probability", [None] * 48)):
        got = hours(change)
        assert got["has_hours"] and got["rains"] == [UNKNOWN] * 24


def test_only_what_is_missing_is_left_out(probe):
    sent = answer("forecast")
    del sent["hourly"], sent["current"]["cloud_cover"], sent["current"]["wind_speed_10m"], sent["utc_offset_seconds"]
    assert probe("forecast", NOW, text(sent)) == [1, 999]
    got = probe("signals", NOW)["weather"]
    assert (got["cloud"], got["wind"], got["has_hours"]) == (0, 0, 0)


@pytest.mark.parametrize("name, midnight, hours, before, after", [
    ("spring", (2027, 3, 14, 8), 23, -28800, -25200), ("autumn", (2026, 11, 1, 7), 25, -25200, -28800)])  # fmt: skip
def test_days_of_23_and_25_hours(probe, name, midnight, hours, before, after):
    """The hours stay one hour apart through a change of the clocks."""
    start = probe("unix", *midnight)
    now = start + 20 * 60
    sent = answer("forecast")
    sent["utc_offset_seconds"] = before
    sent["current"]["time"] = start
    sent["hourly"] = {"time": [start + i * HOUR for i in range(hours + 24)],
                      "temperature_2m": [40 + i for i in range(hours + 24)],
                      "precipitation_probability": list(range(hours + 24))}  # fmt: skip
    assert probe("forecast", now, text(sent)) == [1, before]
    got = probe("signals", now)["weather"]
    assert got["hours_from"] == start and got["temps"] == [40 + i for i in range(24)]
    # The last hour of that local day, on the clock of its own afternoon.
    assert probe("clock", start + (hours - 1) * HOUR, after, 0, 1)[1] == "11:00 PM"


def test_half_hour_zones(probe):
    """In India the local hours begin on the half hour of universal time."""
    sent = answer("forecast")
    sent["utc_offset_seconds"] = 19800
    sent["hourly"]["time"] = [t + 1800 for t in sent["hourly"]["time"]]
    assert probe("forecast", NOW, text(sent)) == [1, 19800]
    got = probe("signals", NOW)["weather"]
    assert got["has_hours"] and abs(got["hours_from"] - NOW) <= HOUR


def test_wrong_offsets_are_not_believed(probe):
    for offset in (86400, -99999, "west", None):
        sent = answer("forecast")
        sent["utc_offset_seconds"] = offset
        assert probe("forecast", NOW, text(sent)) == [1, 999]


# ---- The air ----


def test_air(probe):
    assert probe("air", NOW, text(answer("air")))
    got = probe("signals", NOW)["air"]
    assert got["ok"] and got["index"] == 38
    for bad in ({}, {"error": True, "reason": "x"}, {"current": {}}, {"current": {"us_aqi": None}}, {"current": {"us_aqi": -4}},
                {"current": {"us_aqi": 40, "time": NOW - 4 * HOUR}}):  # fmt: skip
        nothing_changed(probe, lambda: probe("air", NOW, text(bad)))


# ---- The tide ----


def test_tide_table(probe):
    assert probe("tides", text(answer("tides"))) == [1, 4]
    turns = answer("tides")["predictions"]
    times = [probe("iso", t["t"].encode()) for t in turns]
    # Between turns it moves the right way and never past them.
    for i, (start, end) in enumerate(zip(times, times[1:])):
        levels = []
        for step in range(20):
            now = start + (end - start) * step // 20
            assert probe("tide", now)
            got = probe("signals", now)["tide"]
            assert got["ok"] and got["next"] == end and got["next_high"] == (turns[i + 1]["type"] == "H")
            levels.append(got["level"])
        assert levels == sorted(levels, reverse=not got["rising"]) and got["rising"] == (turns[i + 1]["type"] == "H")
        assert -1 <= min(levels) and max(levels) <= 1
    probe("tide", times[0])
    assert probe("signals", times[0])["tide"]["level"] == -1  # the lowest of the table
    nothing_changed(probe, lambda: probe("tide", times[0] - 1))
    nothing_changed(probe, lambda: probe("tide", times[-1]))


def test_tides_that_cannot_be_used(probe):
    assert probe("tides", text(answer("tides"))) == [1, 4]
    for bad in (
        b'{"error": {"message":"No Predictions data was found. Please make sure the Datum input is valid."}}',
        b'{"predictions":[]}',
        b'{"predictions":null}',
        b'{"predictions":[{"t":"2026-12-28 03:25","v":"-0.8","type":"L"}]}',
        b'{"predictions":[{"t":"2026-12-28 03:25","v":"1"},{"t":"2026-12-28 03:31","v":"1"}]}',  # every six minutes, no turns
        b'{"predictions":[{"t":"soon","v":"1","type":"H"},{"t":null,"v":"1","type":"L"}]}',
        b'{"predictions":[{"t":"2026-12-28 03:25","v":"","type":"L"},{"t":"2026-12-28 10:22","type":"H"}]}',
    ):
        assert probe("tides", bad)[0] == 0
    assert probe("tide", NOW)  # the good table is still there


def test_long_and_untidy_tide_tables(probe):
    rows = [{"t": f"2026-12-{28 + i // 4} {i % 4 * 6:02}:00", "v": str(i % 2 * 5), "type": "LH"[i % 2]} for i in range(12)]
    rows = rows[:6] + rows[2:4] + rows[6:]  # two of them again, out of order
    assert probe("tides", text({"predictions": rows})) == [1, 12]
    rows = [{"t": f"2026-12-{1 + i // 4:02} {i % 4 * 6:02}:00", "v": str(i % 2 * 5), "type": "LH"[i % 2]} for i in range(60)]
    assert probe("tides", text({"predictions": rows})) == [1, 16]
    # Water that hardly moves is level, not a division by nothing.
    rows = [{"t": f"2026-12-28 {i * 6:02}:00", "v": "1.0", "type": "LH"[i % 2]} for i in range(4)]
    assert probe("tides", text({"predictions": rows})) == [1, 4]
    assert probe("tide", probe("unix", 2026, 12, 28, 9)) and probe("signals", NOW)["tide"]["level"] == 0


# ---- Warnings ----


def test_the_most_serious_warning(probe):
    """High surf and a statement are real; the tornado was called off, and the
    tsunami is a test."""
    assert probe("alerts", NOW, text(answer("alerts")))
    got = probe("signals", NOW)["alert"]
    assert (got["ok"], got["level"], got["text"]) == (1, 2, "High Wind Warning")
    assert got["until"] == probe("iso", b"2026-12-29T04:00:00-08:00")
    assert got["at"] == probe("iso", b"2026-12-28T04:05:00-08:00")


def one_alert(**changes):
    sent = answer("alerts")
    sent["features"] = sent["features"][1:2]
    sent["features"][0]["properties"].update(changes)
    return text(sent)


@pytest.mark.parametrize("changes, level", [
    ({"severity": "Extreme"}, 3), ({"severity": "Moderate"}, 1), ({"severity": "Minor"}, 1), ({"severity": "Unknown"}, 0),
    ({"messageType": "Update"}, 2), ({"messageType": "Cancel"}, 0), ({"status": "Exercise"}, 0), ({"status": "Draft"}, 0),
    ({"ends": "2026-12-28T10:39:00-08:00"}, 0), ({"ends": None}, 2), ({"ends": None, "expires": "2026-12-28T10:00:00-08:00"}, 0),
    ({"ends": None, "expires": None}, 0), ({"onset": "2026-12-28T20:00:00-08:00"}, 2), ({"onset": "2026-12-29T20:00:00-08:00"}, 0),
    ({"onset": None}, 2), ({"sent": None}, 2),
])  # fmt: skip
def test_what_counts_as_a_warning(probe, changes, level):
    assert probe("alerts", NOW, one_alert(**changes))
    assert probe("signals", NOW)["alert"]["level"] == level


def test_a_cancelled_warning_goes_away(probe):
    assert probe("alerts", NOW, one_alert(severity="Extreme")) and probe("signals", NOW)["alert"]["ok"]
    assert probe("alerts", NOW, one_alert(severity="Extreme", messageType="Cancel"))
    assert not probe("signals", NOW)["alert"]["ok"]
    assert probe("alerts", NOW, one_alert(severity="Extreme"))
    assert probe("alerts", NOW, b'{"type":"FeatureCollection","features":[]}')
    assert not probe("signals", NOW)["alert"]["ok"]


def test_an_error_does_not_clear_a_warning(probe):
    probe("alerts", NOW, one_alert())
    for bad in (b"", b"{}", b'{"title":"Forbidden","status":403,"detail":"User-Agent is required"}', b'{"features":null}', one_alert()[:-2]):
        nothing_changed(probe, lambda: probe("alerts", NOW, bad))


# ---- Quakes ----


def test_the_quake_that_was_felt(probe):
    """The great one is far away, the last was an hour ago, and the smallest
    was too small to feel where it was."""
    assert probe("quakes", NOW, *HOME, 0, text(answer("quakes")))
    got = probe("signals", NOW)["quake"]
    assert (got["ok"], got["magnitude"], got["place"]) == (1, 3.21, "Pacific Grove")
    assert got["away"] == 5 and got["at"] == NOW - 240 + 1
    probe("quakes", NOW, *HOME, 1, text(answer("quakes")))
    assert probe("signals", NOW)["quake"]["away"] == 8


def one_quake(lon=-121.85, lat=36.68, **changes):
    sent = answer("quakes")
    sent["features"] = sent["features"][1:2]
    sent["features"][0]["properties"].update(changes)
    sent["features"][0]["geometry"]["coordinates"] = [lon, lat, 6.4]
    return text(sent)


@pytest.mark.parametrize("magnitude, km, felt", [
    (2.4, 1, False), (2.6, 15, True), (2.6, 40, False), (4.0, 70, True), (4.0, 100, False), (5.5, 300, True), (7.0, 1000, True),
    (6.4, 8800, False)])  # fmt: skip
def test_big_and_far_or_small_and_near(probe, magnitude, km, felt):
    assert probe("quakes", NOW, *HOME, 1, one_quake(lat=HOME[0] + km / 111.19, lon=HOME[1], mag=magnitude))
    got = probe("signals", NOW)["quake"]
    assert bool(got["ok"]) == felt
    assert not felt or got["away"] == pytest.approx(km, abs=1)


def test_quakes_that_are_not_shown(probe):
    for body in (
        one_quake(time=(NOW - 601) * 1000),
        one_quake(time=(NOW + 3600) * 1000),
        one_quake(type="quarry blast"),
        one_quake(mag=None),
        one_quake(time=None),
        one_quake(lon=None),
        b'{"type":"FeatureCollection","metadata":{"count":0},"features":[]}',
        b"<!DOCTYPE HTML><title>503</title>",
    ):
        probe("quakes", NOW, *HOME, 0, body)
        assert probe("signals", NOW)["quake"]["at"] == 0


def test_a_quake_across_the_date_line(probe):
    """Fiji is a short way from Tonga, not once round the world."""
    assert probe("quakes", NOW, -17.8, 178.0, 1, one_quake(lon=-179.5, lat=-17.8, mag=5.5))
    assert probe("signals", NOW)["quake"]["away"] == pytest.approx(265, abs=3)


@pytest.mark.parametrize("place, short", [
    ("9 km NE of Pacific Grove, CA", "Pacific Grove"), ("Off the coast of Oregon", "Off the coast of Oregon"),
    ("Gulf of California", "Gulf of California"), ("142 km SSE of Hihifo, Tonga", "Hihifo"), ("3 km S of Guánica, Puerto Rico", "Guánica"),
    (None, "")])  # fmt: skip
def test_place_names(probe, place, short):
    assert probe("quakes", NOW, *HOME, 0, one_quake(place=place))
    assert probe("signals", NOW)["quake"]["place"] == short


def test_how_far_a_quake_is_felt(probe):
    assert probe("felt", 2.4) == 0
    radii = [probe("felt", m / 10) for m in range(25, 91)]
    assert radii == sorted(radii) and radii[0] == 20 and probe("felt", 4.5) == pytest.approx(125, abs=1)
