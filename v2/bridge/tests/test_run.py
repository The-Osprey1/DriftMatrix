"""The whole companion, with real threads, against the stand-in display."""

import logging
import threading
import time

import pytest
from fake_display import KEY, FakeDisplay
from fake_windows import Session, Windows

from drift_bridge import run as running
from drift_bridge import sender
from drift_bridge.notes import Glance


def until(true, seconds=8.0):
    end = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.02)


@pytest.fixture
def bridge(fake, tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    windows = Windows()
    windows.install(monkeypatch)
    path, stop, threads = tmp_path / "bridge.toml", threading.Event(), []

    def write(text=""):
        path.write_text(f'address = "{fake.address}"\nkey = "{KEY}"\ncomputer = false\n{text}', "utf-8")

    def start():
        threads.append(threading.Thread(target=running.run, args=(path, stop), daemon=True))
        threads[0].start()

    windows.write, windows.start, windows.path = write, start, path
    yield windows
    stop.set()
    for thread in threads:
        thread.join(5)
        assert not thread.is_alive()


def kinds(fake):
    return [s["type"] if s["type"] != "clear" else f"no {s['what']}" for s in fake.signals()]


def test_a_song_comes_and_goes(bridge, fake, monkeypatch):
    pytest.importorskip("PIL")
    monkeypatch.setattr("drift_bridge.media.PAUSE_GRACE", 0.5)
    bridge.current = Session("One More Time", "Daft Punk", position=5, end=320)
    bridge.write()
    bridge.start()
    until(lambda: "media" in kinds(fake))
    bridge.current = None
    until(lambda: kinds(fake)[-1] == "no media")
    assert len(fake.signals()) == 2


def test_the_display_goes_away_and_comes_back(bridge, fake, monkeypatch, caplog):
    pytest.importorskip("PIL")
    monkeypatch.setattr(sender, "LONGEST_PAUSE", 1)
    bridge.current = Session("One More Time", "Daft Punk", position=5, end=320)
    bridge.write()
    bridge.start()
    until(lambda: kinds(fake) == ["media"])
    fake.stop()
    bridge.current = Session("Aerodynamic", "Daft Punk", position=0, end=210)
    until(lambda: "less and less often" in caplog.text)
    again = FakeDisplay(fake.port)
    try:
        until(lambda: again.signals())
        assert [s["title"] for s in again.signals()] == ["Aerodynamic"]
        until(lambda: "answers again" in caplog.text)
    finally:
        again.stop()


def test_changed_settings_count_at_once(bridge, fake):
    bridge.write("media = false")
    bridge.start()
    time.sleep(0.5)
    assert not fake.requests
    bridge.path.with_name("note.txt").write_text("Call the plumber", "utf-8")
    until(lambda: kinds(fake) == ["note"])
    bridge.write("media = maybe")  # a mistake, while someone is typing
    time.sleep(0.5)
    bridge.write("media = false\n")
    until(lambda: kinds(fake) == ["note", "note"])


def test_what_a_broken_source_said_is_taken_back(bridge, fake, monkeypatch, caplog):
    pytest.importorskip("PIL")
    monkeypatch.setattr("drift_bridge.media.Media.every", 0.1)
    bridge.current = Session("One More Time", "Daft Punk", position=5, end=320)
    bridge.write()
    bridge.start()
    until(lambda: kinds(fake) == ["media"])
    bridge.current.about = None  # now every look fails
    until(lambda: kinds(fake) == ["media", "no media"])
    assert caplog.text.count("The song cannot be read") == 1


def test_the_log_holds_nothing_private(bridge, fake, caplog):
    pytest.importorskip("PIL")
    bridge.current = Session("Secret Song", "Secret Band", position=5, end=320)
    fake.refuses = {"media"}
    bridge.write('calendars = ["http://127.0.0.1:9/private-5ecret/basic.ics"]\n')
    bridge.path.with_name("note.txt").write_text("Secret note", "utf-8")
    bridge.start()
    until(lambda: "did not take the media" in caplog.text)
    fake.answer_with = 401
    bridge.path.with_name("note.txt").write_text("Secret note 2", "utf-8")
    until(lambda: "does not accept the key" in caplog.text)
    fake.stop()
    time.sleep(0.3)
    for private in (KEY, "Secret", "5ecret"):
        assert private not in caplog.text


def test_what_a_source_said_is_taken_back_when_it_is_switched_off(bridge, fake, monkeypatch):
    pytest.importorskip("PIL")
    monkeypatch.setattr("drift_bridge.notes.window", lambda: lambda: Glance("winword", "Private.docx - Word", idle[0]))
    monkeypatch.setattr("drift_bridge.notes.Notes.every", 0.05)
    idle = [0]
    bridge.current = Session("One More Time", "Daft Punk", position=5, end=320)
    bridge.write('work = ["Word"]')
    bridge.start()
    until(lambda: "media" in kinds(fake))
    idle[0] = 900
    until(lambda: "note" in kinds(fake))
    bridge.write("media = false\nwork = []  # changed")
    until(lambda: {"no media", "no note"} <= set(kinds(fake)))
