"""Every kind of signal in docs/protocol.md: what is taken, what is refused, and
how long it is believed."""

import json

import pytest

NOW = 1798483200
MINUTE, HOUR, DAY = 60, 3600, 86400
PACIFIC = -28800


@pytest.fixture
def send(probe):
    def send(kind, at=NOW, **fields):
        return bool(probe("signal", at, PACIFIC, json.dumps({"type": kind, **fields}, ensure_ascii=False).encode()))

    return send


@pytest.fixture
def heard(probe):
    return lambda kind, at=NOW: probe("signals", at)[kind]


def believed_until(heard, kind, start, latest):
    """The second at which a fact stops being believed."""
    low, high = start, latest
    assert heard(kind, low)["ok"] and not heard(kind, high)["ok"]
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if heard(kind, middle)["ok"] else (low, middle)
    return high - start


def test_the_example_in_the_protocol(probe, heard):
    assert probe("signal", NOW, PACIFIC, b'{"type":"focus","minutes":25}')
    assert heard("focus") == {"ok": 1, "started": NOW, "length": 1500, "rest": 0}


def test_not_a_signal(probe):
    before = probe("signals", NOW)
    for body in (b"", b"{}", b"[]", b"null", b'"message"', b'{"type":5}', b'{"type":"dance"}', b'{"type":"Message","text":"x"}', b'{"text":"hi"}',
                 b'[{"type":"note","text":"x"}]', b'{"type":"note","text":"x"} trailing', b'{"type":"note","text":"x"', b"\xff\xfe"):  # fmt: skip
        assert not probe("signal", NOW, PACIFIC, body), body
    assert probe("signals", NOW) == before


def test_message(send, heard):
    assert send("message", **{"from": "Ana", "text": "Dinner at seven?", "colour": "#7CE0FF"})
    assert heard("message") == {"at": NOW, "from": "Ana", "text": "Dinner at seven?", "colour": 0x7CE0FF}
    assert not send("message", **{"from": "Ana"}) and not send("message", text="") and not send("message", text=5)
    assert heard("message")["from"] == "Ana"
    assert send("message", text="hello") and heard("message")["from"] == "message"


@pytest.mark.parametrize("colour", ["7CE0FF", "#7CE0F", "#7CE0FFF", "#7CE0FG", "#0x12F", "#-1234", "# 1234", "blue", "", None, 7])
def test_colours_that_are_not(send, heard, colour):
    assert send("message", text="hello", colour=colour)
    assert heard("message")["colour"] == 0x5CC8FF


@pytest.mark.parametrize("letters", ["Dinner at seven? ", "Übermäßig größer ", "晩ご飯は七時です", "🍝🥗🍷", "aé€😀"])
@pytest.mark.parametrize("kind, field, room, extra", [
    ("message", "text", 79, {}), ("message", "from", 23, {"text": "x"}), ("media", "title", 95, {}), ("media", "artist", 95, {"title": "x"}),
    ("event", "title", 47, {"minutes": 5}), ("note", "text", 47, {}), ("alert", "text", 63, {"level": "advice"}),
    ("quake", "place", 39, {"magnitude": 4}), ("countdown", "name", 31, {"on": "2027-06-12"}),
])  # fmt: skip
def test_long_text_is_cut_between_letters(send, heard, letters, kind, field, room, extra):
    whole = letters * 40
    assert send(kind, **extra, **{field: whole})
    got = heard(kind)[field]
    assert whole.startswith(got)
    assert room - 3 <= len(got.encode()) <= room


def test_media(send, heard):
    song = {"playing": True, "title": "Clair de lune", "artist": "Debussy", "position": 60, "length": 300, "colours": ["#112233", "#445566"]}
    assert send("media", **song)
    got = heard("media")
    assert (got["title"], got["artist"], got["position"], got["length"]) == ("Clair de lune", "Debussy", 60, 300)
    assert got["colours"] == [0x112233, 0x445566]
    assert believed_until(heard, "media", NOW, NOW + DAY) == 240 + 20
    # A stream has no end; it is believed for a quarter of an hour at a time.
    assert send("media", title="Radio") and believed_until(heard, "media", NOW, NOW + DAY) == 900
    assert send("media", playing=False) and not heard("media")["ok"]
    assert not send("media", playing=True) and not send("media", artist="Debussy")
    assert send("media", title="x", position=-5, length=1e9) and heard("media")["position"] == 0 and heard("media")["length"] == DAY
    assert send("media", title="x", colours="red") and send("media", title="x", colours=[])


def test_event(send, heard):
    assert send("event", title="Dentist", minutes=25) and heard("event")["starts"] == NOW + 25 * MINUTE
    assert believed_until(heard, "event", NOW, NOW + DAY) == 30 * MINUTE
    assert send("event", title="Dentist", starts=NOW + HOUR) and heard("event")["starts"] == NOW + HOUR
    assert send("event", title="Dentist", starts=NOW - 301) and not heard("event")["ok"]
    assert not send("event", title="Dentist") and not send("event", minutes=5) and not send("event", title="x", minutes=-1)
    assert not send("event", title="x", starts="tomorrow") and not send("event", title="x", minutes=1e300)


def test_focus(send, heard):
    assert send("focus", minutes=25, rest=False)
    # A minute and a half to say well done.
    assert believed_until(heard, "focus", NOW, NOW + DAY) == 25 * MINUTE + 90
    assert send("focus", minutes=5, rest=True) and heard("focus")["rest"]
    for minutes in (0, 0.5, 241, -5, None, "long"):
        assert not send("focus", minutes=minutes), minutes
    assert heard("focus")["length"] == 300
    assert send("focus", stop=True) and not heard("focus")["ok"]


def test_note(send, heard):
    assert send("note", text="chapter four") and heard("note", NOW + 400 * DAY) == {"at": NOW, "text": "chapter four"}
    assert not send("note") and not send("note", text=None)
    assert send("note", text="") and heard("note")["at"] == 0


def test_alert(send, heard):
    for level, number in (("advice", 1), ("warning", 2), ("danger", 3)):
        assert send("alert", level=level, text="Smoke", minutes=30) and heard("alert")["level"] == number
        assert believed_until(heard, "alert", NOW, NOW + DAY) == 30 * MINUTE
    assert send("alert", level="danger", text="Smoke", until=NOW + 100) and believed_until(heard, "alert", NOW, NOW + DAY) == 100
    assert send("alert", level="danger", text="Smoke") and believed_until(heard, "alert", NOW, NOW + DAY) == HOUR
    assert not send("alert", level="loud", text="x") and not send("alert", level="danger") and not send("alert", text="x")
    assert heard("alert")["ok"]
    assert send("alert", level="none") and not heard("alert")["ok"]


def test_quake(send, heard):
    assert send("quake", magnitude=4.6, away=12, place="Pacific Grove")
    assert heard("quake")["magnitude"] == 4.6 and heard("quake")["away"] == 12
    assert believed_until(heard, "quake", NOW, NOW + DAY) == 10 * MINUTE
    for magnitude in (None, -1, 11, "big"):
        assert not send("quake", magnitude=magnitude)


def test_computer(send, heard):
    assert send("computer", cpu=47, gpu=82, memory=60, gpu_temp=71)
    assert believed_until(heard, "computer", NOW, NOW + DAY) == 90
    assert send("computer", cpu=12.9, gpu=400, memory=-3) and [heard("computer")[k] for k in ("cpu", "gpu", "memory", "gpu_temp")] == [12, 100, 0, 0]
    assert not send("computer", gpu=5) and not send("computer", cpu=101)


def test_weather(send, heard):
    hours = {"temps": list(range(40, 64)), "rains": list(range(0, 96, 4))}
    assert send("weather", temp=56.4, sky="rain", cloud=0.9, rain=0.5, wind=12, **hours)
    got = heard("weather")
    assert (got["temp"], got["sky"], got["cloud"], got["rain"], got["wind"]) == (56.4, 2, 0.9, 0.5, 12)
    assert got["has_hours"] and got["temps"] == hours["temps"] and got["rains"] == hours["rains"] and got["hours_from"] == NOW // HOUR * HOUR
    assert believed_until(heard, "weather", NOW, NOW + DAY) == 90 * MINUTE
    for number, sky in enumerate(["clear", "cloudy", "rain", "storm", "snow", "fog"]):
        assert send("weather", temp=50, sky=sky) and heard("weather")["sky"] == number
    assert not send("weather", sky="rain") and not send("weather", temp=1000)
    assert send("weather", temp=50, **{"temps": [50] * 23}) and not heard("weather")["has_hours"]
    assert send("weather", temp=50, temps=[500] * 24, rains=[-5, 200]) and heard("weather")["temps"] == [127] * 24
    assert heard("weather")["rains"][:3] == [0, 100, 255]  # 255: nobody said


def test_old_hours_do_not_pass_as_new(send, heard):
    """A sender may tell the weather now and leave the hours to the forecast,
    but not for ever."""
    assert send("weather", temp=50, temps=[50] * 24)
    assert send("weather", at=NOW + HOUR, temp=51) and heard("weather")["has_hours"]
    assert send("weather", at=NOW + 5 * HOUR, temp=52) and not heard("weather")["has_hours"]


def test_tide(send, heard):
    assert send("tide", level=-0.4, rising=True, next=NOW + HOUR, next_high=True)
    assert heard("tide") == {"ok": 1, "at": NOW, "level": -0.4, "rising": 1, "next": NOW + HOUR, "next_high": 1}
    assert believed_until(heard, "tide", NOW, NOW + DAY) == 45 * MINUTE
    assert not send("tide", level=3) and not send("tide")
    assert send("tide", level=0, next=1e300) and heard("tide")["next"] == 0


def test_air(send, heard):
    assert send("air", index=42) and heard("air")["index"] == 42
    assert believed_until(heard, "air", NOW, NOW + DAY) == 3 * HOUR
    assert not send("air") and not send("air", index=-1)


def test_countdown(probe, send, heard):
    assert send("countdown", name="Summer", on="2027-06-12")
    assert heard("countdown") == {"at": probe("unix", 2027, 6, 12) - PACIFIC, "name": "Summer"}
    for on in ("2027-02-29", "2027-02-30", "2027-13-01", "2027-6-12", "12/06/2027", "2027x06x12", "2027-06-12T00:00", "", None):
        assert not send("countdown", name="Summer", on=on), on
    assert not send("countdown", on="2027-06-12")


def test_clear(send, probe):
    probe("forget")
    empty = probe("signals", NOW)
    kinds = {
        "message": {"text": "x"}, "media": {"title": "x"}, "event": {"title": "x", "minutes": 5}, "focus": {"minutes": 5}, "note": {"text": "x"},
        "alert": {"level": "danger", "text": "x"}, "quake": {"magnitude": 5}, "computer": {"cpu": 5}, "weather": {"temp": 5}, "tide": {"level": 0},
        "air": {"index": 5}, "countdown": {"name": "x", "on": "2027-06-12"},
    }  # fmt: skip
    for kind, fields in kinds.items():
        assert send(kind, **fields) and probe("signals", NOW) != empty, kind
        assert send("clear", what=kind) and probe("signals", NOW) == empty, kind
    assert not send("clear") and not send("clear", what="everything")


def test_a_sender_with_a_wrong_clock(send, heard):
    """A fact cannot come from the future, or it would never go stale."""
    assert send("computer", cpu=5, at=NOW + DAY) and heard("computer")["at"] == NOW + DAY
    assert send("computer", cpu=5) and heard("computer")["at"] == NOW


def test_the_time_a_fact_was_true(probe, heard):
    probe("signal", NOW, PACIFIC, json.dumps({"type": "computer", "cpu": 5, "at": NOW - 80}).encode())
    assert believed_until(heard, "computer", NOW, NOW + DAY) == 10
    probe("signal", NOW, PACIFIC, json.dumps({"type": "computer", "cpu": 5, "at": NOW + DAY}).encode())
    assert heard("computer")["at"] == NOW


# Signals as their own first lines cut in half would show half a letter.
@pytest.mark.parametrize("text", ["abcdefghijklm", "abcdefghijé", "abcdefghij€", "abcdefghi€", "abcdefgh😀", "abcdefghij😀", "😀😀😀", "€€€€€", "ééééééé"])
def test_text_copied_into_a_small_space(probe, text):
    got = bytes.fromhex(probe("fit", text.encode()))
    assert len(got) <= 11 and text.startswith(got.decode())
