"""Ocean 5.4: tail beats that follow swimming speed, and a rare original Bobbin."""
from pathlib import Path

from ocean_atlas import build
from test_ocean_v53 import Clock
from weather.minify_ax import minify

SOURCE = Path(__file__).resolve().with_name("ocean-v5.4.ax")
TEXT = SOURCE.read_text(encoding="utf-8")
BOBBIN = {0xFFA8EC, 0xE070C8, 0xB0509F, 0xFFD2F0, 0x7A2F80}


def test_upload_carries_its_version_and_fits_the_trial_size():
    # Ocean 5.2.1 (13,034 bytes) ran at 70.3% of script memory on the clock.
    upload = minify(TEXT)
    assert build(SOURCE) == TEXT
    assert "# @version 5.4\n" in upload and len(upload.encode()) <= 13034


def test_bobbin_is_rare_in_both_habitats():
    for hour in (12, 20):
        page = Clock(TEXT, hour).page
        kinds = []
        for _ in range(600):
            page.enter(False)
            kinds.append(page.kind)
        share = kinds.count(10) / len(kinds)
        assert 0.01 < share < 0.08, (hour, share)


def test_bobbin_hops_across_and_leaves():
    clock = Clock(TEXT, 12)
    page = clock.page
    page.kind, page.span, page.speed, page.travel, page.age, page.fin, page.side = 10, 7, 260, 0, 0, 0, 1
    rows, seen = set(), 0
    for _ in range(2000):
        px, _ = clock.frame()
        lit = [i for i, c in enumerate(px) if c in BOBBIN]
        if lit:
            seen += 1
            rows.add(min(i // 32 for i in lit))
        if page.kind != 10:
            break
    assert seen > 40 and len(rows) >= 2 and page.kind == -1


def test_tail_beats_faster_when_swimming_faster():
    clock = Clock(TEXT, 12)
    clock.frame()
    page = clock.page
    page.kind, page.pose, page.span, page.speed, page.travel, page.age, page.fin, page.turn = 0, 0, 11, 400, 0, 0, 0, 0
    page.swim(25, 0)
    assert page.fin == 25 * 6  # the slowest point of the stroke
