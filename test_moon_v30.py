"""Render the Moon 3.0 upload in Berry Lite. No network or hardware."""
from pathlib import Path

import pytest

from moon_review import MoonPreview, compile_page, preview_font
from weather.berry_lite import BerryObject
from weather.minify_ax import minify
from weather.moon_panel_sim import Font, R


WEATHER = Path(__file__).resolve().parent / "weather"
OLD = minify((WEATHER / "moon-panel-v2.7.1.ax").read_text(encoding="utf-8"))
SOURCE = (WEATHER / "moon-panel-v3.0.ax").read_text(encoding="utf-8")
NEW = minify(SOURCE)


def test_upload_has_headroom_and_starts_at_local_brightness():
    assert "# @version 3.0" in NEW.splitlines()
    assert len(SOURCE.replace("\n", "\r\n").encode()) <= 16_384
    assert len(NEW.encode()) <= 12_288
    scene = MoonPreview(NEW)
    assert scene.page.init is None
    assert scene.page.dim == 15  # First frame at 22h, before the first loop.
    assert scene.page.duration() == 11_000


@pytest.mark.parametrize("waxing", [True, False])
def test_all_phases_keep_the_same_shadow_terminator_and_lit_area(waxing):
    old, new = MoonPreview(OLD), MoonPreview(NEW, fill=0xFF)
    for pct in range(101):
        for scene in (old, new):
            scene.phase(pct, waxing=waxing, eclipse=72 if pct == 99 else 0)
            scene.screen.clear()
            scene.page.draw_moon_body(0)
        a, b = old.page, new.page
        assert (a.pnm, a.pcts, a.midc, a.litc) == (b.pnm, b.pcts, b.midc, b.litc)
        assert 0 < b.nd * 2 <= len(b.dr)
        lit = {int.from_bytes(b.pal[i:i+3], "big") for i in range(15, 27, 3)}
        assert a.dk not in lit and a.midc not in lit
        for original, shaded in zip(old.screen.px, new.screen.px):
            if original == a.litc and pct > 20:
                assert shaded in lit
            else:
                # All thin crescents keep the full brightness of their sunlit rim.
                assert shaded == original
        if pct == 100:
            assert len(lit) == 4 and lit <= set(new.screen.px)


def test_clock_sync_and_astronomy_match_across_epoch_and_time_changes():
    old, new = MoonPreview(OLD, year=1970), MoonPreview(NEW, year=1970)
    for yr, epoch, hour in [(1970, 0, -1), (2026, 1767225600000, 6),
                            (2026, 1793066400000, 19), (1970, 0, -1),
                            (2030, 1893456000000, 20)]:
        for scene in (old, new):
            c = scene.clock
            c.year, c.epoch_ms, c.hour, c.minute = yr, epoch, hour, 45
            scene.step(61_001)
        for key in ("valid", "phf", "wax", "illum", "ecl", "pnm", "pcts",
                    "dim", "litc", "midc"):
            assert getattr(old.page, key) == getattr(new.page, key)
        assert old.page.pal == new.page.pal[:9]
        if yr == 1970:
            assert not new.page.should_show()
            assert new.page.pnm == "SYNC"


@pytest.mark.parametrize("large", [False, True])
def test_full_visit_keeps_card_timing_and_clean_pan_with_either_font(large):
    font = Font({k: ["######"] * 5 for k in preview_font().glyphs}) if large else None
    old = MoonPreview(OLD, font=font)
    raw = MoonPreview(SOURCE, font=font, fill=0xFF)
    new = MoonPreview(NEW, font=font, fill=0)
    for scene in (old, raw, new):
        scene.clock.hour = 14
        scene.page.loop()
        scene.phase(100)
    labels = set()
    for _ in range(275):
        before = new.page.cam
        old.step(40)
        assert raw.step(40) == new.step(40)
        cam = new.page.cam
        assert abs(cam - before) <= 1 and cam == old.page.cam
        assert old.screen.texts == new.screen.texts
        labels.update(t[2] for t in new.screen.texts)
        if cam:
            # No light from the sky may enter the card, even on a slow pan.
            for end in range(32, 257, 32):
                assert old.screen.px[end-cam:end] == new.screen.px[end-cam:end]
    assert labels == {"FULL", "100%"}


def lit_pixels(scene):
    return {(i % 32, i // 32): color for i, color in enumerate(scene.screen.px) if color}


def passage(scene, slot, elapsed):
    scene.page.shown = slot * 13_000
    scene.screen.clear()
    scene.page.passage(elapsed, R(1))
    return lit_pixels(scene)


def test_meteor_retraces_the_head_path_and_its_last_embers_fade():
    scene = MoonPreview(NEW)
    tail = []
    for elapsed in range(0, 3800, 20):
        left = passage(scene, 0, elapsed)
        right = passage(scene, 5, elapsed)
        assert right == {(31-x, y): c for (x, y), c in left.items()}
        assert len(left) <= 5
        assert all(0 <= x <= 10 and y == 1 + x // 2 for x, y in left)
        if elapsed < 1000 or elapsed >= 2200:
            assert not left
        if 1400 <= elapsed < 1800:
            tail.append(sum(left[5, 3].to_bytes(3, "big")))
    assert tail[0] == 3 * 255
    assert tail == sorted(tail, reverse=True)
    assert tail[-1] < tail[0] // 5


def test_satellite_glints_on_each_side_then_leaves_the_scene_quiet():
    scene = MoonPreview(NEW)
    for elapsed in range(0, 3800, 25):
        pixels = passage(scene, 3, elapsed)
        x = (elapsed - 350) // 100
        if not 0 <= x <= 31 or 12 <= x <= 19:
            assert not pixels
        else:
            assert (x, 5 - x // 7) in pixels
            assert len(pixels) in (1, 3)
        if elapsed in (1150, 2750):
            assert len(pixels) == 3 and pixels[x, 5 - x // 7] == 0xDCFFFF
    for slot in set(range(11)) - {0, 3, 5}:
        assert not any(passage(scene, slot, t) for t in range(0, 3800, 100))


def test_star_cache_starts_filled_and_twinkles_without_flash_or_drift():
    scene = MoonPreview(NEW, fill=0xFF)
    previous = None
    for t in range(0, 3800, 40):
        scene.screen.clear()
        scene.page.draw_stars(t, R(0), R(1))
        stars = lit_pixels(scene)
        assert 6 <= len(stars) <= 16
        if previous is not None:
            assert stars.keys() == previous.keys()
            for pos, color in stars.items():
                now, last = color.to_bytes(3, "big"), previous[pos].to_bytes(3, "big")
                assert max(abs(a-b) for a, b in zip(now, last)) <= 18
        else:
            first = stars
        previous = stars
    assert previous != first


class Pace(BerryObject):
    def __init__(self, value, age):
        self.value, self.age_ms = value, age

    def get(self, key):
        assert key == "nowplaying.pace"
        return self.value

    def age(self, key):
        assert key == "nowplaying.pace"
        return self.age_ms


@pytest.mark.parametrize("hour,pace,age,interval", [
    (6, None, None, 0), (7, "m", 0, 120_000), (9, "b", 0, 120_000),
    (10, None, None, 60_000), (12, "m", 9999, 0), (12, "m", 10_000, 60_000),
    (12, "b", 0, 90_000), (16, "b", -1, 60_000), (17, None, None, 0),
    (19, "b", 9999, 90_000), (19, "b", 10_000, 0), (19, "b", None, 0),
])
def test_previous_visit_spacing_and_playback_context(hour, pace, age, interval):
    elapsed = 0
    page = compile_page(NEW, 0xA5).run({
        "year": lambda: 2026, "epoch_ms": lambda: 1793066400000,
        "hour": lambda: hour, "minute": lambda: 0,
        "now_ms": lambda: elapsed, "shared": Pace(pace, age),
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
