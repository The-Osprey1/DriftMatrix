"""Background-only checks at the visible 32 x 8 resolution."""
import pytest

from ocean_atlas import REEFS, build
from ocean_preview import OceanPreview
from ocean_reef_review import SOURCE
from weather.minify_ax import minify

UPLOAD = minify(SOURCE.read_text(encoding="utf-8"))


def test_scenery_is_in_the_upload_and_decodes_to_both_drawings():
    assert build(SOURCE) == SOURCE.read_text(encoding="utf-8")
    assert "# @version 5.2" in UPLOAD and len(UPLOAD.encode()) <= 12288
    reef = OceanPreview(UPLOAD).page.reef
    assert reef[2] == len(reef)
    for z, (palette, rows) in enumerate(REEFS):
        decoded = [[None] * 32 for _ in range(8)]
        for i in range(reef[z], reef[z+1], 2):
            x, y = reef[i] & 31, reef[i] >> 5
            start = 3 + (reef[i+1] >> 3) * 3
            c = int.from_bytes(reef[start:start+3], "big")
            for j in range(x, x + 1 + (reef[i+1] & 7)):
                assert decoded[y][j] is None
                decoded[y][j] = c
        for y, row in enumerate(rows, 1):
            assert decoded[y] == [None if a == "." else int(palette.split()[int(a)], 16)
                                  for a in row.replace(" ", "")]
        assert not any(any(row[8:24]) for row in decoded[:6])


@pytest.mark.parametrize("mode", range(4))
def test_reef_scrolls_with_water_during_dive(mode):
    r = OceanPreview(UPLOAD)
    r.show()
    p = r.page
    p.mode, p.tide, p.surge = mode, 24000, 20000
    for depth in range(9):
        p.water(depth, 4400, 0)
        if depth < 8:
            assert r.screen.px[(7-depth)*32] == p.tint(0x48374F, 84+p.light//3)
        if depth >= 3:
            # The highest rock lip on the right enters on row 7 at depth 3.
            assert r.screen.px[(10-depth)*32+31] == p.tint(0x24528E, 84+p.light//3)


def test_small_visitors_move_and_leave_the_scene():
    r = OceanPreview(UPLOAD)
    r.show()
    p = r.page
    for zone, pigment, axis in [(0, 0xEF4435, 0), (1, 0x9A91FC, 1)]:
        positions = []
        for t in range(0, 27000, 120):
            p.water(zone*8, t, 0)
            if pigment in r.screen.px:
                idx = r.screen.px.index(pigment)
                positions.append((idx % 32, idx // 32)[axis])
        assert len(set(positions)) >= 8
        assert positions == sorted(positions, reverse=bool(zone))
        assert pigment not in r.screen.px


def test_bloom_illuminates_existing_particles_without_drawing_a_path():
    r = OceanPreview(UPLOAD)
    r.show()
    p = r.page
    for t in range(0, 15000, 300):
        p.surge = 16000
        p.water(8, t, 0)
        old = list(r.screen.px)
        p.surge = 6000
        p.water(8, t, 0)
        changed = [i for i, c in enumerate(r.screen.px) if c != old[i]]
        assert len(changed) <= 7
        assert all(0 < i//32 < 7 for i in changed)
