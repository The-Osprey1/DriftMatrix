"""Frozen RGB and cadence for the refreshed icons, independent of GIF compression."""
from hashlib import sha256
import json
from pathlib import Path

from information_preview import decode


def fingerprint(payload):
    data = decode(payload)
    rgb = bytes.fromhex("".join(frame[y * 32 + x] for frame in data["frames"]
                                for y in range(8) for x in range(8)))
    return {"sha256": sha256(rgb).hexdigest(), "loop": data["loop"], "ms": data["durations"]}


def assert_icon(key, animated, payload):
    path = Path(__file__).with_name("motion_art.json")
    expected = json.loads(path.read_text(encoding="utf-8"))
    assert fingerprint(payload) == expected[key]["motion" if animated else "still"]
