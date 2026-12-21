"""Ocean 5.6: the light follows the real sun at the clock's location."""
from datetime import date, timedelta
from pathlib import Path

import pytest

import ocean_sun
from ocean_atlas import build
from ocean_day_preview import Day, crossing, sun_minutes
from weather.minify_ax import minify

SOURCE = Path(__file__).resolve().with_name("ocean-v5.6.ax")
PREVIOUS = SOURCE.with_name("ocean-v5.5.ax")
TEXT = SOURCE.read_text(encoding="utf-8")
WINTER, SUMMER = date(2026, 12, 21), date(2027, 6, 21)


def test_upload_carries_its_version_and_current_tables():
    assert build(SOURCE) == TEXT
    assert ocean_sun.build(SOURCE) == TEXT
    upload = minify(TEXT)
    assert "# @version 5.6\n" in upload and len(upload.encode()) <= 15123


def test_sun_table_is_within_five_minutes_all_year():
    day = date(2027, 1, 1)
    while day.year == 2027:
        rise, fall = ocean_sun.crossings(day)
        table_rise, table_fall = sun_minutes(day)
        assert abs(table_rise - rise) <= 5 and abs(table_fall - fall) <= 5, day
        day += timedelta(days=1)


@pytest.mark.parametrize("day, offset, zone, amber", [
    (WINTER, -120, 1, False),   # night
    (WINTER, -25, 1, True),     # violet twilight before dawn
    (WINTER, 20, 0, True),      # golden morning
    (WINTER, 180, 0, False),    # day
    (SUMMER, -25, 1, True),
    (SUMMER, 20, 0, True),
    (SUMMER, 300, 0, False),
])
def test_phase_follows_sunrise(day, offset, zone, amber):
    rise, _ = sun_minutes(day)
    page = Day(TEXT, day, rise + offset).page
    assert page.zone == zone
    assert (page.mode == 1) == amber


@pytest.mark.parametrize("day", [WINTER, SUMMER])
def test_evening_runs_golden_then_violet_then_night(day):
    _, fall = sun_minutes(day)
    seen = [(Day(TEXT, day, fall + m).page.zone, Day(TEXT, day, fall + m).page.mode)
            for m in (-30, 20)]
    assert seen == [(0, 1), (1, 1)]
    assert Day(TEXT, day, fall + 120).page.mode != 1


def test_summer_sunset_is_after_8_pm_daylight_time():
    # The table is in standard time; the clock shows daylight time in June.
    _, fall = sun_minutes(SUMMER)
    assert 19 * 60 <= fall <= 19 * 60 + 15


def test_sunset_sinks_into_twilight_over_a_few_seconds():
    _, fall = sun_minutes(WINTER)
    run = Day(TEXT, WINTER, crossing(WINTER, fall + 3, -8))
    depths = []
    for _ in range(250):
        run.frame()
        depths.append(run.page.depth)
    assert depths[0] == 0 and depths[-1] == 8
    assert depths == sorted(depths)
    steps = [i for i in range(1, len(depths)) if depths[i] != depths[i - 1]]
    assert steps[-1] - steps[0] >= 40  # at least 1.6 s, not a jump


@pytest.mark.parametrize("offset, side", [(25, "east"), (-25, "west")])
def test_light_pool_sits_on_the_sun_side_and_shafts_lean_away(offset, side):
    rise, fall = sun_minutes(WINTER)
    run = Day(TEXT, WINTER, (rise if side == "east" else fall) + offset)
    beams = []
    for _ in range(300):
        run.frame()
        beams.append(run.page.beam + 3)
    centre = sum(beams) / len(beams)
    assert centre < 9 if side == "east" else centre > 23
    lean = (16 - run.page.sx) // 4
    assert lean > 0 if side == "east" else lean < 0


def test_noon_pool_is_central():
    run = Day(TEXT, WINTER, 720)
    beams = []
    for _ in range(300):
        run.frame()
        beams.append(run.page.beam + 3)
    assert 13 <= sum(beams) / len(beams) <= 19


def test_before_the_clock_is_set_it_shows_day_without_failing():
    run = Day(TEXT, WINTER, 0)
    run.hour = -1
    run.page.k = 999
    run.page.zone = -1
    run.page.loop()
    run.frame()
    assert run.page.zone == 0


def calls(source, minute, alt=0):
    total = 0
    for start in (0, 7777, 15554):
        run = Day(source, WINTER, minute, alt)
        run.ms = start
        for _ in range(600):
            run.frame()
            total += run.screen.calls
    return total / 1800


@pytest.mark.parametrize("minute", [720, 21 * 60])
def test_drawing_calls_stay_level_with_55(minute):
    assert calls(TEXT, minute) <= calls(PREVIOUS.read_text(encoding="utf-8"), minute) + 4


def test_kelp_forest_draws_no_more_than_the_wreck():
    assert calls(TEXT, 720, 2) <= calls(TEXT, 720, 1)


def test_anglerfish_redraw_is_only_in_56_and_keeps_its_lure_under_the_halo():
    from ocean_atlas import pose_rows
    for pose in range(3):
        new, old = pose_rows(7, pose, angler=True), pose_rows(7, pose)
        assert new != old and len(new[0]) == len(old[0]) == 11
        assert new[2][9] in "LAW"          # the bulb, where the halo is cast
        assert new[0][6:9] == list("JJJ")  # the stalk arches over the head
        assert sum(row.count("W") for row in new) >= 4  # fangs
    assert build(PREVIOUS) == PREVIOUS.read_text(encoding="utf-8")


def visits(minute, n=4000):
    page = Day(TEXT, WINTER, minute).page
    kinds = []
    for _ in range(n):
        page.enter(False)
        kinds.append((page.kind, page.turn))
    return kinds


@pytest.mark.parametrize("minute", [720, 22 * 60])
def test_octopus_is_rare_and_always_turns_back(minute):
    kinds = visits(minute)
    octopus = [turn for kind, turn in kinds if kind == 10]
    assert 0.005 < len(octopus) / len(kinds) < 0.06
    assert all(9 <= turn <= 14 for turn in octopus)
    assert 0.005 < sum(kind == 11 for kind, _ in kinds) / len(kinds) < 0.06


def test_octopus_creeps_in_and_darts_out():
    run = Day(TEXT, WINTER, 720)
    page = run.page
    while page.kind != 10:
        page.rest[0] = 0
        page.enter(False)
    page.side, page.travel = 1, 0
    xs = []
    while page.kind == 10 and len(xs) < 4000:
        run.frame()
        xs.append((page.side, page.travel // page.speed))
    turned = next(i for i, (side, _) in enumerate(xs) if side != xs[0][0])
    assert page.kind == -1                      # it left
    assert turned > 2 * (len(xs) - turned)      # the way out is much faster
    assert max(travel for _, travel in xs[:turned]) <= 14 + page.span


def test_bobbin_blinks_and_flaps_from_the_sprite_sheet():
    from ocean_atlas import pose_rows
    poses = [pose_rows(11, pose, angler=True) for pose in range(3)]
    assert poses[0][1][3] == "W" and poses[2][1][3] == "J"   # blink
    assert poses[0][3][0] == "T" and poses[1][4][0] == "T"   # fin flaps


def kelp_pixels(minute, alt):
    run = Day(TEXT, WINTER, minute, alt)
    run.page.kind, run.page.gap, run.page.school = -1, 10 ** 9, -10 ** 9
    for _ in range(40):
        px = run.frame()
    return px


def test_kelp_forest_is_a_third_biome_by_day():
    reef, kelp = kelp_pixels(720, 0), kelp_pixels(720, 2)
    assert sum(a != b for a, b in zip(reef, kelp)) >= 20
    # At night the third pick keeps the channel.
    assert kelp_pixels(22 * 60, 2) == kelp_pixels(22 * 60, 0)


def test_each_biome_comes_up_about_a_third_of_visits():
    page = Day(TEXT, WINTER, 720).page
    seen = []
    for _ in range(600):
        page.on_hide()
        page.on_show()
        seen.append(page.alt)
    for biome in (0, 1, 2):
        assert 0.25 < seen.count(biome) / len(seen) < 0.42


def test_sea_lions_patrol_only_the_kelp_forest_by_day():
    for minute, alt, expect in ((720, 2, True), (720, 0, False), (22 * 60, 2, False)):
        page = Day(TEXT, WINTER, minute, alt).page
        kinds = []
        for _ in range(600):
            page.enter(False)
            kinds.append(page.kind)
        share = kinds.count(12) / len(kinds)
        assert (0.25 < share < 0.55) if expect else share == 0


def test_kelp_forest_grows_on_rock_not_coral():
    def palette(alt):
        run = Day(TEXT, WINTER, 720, alt)
        run.page.kind, run.page.gap = -1, 10 ** 9
        run.page.rq = -1
        run.frame()
        return [run.page.rc[n] for n in range(16)], run.page.rq
    (reef, q1), (kelp, q2) = palette(0), palette(2)
    assert q1 == q2
    assert all(a != b for a, b in zip(reef[:6], kelp[:6]))   # coral swapped
    assert reef[10:] == kelp[10:]                            # deep unchanged
