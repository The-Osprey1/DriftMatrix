"""Offline motion review samples must line up with real GIFs and app clocks."""
import pytest
import requests

import rotation_policy
import transition_review as review


def test_slide_moves_all_eight_rows_together_without_a_blank_or_duplicate_column():
    before = bytes(c for y in range(8) for x in range(32) for c in (x, y, 60))
    after = bytes(c for y in range(8) for x in range(32) for c in (x+32, y, 230))
    settings = rotation_policy.TARGET_SETTINGS
    assert review.composite(before, after, -1, settings) == before
    shifts = []
    for t in range(0, 481, review.STEP):
        frame = review.composite(before, after, t, settings)
        assert len(frame) == 768
        shifts.append(frame[0])
        for y in range(8):
            start = y * 96
            strip = before[start:start+96] + after[start:start+96]
            cut = frame[0] * 3
            assert frame[start:start+96] == strip[cut:cut+96]
    assert shifts[0] == 0 and shifts[-1] == 32
    assert all(0 < b-a <= 3 for a, b in zip(shifts, shifts[1:]))


def test_preview_replays_the_card_gifs_and_distinguishes_steady_and_looped_states(monkeypatch):
    monkeypatch.setattr(requests.Session, "request", lambda *a, **k: pytest.fail("network access"))
    build = review.capture()
    assert build["settings"] == rotation_policy.TARGET_SETTINGS
    for key, card in build["cards"].items():
        assert card["bytes"] < 2048 and card["iconBytes"] <= 1024
        if key in {"done", "bell", "pass", "back"}:
            assert not card["loop"]
            assert review.pixels(build, key, 2399, {}) == bytes.fromhex("".join(card["frames"][-1]))
        if key == "next":
            assert card["loop"] and sum(card["durations"]) == 4800
            assert review.pixels(build, key, 4800, {}) == review.pixels(build, key, 0, {})
    baseline = {**build, "settings": {"transitionEffect": "Dim", "transitionDurationMs": 360}}
    seen = set()
    for key, app, _, _, labels, step, cue, pair in review.clips((baseline, build)):
        seen.add(key)
        assert len(pair[0]) == len(pair[1]) > cue >= 0
        assert all(len(rgb) == 768 for side in pair for rgb in side)
        if app == "Rotation":
            assert step == 40 and labels == ["Dim · 360 ms", "Slide · 480 ms"]
            for i, (old, new) in enumerate(zip(*pair)):
                age = i * step % review.VISIT_MS - review.START_MS
                if age <= 0 or age >= 480:
                    assert new == old
                assert any(new)
            assert len(pair[1]) * step == review.VISIT_MS * 2
        else:
            assert step == 120 and pair[0] == pair[1]
    assert len(seen) == 8
