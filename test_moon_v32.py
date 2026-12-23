"""Moon 3.2: eclipse moods on top of 3.1. No network or hardware."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from moon_review import MoonPreview
from weather.minify_ax import minify
from weather.moon_panel_sim import R

WEATHER = Path(__file__).resolve().parent / "weather"
OLD = minify((WEATHER / "moon-panel-v3.1.ax").read_text(encoding="utf-8"))
SOURCE = (WEATHER / "moon-panel-v3.2.ax").read_text(encoding="utf-8")
NEW = minify(SOURCE)


def at(when, source=NEW):
    scene = MoonPreview(source)
    scene.clock.epoch_ms = int(when.timestamp() * 1000)
    scene.month, scene.day = when.month, when.day
    scene.page.compute_phase()
    scene.page.compute_position()
    return scene


def test_upload_fits():
    assert "# @version 3.2" in NEW.splitlines()
    assert len(SOURCE.replace("\n", "\r\n").encode()) <= 16_384
    assert len(NEW.encode()) <= 12_288


# Every eclipse of 2026-2027 (NASA eclipse catalogue), and no other dates.
EXPECTED = {
    ("SOLAR", "2026-02"), ("BLOOD", "2026-03"), ("SOLAR", "2026-08"),
    ("LUNAR", "2026-08"), ("SOLAR", "2027-02"), ("LUNAR", "2027-02"),
    ("LUNAR", "2027-07"), ("SOLAR", "2027-08"), ("LUNAR", "2027-08"),
}


def test_moods_match_the_real_eclipses_of_2026_and_2027():
    scene, seen = MoonPreview(NEW), set()
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    while t.year < 2028:
        scene.clock.epoch_ms = int(t.timestamp() * 1000)
        scene.month, scene.day = t.month, t.day
        scene.page.compute_phase()
        if scene.page.ecl or scene.page.sol:
            seen.add((scene.page.pnm, t.strftime("%Y-%m")))
        t += timedelta(hours=6)
    assert seen == EXPECTED


def test_blood_moon_reddens_the_sky_and_the_disc():
    blood = at(datetime(2026, 3, 3, 11, tzinfo=timezone.utc))
    plain = at(datetime(2026, 3, 3, 11, tzinfo=timezone.utc), OLD)
    for s in (blood, plain):
        s.page.dim = 100
        s.page.build_pal()
    assert blood.page.pnm == "BLOOD" and blood.page.ecl == 100
    r, g, b = blood.page.pal[0:3]
    assert r > b and r > g  # The sky turns red.
    pr, pg, pb = plain.page.pal[0:3]
    assert pb > pr
    lr, lg, lb = blood.page.litc.to_bytes(3, "big")
    assert lr > 2 * lb


def test_solar_eclipse_shows_a_dark_disc_inside_a_corona():
    s = at(datetime(2027, 8, 2, 10, tzinfo=timezone.utc))
    assert s.page.pnm == "SOLAR" and s.page.sol > 90
    s.screen.clear()
    s.page.draw_moon_body(R(0))
    px = s.screen.px
    bright = lambda c: sum(c.to_bytes(3, "big"))
    centre = bright(px[3 * 32 + 16])
    for y in range(8):
        row = [x for x in range(32) if px[y * 32 + x]]
        # Each row is a corona pixel, dark disc, corona pixel.
        assert bright(px[y * 32 + row[0]]) > 10 * centre
        assert bright(px[y * 32 + row[-1]]) > 10 * centre
        assert all(bright(px[y * 32 + x]) <= centre for x in row[1:-1])
    for _ in range(150):
        s.step(40)
    assert [t[2] for t in s.screen.texts] == ["SOLAR"]


@pytest.mark.parametrize("hour", [12, 19])
def test_outside_eclipses_3_2_draws_exactly_like_3_1(hour):
    scenes = [MoonPreview(src) for src in (OLD, NEW)]
    for s in scenes:
        s.clock.hour = hour
        s.page.loop()
        s.phase(59)
    for _ in range(275):
        assert scenes[0].step(40) == scenes[1].step(40)
