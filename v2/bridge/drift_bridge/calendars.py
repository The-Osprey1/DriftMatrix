"""The next event, from calendar links or files.

Repeating events are worked out by the recurring-ical-events package, which
knows about moved, skipped and cancelled ones and about summer time. The link
to a private calendar is as good as a password, so it is never written down
anywhere, not even in an error.
"""

from __future__ import annotations

import http.client
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from drift_bridge import Missing, Trouble, say_error, signals

ASK_AGAIN = 300           # seconds between looks at a link
ASK_SOON = 15             # after a failed one, twice as long each time
STILL_TRYING = 3          # failures in a row that may just be a computer waking up
BELIEVED = 6 * 3600       # how long a calendar that cannot be reached is trusted
AHEAD = 36 * 3600         # the display speaks of an event 12 hours before it
UNFOLD_AGAIN = 12 * 3600  # so repeating events never run out
STAYS = 300               # an event is still the one to show for 5 minutes
LARGEST = 4 * 1024 * 1024


@dataclass(frozen=True, order=True)
class Event:
    starts: float
    title: str


def unfold(body: bytes, now: float) -> list[Event]:
    """Every event that starts between five minutes ago and a day and a half
    from now. All-day events have no moment to be on time for, and cancelled
    ones and those marked as free time are not appointments: all left out."""
    import icalendar
    import recurring_ical_events

    try:
        calendar = icalendar.Calendar.from_ical(body)
        _repair(calendar)
        first, last = now - STAYS, now + AHEAD
        # A day more on both sides: times without a zone are placed below.
        around = (datetime.fromtimestamp(t, timezone.utc) for t in (first - 86400, last + 86400))
        found = recurring_ical_events.of(calendar, skip_bad_series=True).between(*around)
    except Exception:  # whatever else it is, it is not a calendar we can read
        raise Trouble("A calendar could not be understood. Its link should end in .ics or be an \"iCal\" link.") from None

    events = set()
    for one in found:
        starts = one.decoded("DTSTART")
        if not isinstance(starts, datetime):
            continue
        if str(one.get("STATUS", "")).upper() == "CANCELLED" or str(one.get("TRANSP", "")).upper() == "TRANSPARENT":
            continue
        moment = starts.timestamp()  # a time without a zone means this computer's
        if first <= moment <= last:
            events.add(Event(moment, str(one.get("SUMMARY", ""))))
    return sorted(events)


def _repair(calendar: object) -> None:
    """Some services cancel one day of a series without saying when it would
    have started, which the unfolding cannot take. The day it stands in for
    is the answer. Anything else without a start is dropped."""
    for event in calendar.walk("VEVENT"):
        if "DTSTART" not in event and "RECURRENCE-ID" in event:
            event["DTSTART"] = event["RECURRENCE-ID"]
    calendar.subcomponents = [c for c in calendar.subcomponents if c.name != "VEVENT" or "DTSTART" in c]


def next_up(events: Iterable[Event], now: float) -> Event | None:
    """The event that has just begun, or else the next one."""
    current = [e for e in events if now - STAYS < e.starts]
    begun = [e for e in current if e.starts <= now]
    return max(begun) if begun else min(current, default=None)


class Calendar:
    """One link or file, asked again only when it is time to."""

    def __init__(self, link: str) -> None:
        self._link = "https" + link[6:] if link.lower().startswith("webcal:") else link
        self._body = b""
        self._events: list[Event] = []
        self._marks: dict[str, str] = {}  # lets the server answer "nothing new"
        self._asked = self._answered = self._unfolded = float("-inf")
        self._failures = 0
        self.trouble = ""

    def events(self, now: float) -> list[Event] | None:
        """What is coming, or None while that is not known yet."""
        if now - self._asked >= (min(ASK_AGAIN, ASK_SOON * 2 ** (self._failures - 1)) if self._failures else ASK_AGAIN):
            self._asked = now
            try:
                body, marks = self._fetch()
                if body != self._body or now - self._unfolded >= UNFOLD_AGAIN:
                    self._events, self._body, self._unfolded = unfold(body, now), body, now
                self._marks, self._answered, self._failures, self.trouble = marks, now, 0, ""
            except (Trouble, OSError, http.client.HTTPException, ValueError) as error:
                self._failures, self.trouble = self._failures + 1, _why(error)
        if now - self._answered > BELIEVED:
            return None if self._failures <= STILL_TRYING else []
        return self._events

    def _fetch(self) -> tuple[bytes, dict[str, str]]:
        marks: dict[str, str | None] = {}
        if self._link.lower().startswith(("http://", "https://")):
            request = urllib.request.Request(
                self._link, headers={"Accept": "text/calendar", "User-Agent": "drift-bridge"} | self._marks)
            try:
                with urllib.request.urlopen(request, timeout=10) as answer:
                    body = answer.read(LARGEST + 1)
                    marks = {"If-None-Match": answer.headers["ETag"], "If-Modified-Since": answer.headers["Last-Modified"]}
            except urllib.error.HTTPError as error:
                error.close()
                if error.code == 304:
                    return self._body, self._marks
                raise Trouble(f"A calendar link answered {error.code}. It may have been switched off.") from None
        else:
            body = Path(self._link).expanduser().read_bytes()
        if len(body) > LARGEST:
            raise Trouble("A calendar is too large to read.")
        return body, {name: value for name, value in marks.items() if value}


def _why(error: Exception) -> str:
    if isinstance(error, FileNotFoundError):
        return "A calendar file is not where the settings say."
    if isinstance(error, (OSError, http.client.HTTPException)):
        return "A calendar cannot be reached. Its last answer is used for up to six hours."
    return say_error(error)


class Calendars:
    every = 15.0
    tells = ("event",)

    def __init__(self, links: Iterable[str]) -> None:
        try:
            import icalendar  # noqa: F401
            import recurring_ical_events  # noqa: F401
        except ImportError:
            raise Missing("Calendars need two packages: pip install icalendar recurring-ical-events") from None
        self._calendars = [Calendar(link) for link in links]
        self.trouble = ""  # one calendar may fail while the others go on

    def read(self) -> dict[str, dict | None]:
        now = time.time()
        known = [c.events(now) for c in self._calendars]
        self.trouble = next((c.trouble for c in self._calendars if c.trouble), "")
        if None in known:
            return {}  # better to say nothing yet than that nothing is coming
        found = next_up(sorted(e for events in known for e in events), now)
        return {"event": signals.event(found.title, found.starts) if found else None}
