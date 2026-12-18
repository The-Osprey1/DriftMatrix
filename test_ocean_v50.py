"""Exercise the exact minified Ocean 5.0 resident on a checked panel."""
import base64
import json

import pytest
from PIL import Image

from ocean_atlas import KEY, PALETTES, SOURCE, build, pose_rows
from ocean_depths_review import BEAT, COUNT, GUIDE, export
from ocean_preview import OceanPreview, Screen
from weather.minify_ax import minify

RAW = SOURCE.read_text(encoding="utf-8")
UPLOAD = minify(RAW)


class Panel(Screen):
    def pixel(self, x, y, c):
        assert 0 <= x < 32 and 0 <= y < 8 and 0 <= c <= 0xffffff
        super().pixel(x, y, c)

    def line(self, a, y, b, end, c):
        assert 0 <= a <= b < 32 and y == end
        for x in range(a, b + 1):
            self.pixel(x, y, c)


@pytest.fixture
def clock(monkeypatch):
    monkeypatch.setattr("ocean_preview.Screen", Panel)
    return OceanPreview(UPLOAD)


@pytest.mark.parametrize("hour,phase,age,zone,pace,pace_age,seconds", [
    (-1, None, 0, 0, None, None, 30),
    (6, "day", 299999, 0, "m", 9999, 20),
    (6, None, None, 1, None, None, 30),
    (7, "night", 300000, 0, "m", 100, 14),
    (8, None, 0, 0, "b", 9999, 8),
    (9, "sunset", 0, 1, "b", 10000, 14),
    (12, "night", 500, 1, "b", -1, 30),
    (16, "night", -1, 0, "m", None, 30),
    (17, "day", 300000, 1, "m", 10000, 30),
    (20, "day", None, 1, "b", 0, 8),
])
def test_schedule(clock, hour, phase, age, zone, pace, pace_age, seconds):
    clock.hour = hour
    clock.shared.phase, clock.shared.age_ms = phase, age
    clock.shared.pace, clock.shared.pace_age_ms = pace, pace_age
    assert clock.page.should_show()
    assert clock.page.duration() == seconds * 1000
    clock.show()
    assert clock.page.zone == zone
    assert clock.page.depth == zone * 8
    assert clock.page.kind // 5 == zone


def test_dive_and_surface_even_when_interrupted(clock):
    p = clock.page
    clock.show()
    for hour, goal in [(17, 8), (7, 0)]:
        clock.hide()
        clock.hour = hour
        clock.advance(3600000, frame_ms=3600000)
        assert p.depth == 8 - goal
        clock.show()
        levels = [p.depth]
        for n in range(40):
            clock.advance(40)
            assert all(clock.screen.px)
            if p.depth != levels[-1]:
                levels.append(p.depth)
            if n == 18:
                before = p.ms, p.kind, p.travel, p.depth, p.seed
                clock.hide()
                clock.advance(90000, frame_ms=90000)
                clock.show()
                assert before == (p.ms, p.kind, p.travel, p.depth, p.seed)
        assert levels == (list(range(9)) if goal else list(reversed(range(9))))
        assert p.zone == p.kind // 5 == goal // 8


@pytest.mark.parametrize("zone", [0, 1])
def test_encounters_vary_by_seed_and_keep_their_spacing(zone):
    starts = set()
    for stamp in (0, 9137, 32054, 78231):
        r = OceanPreview(UPLOAD, wall_ms=stamp)
        r.hour = 21 if zone else 12
        r.show()
        p = r.page
        visits = []
        for _ in range(500):
            visits.append((p.kind - 5 * zone, p.side))
            p.enter(False)
        starts.add(tuple(visits[:6]))
        assert set(visits) == {(k, s) for k in range(5) for s in (-1, 1)}
        rare = [j for j, (k, _) in enumerate(visits) if k >= 3]
        assert 3 <= rare[0] <= 6
        assert all(6 <= b-a <= 11 for a, b in zip(rare, rare[1:]))
        assert all(a != b for (a, _), (b, _) in zip(visits, visits[1:]))
    assert len(starts) == 4


@pytest.mark.parametrize("zone", [0, 1])
def test_real_crossings_stay_in_bounds(clock, zone):
    clock.hour = 20 if zone else 12
    clock.show()
    seen = set()
    for _ in range(5000):
        clock.advance(200, frame_ms=200)
        assert all(clock.screen.px)
        seen.add(clock.page.kind)
    assert seen == {-1, *range(5 * zone, 5 * zone + 5)}


def test_packed_art_matches_all_authored_poses_in_both_directions(clock):
    assert RAW == build()
    assert "# @version 5.0" in UPLOAD and len(UPLOAD.encode()) <= 12288
    clock.show()
    p = clock.page
    for k in range(10):
        palette = [int(color, 16) for color in PALETTES[k // 5].split()]
        count = 6 if k == 9 else 4 if k == 8 else 3
        distinct = set()
        for f in range(count):
            rows = pose_rows(k, f)
            width = len(rows[0])
            # Place the left edge at 5. Cancel pose-dependent vertical bob.
            p.kind, p.pose, p.span = k, f, width
            p.speed = 1
            p.travel = width + 5
            delta = 0
            if k in (0, 2, 5):
                delta = (1, 0, -1)[f]
            elif k == 6 and f == 0:
                delta = 1
            elif k == 4:
                delta = 1
            for s in (1, -1):
                p.side = s
                clock.screen.clear()
                p.animal(delta)
                expected = [0] * 256
                for y, row in enumerate(rows):
                    for x, key in enumerate(row):
                        if key != ".":
                            col = 5+x if s == 1 else 26-x
                            expected[y*32+col] = palette[KEY.index(key)]
                if k == 4:
                    center = 7 if s == 1 else 24
                    expected[center-2] = expected[center+2] = 0xffffff
                assert list(clock.screen.px) == expected, (k, f, s)
                distinct.add(tuple(expected))
        assert len(distinct) == count * 2


def test_field_guide_and_gifs_show_identical_frames(tmp_path):
    export(tmp_path)
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    clips, _ = json.JSONDecoder().raw_decode(html.split("const clips = ", 1)[1])
    for item, (name, _, _) in zip(clips, GUIDE, strict=True):
        sides = [base64.b64decode(d, validate=True) for d in item["data"]]
        assert item["beats"] == COUNT and item["step"] == BEAT
        assert len(sides) == 2 and sides[0] != sides[1]
        with Image.open(tmp_path / (name + ".gif")) as gif:
            n = 0
            for i in range(gif.n_frames):
                gif.seek(i)
                repeat, remainder = divmod(gif.info["duration"], BEAT)
                assert repeat and not remainder
                frame = gif.convert("RGB")
                for rgb, x in zip(sides, (22, 462)):
                    panel = frame.crop((x, 50, x + 416, 154))
                    pixels = panel.resize((32, 8), Image.Resampling.NEAREST).tobytes()
                    assert pixels * repeat == rgb[n*768:(n+repeat)*768]
                n += repeat
            assert n == COUNT
