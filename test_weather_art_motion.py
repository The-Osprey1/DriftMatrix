"""Offline checks against decoded bytes for both weather workers and outfit cards."""
import base64
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json

import pytest
from PIL import Image

import firmware_compat
from visual_system import BLACK, LOW_BRIGHTNESS_DOMINANT_MIN, MAX_PAYLOAD_BYTES
from weather import aqi_brief_push as aqi, outfit_advice, outfit_cards
from weather import weather_brief_push as weather, weather_icons as icons, wx_pages


CONDITIONS = ("clear", "part", "cloudy", "overcast", "fog", "rain", "freezing",
              "drizzle", "snow", "sleet", "storm")
NOW = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)


def decoded(payload, width=8):
    endpoint = "offline://weather-art"
    firmware_compat.observe_device(endpoint, {"version": "1.2.2"})
    wire = firmware_compat.prepare_payload(endpoint, payload)
    assert len(json.dumps(wire).encode()) < MAX_PAYLOAD_BYTES
    raw = base64.b64decode(wire["icon"].removeprefix("data:image/gif;base64,"), validate=True)
    frames, delays = [], []
    with Image.open(BytesIO(raw)) as image:
        assert image.size == (width, 8)
        for index in range(image.n_frames):
            image.seek(index)
            pixels = tuple(image.convert("RGB").getdata())
            assert all(p == BLACK or max(p) >= LOW_BRIGHTNESS_DOMINANT_MIN for p in pixels)
            frames.append(pixels)
            delays.append(image.info.get("duration", 0))
    return frames, delays


@pytest.mark.parametrize("kind", CONDITIONS)
@pytest.mark.parametrize("day", (True, False))
def test_brief_lighting_preserves_every_classic_pose_and_exact_gif_colours(kind, day):
    scene = weather.WeatherScene("current", "72°", kind, day, 72, 57, 85, None)
    actual, delays = decoded(weather.build_payload(scene))
    classic, beat = icons.frames(kind, day)
    lit, _ = icons.panel_frames(kind, day)
    assert delays == [beat] * len(classic)
    assert actual == [tuple(p for row in frame for p in row) for frame in lit]
    assert lit != classic
    for pose, source in zip(actual, classic):
        assert [p != BLACK for p in pose] == [p != BLACK for row in source for p in row]
    assert decoded(weather.build_payload(scene, animated=False))[0] == actual[:1]
    if day:
        assert decoded(wx_pages.build_payload(wx_pages.forecast_scene(kind, 79, 61, 35)))[0] == actual


@pytest.mark.parametrize("kind", sorted(icons.EXTRA_KINDS) + ["storm", "snow"])
def test_outlook_and_alert_have_unbroken_loops_and_small_pixel_changes(kind):
    if kind == "sunset":
        scene = wx_pages.sunset_scene(NOW, NOW - timedelta(hours=6), NOW + timedelta(hours=6))
    elif kind == "wind":
        scene = wx_pages.wind_scene(37, True)
    else:
        scene = wx_pages.PageScene("wxalert", "alert", kind, True, "ALERT", "bad", 0.5, 60_000)
    frames, delays = decoded(wx_pages.build_payload(scene))
    assert len(frames) == len(set(frames)) > 1
    assert all(delay > 0 and delay % 120 == 0 for delay in delays)
    for left, right in zip(frames, frames[1:] + frames[:1]):
        assert 0 < sum(a != b for a, b in zip(left, right)) <= 16


def test_aqi_light_moves_down_both_lobes_then_returns_to_the_airway():
    snapshot = aqi.AQISnapshot(NOW, "UTC", 72, 9.0, (), ())
    frames, _ = decoded(aqi.build_payload(snapshot))
    highlight = frames[0][3 * 8 + 2]
    for frame, depth in zip(frames, (3, 4, 5, 4), strict=True):
        for y in range(8):
            row = frame[y * 8:y * 8 + 8]
            assert row == row[::-1]
        assert max(i // 8 for i, p in enumerate(frame) if p == highlight) == depth


@pytest.mark.parametrize("item", ("TEE", "LIGHT JACKET", "COAT", "RAIN SHELL", "UMBRELLA", "GRIP BOOTS"))
def test_cool_outfit_cue_keeps_the_final_garment_shape_and_black_gutter(item):
    end = NOW + timedelta(hours=12)
    advice = outfit_advice.OutfitAdvice(end.date(), end, 40, 70, (item,), ())
    (cue, reveal), delays = decoded(outfit_cards.build_verdict(advice, NOW), 32)
    assert delays == [1200, 4800]
    positions = [y * 32 + x for y in range(8) for x in range(8)]
    assert all((cue[i] == BLACK) == (reveal[i] == BLACK) for i in positions)
    assert any(cue[i] != reveal[i] for i in positions)
    assert all(cue[y * 32 + 8] == reveal[y * 32 + 8] == BLACK for y in range(8))
