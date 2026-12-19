"""Render the Moon 3.1 upload in Berry Lite. No network or hardware.

3.1 keeps 3.0's sky, disc and astronomy. What changes: the disc never leaves
mid-visit, it sits beside a percentage with a waxing or waning arrow and a
lit-fraction rail, meteors open most visits near real shower peaks, and the
evening sky eases into a deeper night instead of switching on the hour.
"""
from pathlib import Path

import pytest

from moon_review import MoonPreview, preview_font
from weather.minify_ax import minify
from weather.moon_panel_sim import Font, R


WEATHER = Path(__file__).resolve().parent / "weather"
OLD = minify((WEATHER / "moon-panel-v3.0.ax").read_text(encoding="utf-8"))
SOURCE = (WEATHER / "moon-panel-v3.1.ax").read_text(encoding="utf-8")
NEW = minify(SOURCE)
CARD = 10  # First column of the card once it has arrived.


def lit(scene):
    return {(i % 32, i // 32): c for i, c in enumerate(scene.screen.px) if c}


def visit(pct, *, waxing=True, eclipse=0, hour=19, font=None, ms=11_000):
    """Yield (elapsed, scene) for every 40 ms frame of one visit."""
    scene = MoonPreview(NEW, font=font)
    scene.clock.hour = hour
    scene.page.loop()
    if pct is not None:
        scene.phase(pct, waxing=waxing, eclipse=eclipse)
    for elapsed in range(40, ms + 1, 40):
        scene.step(40)
        yield elapsed, scene


def settled(pct, **kw):
    for _, scene in visit(pct, ms=6_000, **kw):
        pass
    return scene


def method(source, name):
    start = source.index(f"  def {name}(")
    return source[start:source.index("\n  def ", start + 1)]


def test_visit_spacing_is_unchanged_from_3_0():
    old = (WEATHER / "moon-panel-v3.0.ax").read_text(encoding="utf-8")
    for name in ("should_show", "duration", "on_show", "shade", "compute_position"):
        assert method(old, name) == method(SOURCE, name)


def test_upload_is_smaller_than_3_0_and_versioned():
    assert "# @version 3.1" in NEW.splitlines()
    assert len(SOURCE.replace("\n", "\r\n").encode()) <= 16_384
    assert len(NEW.encode()) <= len(OLD.encode())
    scene = MoonPreview(NEW)
    assert scene.page.init is None
    assert scene.page.duration() == 11_000


def test_astronomy_and_eligibility_match_3_0():
    old, new = MoonPreview(OLD, year=1970), MoonPreview(NEW, year=1970)
    for yr, epoch, hour in [(1970, 0, -1), (2026, 1767225600000, 6),
                            (2026, 1793066400000, 19), (2030, 1893456000000, 20)]:
        for scene in (old, new):
            c = scene.clock
            c.year, c.epoch_ms, c.hour, c.minute = yr, epoch, hour, 45
            scene.step(61_001)
        for key in ("valid", "phf", "wax", "illum", "ecl", "pnm", "pcts",
                    "dim", "litc", "midc", "nd", "dr"):
            assert getattr(old.page, key) == getattr(new.page, key)


@pytest.mark.parametrize("waxing", [True, False])
def test_opening_disc_is_unchanged_for_every_phase(waxing):
    old, new = MoonPreview(OLD), MoonPreview(NEW)
    for pct in range(101):
        for scene in (old, new):
            scene.phase(pct, waxing=waxing, eclipse=72 if pct == 99 else 0)
            scene.screen.clear()
            scene.page.draw_moon_body(R(0))
        assert old.screen.px == new.screen.px


def test_disc_stays_in_view_and_the_card_never_leaves():
    cams, texts = [], []
    for elapsed, scene in visit(59, waxing=False):
        cam = scene.page.cam
        assert not cams or 0 <= cam - cams[-1] <= 1  # Never backs out.
        cams.append(cam)
        disc = [p for p in lit(scene) if p[1] in range(1, 7)
                and (12 - cam // 2) <= p[0] <= (19 - cam // 2)]
        assert len(disc) >= 30, elapsed
        if elapsed >= 4_900:
            assert cam == 22
            texts.append(scene.screen.texts)
            # A dark gutter, and nothing from the sky reaches the card.
            card = {c for (x, y), c in lit(scene).items() if x >= CARD - 1 and y < 7}
            assert card == {scene.page.litc, 0xC4D6EC}
            assert not any(x == CARD - 1 for x, _ in lit(scene))
    assert cams[0] == 0 and cams[-1] == 22
    assert all(t == [(CARD + 7, 6, "59%", 0xC4D6EC)] for t in texts)


@pytest.mark.parametrize("waxing,head,tail", [(True, 1, 5), (False, 5, 1)])
def test_arrow_points_the_way_the_light_is_going(waxing, head, tail):
    scene = settled(59, waxing=waxing)
    arrow = {p for p, c in lit(scene).items() if CARD + 3 <= p[0] <= CARD + 5
             and 1 <= p[1] <= 5}
    assert (CARD + 4, head) in arrow and (CARD + 3, head) not in arrow
    assert {(CARD + 3, head + (1 if waxing else -1)),
            (CARD + 5, head + (1 if waxing else -1))} <= arrow
    assert (CARD + 4, tail) in arrow
    assert len(arrow) == 7


@pytest.mark.parametrize("pct,eclipse,word", [
    (0, 0, "NEW"), (1, 0, "NEW"), (99, 0, "FULL"), (100, 0, "FULL"), (100, 60, "ECL")])
def test_new_full_and_eclipse_show_the_word_without_an_arrow(pct, eclipse, word):
    scene = settled(pct, eclipse=eclipse)
    (x, y, text, _), = scene.screen.texts
    assert text == word and x > CARD + 2
    assert not any(CARD <= px < x and py < 7 for px, py in lit(scene))


def test_unsynced_clock_shows_sync_card():
    scene = MoonPreview(NEW, year=1970)
    for _ in range(150):
        scene.step(40)
    assert [t[2] for t in scene.screen.texts] == ["SYNC"]


@pytest.mark.parametrize("pct", [2, 25, 59, 80, 98])
def test_rail_fill_matches_the_lit_fraction(pct):
    scene = settled(pct)
    p = scene.page
    row = scene.screen.px[7 * 32 + CARD:8 * 32]
    fill = pct * 21 // 100
    assert len(row) == 22
    assert row[fill] == p.litc  # Pearl leader.
    track = row[fill + 1:]
    assert all(c == track[0] for c in track)
    assert sum(track[0].to_bytes(3, "big")) < sum(p.midc.to_bytes(3, "big")) // 3


@pytest.mark.parametrize("waxing", [True, False])
def test_rail_glint_runs_with_the_light(waxing):
    positions = []
    for elapsed, scene in visit(80, waxing=waxing):
        if elapsed < 4_900:
            continue
        row = scene.screen.px[7 * 32 + CARD:7 * 32 + CARD + 16]
        glint = [i for i, c in enumerate(row) if c not in (scene.page.midc,)]
        positions.append(glint[0] if glint else None)
    moves = [b - a for a, b in zip(positions, positions[1:])
             if a is not None and b is not None and a != b]
    assert moves and all(m == (1 if waxing else -1) for m in moves)


def test_card_survives_brightness_one():
    scene = settled(59)
    p = scene.page
    survives = lambda c: any(v >= 174 for v in c.to_bytes(3, "big"))
    for x, y in lit(scene):
        if x >= CARD and y < 7:
            assert survives(scene.screen.px[y * 32 + x])
    assert survives(p.litc)


def test_wide_font_drops_the_arrow_before_the_value():
    font = Font({k: ["######"] * 5 for k in preview_font().glyphs})
    scene = settled(59, font=font)
    assert [t[2] for t in scene.screen.texts] == ["59%"]


def passage(scene, slot, elapsed):
    scene.page.shown = slot * 13_000
    scene.screen.clear()
    scene.page.passage(elapsed, R(1))
    return lit(scene)


def shower(month, day):
    scene = MoonPreview(NEW)
    scene.month, scene.day = month, day
    scene.page.compute_phase()
    return scene


@pytest.mark.parametrize("month,day,on", [
    (1, 2, True), (1, 3, True), (1, 4, True), (1, 5, False), (1, 1, False),
    (4, 22, True), (5, 6, True), (8, 11, True), (8, 13, True), (10, 21, True),
    (11, 17, True), (12, 13, True), (12, 15, True), (12, 16, False), (12, 18, False),
    (6, 15, False)])
def test_shower_peaks_turn_on_meteor_visits(month, day, on):
    scene = shower(month, day)
    assert scene.page.shw is on
    # At 1.4 s a meteor's embers cross (3, 2) or its mirror; a satellite is
    # then at (10, 4).
    meteors = {s for s in range(11)
               if {(3, 2), (28, 2)} & passage(scene, s, 1400).keys()}
    assert meteors == ({0, 2, 4, 5, 6, 8, 10} if on else {0, 5})


def test_shower_meteors_follow_the_3_0_path_and_satellite_keeps_its_slot():
    old, new = MoonPreview(OLD), shower(1, 3)
    for t in range(0, 3800, 40):
        assert passage(old, 0, t) == passage(new, 0, t) == passage(new, 2, t)
        assert passage(old, 5, t) == passage(new, 5, t)
        assert passage(old, 3, t) == passage(new, 3, t)


def sky(hour, minute):
    scene = MoonPreview(NEW)
    scene.clock.hour, scene.clock.minute, scene.clock.now_ms = hour, minute, 0
    scene.page.dim = 100
    scene.page.build_pal()
    return [int.from_bytes(scene.page.pal[i:i + 3], "big") for i in (0, 3, 6)]


def test_evening_sky_deepens_without_a_jump_on_the_hour():
    for boundary in (4, 7, 10, 18, 21, 24):
        before, after = sky(boundary - 1, 59), sky(boundary % 24, 0)
        for a, b in zip(before, after):
            assert max(abs(x - y) for x, y in zip(a.to_bytes(3, "big"),
                                                   b.to_bytes(3, "big"))) <= 3
    old = MoonPreview(OLD)
    old.clock.hour, old.clock.minute, old.clock.now_ms = 19, 30, 0
    old.page.dim = 100
    old.page.build_pal()
    assert sky(19, 30)[0] == int.from_bytes(old.page.pal[0:3], "big")
    night = sky(21, 30)[0].to_bytes(3, "big")
    assert night[2] > 2 * max(night[0], night[1])  # Deep blue, not grey.


@pytest.mark.parametrize("pct", [8, 59, 100])
def test_opening_matches_3_0_frame_for_frame(pct):
    scenes = [MoonPreview(src) for src in (OLD, NEW)]
    for s in scenes:
        s.clock.hour = 19
        s.page.loop()
        s.phase(pct)
    for _ in range(3_760 // 40):
        assert scenes[0].step(40) == scenes[1].step(40)
