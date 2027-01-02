"""Real-world calendar files in miniature. The clock says Monday 4 January
2027, 08:00 in California, unless a test says otherwise."""

import http.server
import os
import threading
import time
from datetime import datetime, timezone

import pytest

pytest.importorskip("recurring_ical_events")

from drift_bridge import Trouble, calendars  # noqa: E402
from drift_bridge.calendars import AHEAD, Calendar, Calendars, Event, next_up, unfold  # noqa: E402


def utc(*when):
    return datetime(*when, tzinfo=timezone.utc).timestamp()


NOW = utc(2027, 1, 4, 16)


@pytest.fixture(autouse=True)
def california(monkeypatch):
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def ics(*events, head=""):
    body = "".join(f"BEGIN:VEVENT\n{event}\nEND:VEVENT\n" for event in events)
    return f"BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//test\n{head}{body}END:VCALENDAR\n".replace("\n", "\r\n").encode()


def named(body, now=NOW):
    return [(event.title, event.starts - now) for event in unfold(body, now)]


HOUR = 3600


def test_times_with_a_zone_in_universal_time_and_without_one():
    body = ics("UID:1\nSUMMARY:New York\nDTSTART;TZID=America/New_York:20270104T120000",
               "UID:2\nSUMMARY:Universal\nDTSTART:20270104T180000Z",
               "UID:3\nSUMMARY:Here\nDTSTART:20270104T110000",
               "UID:4\nSUMMARY:Outlook\nDTSTART;TZID=Pacific Standard Time:20270104T120000")
    assert named(body) == [("New York", HOUR), ("Universal", 2 * HOUR), ("Here", 3 * HOUR), ("Outlook", 4 * HOUR)]


def test_a_zone_that_only_the_file_explains():
    zone = ("BEGIN:VTIMEZONE\nTZID:Office\nBEGIN:STANDARD\nDTSTART:20001029T020000\nTZOFFSETFROM:-0600\n"
            "TZOFFSETTO:-0700\nTZNAME:X\nEND:STANDARD\nEND:VTIMEZONE\n")
    assert named(ics("UID:1\nSUMMARY:Call\nDTSTART;TZID=Office:20270104T100000", head=zone)) == [("Call", HOUR)]


def test_all_day_cancelled_and_free_time_are_not_appointments():
    body = ics("UID:1\nSUMMARY:Birthday\nDTSTART;VALUE=DATE:20270105",
               "UID:2\nSUMMARY:Called off\nDTSTART:20270104T170000Z\nSTATUS:CANCELLED",
               "UID:3\nSUMMARY:Maybe lunch\nDTSTART:20270104T180000Z\nTRANSP:TRANSPARENT",
               "UID:4\nSUMMARY:Dentist\nDTSTART:20270104T190000Z\nSTATUS:CONFIRMED")
    assert named(body) == [("Dentist", 3 * HOUR)]


WEEKLY = ("UID:a\nSUMMARY:Standup\nDTSTART;TZID=America/Los_Angeles:20261207T090000\nDURATION:PT15M\n"
          "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE")


def test_a_repeating_event_with_skipped_moved_and_cancelled_days():
    assert named(ics(WEEKLY)) == [("Standup", HOUR), ("Standup", 25 * HOUR)]
    skipped = ics(WEEKLY + "\nEXDATE;TZID=America/Los_Angeles:20270104T090000")
    assert named(skipped) == [("Standup", 25 * HOUR)]
    moved = ics(WEEKLY, "UID:a\nSUMMARY:Late standup\nRECURRENCE-ID;TZID=America/Los_Angeles:20270104T090000\n"
                        "DTSTART;TZID=America/Los_Angeles:20270104T113000")
    assert named(moved) == [("Late standup", 3.5 * HOUR), ("Standup", 25 * HOUR)]
    cancelled = ics(WEEKLY, "UID:a\nRECURRENCE-ID;TZID=America/Los_Angeles:20270104T090000\nSTATUS:CANCELLED")
    assert named(cancelled) == [("Standup", 25 * HOUR)]


def test_a_series_that_has_ended_is_over():
    assert named(ics(WEEKLY + ";UNTIL=20261231T000000Z")) == []
    assert named(ics(WEEKLY + ";COUNT=3")) == []


@pytest.mark.parametrize("now, starts", [
    (utc(2027, 3, 13, 16), utc(2027, 3, 13, 17)),  # Saturday, winter time: 9:00 is 17:00 universal
    (utc(2027, 3, 14, 15), utc(2027, 3, 14, 16)),  # Sunday, summer time began overnight
    (utc(2027, 11, 7, 16), utc(2027, 11, 7, 17)),  # and ended
])
def test_nine_in_the_morning_stays_nine_when_the_clocks_change(now, starts):
    daily = ics("UID:d\nSUMMARY:Walk\nDTSTART;TZID=America/Los_Angeles:20270101T090000\nRRULE:FREQ=DAILY")
    assert unfold(daily, now)[0].starts == starts
    floating = ics("UID:d\nSUMMARY:Walk\nDTSTART:20270101T090000\nRRULE:FREQ=DAILY")
    assert unfold(floating, now)[0].starts == starts


def test_one_broken_event_does_not_hide_the_rest():
    body = ics("UID:1\nSUMMARY:No start", "UID:2\nSUMMARY:Rubbish\nDTSTART:yesterday",
               "UID:3\nSUMMARY:Bad rule\nDTSTART:20270104T170000Z\nRRULE:FREQ=SOMETIMES",
               "UID:4\nSUMMARY:Fine\nDTSTART:20270104T180000Z")
    assert ("Fine", 2 * HOUR) in named(body)


@pytest.mark.parametrize("body", [b"", b"<html>Please sign in</html>", b"\xff\xfe\x00"])
def test_a_page_that_is_not_a_calendar_is_said_plainly(body):
    with pytest.raises(Trouble, match="could not be understood"):
        unfold(body, NOW)


def test_which_event_is_up():
    def up(*starts):
        found = next_up([Event(NOW + s, str(s)) for s in starts], NOW)
        return found and found.starts - NOW

    assert up() is None
    assert up(7200, 3600) == 3600
    assert up(-120, 600) == -120       # it has only just begun
    assert up(-120, -60, 600) == -60   # the later of two
    assert up(-400, 600) == 600        # five minutes in, the next one counts
    assert up(-400) is None


# ---- links -----------------------------------------------------------------

class Office:
    """A calendar service, with the private part of the link in its path."""

    def __init__(self):
        self.body, self.status, self.asked, office = ics(WEEKLY), 200, [], self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                office.asked.append(dict(self.headers))
                known = self.headers.get("If-None-Match") == f'"{hash(office.body)}"'
                self.send_response(304 if known and office.status == 200 else office.status)
                self.send_header("ETag", f'"{hash(office.body)}"')
                self.end_headers()
                if office.status == 200 and not known:
                    self.wfile.write(office.body)

            def log_message(self, *_):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        self.link = f"http://127.0.0.1:{self.server.server_port}/private-5ecret/basic.ics"


@pytest.fixture
def office(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    found = Office()
    yield found
    found.server.shutdown()
    found.server.server_close()


def test_a_link_is_asked_every_five_minutes_and_only_for_news(office):
    calendar = Calendar(office.link)
    for minute in range(11):
        assert len(calendar.events(NOW + 60 * minute)) == 2
    assert len(office.asked) == 3
    assert "If-None-Match" not in office.asked[0] and "If-None-Match" in office.asked[1]


def test_the_last_answer_is_trusted_for_six_hours(office):
    calendar = Calendar(office.link)
    calendar.events(NOW)
    office.status = 500
    assert calendar.events(NOW + HOUR) and "500" in calendar.trouble
    for minute in range(10):
        calendar.events(NOW + 6 * HOUR + minute * 60)
    assert calendar.events(NOW + 7 * HOUR) == []
    office.status = 200
    assert calendar.events(NOW + 8 * HOUR) and not calendar.trouble


def test_a_repeating_event_never_runs_out(office):
    calendar = Calendar(office.link)
    for hour in range(0, 24 * 15):
        now = NOW + hour * HOUR
        assert all(-AHEAD < e.starts - now < AHEAD for e in calendar.events(now))
    assert next_up(calendar.events(now), now).starts > now


def test_a_private_link_never_shows_up_in_words(office):
    for link, status in ((office.link, 404), (office.link.replace("http", "webcal"), 200),
                         ("http://127.0.0.1:9/private-5ecret/a.ics", 200), ("http://[bad/private-5ecret", 200),
                         ("/tmp/nowhere/private-5ecret.ics", 200)):
        office.status = status
        source = Calendars([link])
        assert source.read() == {}, "it may only be waking up"
        assert source.trouble and "5ecret" not in source.trouble


def test_the_next_event_of_all_calendars(office, tmp_path, monkeypatch):
    monkeypatch.setattr(calendars.time, "time", lambda: NOW)
    home = tmp_path / "home.ics"
    home.write_bytes(b"\xef\xbb\xbf" + ics("UID:9\nSUMMARY:School run\nDTSTART:20270104T081500"))
    source = Calendars([office.link, str(home)])
    assert source.read() == {"event": {"type": "event", "title": "School run", "starts": int(NOW) + 900}}
    os.remove(home)
    monkeypatch.setattr(calendars.time, "time", lambda: NOW + 1300)
    assert source.read()["event"]["title"] == "Standup" and "file" in source.trouble


def test_a_computer_that_wakes_before_its_network(office):
    calendar = Calendar(office.link)
    assert calendar.events(NOW)
    office.status = 503
    morning = NOW + 9 * HOUR
    assert calendar.events(morning) is None, "not known yet, which is not the same as nothing"
    office.status = 200
    assert calendar.events(morning + 15), "and it does not wait five minutes to ask again"


def test_a_calendar_that_is_gone_is_asked_less_and_less(office):
    office.status = 404
    calendar = Calendar(office.link)
    for second in range(0, HOUR, 5):
        found = calendar.events(NOW + second)
    assert found == [] and len(office.asked) < 18
