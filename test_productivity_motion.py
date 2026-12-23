"""Offline regressions for the desk pages' real, firmware-prefixed GIFs."""
from __future__ import annotations

import pytest

import commute_radar as commute
import firmware_compat
import focus_sprint_preview as focus
import github_sentinel as github
from information_preview import decode
import meeting_sentinel as meeting
import network_sentinel_preview as network
import notify_mirror as mirror
import visual_system as visual


def on_wire(payload):
    endpoint = "offline://productivity-motion"
    firmware_compat.observe_device(endpoint, {"version": "1.2.2"})
    entry = decode(firmware_compat.prepare_payload(endpoint, payload))
    assert entry["bytes"] < 2048
    assert entry["iconBytes"] <= 1024
    for frame in entry["frames"]:
        assert frame[8::32] == ["000000"] * 8
    return entry


@pytest.mark.parametrize("state", [s for s in focus.FocusState if s is not focus.FocusState.IDLE])
@pytest.mark.parametrize("animated", [False, True])
def test_focus_exact_shared_palette_roundtrip(state, animated):
    entry = on_wire(focus.build_payload(state, remaining=90, total=300, animated=animated))
    frames = focus.icon_frames(state, animated=animated)
    assert len(entry["frames"]) == len(frames)
    assert entry["bytes"] < 1600
    for actual, expected in zip(entry["frames"], frames):
        assert [actual[y * 32 + x] for y in range(8) for x in range(8)] == [
            "%02x%02x%02x" % pixel for row in expected for pixel in row
        ]


@pytest.mark.parametrize("kind", ["mail", "chat", "bell"])
def test_notification_motion_survives_one_bit_and_keeps_exact_holds(kind):
    entry = on_wire(mirror.build_payload(mirror.AppRule("sample", "NOTE", kind), 3))
    assert sum(entry["durations"]) == len(mirror.icon_frames(kind)) * 120
    assert all(d > 0 and d % 120 == 0 for d in entry["durations"])
    assert entry["loop"]
    frames = entry["frames"]
    assert len({tuple(c >= 174 for c in bytes.fromhex("".join(frame))) for frame in frames}) >= 3


def test_bell_lip_never_clips_and_clapper_lags_one_beat():
    frames = mirror.bell_frames()
    for previous, current in zip(frames[-1:] + frames[:-1], frames):
        lip = [x for x in range(8) if previous[5][x] != visual.BLACK]
        clapper = [x for x in range(8) if current[6][x] != visual.BLACK]
        assert len(lip) == 6
        assert clapper == lip[2:4]


@pytest.mark.parametrize("traffic", list(commute.TrafficCondition))
def test_road_moves_one_pixel_per_beat_across_the_seam(traffic):
    estimate = commute.CommuteEstimate("WORK", 30, 20, traffic)
    entry = on_wire(commute.build_commute_payload(estimate))
    frames = entry["frames"]
    assert entry["durations"] == [120] * 4
    for a, b in zip(frames, frames[1:] + frames[:1]):
        assert a[:224] == b[:224]
        assert b[224:232] == a[225:232] + a[224:225]


@pytest.mark.parametrize("percent", [0, 17, 30, 50, 67, 83, 100])
def test_network_loss_preserves_six_beats_even_for_consecutive_omissions(percent):
    entry = on_wire(network.build_payload("loss", loss_percent=percent))
    assert entry["durations"] == [120] * 6
    # The outer arcs of omitted packets must stay dark at brightness one.
    for phase, frame in enumerate(entry["frames"]):
        lit = any(max(bytes.fromhex(frame[32 * y + x])) >= 174 for x, y in network.WIFI_ARCS[-1])
        assert lit == (phase not in network.loss_omission_phases(percent))


def test_success_light_traces_once_and_settles_on_the_complete_check():
    run = github.WorkflowRun("a/b", 1, "completed", "success")
    motion = on_wire(github.build_ci_payload(run))
    still = on_wire(github.build_ci_payload(run, animated=False))
    assert not motion["loop"] and not still["loop"]
    assert motion["durations"] == [120] * 8
    assert motion["frames"][0] == motion["frames"][-1] == still["frames"][0]
    assert len({tuple(f) for f in motion["frames"]}) == 7
    for frame in motion["frames"]:
        assert [p for i, p in enumerate(frame) if i % 32 >= 9] == [
            p for i, p in enumerate(still["frames"][0]) if i % 32 >= 9]


@pytest.mark.parametrize(("build", "count"), [
    (lambda anim: github.build_ci_payload(github.WorkflowRun("a/b", 2, "completed", "failure"), anim), 6),
    (lambda anim: github.build_ci_payload(github.WorkflowRun("a/b", 3, "in_progress", None), anim), 4),
    (lambda anim: github.build_pr_payload(github.PRRadarReport("a/b", 4, 2, 49 * 3600), anim), 4),
    (lambda anim: meeting.build_meeting_payload(meeting.ActiveMicSession("Zoom", "z.exe", 0, 30), anim), 6),
])
def test_activity_loops_have_a_complete_static_pose_and_frozen_values(build, count):
    normal, safety = build(True), build(False)
    assert normal["draw"] == safety["draw"]
    motion, still = on_wire(normal), on_wire(safety)
    assert motion["durations"] == [120] * count
    assert motion["loop"] and not still["loop"]
    assert still["frames"] == [motion["frames"][0]]
