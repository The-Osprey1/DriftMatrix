"""Verify the calendar roll in the encoded panel payload, including the GIF seam."""
import base64
from io import BytesIO
import json

from PIL import Image
import pytest

import firmware_compat
import next_up_preview as calendar


def _beats(payload):
    """Expand merged GIF frames so every 120 ms of the loop is checked."""
    url = "offline://calendar-roll"
    firmware_compat.observe_device(url, {"version": "1.2.2"})
    wire = firmware_compat.prepare_payload(url, payload)
    assert len(json.dumps(wire).encode()) < 2048
    prefix, data = wire["icon"].split(",", 1)
    assert prefix == "data:image/gif;base64"
    gif = base64.b64decode(data, validate=True)
    assert len(gif) <= 1024
    beats = []
    with Image.open(BytesIO(gif)) as image:
        assert image.size == (32, 8) and image.info["loop"] == 0
        for index in range(image.n_frames):
            image.seek(index)
            ms = image.info["duration"]
            assert ms > 0 and ms % 120 == 0
            beats.extend([image.convert("RGB")] * (ms // 120))
    assert len(beats) == 40
    return beats


@pytest.mark.parametrize("title, minutes", [
    ("Design review", 59), ("Calendar", 90), ("Dentist appointment", 14),
    ("LAB", 1), ("W" * 400, 540), ("D57U6Z", 99 * 1440),
])
def test_roll_preserves_orbit_and_only_moves_real_text_rows(title, minutes):
    visual = calendar.coerce_event(title=title, minutes_until=minutes)
    poses = calendar.calendar_cards(visual)
    beats = _beats(calendar.build_payload(visual))
    for beat, image in enumerate(beats):
        current = poses[beat // 4]
        following = poses[(beat // 4 + 1) % len(poses)]
        offset = {18: 2, 19: 4}.get(beat % 20, 0)
        for y in range(8):
            for x in range(32):
                if x < 9 or y not in range(1, 6):
                    expected = current[y][x]
                elif y + offset < 6:
                    expected = current[y + offset][x]
                elif y + offset == 6:
                    expected = calendar.BLACK
                else:
                    expected = following[y + offset - 6][x]
                assert image.getpixel((x, y)) == expected


def test_identical_labels_stay_still_even_while_the_calendar_orbits():
    beats = _beats(calendar.build_payload(title="SOON", eta="SOON", urgency="routine"))
    assert len({frame.crop((9, 0, 32, 8)).tobytes() for frame in beats}) == 1
    assert len({frame.crop((0, 0, 8, 8)).tobytes() for frame in beats}) == 10


def test_explicit_now_label_without_numeric_minutes_also_uses_a_direct_cut():
    beats = _beats(calendar.build_payload(title="Review", eta="DUE"))
    labels = [frame.crop((9, 0, 32, 8)).tobytes() for frame in beats]
    assert labels[0] != labels[20]
    assert labels == [labels[0]] * 20 + [labels[20]] * 20


def test_over_budget_roll_falls_back_to_both_held_cards(monkeypatch):
    encode = calendar._encode_cards
    attempts = []

    def limited(timeline):
        attempts.append(len(timeline))
        return bytes(1025) if len(timeline) > 10 else encode(timeline)

    monkeypatch.setattr(calendar, "_encode_cards", limited)
    visual = calendar.coerce_event(title="Lab", minutes_until=43)
    beats = _beats(calendar.build_payload(visual))
    assert attempts == [14, 10]
    poses = calendar.calendar_cards(visual)
    for beat, frame in enumerate(beats):
        pose = poses[beat // 4]
        assert frame.tobytes() == bytes(c for row in pose for pixel in row for c in pixel)
