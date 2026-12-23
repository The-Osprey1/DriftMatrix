"""Ocean 5.5: a shipwreck biome by day and thermal vents by night."""
from pathlib import Path

import pytest

from ocean_atlas import build
from test_ocean_v53 import Clock
from weather.minify_ax import minify

SOURCE = Path(__file__).resolve().with_name("ocean-v5.5.ax")
TEXT = SOURCE.read_text(encoding="utf-8")


def test_upload_carries_its_version():
    assert build(SOURCE) == TEXT
    assert "# @version 5.5\n" in minify(TEXT)


def region(hour, alt, x0, n=120):
    """Pixels of rows 2-7 from column x0 rightward, over n frames."""
    clock = Clock(TEXT, hour)
    clock.page.alt = alt
    clock.page.kind = -1
    clock.page.gap = 10 ** 9
    out = []
    for _ in range(n):
        px = clock.frame()[0]
        out.append([px[y * 32 + x] for y in range(2, 8) for x in range(x0, 32)])
    return out


@pytest.mark.parametrize("hour, x0", [(12, 16), (20, 8)])
def test_other_biome_draws_its_own_scenery(hour, x0):
    plain, other = region(hour, False, x0), region(hour, True, x0)
    changed = [sum(a != b for a, b in zip(p, o)) for p, o in zip(plain, other)]
    assert min(changed) >= 20


def test_scenery_tables_hold_whole_strokes():
    page = Clock(TEXT, 12).page
    for table in (page.wk, page.vt):
        assert len(table) % 6 == 0
        for i in range(0, len(table), 6):
            x, y, w = table[i], table[i + 1], table[i + 2]
            assert 0 <= x and x + w <= 31 and 0 < y <= 7


def test_about_one_visit_in_three_shows_the_other_biome():
    clock = Clock(TEXT, 12)
    seen = []
    for _ in range(300):
        clock.page.on_hide()
        clock.page.on_show()
        seen.append(bool(clock.page.alt))
    assert 0.2 < sum(seen) / len(seen) < 0.45
