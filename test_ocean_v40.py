"""Exercise the Ocean 4.0 upload as Berry against a synthetic 32x8 panel."""
from pathlib import Path

import pytest

from ocean_preview import OceanPreview, R, Screen
from weather.minify_ax import minify

RAW = Path(__file__).with_name("ocean-v4.0.ax").read_text(encoding="utf-8")
UPLOAD = minify(RAW)


class CheckedScreen(Screen):
    """Catch off-panel calls before the screen model silently clips them."""

    def clear(self):
        super().clear()
        self.calls = 0

    def pixel(self, x, y, c):
        assert 0 <= x < 32 and 0 <= y < 8
        self.calls += 1
        super().pixel(x, y, c)

    def line(self, x0, y0, x1, y1, c):
        assert 0 <= x0 <= x1 < 32 and 0 <= y0 == y1 < 8
        self.calls += 1
        for x in range(x0, x1 + 1):
            super().pixel(x, y0, c)


@pytest.mark.parametrize("hour,phase,age,pace,pace_age,eligible,duration", [
    (-1, None, 0, None, None, True, 30),
    (6, "day", 100, "m", 9999, True, 20),
    (7, "night", 300000, "m", 100, True, 14),
    (8, None, 0, "b", 9999, True, 8),
    (9, None, 0, "b", 10000, True, 14),
    (12, "night", 500, "b", -1, False, 30),
    (16, None, 0, "m", None, True, 30),
    (17, "day", 300000, "m", 10000, False, 30),
])
def test_adaptive_day_and_pace(hour, phase, age, pace, pace_age, eligible, duration):
    r = OceanPreview(UPLOAD)
    r.hour = hour
    r.shared.get = {"sunset.phase": phase, "nowplaying.pace": pace}.__getitem__
    r.shared.age = {"sunset.phase": age, "nowplaying.pace": pace_age}.__getitem__
    assert r.page.should_show() == eligible
    assert r.page.duration() == duration * 1000


def test_ten_visible_minutes_keep_all_visitors_in_bounds_and_reuse_caches(monkeypatch):
    assert "# @version 4.0" in UPLOAD and len(UPLOAD.encode()) <= 12288
    monkeypatch.setattr("ocean_preview.Screen", CheckedScreen)
    r = OceanPreview(UPLOAD)
    r.show()
    p = r.page
    cache, fish = p.cache, p.fish
    assert len(cache) == 146 and len(fish) == 16
    seen, calls, last = set(), [], -1
    for _ in range(3000):
        r.advance(200, frame_ms=200)
        calls.append(r.screen.calls)
        assert all(r.screen.px)
        assert cache is p.cache and fish is p.fish
        assert 0 <= p.nsl <= 48 and 48 <= p.nkl <= 102 and 102 <= p.nbed <= 146
        assert p.nsl % 3 == p.nkl % 3 == (p.nbed - 102) % 4 == 0
        if p.vk != last:
            if p.vk == 0:
                assert p.scene_ms >= 150000
                assert 240000 <= p.shark_next - p.scene_ms < 360000
            if p.vk == 6:
                assert p.scene_ms >= 60000
                assert 180000 <= p.whale_next - p.scene_ms < 270000
            last = p.vk
        seen.add(p.vk)
    assert seen == set(range(-1, 7))
    assert sum(calls) / len(calls) < 52 and max(calls) <= 72


def test_hidden_time_does_not_skip_the_whales_breath():
    r = OceanPreview(UPLOAD)
    r.show()
    r.advance(82400, frame_ms=200)
    p = r.page
    assert p.vk == 6 and p.vd < 0 and 14 <= p.vx <= 16
    assert r.screen.px.count(0xFFFFFF) == 2
    state = p.scene_ms, p.vx, p.seed, p.whale_next, tuple(p.fish)
    r.hide()
    r.advance(600000, frame_ms=1000)
    r.page.draw()
    assert state == (p.scene_ms, p.vx, p.seed, p.whale_next, tuple(p.fish))
    r.show()
    r.advance(40)
    assert p.scene_ms == 82440 and r.screen.px.count(0xFFFFFF) == 2


def test_whale_flukes_depth_and_split_spray_mirror_in_both_directions():
    def whale(source, t, direction):
        r = OceanPreview(source)
        p = r.page
        p.vk, p.vx, p.vy, p.vd = 6, R(16), R(3.5), R(direction)
        p.draw_visitor(t, R(t))
        return {((i % 32 - 16) * direction, i // 32): c
                for i, c in enumerate(r.screen.px) if c}

    frames = {}
    for t in (100, 600, 900, 1400, 1900, 3000):
        frame = whale(UPLOAD, t, 1)
        assert frame == whale(RAW, t, 1) == whale(UPLOAD, t, -1)
        frames[t] = frame
    spray = [{xy for xy, c in frame.items() if c == 0xFFFFFF}
             for frame in frames.values()]
    assert spray == [set(), {(1, 0), (3, 0)}, {(0, 0), (4, 0)},
                     {(0, 1), (4, 1)}, set(), set()]
    assert (-7, 2) in frames[100] and (-7, 2) not in frames[600]
    assert frames[1900][4, 4] == frames[3000][4, 5] == 0x0A1440


def test_shoal_changes_spacing_and_reacts_in_proportion_to_the_visitor():
    def sample(kind, x, ms=1000):
        r = OceanPreview(UPLOAD)
        r.show()
        p = r.page
        p.scene_ms = ms
        p.vk, p.vx, p.vy = kind, R(x), R(2.0 if kind == 0 else 3.5)
        p.loop()
        return p.scat, abs(p.fish[8] - p.fish[11])

    assert sample(-1, 0, 1800)[1] > sample(-1, 0, 3600)[1]
    calm = sample(6, 30)
    ray, whale, shark = sample(1, 8), sample(6, 8), sample(0, 3)
    assert 0 == calm[0] < ray[0] < whale[0] < shark[0]
    assert calm[1] < ray[1] < whale[1] < shark[1]


def test_slow_cache_limits_glow_to_one_point_below_the_light():
    r = OceanPreview(UPLOAD)
    r.show()
    p = r.page
    glowing = 0
    for ms in range(0, 60000, 100):
        p.slow(ms, R(ms))
        rows = [p.cache[i + 1] for i in range(48, p.nkl, 3)
                if p.cache[i + 2] == 30]
        assert len(rows) <= 1 and all(row >= 4 for row in rows)
        glowing += len(rows)
    assert 0 < glowing < 300
