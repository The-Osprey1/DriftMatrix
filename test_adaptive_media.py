"""Cross the real loopback HTTP boundary without touching a user's panel."""
from datetime import datetime
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import time

import pytest

import display_policy
import gaming_context
from media_policy import MediaPolicy, Presentation
from now_playing_bridge import BridgeState, BridgeStateStore, STATE_PATH
import now_playing_push as media
from now_playing_review import MediaPreview
from runtime_paths import data_directory
from test_gaming_context import run_pc, PANEL
from test_now_playing_bridge import request, running_server
from test_now_playing_v27 import WIRED, shared
from test_panel_client import FakeClock, FakeResponse
from test_worker_lifecycle import make_config


def track(identity):
    return BridgeState(playing=True, identity=identity, text=identity.upper(), progress=15)


def test_media_http_to_resident_skips_guards_and_deactivates(tmp_path, shared):
    clock = FakeClock()
    store = BridgeStateStore(clock=clock.monotonic, stale_after=15)
    with data_directory(tmp_path):
        store.presentation = MediaPolicy(PANEL, monotonic=clock.monotonic, wall_now=clock.wall_now)
    renderer = MediaPreview(WIRED)
    with running_server(store) as server:
        def poll(identity=None, elapsed=0):
            clock.advance(elapsed)
            renderer.now = int(clock.monotonic() * 1000)
            if identity:
                store.update(track(identity))
            status, _, body = request(server, "GET", STATE_PATH)
            assert status == 200
            renderer.page.on_state(body.decode("ascii"), status)
            return json.loads(body)["a"]

        assert poll() == Presentation.NORMAL
        assert shared.calls[-1] == ("pace", "d")
        assert poll("one") == Presentation.NORMAL
        assert renderer.rotation.shows == 1
        assert shared.calls[-1] == ("pace", "m")
        renderer.page.on_show()
        assert poll("two", 1) == poll("three", 1) == poll("four", 1) == Presentation.HOLD
        assert renderer.rotation.advances == 1
        renderer.page.on_hide()
        assert poll("four", 1) == Presentation.HOLD
        assert poll("four", 1) == Presentation.NORMAL
        assert renderer.rotation.shows == 2
        assert renderer.page.label == "FOUR"
        with data_directory(tmp_path):
            display_policy.protect_cue(PANEL)
        assert poll("five", 1) == poll("five", 2) == Presentation.HOLD
        assert renderer.rotation.shows == 2
        assert not renderer.page.should_show()
        with data_directory(tmp_path):
            display_policy.publish_time(PANEL, "foreground.json", time.time() - 11)
        assert poll("five", 1) == Presentation.NORMAL
        assert renderer.page.label == "FIVE" and renderer.rotation.shows == 3
        assert poll("five", 1) == Presentation.NORMAL and renderer.rotation.shows == 3
        assert poll(elapsed=16) == Presentation.NORMAL
        assert not renderer.page.should_show()
        assert shared.calls[-1] == ("pace", "d")
        assert poll("six", 1) == Presentation.NORMAL and renderer.rotation.shows == 4


def test_passive_mode_while_busy_and_no_replay_when_work_ends(tmp_path, shared):
    clock = FakeClock()
    store = BridgeStateStore()
    busy = True
    signal = display_policy.AttentionSignal(PANEL, lambda: busy)
    renderer = MediaPreview(WIRED)
    with data_directory(tmp_path):
        store.presentation = MediaPolicy(PANEL, wall_now=clock.wall_now, monotonic=clock.monotonic)
        gaming_context.publish(PANEL, pushed_at=time.time())
        assert store.payload()["a"] == Presentation.GAME
        signal.tick()
        assert store.payload()["a"] == Presentation.PASSIVE
        assert not display_policy.attention_active("http://192.0.2.200")
        store.update(track("sample"))
        renderer.page.on_state(json.dumps(store.payload()), 200)
        assert renderer.page.should_show() and renderer.rotation.shows == 0
        assert shared.calls[-1] == ("pace", "b")
        busy = False
        signal.tick()
        assert store.payload()["a"] == Presentation.GAME
        gaming_context.publish(PANEL, pushed_at=None)
        assert store.payload()["a"] == Presentation.NORMAL
        renderer.page.on_state(json.dumps(store.payload()), 200)
        assert renderer.rotation.shows == 0


def test_attention_signal_expires_and_does_not_write_every_tick(tmp_path, monkeypatch):
    now = 200
    monkeypatch.setattr(display_policy, "time", SimpleNamespace(time=lambda: now))
    write = Mock(wraps=display_policy.publish_time)
    monkeypatch.setattr(display_policy, "publish_time", write)
    with data_directory(tmp_path):
        signal = display_policy.AttentionSignal(PANEL, lambda: True)
        signal.tick()
        now += 9
        signal.tick()
        assert write.call_count == 1
        now += 1
        signal.tick()
        assert write.call_count == 2
        now += 29
        assert display_policy.attention_active(PANEL)
        now += 1
        assert not display_policy.attention_active(PANEL)


@pytest.mark.parametrize("hour,minute,expected", [(20, 44, 1), (20, 45, 0), (1, 5, 0), (6, 20, 1)])
def test_media_obeys_configured_clock_boundaries(hour, minute, expected):
    policy = MediaPolicy(PANEL, quiet_hours={"start": "20:45", "end": "06:20"},
                         wall_now=lambda: datetime(2026, 12, 15, hour, minute))
    assert policy("song") == expected


@pytest.mark.parametrize("hour,app,seconds", [(7, "planes0", 4), (8, "commute0", 6),
                                               (10, "planes0", 6), (17, "planes0", 5),
                                               (19, "quake0", 10), (21, "focus", 10)])
def test_routine_duration_by_hour_preserves_important_pages(hour, app, seconds):
    session = Mock()
    session.put.return_value = FakeResponse()
    clock = FakeClock(wall=datetime(2026, 12, 15, hour))
    panel = display_policy.HubPanelClient(PANEL, session=session, clock=clock)
    panel.push_app(app, {"durationMs": 10000})
    assert session.put.call_args.kwargs["json"]["durationMs"] == seconds * 1000


@pytest.mark.parametrize("cpu,ram,gpu,expected", [(90, 0, 0, 0), (0, 0, 99, 0), (0, 93, 0, 1)])
def test_pc_keeps_page_but_yields_during_focus(tmp_path, monkeypatch, cpu, ram, gpu, expected):
    with data_directory(tmp_path):
        display_policy.AttentionSignal(PANEL, lambda: True).tick()
    pages, requests = run_pc(tmp_path, monkeypatch, cpu=cpu, ram=ram, gpu=gpu)
    assert pages[-1] and requests == expected


def test_configured_template_advertises_adaptive_modes_before_media_setup(make_config, monkeypatch):
    import threading
    config = make_config("media", {
        "script_path": str(Path(__file__).parent / "now_playing-v2.7.ax"), "allow_script_install": False,
    })
    monkeypatch.setattr(media, "MediaManager", object())
    monkeypatch.setattr(media, "configure_logging", Mock())
    monkeypatch.setattr(media, "resolve_lan_ip", lambda ip: "127.0.0.1")
    monkeypatch.setattr(media, "remove_legacy_pushed_app", lambda *args: False)
    monkeypatch.setattr(media, "ensure_script_installed", Mock(return_value=False))
    event = threading.Event()
    server = Mock()
    captured = []
    def start(host, port, store, ip):
        captured.append(store.payload())
        event.set()
        return server
    monkeypatch.setattr(media, "make_server", start)
    assert media.run_worker(config, event) == 0
    assert captured[0]["p"] is False and captured[0]["a"] in (0, 1)
