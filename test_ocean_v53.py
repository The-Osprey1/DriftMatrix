"""Ocean 5.3: Ocean 5.2's scene with fewer native drawing calls per frame."""
from pathlib import Path

import pytest

from ocean_atlas import REEFS, REEFS_53, build
from ocean_currents_soak import CheckedPanel
from ocean_preview import Shared
from ocean_timing_build import timing_build
from weather.berry_lite import Program
from weather.minify_ax import minify
from weather.moon_panel_sim import R

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "ocean-v5.3.ax"
PREVIOUS = ROOT / "ocean-v5.2.ax"
TIMING = ROOT / "docs" / "profiling" / "ocean-v5.3-timing.ax"
UPLOAD = minify(SOURCE.read_text(encoding="utf-8"))


class Clock:
    """Run one minified Ocean build offline, counting native drawing calls."""

    def __init__(self, source, hour):
        self.ms = 0
        self.hour = hour
        self.logs = []
        self.screen = CheckedPanel()
        self.page = Program(minify(source), real_type=R, resize_fill=0xA5).run({
            "now_ms": lambda: self.ms,
            "epoch_ms": lambda: 1797537600000 + self.ms,
            "hour": lambda: self.hour,
            "shared": Shared(),
            "pixel": self.screen.pixel,
            "line": self.screen.line,
            "log": self.logs.append,
        })
        self.page.on_show()
        self.page.loop()

    def frame(self, step=25):
        self.ms += step
        self.screen.clear()
        self.page.draw()
        return list(self.screen.px), self.screen.calls

    def run(self, seconds, step=25):
        frames = [self.frame(step) for _ in range(seconds * 1000 // step)]
        return frames, sum(c for _, c in frames) / len(frames)


def test_upload_fits_the_cap_and_carries_its_version():
    assert build(SOURCE) == SOURCE.read_text(encoding="utf-8")
    assert "# @name Ocean" in UPLOAD and "# @version 5.3\n" in UPLOAD
    assert len(UPLOAD.encode()) <= 12288


def test_merged_reef_keeps_the_52_outline_and_palettes():
    for (old_palette, old_rows), (palette, rows) in zip(REEFS, REEFS_53, strict=True):
        assert palette == old_palette
        for old, new in zip(old_rows, rows, strict=True):
            assert [c == "." for c in old] == [c == "." for c in new]


@pytest.mark.parametrize("hour, ceiling", [(12, 0.95), (20, 0.85)])
def test_frames_make_fewer_native_calls_than_52(hour, ceiling):
    _, before = Clock(PREVIOUS.read_text(encoding="utf-8"), hour).run(60)
    _, after = Clock(SOURCE.read_text(encoding="utf-8"), hour).run(60)
    assert after <= before * ceiling, (before, after)


def flicker(source, hour, frames=800):
    """Pixels per frame whose brightness reverses direction from the last frame."""
    clock = Clock(source, hour)
    clock.run(5)
    prev = step = None
    flips = 0
    for _ in range(frames):
        px, _ = clock.frame()
        lum = [(c >> 16) + ((c >> 8) & 255) + (c & 255) for c in px]
        if prev is not None:
            d = [a - b for a, b in zip(lum, prev)]
            if step is not None:
                flips += sum(1 for a, b in zip(d, step) if a * b < 0)
            step = d
        prev = lum
    return flips / frames


@pytest.mark.parametrize("hour", [12, 20])
def test_water_light_changes_slowly_instead_of_shimmering(hour):
    """5.2's 61 ms shimmer made about 20 pixels a frame flick back and forth."""
    assert flicker(PREVIOUS.read_text(encoding="utf-8"), hour) > 10
    assert flicker(SOURCE.read_text(encoding="utf-8"), hour) < 3


def test_swimming_speed_eases_without_jumps():
    for kind in range(10):
        clock = Clock(SOURCE.read_text(encoding="utf-8"), 12 if kind < 5 else 20)
        clock.frame()
        page = clock.page
        page.zone, page.pose = kind // 5, 0
        page.depth = page.goal = page.zone * 8
        page.kind, page.side, page.span, page.speed = kind, 1, 20, 400
        page.travel, page.age, page.turn = 0, 0, 0
        last = None
        for _ in range(400):
            before = page.travel
            page.swim(25, 0)
            gain = page.travel - before
            if last is not None and kind not in (6, 8):
                assert abs(gain - last) <= 8, kind
            last = gain


def test_plankton_glows_where_a_visitor_swims():
    clock = Clock(SOURCE.read_text(encoding="utf-8"), 20)
    page = clock.page
    glow = {page.tint(0x5AFFE9, a) for a in range(60, 129)}
    clock.screen.clear()
    page.kind = -1
    page.deep(0, 4400, 0)
    assert not glow & set(clock.screen.px)
    page.kind, page.side, page.speed, page.span = 5, 1, 240, 12
    lit = 0
    for travel in range(0, 44 * 240, 240):
        clock.screen.clear()
        page.travel = travel
        page.deep(0, 4400, 0)
        lit += bool(glow & set(clock.screen.px))
    assert lit >= 10


def test_twilight_school_fades_near_a_visitor():
    clock = Clock(SOURCE.read_text(encoding="utf-8"), 20)
    page = clock.page
    page.kind, page.side, page.speed, page.span = 5, 1, 240, 12
    page.travel, page.school, page.flow, page.size, page.pace = 22 * 240, 4000, 0, 5, 150
    clock.screen.clear()
    page.shoal(0, 0)
    near = clock.screen.px[:]
    clock.screen.clear()
    page.kind = -1
    page.shoal(0, 0)
    far = clock.screen.px[:]
    assert 0x77FFF1 in far and 0x77FFF1 not in near


def test_crossing_resumes_where_it_left_off_after_another_page():
    clock = Clock(SOURCE.read_text(encoding="utf-8"), 12)
    while clock.page.kind < 0:
        clock.frame()
    for _ in range(40):
        clock.frame()
    kind, travel = clock.page.kind, clock.page.travel
    clock.page.on_hide()
    clock.ms += 8000
    clock.page.on_show()
    clock.page.loop()
    clock.frame()
    assert clock.page.kind == kind
    assert 0 < clock.page.travel - travel < 200 * 60


def test_timing_build_is_current_draws_the_same_and_logs_each_stage():
    text = SOURCE.read_text(encoding="utf-8")
    assert TIMING.read_text(encoding="utf-8") == timing_build(text)
    assert (TIMING.with_name("ocean-v5.2-timing.ax").read_text(encoding="utf-8")
            == timing_build(PREVIOUS.read_text(encoding="utf-8")))
    assert "# @version 5.3t" in TIMING.read_text(encoding="utf-8")
    plain, timed = Clock(text, 20), Clock(timing_build(text), 20)
    for _ in range(400):
        assert plain.frame()[0] == timed.frame()[0]
    assert len(timed.logs) == 2
    fields = timed.logs[0].split()
    assert fields[:2] == ["T", "200"] and len(fields) == 8
    assert int(fields[2]) == 200 * 25
