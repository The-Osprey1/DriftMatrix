"""Ocean 5.5: a shipwreck biome by day and thermal vents by night."""
from pathlib import Path

from ocean_atlas import build
from test_ocean_v53 import Clock
from weather.minify_ax import minify

SOURCE = Path(__file__).resolve().with_name("ocean-v5.5.ax")
TEXT = SOURCE.read_text(encoding="utf-8")


def test_upload_carries_its_version():
    assert build(SOURCE) == TEXT
    assert "# @version 5.5\n" in minify(TEXT)


def frames(hour, alt, n=200):
    clock = Clock(TEXT, hour)
    clock.page.alt = alt
    return [set(clock.frame()[0]) for _ in range(n)]


def test_shipwreck_replaces_eelgrass_by_day():
    wreck = {0x3E2716, 0x5A3A22, 0x8A6038}
    assert all(wreck <= f for f in frames(12, True))
    assert not any(wreck & f for f in frames(12, False))


def test_vents_replace_the_distant_bell_by_night():
    vents = {0x51443D, 0x6A5548, 0xE0303A}
    # A passing visitor can hide a chimney for a moment.
    shown = frames(20, True)
    assert sum(vents <= f for f in shown) > 0.75 * len(shown)
    assert not any(vents & f for f in frames(20, False))


def test_about_one_visit_in_three_shows_the_other_biome():
    clock = Clock(TEXT, 12)
    seen = []
    for _ in range(300):
        clock.page.on_hide()
        clock.page.on_show()
        seen.append(bool(clock.page.alt))
    assert 0.2 < sum(seen) / len(seen) < 0.45
