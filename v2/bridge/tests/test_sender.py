"""When the display is told, with a clock that the tests turn by hand."""

import logging

import pytest

from drift_bridge import signals
from drift_bridge.display import Away, Refused, WrongKey
from drift_bridge.sender import Sender


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


class Ear:
    """Takes the place of `Display` and keeps what it was told."""

    def __init__(self, clock):
        self.clock, self.heard, self.tries, self.trouble, self.dislikes = clock, [], [], None, set()

    def tell(self, batch):
        self.tries.append(self.clock.now)
        if self.trouble:
            raise self.trouble
        if self.dislikes & {s["type"] for s in batch}:
            raise Refused("No, thank you.")
        self.heard.append((self.clock.now, batch))

    def types(self):
        return [[s["type"] for s in batch] for _, batch in self.heard]


@pytest.fixture
def desk():
    clock = Clock()
    ear = Ear(clock)
    sender = Sender(ear, clock)

    def wait(seconds, step=0.25):
        for _ in range(round(seconds / step)):
            clock.now += step
            sender.step()

    return clock, ear, sender, wait


NOTE = signals.note("Budget 2027")
BUSY = {"type": "computer", "cpu": 40, "memory": 50}


def song(title="One More Time", position=10.0):
    return signals.media(title, "Daft Punk", position, 320)


def test_a_fact_is_told_at_once_and_repeated_within_a_minute(desk):
    clock, ear, sender, wait = desk
    sender.state({"computer": BUSY})
    wait(200)
    times = [t for t, _ in ear.heard]
    assert times[0] - 1000 <= 0.25
    assert len(times) == 4
    assert max(b - a for a, b in zip(times, times[1:])) <= 60


def test_nothing_is_ever_sent_faster_than_once_a_second(desk):
    clock, ear, sender, wait = desk
    for i in range(400):
        sender.state({"computer": BUSY | {"cpu": i % 100}, "message": signals.message(str(i))})
        clock.now += 0.05
        sender.step()
    gaps = [b - a for a, b in zip(ear.tries, ear.tries[1:])]
    assert len(gaps) >= 18 and min(gaps) >= 1 - 1e-6


def test_a_song_that_simply_plays_on_is_not_news_but_a_jump_is(desk):
    clock, ear, sender, wait = desk
    for second in range(30):
        sender.state({"media": song(position=10 + second)})
        wait(1)
    assert len(ear.heard) == 1
    sender.state({"media": song(position=200)})
    wait(1)
    assert len(ear.heard) == 2 and ear.heard[1][1][0]["position"] == pytest.approx(200, abs=1)


def test_a_repeated_song_says_where_it_has_got_to(desk):
    clock, ear, sender, wait = desk
    sender.state({"media": song(position=10)})
    wait(51)  # the source said nothing more meanwhile
    assert ear.heard[-1][1][0]["position"] == pytest.approx(60, abs=1.5)


def test_a_new_song_is_told_at_once(desk):
    clock, ear, sender, wait = desk
    sender.state({"media": song()})
    wait(2)
    sender.state({"media": song("Aerodynamic", 0)})
    wait(1)
    assert [b[0]["title"] for _, b in ear.heard] == ["One More Time", "Aerodynamic"]


def test_a_fact_that_ends_is_cleared_once(desk):
    clock, ear, sender, wait = desk
    sender.state({"media": song()})
    wait(2)
    sender.state({"media": None})
    wait(130)
    assert [b for _, b in ear.heard][1:] == [[{"type": "clear", "what": "media"}]]


def test_what_travels_together_goes_in_one_request(desk):
    clock, ear, sender, wait = desk
    sender.state({"computer": BUSY})
    wait(10)
    sender.state({"note": NOTE})
    wait(45)
    assert ear.types() == [["computer"], ["note"], ["computer", "note"]]


def test_a_message_is_shown_once(desk):
    clock, ear, sender, wait = desk
    sender.state({"message": signals.message("Dinner at seven?", "Ana")})
    wait(300)
    assert ear.types() == [["message"]]


def test_pauses_grow_while_the_display_is_away_and_only_the_present_is_told_after(desk, caplog):
    caplog.set_level(logging.INFO, "drift_bridge")
    clock, ear, sender, wait = desk
    sender.state({"note": NOTE})
    wait(2)
    ear.trouble = Away("The display does not answer.")
    sender.state({"message": signals.message("Old news")})
    for i in range(600):
        sender.state({"computer": BUSY | {"cpu": i % 100}})
        wait(1)
    gaps = [b - a for a, b in zip(ear.tries[1:], ear.tries[2:])]
    assert gaps[:6] == pytest.approx([2, 4, 8, 16, 32, 60], abs=0.3)
    assert max(gaps) <= 60.5
    ear.trouble, before = None, len(ear.heard)
    wait(61)
    told = [batch for _, batch in ear.heard[before:]]
    assert told[0] == [NOTE, BUSY | {"cpu": 99}]  # everything that is true, nothing that was
    assert [r.message for r in caplog.records] == [
        "The display does not answer. Trying again, less and less often.", "The display answers again."]


def test_a_message_survives_a_short_absence(desk):
    clock, ear, sender, wait = desk
    ear.trouble = Away("Away.")
    sender.state({"message": signals.message("Dinner at seven?")})
    wait(5)
    ear.trouble = None
    wait(20)
    assert ear.types() == [["message"]]


def test_a_wrong_key_is_said_once_and_hardly_tried_again(desk, caplog):
    clock, ear, sender, wait = desk
    ear.trouble = WrongKey("The display does not accept the key.")
    for i in range(1200):
        sender.state({"computer": BUSY | {"cpu": i % 100}})
        wait(1)
    assert len(caplog.records) == 1
    assert len(ear.tries) <= 5


def test_one_refused_fact_does_not_hold_up_the_others(desk, caplog):
    clock, ear, sender, wait = desk
    ear.dislikes = {"note"}
    sender.state({"note": NOTE, "computer": BUSY, "media": song()})
    wait(5)
    assert sorted(kind for batch in ear.types() for kind in batch) == ["computer", "media"]
    wait(300)
    assert len(caplog.records) == 1 and "note" in caplog.text and "Budget" not in caplog.text
    assert len(ear.tries) < 25  # and it is not offered again and again
    ear.dislikes = set()
    sender.state({"note": signals.note("Something else")})
    wait(2)
    assert ear.heard[-1][1][0]["text"] == "Something else"


def test_a_newer_message_takes_the_place_of_one_that_waits(desk):
    clock, ear, sender, wait = desk
    sender.state({"computer": BUSY})
    wait(0.25)
    sender.state({"message": signals.message("first")})
    sender.state({"message": signals.message("second")})
    wait(5)
    assert [s["text"] for _, b in ear.heard for s in b if s["type"] == "message"] == ["second"]


def test_a_song_from_before_the_computer_slept_is_not_told_again(desk):
    clock, ear, sender, wait = desk
    sender.state({"media": song(), "event": signals.event("Dentist", 2e9)})
    wait(2)
    clock.now += 8 * 3600
    wait(3)
    assert ear.types() == [["media", "event"], ["event"]]
    sender.state({"media": None})
    wait(3)
    assert ear.heard[-1][1] == [signals.clear("media")]
