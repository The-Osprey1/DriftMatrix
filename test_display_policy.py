"""Exercise the shared Hub client with offline HTTP and deterministic clocks."""
from contextlib import contextmanager
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import display_policy as policy
import panel_gate
import pc_stats_push as pc
from focus_sprint import Phase
from panel_client import ActivationOutcome, MutationPriority, PanelClientError
from runtime_paths import data_directory
from test_panel_client import FakeClock, FakeResponse
from test_utility_hub import FakePanel, SequenceProbe, sample
import utility_hub as hub


URL = "http://192.0.2.45"


@pytest.fixture
def panel(tmp_path):
    session = Mock()
    session.put.return_value = FakeResponse()
    with data_directory(tmp_path):
        yield policy.HubPanelClient(URL, session=session, clock=FakeClock())


@pytest.mark.parametrize("app", ["notify0", "iss0", "ghsentinel"])
def test_optional_interruptions_stay_in_rotation_while_busy(panel, app):
    panel.busy = lambda: True
    panel.push(app, {"durationMs": 10000, "lifetimeMs": 45000})
    suppressed = panel.activate(app)
    assert not suppressed.sent and suppressed.reason == "busy"
    assert panel.session.put.call_count == 1
    assert panel.session.put.call_args.kwargs["json"] == {"durationMs": 4000, "lifetimeMs": 45000}
    assert panel.seconds_until_activation() == 0
    panel.busy = lambda: False
    assert panel.activate_app(app).sent
    assert not policy.yield_to_cue(URL)


@pytest.mark.parametrize("app", ["companion0", "commute0", "miku0", "planes0", "countdown"])
def test_duration_adapts_at_next_push_without_touching_cached_art(panel, app):
    source = {"durationMs": 8000, "lifetimeMs": 60000, "draw": [["pixel", 1, 2, "#ff00aa"]]}
    still = {**source, "draw": []}
    panel.push_app(app, source, static_payload=still)
    assert panel.session.put.call_args.kwargs["json"] == {**source, "durationMs": 6000}
    panel.busy = lambda: True
    panel._latch_static("test fallback")
    panel.push_app(app, source, static_payload=still)
    assert panel.session.put.call_args.kwargs["json"] == {**still, "durationMs": 4000}
    assert source["durationMs"] == still["durationMs"] == 8000
    assert panel.session.put.call_count == 2
    panel.session.get.assert_not_called()


@pytest.mark.parametrize("app", ["quake0", "quake1", "networksentinel", "nextup", "focus",
                                 "deskreminder", "onair0", "nowplaying", "custom"])
def test_protected_visits_are_unchanged(panel, app):
    panel.busy = lambda: True
    source = {"durationMs": 12500, "lifetimeMs": 60000}
    panel.push_app(app, dict(source))
    assert panel.session.put.call_args.kwargs["json"] == source


@pytest.mark.parametrize("source", [{"durationMs": 1500}, {"text": "Scrolling copy", "durationMs": 9000}, {}])
def test_never_extend_or_cut_scrolling_text(panel, source):
    panel.busy = lambda: True
    panel.push_app("planes0", dict(source))
    assert panel.session.put.call_args.kwargs["json"] == source


@pytest.mark.parametrize("app", ["quake0", "networksentinel", "nextup", "focus", "deskreminder", "onair0"])
def test_foreground_cue_protects_only_its_panel_and_expires(panel, monkeypatch, app):
    now = 1000
    monkeypatch.setattr(policy, "time", SimpleNamespace(time=lambda: now))
    panel.busy = lambda: True
    assert panel.activate_app(app).sent
    assert policy.yield_to_cue(URL + "/")
    assert not policy.yield_to_cue("http://192.0.2.46")
    now += 9
    panel.clock.advance(9)
    assert policy.yield_to_cue(URL)
    assert panel.activate_app("focus").reason == "cooldown"
    now += 1
    assert not policy.yield_to_cue(URL)


def test_quiet_hours_and_emergency_use_the_existing_panel_rules(panel):
    panel.busy = lambda: True
    panel.clock.wall = datetime(2026, 12, 15, 22)
    assert panel.activate_app("focus").reason == "quiet-hours"
    assert not policy.yield_to_cue(URL)
    assert panel.activate_app("quake0", ignore_quiet_hours=True).sent
    assert policy.yield_to_cue(URL)
    assert panel.activate_app("quake0", ignore_quiet_hours=True).reason == "cooldown"


def test_failed_activation_does_not_claim_the_foreground(panel):
    panel.session.put.return_value = FakeResponse(503)
    with pytest.raises(PanelClientError):
        panel.activate_app("deskreminder")
    assert not policy.yield_to_cue(URL)
    assert panel.seconds_until_activation() > 0


def test_signal_io_failure_does_not_repeat_a_successful_activation(panel, monkeypatch):
    monkeypatch.setattr(policy, "atomic_json", Mock(side_effect=OSError("read-only")))
    assert panel.activate_app("focus").sent
    assert not policy.yield_to_cue(URL)
    assert panel.session.put.call_count == 1


def test_hub_uses_live_context_before_optional_scenes(monkeypatch):
    focus, meeting = Mock(), Mock(active_session=None)
    focus.engine.state.phase = Phase.IDLE
    runner = Mock()
    monkeypatch.setattr(hub, "configure_logging", Mock())
    monkeypatch.setattr(hub, "build_focus_controller", Mock(return_value=focus))
    monkeypatch.setattr(hub, "build_meeting_controller", Mock(return_value=meeting))
    monkeypatch.setattr(hub, "UtilityHubRunner", runner)
    config = hub.HubConfig(panel_url=URL, network=hub.NetworkConfig(enabled=False),
                           reminders_enabled=True, game_mode=hub.GameModeHubConfig(enabled=True),
                           quakes=hub.QuakesHubConfig(enabled=True))
    hub.run_hub(config)
    services = runner.call_args.args[0]
    game = next(s for s in services if isinstance(s, hub.game_mode.GameModeController))
    quake = next(s for s in services if isinstance(s, hub.quake_watch.QuakeWatchController))
    desk = next(s for s in services if isinstance(s, hub.desk_reminder.ReminderController))
    assert services.index(focus) < services.index(desk) < services.index(meeting)
    assert services.index(meeting) < services.index(game) < services.index(quake)
    assert game.panel_url == URL
    panel = quake.scene.panel
    assert isinstance(panel, policy.HubPanelClient)
    assert not panel.busy()
    focus.engine.state.phase = Phase.FOCUS_RUNNING
    assert panel.busy()
    focus.engine.state.phase = Phase.FOCUS_PAUSED
    assert not panel.busy()
    meeting.active_session = object()
    assert panel.busy()
    meeting.active_session = None
    game.is_gaming = lambda: True
    assert panel.busy()


def test_network_retries_a_confirmed_outage_without_resending_the_page():
    down = sample(router=False, wan=None, dns=None, login=None, latency=None)
    clock, panel = FakeClock(), FakePanel()
    panel.activate_app = Mock(side_effect=[
        ActivationOutcome(False, "cooldown", MutationPriority.OUTAGE, 7),
        ActivationOutcome(True, "sent", MutationPriority.OUTAGE),
    ])
    controller = hub.NetworkSentinelController(hub.NetworkConfig(), SequenceProbe([down]*6),
                                                panel, clock=clock)
    for _ in range(3):
        assert not controller.tick().activated
        clock.advance(5)
    assert not controller.tick().activated
    panel.activate_app.assert_called_once_with("networksentinel", priority=MutationPriority.OUTAGE, fast=False)
    clock.advance(2)
    assert controller.tick().activated
    assert not controller.tick().activated
    assert panel.activate_app.call_count == 2
    assert len(panel.pushes) == 1


def test_pc_rechecks_when_a_foreground_cue_arrives_while_waiting_for_the_gate(panel, monkeypatch):
    @contextmanager
    def gate(source, op, app, **kwargs):
        record = Mock(op=op)
        if source == pc.GATE_SOURCE:
            # Simulate the Hub winning the write lock just before PC Stats.
            assert not policy.yield_to_cue(URL)
            assert panel.activate_app("deskreminder").sent
            yield record
            assert record.op != "activate"
        else:
            yield record
            assert policy.yield_to_cue(URL)  # visible before the lock is released

    monkeypatch.setattr(panel_gate, "mutation", gate)
    put = Mock()
    monkeypatch.setattr(pc.requests, "put", put)
    assert pc.activate_app(settings=pc.PCSettings(panel_url=URL)) is None
    put.assert_not_called()
    assert panel.session.put.call_count == 1


def test_network_recovery_supersedes_a_waiting_outage():
    down = sample(router=False, wan=None, dns=None, login=None, latency=None)
    clock, panel = FakeClock(), FakePanel()
    panel.activate_app = Mock(return_value=ActivationOutcome(False, "cooldown", MutationPriority.OUTAGE, 10))
    controller = hub.NetworkSentinelController(hub.NetworkConfig(), SequenceProbe([down]*3 + [sample()]*7),
                                               panel, clock=clock)
    for _ in range(9):
        result = controller.tick()
        clock.advance(1)
    assert result.decision.is_recovery
    clock.advance(5)
    assert not controller.tick().activated
    assert panel.activate_app.call_count == 2  # outage and BACK
