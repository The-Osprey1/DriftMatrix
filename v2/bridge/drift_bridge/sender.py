"""Decides when the display needs to hear something.

Sources say what is true as often as they like. The display is told when a
fact changes, and again before it would stop believing it. Only the newest
state is kept, so a display that was away hears how things are now and never
a queue of how they were.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from drift_bridge import signals
from drift_bridge.display import Away, Display, Refused, WrongKey

log = logging.getLogger("drift_bridge")

PACE = 1            # seconds between requests, at least
REPEAT = 50         # the protocol asks for 60; this leaves room for one lost try
MESSAGE_LIFE = 60   # a message that could not be delivered by then is old news
LONGEST_PAUSE = 60
WRONG_KEY_PAUSE = 300
SEEK = 3            # seconds a song may drift before it counts as a jump
SLEPT = 30          # seconds without a step: the computer was asleep

_NEVER = object()


def is_news(told_at: float, told: object, at: float, fact: dict | None) -> bool:
    if told is _NEVER or told is None or fact is None:
        return told is not fact
    moving = "position" in told and "position" in fact
    if moving and abs(fact["position"] - told["position"] - (at - told_at)) > SEEK:
        return True
    return {**told, "position": 0} != {**fact, "position": 0}


class Sender:
    def __init__(self, display: Display, clock: Callable[[], float] = time.monotonic) -> None:
        self._display, self._clock = display, clock
        self._lock = threading.Lock()
        self._facts: dict[str, tuple[float, dict | None]] = {}  # None: known not to be so
        self._message: tuple[float, dict] | None = None
        self._told: dict[str, tuple[float, dict | None]] = {}
        self._refused: dict[str, tuple[float, dict | None]] = {}
        self._next = 0.0
        self._stepped = clock()
        self._pause = 0.0
        self._one_by_one = False
        self._said = ""

    def state(self, facts: dict[str, dict | None]) -> None:
        """Called by the sources, from their own threads."""
        now = self._clock()
        with self._lock:
            for kind, fact in facts.items():
                if kind != "message":
                    self._facts[kind] = (now, fact)
                elif fact:  # shown once, and the display shows one at a time
                    self._message = (now, fact)

    def told(self) -> set[str]:
        """The kinds of fact that the display now has from here."""
        return {kind for kind, (_, fact) in self._told.items() if fact}

    def step(self) -> None:
        """Sends at most one request. Call it a few times a second."""
        now = self._clock()
        if now - self._stepped > SLEPT:
            self._forget(now - SLEPT)
        self._stepped = now
        if now < self._next:
            return
        batch = self._due(now)
        if not batch:
            return
        if self._one_by_one:
            batch = dict([next(iter(batch.items()))])
        pause = PACE
        try:
            self._display.tell([fact or signals.clear(kind) for kind, fact in batch.items()])
        except Refused as error:
            if len(batch) > 1:  # one bad entry spoils a list, so find out which
                self._one_by_one = True
            else:
                kind, fact = next(iter(batch.items()))
                self._say(f"The display did not take the {kind}: {error}")
                self._refused[kind] = now, fact  # not offered again until it changes
                self._deliver(batch)
        except WrongKey as error:
            self._say(str(error))
            pause = WRONG_KEY_PAUSE
        except Away as error:
            self._say(f"{error} Trying again, less and less often.")
            self._told.clear()  # it may come back having forgotten everything
            self._refused.clear()
            pause = self._pause = min(LONGEST_PAUSE, max(2, self._pause * 2))
        else:
            if self._pause:
                log.info("The display answers again.")
            self._pause = 0
            if not self._one_by_one:
                self._said = ""
            self._told |= {kind: (now, fact) for kind, fact in batch.items() if kind != "message"}
            self._deliver(batch)
        self._next = self._clock() + pause

    def _due(self, now: float) -> dict[str, dict | None]:
        with self._lock:
            facts, letter = dict(self._facts), self._message
            if letter and now - letter[0] > MESSAGE_LIFE:
                self._message = letter = None
        due, others = {}, {}
        for kind, (at, fact) in facts.items():
            if fact and "position" in fact:  # where the song has got to by now
                fact = fact | {"position": round(min(fact["length"], fact["position"] + now - at), 1)}
            if kind in self._refused and not is_news(*self._refused[kind], now, fact):
                continue
            told_at, told = self._told.get(kind, (0.0, _NEVER))
            if is_news(told_at, told, now, fact) or (fact and now - told_at >= REPEAT):
                due[kind] = fact
            elif fact and now - told_at >= REPEAT / 2:
                others[kind] = fact
        if letter:
            due["message"] = letter[1]
        if due:
            due |= others  # one request carries what would soon need its own
        else:
            self._one_by_one = False
        return due

    def _forget(self, before: float) -> None:
        """What changes by the second is not true any more after a sleep. Its
        source will say how things are now."""
        with self._lock:
            for kind in ("media", "computer"):
                if self._facts.get(kind, (before,))[0] < before:
                    del self._facts[kind]

    def _deliver(self, batch: dict[str, dict | None]) -> None:
        """A message is dealt with once, unless a newer one has taken its place."""
        with self._lock:
            if self._message and self._message[1] is batch.get("message"):
                self._message = None

    def _say(self, sentence: str) -> None:
        if sentence != self._said:
            log.warning(sentence)
            self._said = sentence
