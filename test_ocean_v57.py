"""Ocean 5.7: the 5.6 scenes for about a third less script work a frame."""
from datetime import date
from pathlib import Path
import re

import pytest

import ocean_sun
from ocean_atlas import REEFS_53, art_bytes, atlas, build, fewest_strokes, reef_bytes
from ocean_day_preview import Day
from weather.minify_ax import minify

SOURCE = Path(__file__).resolve().with_name("ocean-v5.7.ax")
PREVIOUS = SOURCE.with_name("ocean-v5.6.ax")
TEXT, OLD = SOURCE.read_text(encoding="utf-8"), PREVIOUS.read_text(encoding="utf-8")
WINTER = date(2026, 12, 21)
NOON, NIGHT = 720, 21 * 60


def test_upload_is_current_and_fits_the_install_block():
    assert build(SOURCE) == TEXT and ocean_sun.build(SOURCE) == TEXT
    assert build(PREVIOUS) == OLD
    upload = minify(TEXT)
    assert "# @version 5.7\n" in upload
    # An install needs 3.5x the upload in one block; the clock had 51,188 bytes
    # with Ocean deleted on 2026-12-20.
    assert len(upload.encode()) * 3.5 <= 51_188


def old_scene(start, end):
    parts = re.search(r'o\.wk=bytes\("(\w+)"\+\n\s+"(\w+)"\+', OLD).groups()
    data = bytes.fromhex("".join(parts))
    return [data[i:i + 6] for i in range(start, end, 6)]


@pytest.mark.parametrize("which, reef, scene", [
    (0, 0, ()), (1, 0, (0, 168)), (2, 1, ()), (3, 1, (168, 348))])
def test_packed_scenery_paints_exactly_the_56_art(which, reef, scene):
    data, start, split = reef_bytes(REEFS_53)
    begin, end = (start, split) if reef == 0 else (split, len(data))
    want = {}
    for i in range(begin, end, 2):
        u, v = data[i], data[i + 1]
        for x in range(u & 31, (u & 31) + (v & 7) + 1):
            want[x, u >> 5] = data[(v >> 3) * 3:(v >> 3) * 3 + 3]
    for x, y, w, *rgb in old_scene(*scene) if scene else ():
        want.update({(x + k, y): bytes(rgb) for k in range(w + 1)})
    art, got, strokes = art_bytes(), {}, 0
    for i in range(466 + art[which] * 2, 466 + art[which + 1] * 2, 2):
        u, v = art[i], art[i + 1]
        assert (u & 31) + (v & 7) < 32
        for x in range(u & 31, (u & 31) + (v & 7) + 1):
            got[x, u >> 5] = art[5 + (v >> 3) * 3:8 + (v >> 3) * 3]
        strokes += 1
    assert got == want
    assert strokes <= (end - begin) // 2 + (len(old_scene(*scene)) if scene else 0)


def test_fewest_strokes_nests_and_leaves_water_open():
    assert fewest_strokes((1, 2, 1, None, 3)) == ((0, 3, 1), (1, 1, 2), (4, 1, 3))
    assert sorted(s[1] for s in fewest_strokes((5,) * 12)) == [4, 8]


def test_sprite_table_only_moved():
    ink, table, runs = atlas(True)
    art = art_bytes()
    assert art[101:245] == ink and art.endswith(runs)
    base = len(art) - len(runs)
    for at in range(0, len(table), 17):
        assert art[245 + at] == table[at]
        for slot in range(at + 1, at + 17, 2):
            assert (int.from_bytes(art[245 + slot:247 + slot], "little")
                    == int.from_bytes(table[slot:slot + 2], "little") + base)


def work(source, minute, alt, frames=1200):
    """Native draws plus script calls to the four helpers, per frame."""
    run = Day(source, WINTER, minute, alt)
    run.page.seed = 777
    total = [0]
    for name in ("tint", "bar", "wave", "scene"):
        original = getattr(run.page, name)

        def counted(*args, _call=original):
            total[0] += 1
            return _call(*args)
        object.__setattr__(run.page, name, counted)
    for _ in range(frames):
        run.frame()
        total[0] += run.screen.calls
    return total[0] / frames


@pytest.mark.parametrize("minute, alt, share", [
    (NOON, 0, .90), (NOON, 1, .67), (NOON, 2, .80), (NIGHT, 0, .85), (NIGHT, 1, .70)])
def test_every_biome_does_less_work(minute, alt, share):
    assert work(TEXT, minute, alt) <= share * work(OLD, minute, alt)


@pytest.mark.parametrize("minute, alt", [(NOON, 0), (NOON, 1), (NOON, 2), (NIGHT, 0), (NIGHT, 1)])
def test_frames_match_56_apart_from_small_touches(minute, alt):
    new, old = Day(TEXT, WINTER, minute, alt), Day(OLD, WINTER, minute, alt)
    new.page.seed = old.page.seed = 777
    changed = [sum(a != b for a, b in zip(new.frame(), old.frame())) for _ in range(1200)]
    # Spray, claw, bubbles, and motes or sand light now passing behind rocks.
    assert max(changed) <= 12 and sum(changed) / len(changed) < 3


def test_water_colours_follow_depth_and_light():
    run = Day(TEXT, WINTER, NOON, 1)
    keys = set()
    for _ in range(300):
        run.frame()
        keys.add(run.page.rc[48])
    assert 10 < len(keys) < 200  # reused between changes, but never frozen


def test_a_new_biome_refreshes_the_scenery_palette():
    run = Day(TEXT, WINTER, NOON, 1)
    run.frame()
    wreck = list(run.page.rc[:10])
    run.page.on_show()
    run.page.alt = 2
    run.frame()
    assert list(run.page.rc[:10]) != wreck


def test_dolphin_throws_spray_only_at_the_leap():
    run = Day(TEXT, WINTER, NOON, 1)
    run.frame()
    page = run.page
    page.kind, page.side, page.turn, page.span, page.speed = 4, 1, 0, page.art[245 + 17 * 4], 175
    seen = []
    for column in range(1, 40):
        page.travel, page.school = column * page.speed, -9999
        run.screen.clear()
        page.animal(0)
        seen.append(sum(run.screen.px[x] == 0xFFFFFF for x in (5, 6, 8, 9)) >= 2)
    assert 5 <= sum(seen) <= 25 and not seen[-1]
