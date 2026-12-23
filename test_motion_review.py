"""Coverage of actual panel payloads, including the application gallery."""
import base64
from io import BytesIO

from PIL import Image
import pytest

import game_mode
import iss_watch
import miku_sentinel as voice
import motion_review
from panel_scene import encode_icon_gif
import quake_watch
import visual_system as vs


def assert_exact_cycle(frames, beat=120):
    # Pillow coalesces repeated frames. Check the actual pose at every
    # beat, including held poses, instead of assuming a GIF frame count.
    data = encode_icon_gif(frames, beat)
    seen = []
    with Image.open(BytesIO(data)) as gif:
        assert gif.size == (8, 8) and gif.info["loop"] == 0
        for index in range(gif.n_frames):
            gif.seek(index)
            assert gif.info["duration"] % beat == 0
            seen.extend([gif.convert("RGB").tobytes()] * (gif.info["duration"] // beat))
    assert seen == [bytes(ch for row in frame for pixel in row[:8] for ch in pixel) for frame in frames]


@pytest.mark.parametrize("magnitude", [2.5, 3.0, 5.5, 8.0])
def test_wave_has_eight_distinct_symmetric_poses(magnitude):
    frames = quake_watch.icon_frames(magnitude)
    assert_exact_cycle(frames)
    assert len({str(f) for f in frames}) == 8
    for f in frames:
        assert f == f[::-1]
        assert all(row[:8] == row[:8][::-1] for row in f)


def test_station_and_gamepad_survive_shared_palette():
    assert_exact_cycle(iss_watch.icon_frames())
    pad = game_mode.icon_frames()
    assert_exact_cycle(pad, 240)
    data = game_mode.build_payload(game_mode.GpuReading(78, 80), 35)
    with Image.open(BytesIO(base64.b64decode(data["icon"]))) as gif:
        assert gif.n_frames == 4 and gif.info["duration"] == 240


def test_voice_assistant_states_are_distinct_and_off_is_still():
    loops = set()
    for activity in voice.MikuActivity:
        data = voice.build_miku_icon_gif(voice.MikuState.LIVE, activity=activity)
        with Image.open(BytesIO(data)) as gif:
            assert gif.n_frames > 1
            loops.add(data)
        with Image.open(BytesIO(voice.build_miku_icon_gif(voice.MikuState.OFF, activity=activity))) as gif:
            assert gif.n_frames == 1
    assert len(loops) == len(voice.MikuActivity)


def test_host_gallery_has_bounded_payloads_and_keeps_all_values_still(monkeypatch):
    import requests
    monkeypatch.setattr(requests.Session, "request", lambda *a, **kw: pytest.fail("network request"))
    scenes = motion_review.capture_host()
    assert {"gaming", "iss", "miku-live", "cpu", "gpu", "combined", "companion-idle",
            "forecast", "wear-tee", "meeting", "ride-clear", "ci-running",
            "pr", "night", "alert", "outlook", "aqi-72", "done", "mail",
            "calendar-review", "reminder-normal", "net-loss"} <= set(scenes)
    for key, sample in scenes.items():
        assert sample["size"] < 2048
        assert len(sample["frames"]) == len(sample["durations"])
        assert all(len(frame) == 32 * 8 * 6 for frame in sample["frames"])
        if key != "forecast":
            assert all(ms > 0 and ms % 120 == 0 for ms in sample["durations"])
        if key == "forecast" or key.startswith(("calendar-", "wear-")):
            continue  # Deliberate two-card readings.
        lanes = {b"".join(bytes.fromhex(frame)[y*96+27:(y+1)*96] for y in range(8))
                 for frame in sample["frames"]}
        assert len(lanes) == 1, key
