"""A small stand-in for the display that follows docs/protocol.md to the letter.

It is stricter than a real one: a field the protocol does not list is refused,
so nothing this package sends can quietly be ignored.
"""

from __future__ import annotations

import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "6FQ2-9KTM-XW4B"
TYPES = ("message", "media", "event", "focus", "note", "alert", "quake", "computer", "weather", "tide", "air",
         "countdown")

number = (int, float)
percent = lambda v: isinstance(v, number) and 0 <= v <= 100  # noqa: E731
text = lambda v: isinstance(v, str)  # noqa: E731
truth = lambda v: isinstance(v, bool)  # noqa: E731
amount = lambda v: isinstance(v, number) and not isinstance(v, bool) and v >= 0  # noqa: E731
colour = lambda v: text(v) and re.fullmatch("#[0-9A-Fa-f]{6}", v)  # noqa: E731

# type: (fields it may have, fields it must have)
SIGNALS = {
    "message": ({"from": text, "text": text, "colour": colour}, {"text"}),
    "media": ({"playing": truth, "title": text, "artist": text, "position": amount, "length": amount,
               "colours": lambda v: isinstance(v, list) and len(v) == 2 and all(colour(c) for c in v)}, {"title"}),
    "event": ({"title": text, "starts": lambda v: amount(v) and v > 1e9, "minutes": amount}, {"title"}),
    "focus": ({"minutes": lambda v: amount(v) and 1 <= v <= 240, "rest": truth, "stop": truth}, set()),
    "note": ({"text": text}, {"text"}),
    "computer": ({"cpu": percent, "gpu": percent, "memory": percent, "gpu_temp": amount}, {"cpu"}),
    "quake": ({"magnitude": amount, "away": amount, "place": text}, {"magnitude"}),
    "clear": ({"what": lambda v: v in TYPES}, {"what"}),
}


def mistake(signal: object) -> str:
    if not isinstance(signal, dict) or signal.get("type") not in SIGNALS:
        return "I do not know this type of signal."
    may, must = SIGNALS[signal["type"]]
    fields = {k: v for k, v in signal.items() if k != "type"}
    for name, value in fields.items():
        if name not in may:
            return f"A {signal['type']} has no {name}."
        if not may[name](value):
            return f"The {name} of this {signal['type']} is not right."
    return "" if must <= fields.keys() else f"This {signal['type']} is not complete."


class FakeDisplay:
    def __init__(self, port: int = 0) -> None:
        self.requests: list[tuple[float, str, str, object]] = []  # when, method, path, body
        self.headers: list[dict[str, str]] = []
        self.answer_with: int | None = None  # a status to give instead of doing anything
        self.refuses: set[str] = set()       # types this display does not take
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do(self) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(size)
                outer.headers.append(dict(self.headers))
                status, answer = outer.answer(self.command, self.path, self.headers.get("Authorization"), raw)
                body = json.dumps(answer).encode() if answer is not None else b""
                self.send_response(status)
                if status == 302:
                    self.send_header("Location", "http://example.com/")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_PUT = do

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self.server.server_port
        self.address = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def answer(self, method: str, path: str, auth: str | None, raw: bytes) -> tuple[int, object]:
        body = json.loads(raw) if raw else None
        self.requests.append((time.monotonic(), method, path, body))
        if self.answer_with:
            return self.answer_with, {"error": "Not now."}
        if (method, path) == ("GET", "/hello"):
            return 200, {"name": "driftmatrix", "version": "2.0.0", "api": 1}
        if auth != f"Bearer {KEY}":
            return 401, {"error": "The key is missing or wrong."}
        if len(raw) > 4096:
            return 413, {"error": "That is too much at once."}
        if (method, path) == ("GET", "/state"):
            return 200, {"name": "driftmatrix", "version": "2.0.0", "uptime": 86400}
        if (method, path) == ("POST", "/gesture"):
            good = body in ({"do": "press"}, {"do": "hold"}) or (
                body.keys() == {"do", "steps"} and body["do"] == "turn" and isinstance(body["steps"], int))
            return (204, None) if good else (400, {"error": "Turn, press or hold."})
        if (method, path) == ("POST", "/signal"):
            signals = body if isinstance(body, list) else [body]
            if not 1 <= len(signals) <= 16:
                return 400, {"error": "Send 1 to 16 signals."}
            for signal in signals:
                if wrong := mistake(signal):
                    return 400, {"error": wrong}
                if signal["type"] in self.refuses:
                    return 400, {"error": f"No {signal['type']} here."}
            return 204, None
        return 404, {"error": "There is nothing here."}

    def signals(self) -> list[dict]:
        """Every signal it was sent, in order, lists taken apart."""
        sent = [body for _, method, path, body in self.requests if path == "/signal"]
        return [signal for body in sent for signal in (body if isinstance(body, list) else [body])]
