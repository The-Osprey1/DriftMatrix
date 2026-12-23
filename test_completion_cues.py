"""Check completion poses, real GIF timing, and delivery through a fake panel."""

import base64
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image
import pytest

import desk_reminder as reminder
import firmware_compat
import focus_sprint_preview as focus
from information_preview import decode
from panel_client import PanelClient
from panel_scene import encode_icon_gif
import visual_system as visual


def _decode_wire(payload):
    url = "offline://completion-cues"
    firmware_compat.observe_device(url, {"version": "1.2.2"})
    return decode(firmware_compat.prepare_payload(url, payload))


@pytest.mark.parametrize("scene", ["focus", "bell"])
def test_cues_share_timing_quiet_ends_and_fixed_reading(scene):
    def payload(animated):
        if scene == "focus":
            return focus.build_payload("focus_done_cue", remaining=0, total=1500, cycle=1, animated=animated)
        return reminder.build_payload(reminder.Reminder("sample", "WATER", 0, 60), 60, animated=animated)

    primary, still = payload(True), payload(False)
    for field in ("durationMs", "lifetimeMs", "lifetimeExpiry", "backgroundColor"):
        assert primary[field] == still[field]
    data = _decode_wire(primary)
    reference, = _decode_wire(still)["frames"]
    assert data["durations"] == [240] * 5
    assert not data["loop"]
    assert data["bytes"] < 2048 and data["iconBytes"] <= 1024
    frames = data["frames"]
    assert frames[0] == frames[-1] == reference
    assert len(set(map(tuple, frames))) == 4
    for frame in frames:
        assert frame[8::32] == ["000000"] * 8
        assert all(a == b for i, (a, b) in enumerate(zip(frame, reference)) if i % 32 >= 8)
        icon = [bytes.fromhex(p) for i, p in enumerate(frame) if i % 32 < 8 and p != "000000"]
        assert all(max(rgb) >= 174 for rgb in icon)
    if scene == "bell":
        assert [frame[6 * 32:6 * 32 + 8].index("ff912d") for frame in frames] == [3, 2, 3, 4, 3]
    else:
        assert [frame.index(bytes(focus.ICE).hex()) % 32 for frame in frames[1:4]] == [3, 5, 7]
    with Image.open(BytesIO(base64.b64decode(primary["icon"]))) as gif:
        assert gif.size == (8, 8) and "loop" not in gif.info
        for i in range(gif.n_frames):
            gif.seek(i)
            assert "transparency" not in gif.info


def test_finite_gif_keeps_repeated_timing_but_loop_still_compresses():
    pair = [visual.new_frame(c) for c in (visual.GOLD, visual.PEARL)]
    with Image.open(BytesIO(encode_icon_gif(pair * 2, loop=False))) as gif:
        assert "loop" not in gif.info and gif.n_frames == 4
    with Image.open(BytesIO(encode_icon_gif(pair * 2))) as gif:
        assert gif.info["loop"] == 0 and gif.n_frames == 2


def test_only_first_due_push_moves_even_during_cooldown(tmp_path):
    path, now, panel = tmp_path / "reminder.json", [1000], Mock()
    panel.activate_app.side_effect = [
        SimpleNamespace(sent=False, reason="cooldown", retry_after_seconds=2),
        SimpleNamespace(sent=True),
    ]
    saved = reminder.schedule(path, "TEA", 1, now=now[0])
    service = reminder.ReminderController(panel, path=path, clock=lambda: now[0], monotonic=lambda: now[0])
    assert service.tick() == "countdown"
    assert "icon" not in panel.push_app.call_args.args[1]
    now[0] = saved.due_at
    assert service.tick() == "due"
    assert panel.push_app.call_args.args[1] == reminder.build_payload(saved, now[0], animated=True)
    assert panel.push_app.call_args.kwargs["static_payload"] == reminder.build_payload(saved, now[0])
    now[0] += 2
    assert service.tick() == "due"
    assert panel.push_app.call_count == 2 and panel.activate_app.call_count == 2
    now[0] += 3
    assert service.tick() == "due"
    assert panel.push_app.call_count == 3 and panel.activate_app.call_count == 2
    assert panel.push_app.call_args.args[1] == reminder.build_payload(saved, now[0])


@pytest.mark.parametrize("retry", [False, True])
def test_late_or_retried_due_delivery_uses_still(tmp_path, retry):
    path, now, panel = tmp_path / "reminder.json", [60], Mock()
    reminder.schedule(path, "TEA", 1, now=0)
    service = reminder.ReminderController(panel, path=path, clock=lambda: now[0], monotonic=lambda: now[0])
    if retry:
        panel.push_app.side_effect = [RuntimeError("response lost"), None]
        assert service.tick() == "panel_unavailable"
        assert "icon" in panel.push_app.call_args.args[1]
        assert service.tick() == "retry_wait"
    now[0] += reminder.REFRESH_SECONDS
    assert service.tick() == "due"
    assert "icon" not in panel.push_app.call_args.args[1]
    panel.activate_app.assert_called_once()


def test_firmware_static_fallback_sends_only_the_original_bitmap(tmp_path):
    path, session = tmp_path / "reminder.json", Mock()
    saved = reminder.schedule(path, "TEA", 1, now=0)
    session.get.return_value.status_code = session.put.return_value.status_code = 200
    session.get.return_value.json.side_effect = [
        {"version": "1.2.2", "uptimeSeconds": 800}, {"version": "1.2.2", "uptimeSeconds": 8}
    ]
    panel = PanelClient("http://completion.invalid", session=session)
    panel.probe_device()
    panel.probe_device()
    assert panel.static_latched
    reminder.ReminderController(panel, path=path, clock=lambda: 60).tick()
    assert session.put.call_args_list[0].kwargs["json"] == reminder.build_payload(saved, 60)
