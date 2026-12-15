"""Offline pixel, timing and buffer checks for the versioned motion candidates."""
import pytest

from moon_review import MoonPreview
from now_playing_bridge import install_source, render_script_source
from now_playing_review import MediaPreview
from ocean_preview import OceanPreview
from resident_motion_preview import ROOT, SOURCES, samples
from weather.minify_ax import minify
from weather.moon_panel_sim import R


def source(name, revised=True):
    return (ROOT / SOURCES[name][int(revised)]).read_text(encoding="utf-8")


@pytest.mark.parametrize("name,version", [("ocean", "3.5"), ("moon", "2.7"), ("nowplaying", "2.6")])
def test_preview_is_executed_animated_art(name, version):
    candidate = source(name)
    assert f"# @version {version}" in minify(candidate).splitlines()
    assert len(minify(candidate).encode()) <= 12_288
    frames = samples(name, count=16)
    assert all(f.size == (32, 8) and f.mode == "RGB" for f in frames)
    assert len({f.tobytes() for f in frames}) >= 8
    assert frames[0].tobytes() != samples(name, revised=False, count=1)[0].tobytes()


def test_ocean_visitors_and_hidden_clock_match_across_minification():
    raw = source("ocean")
    base, large, small = (OceanPreview(s) for s in (source("ocean", False), raw, minify(raw)))
    for runner in (base, large, small):
        runner.show()
        assert runner.page.duration() == 30_000
    # Accelerated visit through first encounter and a long interval offscreen.
    for _ in range(150):
        base.advance(200, frame_ms=200)
        assert large.advance(200, frame_ms=200) == small.advance(200, frame_ms=200)
        assert (base.page.vk, base.page.vx) == (small.page.vk, small.page.vx)
    small.hide()
    small.advance(600_000)
    assert small.page.scene_ms == 30_000
    # Force all six visitors at both edges and in both directions.
    for kind in range(6):
        for x in (-2, 14, 32):
            for direction in (-1, 1):
                poses = set()
                for t in range(0, 2400, 200):
                    for r in (large, small):
                        r.screen.clear()
                        p = r.page
                        p.vk, p.vx, p.vd = kind, R(x), R(direction)
                        p.vy = R(p.VY[kind] / 10)
                        p.draw_visitor(t, R(t))
                    assert large.screen.px == small.screen.px
                    poses.add(tuple(small.screen.px))
                if x == 14:
                    assert len(poses) >= 2


def test_reef_keeps_every_seabed_run_and_anchors_the_kelp():
    old, new = (OceanPreview(source("ocean", flag)).page for flag in (False, True))
    for start in range(32):
        old.build_bed(start)
        new.build_bed(start)
        assert old.nbed == new.nbed <= len(new.bed)
        assert old.bed[:old.nbed] == new.bed[:new.nbed]
        new.bg = start
        new.slow(0, R(0))
        assert new.nkl <= len(new.KL)
        roots = {new.KL[i] for i in range(0, new.nkl, 3)
                 if new.KL[i + 1] == 7 and new.KL[i + 2] == 6}
        assert roots == {(x - start) % 32 for x in new.kx}


def test_nebula_cache_covers_every_drift_position():
    old, new = (MoonPreview(source("moon", flag)) for flag in (False, True))
    for step in range(64):
        for runner in (old, new):
            runner.clock.now_ms = step * 3400
            runner.page.build_map()
        n = old.page.nn * 3
        assert n == new.page.nn * 3 <= len(new.page.nr)
        assert old.page.nr[:n] == new.page.nr[:n]


def test_moon_retains_labels_and_gives_them_a_black_background():
    raw = source("moon")
    old, large, small = (MoonPreview(s) for s in (source("moon", False), raw, minify(raw)))
    for runner in (old, large, small):
        runner.clock.hour = 18
        runner.phase(78)
        assert runner.page.duration() == 11_000
    held = 0
    for _ in range(275):
        old.step(40)
        assert large.step(40) == small.step(40)
        assert old.screen.texts == small.screen.texts
        if small.page.cam == 32:
            held += 1
            with_sky = small.screen.px[:]
            small.screen.clear()
            small.page.draw_labels(R(32))
            assert small.screen.px == with_sky
    assert held > 80


@pytest.mark.parametrize("wax", [False, True])
def test_two_tone_maria_only_cover_lit_pixels(wax):
    old, new = (MoonPreview(source("moon", flag)) for flag in (False, True))
    for illumination in (0, 12, 50, 78, 100):
        for runner in (old, new):
            runner.phase(illumination, waxing=wax)
        assert old.page.dr == new.page.dr
        new.screen.clear()
        new.page.draw_moon_body(R(0))
        before = new.screen.px[:]
        new.page.draw_surface(R(0))
        changed = [(a, b) for a, b in zip(before, new.screen.px) if a != b]
        assert all(a == new.page.litc for a, _ in changed)
        if illumination == 100:
            assert len(changed) == 6 and len({b for _, b in changed}) == 2


def test_meteors_alternate_sides_without_jumps_or_crossing_the_disc():
    runner = MoonPreview(source("moon"))
    for visit in range(6):
        for tick in range(12):
            runner.screen.clear()
            runner.page.meteor(47_000 * visit + tick * 80 + 40, R(1))
            points = {(i % 32, i // 32) for i, c in enumerate(runner.screen.px) if c}
            assert points == {(31 - x if visit % 2 else x, visit % 3 + x // 2)
                              for x in range(max(0, tick - 4), tick + 1)}


@pytest.mark.parametrize("calm", [False, True])
def test_vinyl_preserves_title_lane_progress_and_reduced_motion(calm):
    url = "http://192.0.2.5:9971/api/state"
    raw = source("nowplaying")
    compact = install_source(raw, url)
    assert len(compact.encode()) <= 12_288
    old, large, small = (MediaPreview(s) for s in (
        source("nowplaying", False), render_script_source(raw, url), compact))
    for r in (old, large, small):
        r.receive("ECHO IN THE NIGHT", 14, reduced_motion=calm)
        r.page.on_show()
    icons = set()
    for t in range(1000, 13200, 40):
        a, b, c = (r.draw_at(t) for r in (old, large, small))
        assert b.tobytes() == c.tobytes()
        assert a.crop((8, 0, 32, 8)).tobytes() == c.crop((8, 0, 32, 8)).tobytes()
        assert old.rotation.advances == small.rotation.advances
        assert old.page.record_phase == small.page.record_phase
        assert c.crop((8, 0, 9, 8)).getbbox() is None
        icons.add(c.crop((0, 0, 8, 8)).tobytes())
    assert len(icons) == (1 if calm else 16)
    assert small.rotation.advances == 1
