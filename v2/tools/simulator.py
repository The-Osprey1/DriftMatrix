"""A DriftMatrix without the hardware, for building things that talk to one.

The pictures come from the real engine, compiled for this computer. The web
side follows v2/docs/protocol.md, and answers this computer only.

    python v2/tools/simulator.py                    an ordinary day
    python v2/tools/simulator.py --setup            fresh out of the box
    python v2/tools/simulator.py --now 2027-06-12T18:30 --speed 60

The weather, tides, sensors and Wi-Fi are made up: during setup every network
lets the display in, unless the password is "wrong password". Nothing is
saved, and nothing outside this computer is contacted. It needs a C++
compiler; CXX chooses one, and GEN chooses another folder of compiled art, as
in v2/sim/build.sh.
"""

from __future__ import annotations

import argparse
import copy
import ctypes
import hashlib
import hmac
import io
import json
import math
import os
import re
import secrets
import shutil
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "firmware" / "main" / "web" / "index.html"
VERSION = "2.0.0"
KEY = "6FQ2-9KTM-XW4B"  # the example in the protocol, so its commands work here
LETTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"  # none that look alike
WIDTH, HEIGHT = 128, 32
FRAMES = 30  # a second
MOST_BODY, MOST_IMAGE, MOST_SIGNALS = 4096, 8 << 20, 16
AWAY = 3  # seconds to start again, or to join a network
STORIES = "idle welcome media event focus message quake alert notice".split()
PLACES = "moon sky shore reef deep".split()
TESTS = "none panels white dark off".split()
CHIPS = "plain fm6126a icn2038s mbi5124 dp3246".split()
MOST_ROWS = 30  # of history in one answer
NETWORKS = [
    {"ssid": "Home", "signal": -55, "locked": True},
    {"ssid": "Lighthouse", "signal": -63, "locked": True},
    {"ssid": "Cafe downstairs", "signal": -79, "locked": False},
    {"ssid": "<b>Harbour & Sons</b>", "signal": -88, "locked": True},
]
SETTINGS = {
    "name": "driftmatrix", "lat": 36.62, "lon": -121.9, "zone": "PST8PDT,M3.2.0,M11.1.0",
    "metric": False, "clock24": False, "still": False, "wander": 1, "festive": True,
    "quiet": {"on": True, "from": "21:30", "to": "07:00", "dark": True},
    "brightness": 1.0, "tide_station": "9413450", "alerts": True, "quakes": True,
    "panels": {"turned": True, "swapped": False, "chip": "plain"},
    "wifi": {"ssid": "Home", "password_set": True},
}
# A mild day in Monterey, from midnight.
TEMPS = [52, 51, 51, 50, 50, 49, 50, 52, 55, 59, 62, 64, 66, 67, 66, 64, 61, 58, 56, 55, 54, 53, 53, 52]
HALF_TIDE = 22350  # seconds between high and low water


class Problem(Exception):
    """An answer that is not a success, in a sentence a person can act on."""

    def __init__(self, status: int, words: str) -> None:
        super().__init__(words)
        self.status = status


# ---------------------------------------------------------------- the engine

def build_engine() -> Path:
    """Compile the engine once for each version of its source."""
    gen = Path(os.environ.get("GEN") or ROOT / "core" / "gen")
    sources = [*sorted((ROOT / "core" / "src").glob("*.cpp")), gen / "art.cpp", Path(__file__).with_name("simulator_shim.cpp")]
    headers = [*sorted((ROOT / "core" / "include" / "drift").glob("*.h")), gen / "art.h"]
    compiler = next(filter(None, map(shutil.which, filter(None, [os.environ.get("CXX"), "c++", "g++", "clang++"]))), None)
    if not compiler:
        raise SystemExit("The simulator needs a C++ compiler. Install g++ or clang++, or set CXX to one.")
    command = [compiler, "-std=c++17", "-O2", "-shared", f"-I{ROOT / 'core' / 'include'}", f"-I{gen}"]
    command += ["-static"] if sys.platform == "win32" else ["-fPIC"]

    mark = hashlib.sha256(" ".join(command).encode())
    for path in sources + headers:
        mark.update(path.read_bytes())
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "driftmatrix"
    library = cache / f"engine-{mark.hexdigest()[:16]}{'.dll' if sys.platform == 'win32' else '.so'}"
    if not library.exists():
        cache.mkdir(parents=True, exist_ok=True)
        fresh = library.with_name(f"{os.getpid()}-{library.name}")
        subprocess.run([*command, *map(str, sources), "-o", str(fresh)], check=True)
        fresh.replace(library)
    return library


def load_engine() -> ctypes.CDLL:
    lib = ctypes.CDLL(str(build_engine()))
    display, real, number, truth, text = ctypes.c_void_p, ctypes.c_float, ctypes.c_int, ctypes.c_bool, ctypes.c_char_p
    for name, gives, *takes in [
        ("new", display, ctypes.c_double),
        ("free", None, display),
        ("frame", None, display, ctypes.c_double, real, ctypes.c_void_p),
        ("signals", truth, display, ctypes.POINTER(text), number, ctypes.c_double),
        ("turn", None, display, number),
        ("press", None, display),
        ("hold", None, display),
        ("near", None, display, truth),
        ("lux", None, display, real),
        ("notice", None, display, text, text),
        ("test_card", None, ctypes.c_double, ctypes.c_void_p),
        ("brightness", real, display),
        ("story", number, display),
        ("place", number, display),
        ("quiet", truth, display),
        ("diving", truth, display),
        ("offset", None, display, number),
        ("place_and_units", None, display, real, real, truth, truth),
        ("manner", None, display, truth, number, truth),
        ("quiet_hours", None, display, number, number, truth),
    ]:
        function = getattr(lib, f"drift_{name}")
        function.restype, function.argtypes = gives, takes
    return lib


# -------------------------------------------------------------- the settings

def posix_zone(text: str) -> ZoneInfo:
    """The clock rules in a line such as "PST8PDT,M3.2.0,M11.1.0".

    Python only reads such lines at the end of a time zone file, so this makes
    the smallest file that can hold one.
    """
    if not re.fullmatch(r"[A-Za-z0-9<>+\-:,./]{3,48}", text):
        raise ValueError("not a POSIX time zone")
    head = struct.Struct(">4sc15x6l")
    file = head.pack(b"TZif", b"2", 0, 0, 0, 0, 0, 0) + head.pack(b"TZif", b"2", 0, 0, 0, 0, 1, 4)
    return ZoneInfo.from_file(io.BytesIO(file + struct.pack(">lbb", 0, 0, 0) + b"UTC\0\n" + text.encode() + b"\n"))


def _is(value: object, kind: type) -> bool:
    return isinstance(value, kind) and (kind is bool or not isinstance(value, bool))


def _between(low: float, high: float):
    return lambda v: _is(v, (int, float)) and low <= v <= high


def _zone(v: object) -> bool:
    try:
        return v == "" or isinstance(v, str) and bool(posix_zone(v))
    except ValueError:
        return False


def _switch(v: object) -> bool:
    return _is(v, bool)


def _time(v: object) -> bool:
    return isinstance(v, str) and bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v))


# What each setting may be, and what to say when it is something else.
RULES = {
    "name": (lambda v: isinstance(v, str) and bool(re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,22}[a-z0-9])?", v)),
             "The name can use small letters, digits and hyphens, up to 24."),
    "lat": (_between(-90, 90), "Latitude goes from -90 to 90."),
    "lon": (_between(-180, 180), "Longitude goes from -180 to 180."),
    "zone": (_zone, "That time zone is not one the clock can follow. Send one like PST8PDT,M3.2.0,M11.1.0, or nothing."),
    "metric": (_switch, "metric is true or false."),
    "clock24": (_switch, "clock24 is true or false."),
    "still": (_switch, "still is true or false."),
    "wander": (lambda v: _is(v, int) and 0 <= v <= 2, "wander is 0, 1 or 2."),
    "festive": (_switch, "festive is true or false."),
    "brightness": (_between(0.05, 1), "Brightness goes from 0.05 to 1."),
    "tide_station": (lambda v: isinstance(v, str) and bool(re.fullmatch(r"(\d{7})?", v)),
                     "A tide station is a number of 7 digits, such as 9413450, or nothing."),
    "alerts": (_switch, "alerts is true or false."),
    "quakes": (_switch, "quakes is true or false."),
    "quiet": {
        "on": (_switch, "quiet.on is true or false."),
        "from": (_time, "Quiet hours start at a time such as 21:30."),
        "to": (_time, "Quiet hours end at a time such as 07:00."),
        "dark": (_switch, "quiet.dark is true or false."),
    },
    "panels": {
        "turned": (_switch, "panels.turned is true or false."),
        "swapped": (_switch, "panels.swapped is true or false."),
        "chip": (lambda v: v in CHIPS, "The panel chip is plain, fm6126a, icn2038s, mbi5124 or dp3246."),
    },
    "wifi": {
        "ssid": (lambda v: isinstance(v, str) and 1 <= len(v.encode()) <= 32, "A network name has 1 to 32 letters."),
        "password": (lambda v: isinstance(v, str) and (not v or 8 <= len(v.encode()) <= 63),
                     "A Wi-Fi password has at least 8 letters."),
        "password_set": (_switch, "password_set is true or false."),
    },
}


def merge(old: dict, new: object, rules: dict = RULES) -> dict:
    """The old settings with the new ones laid over them, or a Problem."""
    if not isinstance(new, dict):
        raise Problem(400, "Settings are a JSON object.")
    out = dict(old)
    for name, value in new.items():
        rule = rules.get(name)
        if rule is None:
            raise Problem(400, f"There is no setting called {name}.")
        if isinstance(rule, dict):
            out[name] = merge(old[name], value, rule)
        elif not rule[0](value):
            raise Problem(400, rule[1])
        else:
            out[name] = value
    return out


# --------------------------------------------------------------- the display

class Simulator:
    """One display: the engine, its settings, and a thread that keeps it moving."""

    def __init__(self, *, now: float | None = None, speed: float = 1, setup: bool = False, key: str = KEY) -> None:
        self.lib = load_engine()
        self.lock = threading.RLock()
        self.settings = copy.deepcopy(SETTINGS)
        self.password = "" if setup else "a made-up password"
        self.trouble = ""  # why the last network did not work
        self.key, self.setup, self.speed = key, setup, speed
        self.placed = not setup  # until then it does not know where it lives
        if setup:
            self.settings.update(wifi={"ssid": "", "password_set": False}, tide_station="")
        self.began_at, self.clock_from = time.monotonic(), time.time() if now is None else now
        self.picture = bytes(WIDTH * HEIGHT * 3)
        self.display = None
        self.starts = 0
        self.start("power")
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def now(self) -> float:
        return self.clock_from + (time.monotonic() - self.began_at) * self.speed

    def start(self, reason: str) -> None:
        """Begin again, as after a power cut: settings stay, facts are gone."""
        with self.lock:
            if self.display:
                self.lib.drift_free(self.display)
            self.started, self.reset = self.now(), reason
            self.display = ctypes.c_void_p(self.lib.drift_new(self.started))
            self.told: set[str] = set()  # facts someone else looks after
            self.sampled = -math.inf
            self.lux = 180.0
            self.starts += 1
            self.test, self.test_until = "none", 0.0
            self.rows: list[list] = []  # of history, one a minute
            self.slowest, self.rate = 0.0, float(FRAMES)
            self.join_at = self.away_until = 0.0
            self.use_settings()
            if self.setup:
                self.lib.drift_notice(self.display, b"wi-fi DriftMatrix", b"password 12345678")
            for _ in range(60):
                self.lib.drift_lux(self.display, self.lux)
            self.lib.drift_near(self.display, True)

    def use_settings(self) -> None:
        s, quiet = self.settings, self.settings["quiet"]
        # A real one without a rule asks the weather service; here the Sun decides.
        self.zone = posix_zone(s["zone"]) if s["zone"] else timezone(timedelta(hours=round(s["lon"] / 15)))
        minutes = [int(quiet[k][:2]) * 60 + int(quiet[k][3:]) if quiet["on"] else 0 for k in ("from", "to")]
        self.lib.drift_place_and_units(self.display, s["lat"], s["lon"], s["metric"], s["clock24"])
        self.lib.drift_manner(self.display, s["still"], s["wander"], s["festive"])
        self.lib.drift_quiet_hours(self.display, *minutes, quiet["dark"])
        self.set_offset()

    def set_offset(self) -> None:
        offset = datetime.fromtimestamp(self.now(), self.zone).utcoffset()
        self.lib.drift_offset(self.display, int(offset.total_seconds()))

    def run(self) -> None:
        last = time.monotonic()
        picture = ctypes.create_string_buffer(WIDTH * HEIGHT * 3)
        while not self.stopping.wait(max(0.0, last + 1 / FRAMES - time.monotonic())):
            tick = time.monotonic()
            passed, last = tick - last, tick
            with self.lock:
                now = self.now()
                if self.away_until:
                    if tick < self.away_until:
                        continue
                    self.start("restart")
                if self.join_at and tick >= self.join_at:
                    self.join()
                self.set_offset()
                if not self.setup and now - self.sampled > 600:
                    self.sample(now)
                self.lib.drift_lux(self.display, self.lux)
                self.lib.drift_frame(self.display, now, passed, picture)
                if tick > self.test_until:
                    self.test = "none"
                if self.test == "panels":
                    self.lib.drift_test_card(tick, picture)
                self.picture = picture.raw if self.test in ("none", "panels") else bytes([255 * (self.test == "white")]) * len(self.picture)
                if now - self.started >= (len(self.rows) + 1) * 60:
                    self.rows.append(self.row(now))
                self.slowest = max(self.slowest * 0.999, (time.monotonic() - tick) * 1000)
                self.rate += (1 / max(passed, 1e-3) - self.rate) * 0.05

    def join(self) -> None:
        """The end of setup, or another try at it."""
        self.join_at = 0.0
        if self.password == "wrong password":
            self.trouble = "That password did not work."
            self.lib.drift_notice(self.display, b"wi-fi", self.trouble.encode())
        else:
            self.setup = False
            self.lib.drift_notice(self.display, b"", b"")

    def sample(self, now: float) -> None:
        """Made-up weather and tides, unless someone sends their own."""
        self.sampled = now
        hour = datetime.fromtimestamp(now, self.zone).hour
        warm = lambda f: round((f - 32) / 1.8) if self.settings["metric"] else f
        temps = [warm(TEMPS[(hour + i) % 24]) for i in range(24)]
        turn = (math.ceil(now / HALF_TIDE - 0.5) + 0.5) * HALF_TIDE
        facts = [
            {"type": "weather", "temp": temps[0], "sky": "clear", "cloud": 0.4, "wind": 9, "temps": temps,
             "rains": [55 if i in (9, 10, 11) else 4 for i in range(24)]},
            {"type": "tide", "level": math.sin(now / HALF_TIDE * math.pi), "rising": math.cos(now / HALF_TIDE * math.pi) > 0,
             "next": turn, "next_high": math.sin(turn / HALF_TIDE * math.pi) > 0},
            {"type": "air", "index": 38},
        ]
        if not self.settings["tide_station"]:
            facts.pop(1)
        self.signal([f for f in facts if f["type"] not in self.told])

    def row(self, now: float) -> list:
        """What GET /history tells about this minute. The memory is made up."""
        return [int(now - self.started), int(now), 143000, 121000, 65000, 14_000_000, round(self.rate, 1), round(self.slowest, 1),
                -61, 1, round(self.light() * 100)]

    def light(self) -> float:
        if self.test != "none":
            return float(self.test in ("panels", "white"))
        return self.lib.drift_brightness(self.display) * self.settings["brightness"]

    def signal(self, facts: list) -> bool:
        with self.lock:
            texts = (ctypes.c_char_p * len(facts))(*(json.dumps(f).encode() for f in facts))
            return self.lib.drift_signals(self.display, texts, len(facts), self.now())

    def change(self, new: dict) -> dict:
        """Apply a PUT /settings; returns them, and the key when it is new."""
        with self.lock:
            new = dict(new)
            fresh = new.pop("new_key", False)
            if not _is(fresh, bool):
                raise Problem(400, "new_key is true or left out.")
            if self.setup and not (isinstance(new.get("wifi"), dict) and new["wifi"].get("ssid")):
                raise Problem(400, "Choose a Wi-Fi network first.")
            if ("lat" in new) != ("lon" in new):
                raise Problem(400, "Send the latitude and the longitude together.")
            merged = merge(self.settings, new)
            wifi = merged["wifi"]
            if "wifi" in new:
                self.password = new["wifi"].get("password", self.password)
            if merged["panels"]["chip"] != self.settings["panels"]["chip"]:
                self.restart()
            self.settings = {**merged, "wifi": {"ssid": wifi["ssid"], "password_set": bool(self.password)}}
            self.placed = self.placed or "lat" in new
            self.use_settings()
            self.sampled = -math.inf  # units or place may have changed
            if fresh:
                self.key = "-".join("".join(secrets.choice(LETTERS) for _ in range(4)) for _ in range(3))
            if self.setup:
                self.trouble = ""
                self.lib.drift_notice(self.display, b"wi-fi", b"trying to join")
                self.join_at = time.monotonic() + AWAY
            return {**self.known(), "key": self.key} if fresh or self.setup else self.known()

    def known(self) -> dict:
        """The settings, without a place before someone has chosen one."""
        return {name: v for name, v in self.settings.items() if self.placed or name not in ("lat", "lon")}

    def gesture(self, do: str, steps: int) -> None:
        with self.lock:
            if do == "turn":
                self.lib.drift_turn(self.display, steps)
            else:
                getattr(self.lib, f"drift_{do}")(self.display)

    def restart(self) -> None:
        with self.lock:
            self.away_until = time.monotonic() + AWAY

    def state(self) -> dict:
        with self.lock:
            now = self.now()
            feeds = ["weather", "air"] + [name for name in ("alerts", "quakes") if self.settings[name]]
            feeds += ["tides"] if self.settings["tide_station"] else []
            answered = {"age": int(now - self.sampled)} if self.sampled > 0 else {}
            return {
                "name": self.settings["name"], "version": VERSION, "board": "simulator",
                "uptime": int(now - self.started), "reset": self.reset, "time": int(now), "clock": "network",
                "story": STORIES[self.lib.drift_story(self.display)], "place": PLACES[self.lib.drift_place(self.display)],
                "brightness": round(self.light(), 3), **({"test": self.test} if self.test != "none" else {}),
                "starts": {"all": self.starts, "bad": 0, "last_bad": ""},
                "diving": self.lib.drift_diving(self.display), "quiet": self.lib.drift_quiet(self.display),
                "frames": {"rate": round(self.rate, 1), "slowest_ms": round(self.slowest, 1)},
                "wifi": {"signal": -61, "joins": 1},
                "memory": {"free": 143000, "least": 121000, "largest": 65000, "outside": 14_000_000},
                "room": {"temp": 21.8 if self.settings["metric"] else 71.2, "humidity": 41, "light": round(self.lux), "someone": True},
                "senses": {"knob": True, "light": True, "presence": True, "climate": True, "clock": True},
                "feeds": {name: {**answered, "tries": 0, "error": ""} for name in feeds},
            }

    def stop(self) -> None:
        self.stopping.set()
        self.thread.join()
        self.lib.drift_free(self.display)


# -------------------------------------------------------------- the web side

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    sim: Simulator
    OPEN = {"GET /", "GET /hello", "GET /view"}
    ANSWERS = {
        "GET /": "page", "GET /hello": "hello", "GET /view": "view", "GET /networks": "networks",
        "GET /state": "state", "GET /screen": "screen", "GET /settings": "settings", "PUT /settings": "change",
        "POST /signal": "signal", "POST /gesture": "gesture", "GET /history": "history", "POST /test": "test", "POST /update": "update", "POST /restart": "restart",
    }

    def answer(self) -> None:
        if time.monotonic() < self.sim.away_until:
            self.close_connection = True  # starting again: nobody is home
            return
        self.body = b""
        try:
            path = self.path.split("?")[0]
            request = f"{self.command} {path}"
            self.read_body(MOST_IMAGE if request == "POST /update" else MOST_BODY)
            if not self.called_by_name():
                raise Problem(403, "Use the address that the display shows, or its name ending in .local.")
            name = self.ANSWERS.get(request)
            if not self.sim.setup and request not in self.OPEN and not self.has_key():
                raise Problem(401, "This needs the display's key.")
            if not name:
                known = any(r.endswith(f" {path}") for r in self.ANSWERS)
                raise Problem(405 if known else 404, f"{path} does not do that." if known else f"There is nothing at {path}.")
            getattr(self, name)()
        except Problem as problem:
            self.reply(problem.status, {"error": str(problem)})
        except ConnectionError:
            self.close_connection = True

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = answer

    def read_body(self, most: int) -> None:
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            raise Problem(411, "Send the whole body at once, with its length.")
        size = self.headers.get("Content-Length", "0")
        if not size.isdecimal():
            self.close_connection = True
            raise Problem(400, "The length of the body is not a number.")
        if int(size) > most:
            self.close_connection = True
            self.rfile.read(min(int(size), 1 << 20))  # so the sender is listening when the answer comes
            raise Problem(413, f"That is too long. The most is {most:,} bytes.")
        self.body = self.rfile.read(int(size))

    def called_by_name(self) -> bool:
        """Not under the name of some other site, whose page made a browser ask."""
        host = self.headers.get("Host", "").rsplit(":", 1)[0].lower()
        return host in (f"{self.sim.settings['name']}.local", "127.0.0.1", "localhost")

    def has_key(self) -> bool:
        given = self.headers.get("Authorization", "")
        return hmac.compare_digest(given.encode(), f"Bearer {self.sim.key}".encode())

    def json(self) -> object:
        def refuse(word: str) -> None:
            raise ValueError(word)
        try:
            return json.loads(self.body, parse_constant=refuse)
        except (ValueError, RecursionError):
            raise Problem(400, "That is not complete JSON.") from None

    def reply(self, status: int, body: dict | list | bytes | None = None, kind: str = "application/json") -> None:
        data = b"" if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        self.close_connection = True  # the request could not even be read
        self.reply(code, {"error": message or "That request could not be read."})

    def log_message(self, *_: object) -> None:
        pass

    def page(self) -> None:
        self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")

    def view(self) -> None:
        self.reply(200, VIEW.replace("KEY", json.dumps(self.sim.key)).encode(), "text/html; charset=utf-8")

    def hello(self) -> None:
        about = {"name": self.sim.settings["name"], "version": VERSION, "api": 1}
        if self.sim.setup:
            about.update(setup=True, trying=self.sim.join_at > 0, trouble=self.sim.trouble)
        self.reply(200, about)

    def networks(self) -> None:
        self.reply(200, NETWORKS)

    def state(self) -> None:
        self.reply(200, self.sim.state())

    def screen(self) -> None:
        self.reply(200, self.sim.picture, "application/octet-stream")

    def settings(self) -> None:
        self.reply(200, self.sim.known())

    def change(self) -> None:
        new = self.json()
        if not isinstance(new, dict):
            raise Problem(400, "Settings are a JSON object.")
        self.reply(200, self.sim.change(new))

    def signal(self) -> None:
        facts = self.json()
        facts = facts if isinstance(facts, list) else [facts]
        if not 1 <= len(facts) <= MOST_SIGNALS:
            raise Problem(400, f"Send between 1 and {MOST_SIGNALS} signals at a time.")
        if not self.sim.signal(facts):
            raise Problem(400, "A signal was not understood, so none was used. Check its type and fields.")
        self.sim.told.update(f["type"] for f in facts)
        self.reply(204)

    def gesture(self) -> None:
        g = self.json()
        do, steps = (g.get("do"), g.get("steps", 1)) if isinstance(g, dict) else (None, 0)
        if do not in ("turn", "press", "hold") or not (_is(steps, int) and steps and -20 <= steps <= 20):
            raise Problem(400, 'A gesture is {"do":"turn","steps":1}, {"do":"press"} or {"do":"hold"}.')
        self.sim.gesture(do, steps)
        self.reply(204)

    def history(self) -> None:
        after = parse_qs(urlsplit(self.path).query).get("after", ["0"])[0]
        new = [r for r in self.sim.rows if r[0] > int(after if after.isdecimal() else 0)]
        self.reply(200, {"start": self.sim.starts, "more": len(new) > MOST_ROWS, "rows": new[:MOST_ROWS]})

    def test(self) -> None:
        t = self.json()
        show, minutes = (t.get("show"), t.get("minutes", 5)) if isinstance(t, dict) else (None, 5)
        if not _between(0.1, 60)(minutes):
            raise Problem(400, "A test lasts from 0.1 to 60 minutes.")
        if show not in TESTS:
            raise Problem(400, "The tests are panels, white, dark, off, and none to stop.")
        with self.sim.lock:
            self.sim.test, self.sim.test_until = show, time.monotonic() + minutes * 60
        self.reply(204)

    def update(self) -> None:
        if self.body[:1] != b"\xe9":  # how every image for this chip begins
            raise Problem(400, "That file is not a DriftMatrix update.")
        self.reply(204)
        self.sim.restart()

    def restart(self) -> None:
        self.reply(204)
        self.sim.restart()


def serve(sim: Simulator, port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), type("Handler", (Handler,), {"sim": sim}))
    server.daemon_threads = True
    return server


VIEW = """<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DriftMatrix, live</title><link rel="icon" href="data:,">
<style>
body{margin:0;min-height:100vh;display:grid;place-content:center;gap:24px;background:#0f5a5e;color:#eafff6;font:17px/1.5 system-ui,sans-serif;text-align:center}
canvas{display:block;width:min(94vw,1536px);aspect-ratio:4;background:#050608;border:max(8px,1.4vw) solid #6a3f20;border-radius:12px;box-shadow:inset 0 1px #ffd9a63d,0 30px 40px -20px #001a1c}
p{margin:0}
</style>
<canvas id="screen" width="1536" height="384" role="img" aria-label="The display, live"></canvas>
<p id="note">Arrow up and down turn the knob. Enter presses it. H holds it.</p>
<script>
const headers={Authorization:'Bearer '+KEY},c=document.getElementById('screen').getContext('2d'),note=document.getElementById('note'),words=note.textContent;
const dots=new OffscreenCanvas(128,32),d=dots.getContext('2d'),image=d.createImageData(128,32);image.data.fill(255);
const hole=new OffscreenCanvas(12,12),h=hole.getContext('2d');h.fillStyle='#050608';h.fillRect(0,0,12,12);h.globalCompositeOperation='destination-out';h.beginPath();h.arc(6,6,5.2,0,7);h.fill();
const mask=c.createPattern(hole,'repeat');
async function look(){
  try{
    const answer=await fetch('/screen',{headers});
    if(!answer.ok)throw 0;
    const rgb=new Uint8Array(await answer.arrayBuffer());
    for(let i=0,j=0;i<rgb.length;i+=3,j+=4)image.data.set(rgb.subarray(i,i+3),j);
    d.putImageData(image,0,0);
    c.imageSmoothingEnabled=false;c.globalCompositeOperation='source-over';c.globalAlpha=1;c.drawImage(dots,0,0,1536,384);
    c.fillStyle=mask;c.fillRect(0,0,1536,384);
    c.imageSmoothingEnabled=true;c.globalCompositeOperation='lighter';c.globalAlpha=.2;c.drawImage(dots,0,0,1536,384);
    note.textContent=words;
  }catch{note.textContent='The simulator is not answering. If it started again with a new key, reload this page.'}
  setTimeout(()=>requestAnimationFrame(look),40);
}
look();
const moves={ArrowUp:{do:'turn',steps:-1},ArrowDown:{do:'turn',steps:1},Enter:{do:'press'},h:{do:'hold'}};
onkeydown=e=>{const g=moves[e.key];if(g&&!e.repeat){e.preventDefault();fetch('/gesture',{method:'POST',headers,body:JSON.stringify(g)}).catch(()=>{})}};
</script></html>
"""


def moment(text: str) -> float:
    """Unix seconds, or a date and time as the display's own clock would show it."""
    try:
        return float(text)
    except ValueError:
        when = datetime.fromisoformat(text)
        return (when if when.tzinfo else when.replace(tzinfo=posix_zone(SETTINGS["zone"]))).timestamp()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8032)
    parser.add_argument("--setup", action="store_true", help="start as a new display that has no Wi-Fi yet")
    parser.add_argument("--now", type=moment, help="the time to start from: Unix seconds, or 2027-06-12T18:30 in Monterey")
    parser.add_argument("--speed", type=float, default=1, help="how fast the clock runs; 1440 is a day a minute")
    parser.add_argument("--key", default=KEY, help="the display's key (default: %(default)s)")
    args = parser.parse_args()

    sim = Simulator(now=args.now, speed=args.speed, setup=args.setup, key=args.key)
    server = serve(sim, args.port)
    home = f"http://127.0.0.1:{server.server_port}"
    print(f"Settings page  {home}/\nLive view      {home}/view\nKey            {sim.key}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()
    sim.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
