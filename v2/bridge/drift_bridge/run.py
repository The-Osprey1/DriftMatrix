"""Keeps the display told for as long as the computer is on."""

from __future__ import annotations

import logging
import sys
import threading
from functools import partial
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable

from drift_bridge import Missing, Trouble, notes, say_error
from drift_bridge.calendars import Calendars
from drift_bridge.computer import Computer
from drift_bridge.display import Display
from drift_bridge.media import Media
from drift_bridge.notifications import Notifications
from drift_bridge.sender import Sender
from drift_bridge.settings import Settings, load

log = logging.getLogger("drift_bridge")

GIVE_UP = 3  # failures in a row before what a source last said is taken back
KINDS = {"song": "media", "computer": "computer", "calendar": "event", "work": "note"}  # what each source tells


def sources(settings: Settings, pin: Path) -> dict[str, Callable[[], object]]:
    """What the settings ask for, by the name people know it by."""
    wanted: dict[str, Callable[[], object]] = {}
    if settings.media:
        wanted["song"] = Media
    if settings.computer:
        wanted["computer"] = Computer
    if settings.notifications:
        wanted["notifications"] = partial(Notifications, settings.notifications)
    if settings.calendars:
        wanted["calendar"] = partial(Calendars, settings.calendars)
    if settings.work:
        wanted["work"] = lambda: notes.Notes(pin, settings.work, notes.window())
    else:
        wanted["note"] = partial(notes.Notes, pin, (), None)
    return wanted


def follow(name: str, make: Callable[[], object], sender: Sender, stop: threading.Event) -> None:
    """Asks one source again and again. Each has its own thread, so a slow
    calendar never holds up the song."""
    try:
        source = make()
    except Missing as missing:
        log.warning(str(missing))
        return
    failures, said = 0, ""
    while not stop.is_set():
        try:
            sender.state(source.read())
            failures, trouble = 0, getattr(source, "trouble", "")
        except Exception as error:  # one bad moment must not end the source
            failures, trouble = failures + 1, f"The {name} cannot be read: {say_error(error)}"
            if failures == GIVE_UP:
                sender.state(dict.fromkeys(source.tells))
        if trouble and trouble != said:
            log.warning(trouble)
        said = trouble
        stop.wait(source.every)


def run(path: Path, stop: threading.Event) -> None:
    """Runs until told to stop, and starts afresh when the settings change."""
    told: set[str] = set()
    while not stop.is_set():
        changed = _changed(path)
        try:
            settings = load(path)
        except Trouble as trouble:
            log.warning(str(trouble))
            while _changed(path) == changed and not stop.wait(1):
                pass
            continue
        sender, enough = Sender(Display(settings.address, settings.key)), threading.Event()
        pin = notes.pinned_path(path)
        wanted = sources(settings, pin)
        # What was told by a source that is now switched off is taken back.
        keep = {KINDS.get(name) for name in wanted} | ({"note"} if pin.exists() else set())
        sender.state(dict.fromkeys(told - keep))
        threads = [threading.Thread(target=follow, args=(name, make, sender, enough), name=name, daemon=True)
                   for name, make in wanted.items()]
        log.info(f"Telling the display at {settings.address} about: {', '.join(wanted)}.")
        for thread in threads:
            thread.start()
        try:
            while not stop.wait(0.2) and _changed(path) == changed:
                sender.step()
        finally:
            told = sender.told()
            enough.set()
            for thread in threads:
                thread.join(2)


def _changed(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def keep_log(folder: Path) -> None:
    """A small file next to the settings, and the window if there is one. It
    never holds the key, a link, a song or the words of a notification."""
    folder.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [
        RotatingFileHandler(folder / "bridge.log", maxBytes=200_000, backupCount=1, encoding="utf-8")]
    if sys.stderr:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s", handlers=handlers)
    log.setLevel(logging.INFO)
