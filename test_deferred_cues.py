"""Exercise the controllers with deterministic clocks and no panel traffic."""

from datetime import datetime
from unittest.mock import Mock, call

import pytest

import desk_reminder as reminders
import meeting_sentinel as meeting
from focus_control import CommandType
from focus_controller import FocusController, FocusPolicy
from focus_sprint import Phase
from panel_client import ACTIVE_APP_PATH, ActivationOutcome, MutationPriority, PanelClient
from test_focus_controller import FakeClock, FakeQueue, make_command


SENT = ActivationOutcome(True, "sent", MutationPriority.FOCUS)
QUIET = ActivationOutcome(False, "quiet-hours", MutationPriority.FOCUS)


def cooldown(seconds):
    return ActivationOutcome(False, "cooldown", MutationPriority.FOCUS, seconds)


def make_focus(tmp_path, panel, clock):
    queue = FakeQueue([make_command(CommandType.START, minutes=1)])
    return FocusController(panel, queue=queue, clock=clock, state_path=tmp_path / "focus.json")


def make_reminder(tmp_path, panel, clock):
    path = tmp_path / "reminder.json"
    reminders.schedule(path, "TEA", 1, now=clock.wall_time() - 60)
    return reminders.ReminderController(
        panel, path=path, clock=clock.wall_time, monotonic=clock.monotonic,
    )


def make_meeting(tmp_path, panel, clock):
    detector = Mock(return_value=meeting.ActiveMicSession("Teams", "teams.exe", clock.wall_time()))
    return meeting.MeetingSentinelController(panel, clock=clock, detector=detector)


def test_overlapping_cues_share_the_global_panel_cooldown(tmp_path):
    clock = FakeClock()
    clock.wall_now = lambda: datetime(2026, 12, 15, 12, 0)
    clock.sleep = clock.advance
    session = Mock()
    session.get.return_value.status_code = session.put.return_value.status_code = 200
    session.get.return_value.json.return_value = {"version": "1.2.2", "uptimeSeconds": 3600}
    panel = PanelClient("http://panel.invalid", session=session, clock=clock)
    focus = make_focus(tmp_path, panel, clock)
    desk = make_reminder(tmp_path, panel, clock)

    assert panel.activate_app("nextup", priority=MutationPriority.NEXT_UP).sent
    assert not focus.tick().activated
    assert desk.tick() == "due" and desk.announced is None
    clock.advance(panel.seconds_until_activation())
    assert focus.tick().activated
    assert desk.tick() == "due" and desk.announced is None
    clock.advance(panel.seconds_until_activation())
    assert not focus.tick().activated
    assert desk.tick() == "due" and desk.announced is not None
    activations = [request.kwargs["json"]["name"] for request in session.put.call_args_list
                   if request.args[0].endswith(ACTIVE_APP_PATH)]
    assert activations == ["nextup", "focus", reminders.APP_NAME]


@pytest.mark.parametrize("factory", [make_focus, make_reminder, make_meeting])
def test_retry_on_first_eligible_tick_does_not_need_another_push(tmp_path, factory):
    panel, clock = Mock(), FakeClock()
    service = factory(tmp_path, panel, clock)
    panel.activate_app.side_effect = [cooldown(2.5), SENT]
    initial = service.tick()
    if factory is make_focus:
        assert initial.pushed and initial.panel_deferred and not initial.activated
    elif factory is make_meeting:
        assert initial.pushed and not initial.activated
    else:
        assert initial == "due" and service.announced is None
    clock.advance(2)
    service.tick()
    assert panel.activate_app.call_count == 1
    clock.advance(.5)
    result = service.tick()
    if factory is make_focus:
        assert result.activated and not result.panel_deferred and not result.pushed
    elif factory is make_meeting:
        assert result.activated and not result.pushed
    else:
        assert service.announced == reminders.read_reminder(service.path).id
    panel.push_app.assert_called_once()
    clock.advance(5)
    service.tick()
    expected = {
        make_focus: call("focus", priority=MutationPriority.FOCUS),
        make_reminder: call(reminders.APP_NAME, priority=MutationPriority.FOCUS),
        make_meeting: call(meeting.APP_NAME),
    }
    assert panel.activate_app.call_args_list == [expected[factory]] * 2


@pytest.mark.parametrize("factory", [make_focus, make_reminder, make_meeting])
@pytest.mark.parametrize("outcome", [QUIET, TimeoutError("ambiguous send")])
def test_quiet_or_uncertain_request_does_not_replay(tmp_path, factory, outcome):
    panel, clock = Mock(), FakeClock()
    service = factory(tmp_path, panel, clock)
    panel.activate_app.side_effect = [cooldown(2), outcome]
    service.tick()
    clock.advance(2)
    service.tick()
    clock.advance(10)
    service.tick()
    assert panel.activate_app.call_count == 2
    if factory is make_reminder:
        assert service.announced is None


@pytest.mark.parametrize("factory", [make_focus, make_reminder, make_meeting])
def test_repeated_cooldowns_cannot_extend_original_deadline(tmp_path, factory):
    panel, clock = Mock(), FakeClock()
    service = factory(tmp_path, panel, clock)
    panel.activate_app.return_value = cooldown(10)
    for _ in range(5):
        service.tick()
        clock.advance(10)
    assert panel.activate_app.call_count == 3
    assert panel.push_app.call_count == 5  # Still available in ordinary rotation.


@pytest.mark.parametrize("factory", [make_focus, make_reminder])
def test_cue_waits_for_successful_push_and_respects_panel_backoff(tmp_path, factory):
    panel, clock = Mock(), FakeClock()
    service = factory(tmp_path, panel, clock)
    panel.push_app.side_effect = [OSError("offline"), None]
    panel.activate_app.return_value = SENT
    service.tick()
    service.tick()
    panel.push_app.assert_called_once()
    panel.activate_app.assert_not_called()
    clock.advance(5)
    service.tick()
    panel.activate_app.assert_called_once()


@pytest.mark.parametrize("command", [CommandType.PAUSE, CommandType.STOP])
def test_superseded_focus_start_never_takes_the_foreground(tmp_path, command):
    panel, clock = Mock(), FakeClock()
    service = make_focus(tmp_path, panel, clock)
    panel.activate_app.side_effect = [cooldown(4), QUIET]
    service.tick()
    service.queue.add(make_command(command, command_id="00000000-0000-0000-0000-000000000002"))
    clock.advance(1)
    assert not service.tick().activated
    clock.advance(3)
    assert not service.tick().activated
    assert panel.activate_app.call_count == (1 if command == CommandType.STOP else 2)


def test_focus_done_cue_expires_during_slow_push(tmp_path):
    panel, clock = Mock(), FakeClock()
    service = make_focus(tmp_path, panel, clock)
    panel.activate_app.return_value = SENT
    service.tick()
    clock.advance(60)
    panel.push_app.side_effect = lambda *a, **kw: clock.advance(6)
    done = service.tick()
    assert done.phase == Phase.FOCUS_DONE_CUE and done.pushed and not done.activated
    panel.activate_app.assert_called_once()


def test_focus_paused_visibility_expires_during_slow_push(tmp_path):
    panel, clock = Mock(), FakeClock()
    service = make_focus(tmp_path, panel, clock)
    service.policy = FocusPolicy(paused_visibility_seconds=2)
    panel.activate_app.return_value = SENT
    service.tick()
    service.queue.add(make_command(CommandType.PAUSE, command_id="00000000-0000-0000-0000-000000000002"))
    panel.push_app.side_effect = lambda *a, **kw: clock.advance(3)
    paused = service.tick()
    assert paused.phase == Phase.FOCUS_PAUSED and paused.pushed and not paused.activated
    panel.activate_app.assert_called_once()


@pytest.mark.parametrize("change", ["dismiss", "replace", "expire", "corrupt"])
def test_old_reminder_never_activates_after_change(tmp_path, change):
    panel, clock = Mock(), FakeClock()
    service = make_reminder(tmp_path, panel, clock)
    if change == "expire":
        clock.advance(reminders.DUE_WINDOW_SECONDS - 1)
    panel.activate_app.return_value = cooldown(2)
    service.tick()
    if change == "dismiss":
        service.path.unlink()
    elif change == "replace":
        reminders.schedule(service.path, "BREAK", 1, now=clock.wall_time())
    elif change == "corrupt":
        service.path.write_text("broken")
    clock.advance(2)
    service.tick()
    panel.activate_app.assert_called_once()
    assert service.announced is None


def test_reminder_dismissed_during_push_does_not_activate(tmp_path):
    panel, clock = Mock(), FakeClock()
    service = make_reminder(tmp_path, panel, clock)
    panel.push_app.side_effect = lambda *a, **kw: service.path.unlink()
    service.tick()
    panel.activate_app.assert_not_called()


def test_failed_on_air_push_cannot_leave_busy_signal_after_call(tmp_path):
    panel, clock = Mock(), FakeClock()
    service = make_meeting(tmp_path, panel, clock)
    panel.push_app.side_effect = OSError("offline")
    assert not service.tick().pushed
    assert service.active_session is not None
    service.detector.return_value = None
    assert not service.tick().active
    assert service.active_session is None
    panel.activate_app.assert_not_called()
    panel.delete_pushed_app.assert_not_called()


def test_on_air_cue_starts_after_first_successful_push_and_ends_with_call(tmp_path):
    panel, clock = Mock(), FakeClock()
    service = make_meeting(tmp_path, panel, clock)
    panel.push_app.side_effect = [OSError("offline"), None]
    panel.activate_app.return_value = cooldown(2)
    assert not service.tick().pushed
    panel.activate_app.assert_not_called()
    clock.advance(5)
    assert service.tick().pushed
    service.detector.return_value = None
    clock.advance(2)
    assert service.tick().deleted
    assert service.active_session is None
    panel.activate_app.assert_called_once()


def test_on_air_undated_scans_do_not_repeat_or_replace_the_cue(tmp_path):
    panel, clock = Mock(), FakeClock()
    service = make_meeting(tmp_path, panel, clock)
    service.detector.side_effect = lambda: meeting.ActiveMicSession(
        "Teams", "teams.exe", clock.wall_time(), elapsed_known=False,
    )
    panel.activate_app.side_effect = [cooldown(2), SENT]
    assert service.tick().pushed
    clock.advance(1)
    assert not service.tick().activated
    clock.advance(1)
    assert service.tick().activated
    panel.push_app.assert_called_once()


def test_back_to_back_calls_replace_the_old_pending_cue(tmp_path):
    panel, clock = Mock(), FakeClock()
    service = make_meeting(tmp_path, panel, clock)
    panel.activate_app.side_effect = [cooldown(2), QUIET]
    assert service.tick().pushed
    clock.advance(1)
    service.detector.return_value = meeting.ActiveMicSession("Teams", "teams.exe", clock.wall_time())
    assert service.tick().pushed
    clock.advance(1)
    assert not service.tick().activated
    assert panel.activate_app.call_count == 2
