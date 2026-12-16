"""Ocean 3.5.1 has adaptive visits, fixed cache partitions and unchanged pixels."""
from pathlib import Path

import pytest

from ocean_preview import OceanPreview
from weather.minify_ax import minify

ROOT = Path(__file__).resolve().parent
OLD = minify((ROOT / 'ocean-v3.5.ax').read_text(encoding='utf-8'))
RAW = (ROOT / 'ocean-v3.5.1.ax').read_text(encoding='utf-8')
NEW = minify(RAW)


@pytest.mark.parametrize('hour,pace,age,expected', [
    (-1, None, None, 30), (6, None, None, 30), (7, None, None, 14),
    (9, 'm', 0, 14), (10, 'm', 9999, 20), (12, 'm', 10000, 30),
    (8, 'b', 9999, 8), (15, 'b', 0, 8), (8, 'b', 10000, 14),
    (12, 'b', -1, 30), (10, 'm', None, 30), (12, 'unknown', 1, 30),
])
def test_pace_changes_only_duration(hour, pace, age, expected):
    runner = OceanPreview(NEW)
    runner.hour = hour
    runner.shared.get = lambda key: {'nowplaying.pace': pace, 'sunset.phase': None}[key]
    runner.shared.age = lambda key: {'nowplaying.pace': age}[key]
    assert runner.page.duration() == expected * 1000
    assert runner.page.should_show() == (hour == -1 or 7 <= hour < 17)


def test_visible_timeline_preserves_all_visitors_pixels_and_hidden_time():
    assert '# @version 3.5.1' in NEW and len(NEW.encode()) < len(OLD.encode())
    old, new = OceanPreview(OLD), OceanPreview(NEW)
    for runner in old, new:
        runner.show()
    cache = new.page.cache
    assert len(cache) == 146
    seen = set()
    for tick in range(2100):  # Seven visible minutes, including the shark
        if tick == 1000:
            for runner in old, new:
                runner.hide()
                runner.advance(600_000)
                runner.hour = 16
                runner.show()
        assert old.advance(200, frame_ms=200) == new.advance(200, frame_ms=200)
        a, b = old.page, new.page
        assert (a.seed, a.vk, a.scene_ms) == (b.seed, b.vk, b.scene_ms)
        assert b.fish == a.fx + a.fy + a.tx + a.ty
        seen.add(b.vk)
        assert cache is b.cache and len(cache) == 146
        assert b.nsl <= 48 and 48 <= b.nkl <= 102 and 102 <= b.nbed <= 146
        assert cache[:b.nsl] == a.SL[:a.nsl]
        assert cache[48:b.nkl] == a.KL[:a.nkl]
        assert cache[102:b.nbed] == a.bed[:a.nbed]
    assert seen == set(range(-1, 6))


def test_both_masks_and_all_colours_survive_packing_and_minification():
    old, raw, new = OceanPreview(OLD), OceanPreview(RAW), OceanPreview(NEW)
    assert new.page.data[52:] == old.page.R1 + old.page.R2
    for hour in range(-1, 24):
        for runner in old, raw, new:
            runner.hour = hour
            runner.show()
        assert raw.page.W == new.page.W == old.page.W + old.page.H
        for _ in range(8):
            assert old.advance(40) == raw.advance(40) == new.advance(40)
