"""The command line, small enough for a macro pad or a shortcut."""

from __future__ import annotations

import argparse
import json
import sys
import threading
from datetime import datetime
from pathlib import Path

from drift_bridge import Trouble, notes, say_error, signals
from drift_bridge.display import Display
from drift_bridge.settings import Settings, default_path, load


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="drift-bridge", description="Tells a DriftMatrix display what this computer knows.")
    parser.add_argument("--settings", type=Path, default=default_path(), help="another settings file")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    commands.add_parser("run", help="keep the display told, until stopped")
    commands.add_parser("check", help="try everything the settings ask for, and say what is missing")
    one = commands.add_parser("focus", help="focus 25 starts a dive, focus stop ends it")
    one.add_argument("minutes", help="how long, or stop")
    one.add_argument("--rest", action="store_true", help="a break instead of work")
    one = commands.add_parser("note", help="pin a note; without words, take it down")
    one.add_argument("words", nargs="*")
    one = commands.add_parser("message", help="show a message once")
    one.add_argument("words", nargs="+")
    one.add_argument("--from", dest="sender", default="", help="who it is from")
    one.add_argument("--colour", default="", help='such as "#7CE0FF"')
    one = commands.add_parser("turn", help="turn the knob: up to the sky, down to the sea floor")
    one.add_argument("way", choices=("up", "down"))
    one.add_argument("steps", nargs="?", type=int, default=1)
    commands.add_parser("press", help="press the knob: tell me more")
    commands.add_parser("hold", help="hold the knob: start or stop a dive")
    one = commands.add_parser("send", help="any signal: send quake magnitude=4.2 away=12 place=Salinas")
    one.add_argument("type", help="the type of signal, or a whole signal as JSON")
    one.add_argument("fields", nargs="*", metavar="name=value")
    return parser


# Fields that are words even when they look like a number: a book called 1984.
WORDS = {"title", "artist", "text", "from", "place", "name", "on", "what", "level", "sky", "colour"}


def as_signal(kind: str, fields: list[str]) -> dict | list:
    """name=value pairs, because quotes inside quotes are misery in a shortcut."""
    if kind.lstrip()[:1] in ("{", "["):
        try:
            return json.loads(" ".join([kind, *fields]))
        except ValueError:
            raise Trouble("That is not complete JSON.") from None
    signal: dict = {"type": kind}
    for pair in fields:
        name, equals, value = pair.partition("=")
        if not equals:
            raise Trouble(f"{pair!r} should look like name=value.")
        try:
            signal[name] = value if name in WORDS else json.loads(value)
        except ValueError:  # a plain word
            signal[name] = value
    return signal


def pin(path: Path, text: str) -> dict:
    """Keeps the note in a file too, for `run` to put back after the display
    has been switched off, and to leave alone when it pins one of its own."""
    if not text.strip():
        path.unlink(missing_ok=True)
        return signals.clear("note")
    note = signals.note(text)
    if not note["text"]:
        raise Trouble("The display has none of those letters. It can draw the ones of western Europe.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")
    return note


def do(args: argparse.Namespace, settings: Settings) -> None:
    display = Display(settings.address, settings.key)
    words = " ".join(getattr(args, "words", []))
    match args.command:
        case "turn":
            display.gesture("turn", args.steps if args.way == "down" else -args.steps)
        case "press" | "hold":
            display.gesture(args.command)
        case "focus" if args.minutes == "stop":
            display.tell([{"type": "focus", "stop": True}])
        case "focus":
            if not args.minutes.isdecimal():
                raise Trouble('Say how many minutes, as in "drift-bridge focus 25", or "focus stop".')
            display.tell([{"type": "focus", "minutes": int(args.minutes)} | ({"rest": True} if args.rest else {})])
        case "note":
            display.tell([pin(notes.pinned_path(args.settings), words)])
        case "message":
            display.tell([signals.message(words, args.sender, args.colour)])
        case "send":
            found = as_signal(args.type, args.fields)
            display.tell(found if isinstance(found, list) else [found])


def check(settings: Settings, path: Path) -> bool:
    """Reads everything once and shows it here. The display is only asked how
    it is; nothing is told to it."""
    from drift_bridge.run import sources

    good = True

    def line(name: str, words: str, fine: bool = True) -> None:
        nonlocal good
        good = good and fine
        print(f"{name:<14} {'' if fine else 'PROBLEM: '}{words}")

    line("settings", str(path))
    display = Display(settings.address, settings.key)
    try:
        line("display", f"{display.hello().get('name', 'something')} answers at {settings.address}")
        state = display.state()
        line("key", f"accepted; the display has been on for {_span(state.get('uptime', 0))}")
    except Trouble as trouble:
        line("display", str(trouble), False)
    for name, make in sources(settings, notes.pinned_path(path)).items():
        try:
            source = make()
            line(name, describe(source.read()))
            if trouble := getattr(source, "trouble", ""):
                line(name, trouble, False)
        except Exception as error:
            line(name, say_error(error), False)
    return good


def describe(facts: dict[str, dict | None]) -> str:
    fact = next((fact for fact in facts.values() if fact), None)
    if not fact:
        return "ready, nothing to tell right now"
    if "starts" in fact:
        fact = fact | {"starts": datetime.fromtimestamp(fact["starts"]).strftime("%A %H:%M")}
    return ", ".join(f"{name.replace('_', ' ')} {value}" for name, value in fact.items() if name != "type")


def _span(seconds: float) -> str:
    for unit, name in ((86400, "days"), (3600, "hours"), (60, "minutes")):
        if seconds >= 2 * unit:
            return f"{int(seconds // unit)} {name}"
    return f"{int(seconds)} seconds"


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "run":
            from drift_bridge.run import keep_log, run

            keep_log(args.settings.parent)
            run(args.settings, threading.Event())
            return 0
        settings = load(args.settings)
        if args.command == "check":
            return 0 if check(settings, args.settings) else 1
        do(args, settings)
        return 0
    except Trouble as trouble:
        print(trouble, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0


def background() -> int:
    return main(["run"])
