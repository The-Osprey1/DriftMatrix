"""Reads the one settings file."""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field, fields
from importlib import resources
from pathlib import Path
from urllib.parse import urlsplit

from drift_bridge import Trouble


@dataclass(frozen=True)
class Settings:
    address: str = "http://driftmatrix.local"
    key: str = field(default="", repr=False)
    media: bool = True
    computer: bool = True
    calendars: tuple[str, ...] = field(default=(), repr=False)
    notifications: tuple[str, ...] = ()
    work: tuple[str, ...] = ()


def folder() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home())) / "DriftMatrix"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "driftmatrix"


def default_path() -> Path:
    return folder() / "bridge.toml"


def load(path: Path) -> Settings:
    try:
        text = path.read_text("utf-8-sig")  # Notepad may put a marker in front
    except FileNotFoundError:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(resources.files("drift_bridge").joinpath("starter.toml").read_text("utf-8"), "utf-8")
        raise Trouble(f"There is now a settings file at {path}. Put the display's key in it.") from None
    except (OSError, UnicodeDecodeError) as error:
        raise Trouble(f"{path} cannot be read ({type(error).__name__}).") from None
    return parse(text, path.name)


def parse(text: str, name: str = "bridge.toml") -> Settings:
    try:
        found = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise Trouble(f"{name} has a mistake: {error}. Windows paths need 'single quotes'.") from None

    known = {f.name: f.default for f in fields(Settings)}
    for key, value in found.items():
        if key not in known:
            raise Trouble(f"{name}: there is no setting called {key!r}. The settings are: {', '.join(known)}.")
        if isinstance(known[key], tuple):
            if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
                raise Trouble(f'{name}: {key} must be a list of names or links, such as ["one", "two"].')
            found[key] = tuple(v.strip() for v in value)
        elif type(value) is not type(known[key]):
            raise Trouble(f"{name}: {key} must be " + ("true or false." if isinstance(known[key], bool) else "text in quotes."))

    settings = Settings(**found)
    try:
        where = urlsplit(settings.address)
        good = where.scheme == "http" and where.hostname and where.port != 0 and not where.path.strip("/") and not where.username
    except ValueError:  # half an address, or a port that is a word
        good = False
    if not good:
        raise Trouble(f'{name}: address must look like "http://driftmatrix.local".')
    if not settings.key:
        raise Trouble(f"{name}: put the display's key in it. The key is on the display's settings page.")
    if not re.fullmatch(r"[!-~]+", settings.key):
        raise Trouble(f"{name}: the key has a space or a strange letter in it.")
    return settings
