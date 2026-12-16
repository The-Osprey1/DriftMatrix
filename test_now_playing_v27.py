"""Device-side Now Playing 2.7, with the existing offline Berry boundaries."""

import json
from pathlib import Path
import random

import pytest

from now_playing_bridge import install_source
from now_playing_review import MediaPreview
from weather.berry_lite import BerryObject, Program
from weather.minify_ax import minify


ROOT = Path(__file__).parent
OLD = (ROOT / "now_playing-v2.6.ax").read_text(encoding="utf-8")
NEW = (ROOT / "now_playing-v2.7.ax").read_text(encoding="utf-8")
URL = "http://192.0.2.54:8765/nowplaying"
WIRED = install_source(NEW, URL)


class Shared(BerryObject):
    def __init__(self):
        self.calls = []

    def set(self, key, value):
        self.calls.append((key, value))
        return True


@pytest.fixture
def shared(monkeypatch):
    runtime = Program.run
    store = Shared()

    def run(program, natives):
        return runtime(program, dict(natives, shared=store))

    monkeypatch.setattr(Program, "run", run)
    return store


def poll(r, mode, identity="a", title="WAIT", **metadata):
    r.body = json.dumps({"p": True, "a": mode, "i": identity, "t": title, "g": 12, **metadata})
    r.status = 200
    r.page.on_state(r.body, r.status)


@pytest.mark.parametrize("source", [NEW, WIRED])
def test_brief_skips_yield_once_and_only_settled_track_interrupts(source, shared):
    r = MediaPreview(source)
    poll(r, 1)
    assert r.page.should_show() and r.rotation.shows == 1
    r.page.on_show()
    for track in ("b", "c", "c", "d"):
        poll(r, 3, track, "PENDING")
        assert not r.page.should_show()
        assert r.page.identity == "a"
        assert r.page.label == "WAIT"
    assert r.rotation.advances == r.rotation.shows == 1
    r.page.on_hide()
    for _ in range(3):
        poll(r, 1, "d", "SETTLED")
    assert r.rotation.shows == 2
    assert r.page.label == "SETTLED"
    assert r.page.should_show()
    assert shared.calls == [("pace", t) for t in "mbbbbmmm"]


def test_protected_track_does_not_steal_foreground_or_replay_at_release(shared):
    r = MediaPreview(WIRED)
    poll(r, 1)
    r.page.on_show()
    poll(r, 3)
    assert not r.page.should_show()
    r.draw_at(9500)
    assert r.rotation.advances == 0
    r.page.on_hide()
    poll(r, 1)
    assert not r.page.should_show()
    assert r.rotation.shows == 1
    poll(r, 3, "next")
    poll(r, 0, "next")
    poll(r, 1, "next")
    assert r.page.should_show()
    assert r.rotation.shows == 1


@pytest.mark.parametrize("mode,duration,automatic", [(0, 7000, 0), (1, 7000, 1), (2, 4000, 0)])
def test_short_visits_expire_once_and_normal_reminder_still_works(shared, mode, duration, automatic):
    r = MediaPreview(WIRED)
    poll(r, mode)
    assert r.page.should_show()
    r.page.on_show()
    r.draw_at(1000 + duration - 1)
    assert r.rotation.advances == 0
    for t in (0, 1, 500):
        r.draw_at(1000 + duration + t)
    assert r.rotation.advances == 1 and r.rotation.shows == automatic
    r.page.on_hide()
    r.draw_at(300999)
    assert not r.page.should_show()
    r.draw_at(301000)
    assert r.page.should_show()


def test_pause_and_user_navigation_suppress_duplicate_rotation_requests(shared):
    r = MediaPreview(WIRED)
    poll(r, 1)
    r.page.on_show()
    r.page.on_button("right")
    poll(r, 1, title="A REVISED TITLE")
    r.draw_at(1001)
    poll(r, 1, p=False)
    r.draw_at(1025)
    assert not r.page.should_show() and r.rotation.advances == 0
    r.page.on_hide()
    assert r.page.columns is r.page.cards is r.page.label is None
    poll(r, 1)
    r.page.on_show()
    before = r.draw_at(1050)
    for _ in range(4):
        poll(r, 1, p=False)
    after = r.draw_at(1051)
    assert before.tobytes() == after.tobytes()
    assert r.rotation.advances == 1
    r.page.on_hide()
    assert r.page.columns is r.page.cards is r.page.label is None


@pytest.mark.parametrize("mode", [0, 1, 2, 3])
def test_pacing_hint_contains_no_track_data_and_updates_even_when_idle(shared, mode):
    r = MediaPreview(WIRED)
    for playing in (True, False):
        poll(r, mode, p=playing)
    assert shared.calls == [("pace", x) for x in ("md" if mode == 1 else "bb")]
    r.receive()
    r.receive(playing=False)
    assert len(shared.calls) == 2
    for wrong in (False, 1.5, "0", -1, 4):
        poll(r, wrong)
        assert not r.page.should_show()
    poll(r, mode, p=1)
    assert len(shared.calls) == 2


def test_legacy_bridge_requires_no_pacing_native_and_stale_media_exits_once():
    r = MediaPreview(WIRED)
    r.receive()
    assert r.rotation.shows == 1 and r.page.should_show()
    r.page.on_show()
    r.body = None
    r.draw_at(6500)
    assert r.page.should_show()
    r.draw_at(7000)
    assert not r.page.should_show()
    r.draw_at(10000)
    assert r.rotation.advances == 1


@pytest.mark.parametrize("calm", [True, False])
def test_precomputed_font_and_packed_word_breaks_match_26(calm):
    a, b = MediaPreview(OLD), MediaPreview(WIRED)
    rng = random.Random(143)
    chars = a.page.alphabet + "@$%"
    for title in [chars, "M"*120, " "*120] + ["".join(rng.choices(chars, k=rng.randint(1, 120))) for _ in range(25)]:
        for r in (a, b):
            r.receive(title, reduced_motion=calm)
        assert a.page.columns == b.page.columns
        assert a.page.cards == b.page.cards
        for index in range(max(1, len(b.page.cards)//2)):
            a.page.card_index = b.page.step = index
            assert a.draw_at(1000).tobytes() == b.draw_at(1000).tobytes()
            assert b.page.count <= len(b.page.runs) == 140


@pytest.mark.parametrize("calm", [False, True])
def test_game_keeps_complete_title_scroll_or_all_whole_cards(shared, calm):
    r = MediaPreview(WIRED)
    poll(r, 2, title="M"*120, m=calm)
    r.page.on_show()
    steps = len(r.page.cards)//2 if calm else len(r.page.columns)+8
    assert steps == (30 if calm else 727)
    for step in range(steps):
        assert r.page.step == step and r.rotation.advances == 0
        if calm:
            r.draw_at(r.now+2000)
        else:
            for frame in range(3):
                r.draw_at(r.now + (650 if not step and not frame else 25))
        assert r.page.count <= len(r.page.runs)
    assert r.rotation.advances == 1 and r.rotation.shows == 0


def test_art_and_progress_match_before_spin_up_and_reduced_motion_never_spins():
    for progress in range(-1, 25):
        a, b = MediaPreview(OLD), MediaPreview(WIRED)
        for r in (a, b):
            r.receive("WAIT", progress, reduced_motion=True)
            r.page.on_show()
        for t in (1000, 1250, 1500, 1900):
            assert a.draw_at(t).tobytes() == b.draw_at(t).tobytes()
            assert b.page.pose == 0


def test_spin_up_and_dropped_frames_advance_only_one_pose():
    r = MediaPreview(WIRED)
    r.receive("WAIT")
    r.page.on_show()
    for stamp, pose in ((1000, 0), (1190, 0), (1200, 1), (1320, 1), (1390, 2),
                        (2000, 3), (2119, 3), (2120, 4), (5000, 5)):
        r.draw_at(stamp)
        assert r.page.pose == pose


def test_new_template_is_smaller_and_retains_advertised_features():
    assert "# @version 2.7" in WIRED.splitlines()
    assert "# @feature adaptive_media" in WIRED.splitlines()
    assert "# @feature reduced_motion" in WIRED.splitlines()
    assert "__STATE_URL__" not in WIRED
    assert len(WIRED.encode()) < len(install_source(OLD, URL).encode()) - 1800
    assert minify(WIRED) == WIRED
