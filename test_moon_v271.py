"""Moon 2.7.1 retains the 2.7 frames, with new admission intervals between visits."""
from pathlib import Path

import pytest

from moon_review import MoonPreview, compile_page, preview_font
from weather.berry_lite import BerryObject
from weather.minify_ax import minify
from weather.moon_panel_sim import Font


WEATHER = Path(__file__).resolve().parent / "weather"
BEFORE = minify((WEATHER / "moon-panel-v2.7.ax").read_text(encoding="utf-8"))
SOURCE = (WEATHER / "moon-panel-v2.7.1.ax").read_text(encoding="utf-8")
AFTER = minify(SOURCE)


def pair(**kwargs):
    return MoonPreview(BEFORE, **kwargs), MoonPreview(AFTER, **kwargs)


def test_compact_source_and_packed_levels_reproduce_the_original_texture():
    assert "# @version 2.7.1" in AFTER.splitlines()
    assert len(SOURCE.encode()) <= 16_384
    assert len(AFTER.encode()) < 11_000 < len(BEFORE.encode())
    old, new = pair()
    assert new.page.init is None
    texture = old.page.neb
    levels = []
    for cell in range(64 * 8):
        # The last row wraps at 505 cells, an intentional detail of the old sky.
        weight = 6 + cell // 64
        intensity = min(15, texture[cell % len(texture)] * weight // 13)
        levels.append(0 if intensity < 3 else (intensity + 4) // 5)
    packed = bytes(sum(levels[i + n] << (2 * n) for n in range(4)) for i in range(0, 512, 4))
    assert new.page.neb == packed
    assert (len(new.page.sky), len(new.page.sm)) == (72, 6)


def test_every_packed_run_matches_at_every_drift_position():
    old, new = pair(fill=0xFF)
    counts = []
    for step in range(64):
        for scene in (old, new):
            scene.clock.now_ms = step * 3400
            scene.page.build_map()
        assert new.page.nn == old.page.nn
        counts.append(new.page.nn)
        for i in range(new.page.nn):
            assert old.page.nr[3*i:3*i+3] == new.page.nr[2*i:2*i+2] + b"\0"
        assert old.step(1) == new.step(1)
    assert max(counts) * 2 == len(new.page.nr) == 52


def test_all_tints_and_gain_values_match_including_dawn_and_dusk():
    old, new = pair()
    for hour, minute in [(-1, 0), (3, 59), (4, 0), (6, 0), (6, 29), (6, 30),
                         (7, 0), (10, 0), (18, 0), (20, 30), (20, 59), (21, 0)]:
        for i in range(201):
            for scene in (old, new):
                scene.clock.hour, scene.clock.minute = hour, minute
                scene.clock.now_ms = i * 400
                scene.page.loop()
            assert old.page.dim == new.page.dim
            assert old.page.pal == new.page.pal


@pytest.mark.parametrize("wax", [True, False])
def test_disc_and_maria_have_identical_pixels_from_new_to_full_moon(wax):
    old, new = pair()
    for illumination in range(101):
        for scene in (old, new):
            scene.phase(illumination, waxing=wax, eclipse=72 if illumination == 99 else 0)
        assert old.page.dr == new.page.dr
        for cam in (0, 9, 12, 16, 20, 21, 31):
            for scene in (old, new):
                scene.screen.clear()
                scene.page.draw_moon_body(cam)
                scene.page.draw_surface(cam)
            assert old.screen.px == new.screen.px


@pytest.mark.parametrize("large_font", [False, True])
def test_complete_visit_camera_and_text_with_both_fonts(large_font):
    font = Font({c: ["######"] * 5 for c in preview_font().glyphs}) if large_font else None
    old, new = pair(font=font)
    raw = MoonPreview(SOURCE, font=font)
    for scene in (old, new, raw):
        scene.phase(100)
        assert scene.page.duration() == 11_000
    for _ in range(460):
        assert old.step(24) == new.step(24) == raw.step(24)
        assert old.screen.texts == new.screen.texts == raw.screen.texts


def test_astronomy_and_clock_recovery_match_including_forced_unsynced_draw():
    old, new = pair(year=1970)
    for epoch in (0, 1767225600000, 1793066400000, 1893456000000):
        for year in (1970, 2026):
            for scene in (old, new):
                scene.clock.year = year
                scene.clock.epoch_ms = epoch
                scene.clock.hour = -1 if year == 1970 else 20
                scene.clock.minute = 45
            assert old.step(61_001) == new.step(61_001)
            assert old.page.valid == new.page.valid == (year == 2026)
            assert old.page.pnm == new.page.pnm
            assert old.page.pcts == new.page.pcts
            assert old.page.phf == new.page.phf


class Pace(BerryObject):
    def __init__(self, value, age):
        self.value, self.age_ms = value, age

    def get(self, key):
        assert key == "nowplaying.pace"
        return self.value

    def age(self, key):
        assert key == "nowplaying.pace"
        return self.age_ms


@pytest.mark.parametrize("hour,value,age,interval", [
    (6, None, None, 0),
    (7, None, None, 120_000), (8, "m", 0, 120_000), (9, "b", 50, 120_000),
    (10, None, None, 60_000), (16, "unknown", 0, 60_000),
    (12, "m", 9999, 0), (12, "m", 10_000, 60_000),
    (12, "b", 0, 90_000), (12, "b", -1, 60_000),
    (17, None, None, 0), (19, "b", 9999, 90_000),
    (19, "b", 10_000, 0), (19, "b", None, 0), (19, "b", -1, 0),
])
def test_spacing_only_gates_repeat_visits_while_the_context_is_fresh(hour, value, age, interval):
    elapsed = 0
    page = compile_page(AFTER, 0xA5).run({
        "year": lambda: 2026, "epoch_ms": lambda: 1793066400000,
        "hour": lambda: hour, "minute": lambda: 0,
        "now_ms": lambda: elapsed, "shared": Pace(value, age),
    })
    assert page.should_show()
    page.on_show()
    if interval:
        elapsed = interval - 1
        assert not page.should_show()
    elapsed = interval
    assert page.should_show()
    page.valid = False
    assert not page.should_show()
