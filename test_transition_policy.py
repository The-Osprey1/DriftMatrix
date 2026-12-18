"""The narrow rollout changes exactly two settings, even for a custom loop."""
import json
from unittest.mock import Mock

import pytest

import rotation_policy as policy


CURRENT = {"appDurationMs": 9500, "transitionEffect": "Dim", "transitionDurationMs": 360}
CUSTOM = policy.LoopState(("Time", "ocean", "Time"), ("Date", "moon"))


def panel(monkeypatch, *, transitions=("Slide", "Dim")):
    session = Mock()
    session.get.return_value.json.return_value = {"transitions": list(transitions), "effects": ["Slide"]}
    monkeypatch.setattr(policy, "verify_panel_stable", Mock(side_effect=[(123, 125), (128, 130)]))
    monkeypatch.setattr(policy, "fetch_state", Mock(return_value=CUSTOM))
    settings = dict(CURRENT)
    monkeypatch.setattr(policy, "fetch_rotation_settings", lambda *_: settings.copy())
    session.patch.side_effect = lambda *args, json, **kw: (settings.update(json), Mock(status_code=200))[1]
    return session, settings


def test_scoped_update_and_rollback_keep_custom_loop_and_visit_length(tmp_path, monkeypatch):
    session, settings = panel(monkeypatch)
    change = policy.apply_policy(session, transitions=policy.TARGET_SETTINGS, backup_dir=tmp_path / "apply")
    assert change.settings_changed and not change.order_changed
    assert change.postflight_uptimes == (128, 130)
    assert json.loads(change.order_backup.read_text()) == CUSTOM.payload()
    saved = json.loads(change.settings_backup.read_text())
    assert saved == CURRENT
    assert session.patch.call_args.kwargs["json"] == {
        "transitionEffect": "Slide", "transitionDurationMs": 480}
    assert settings["appDurationMs"] == CURRENT["appDurationMs"]
    policy.verify_panel_stable.side_effect = [(135, 137), (140, 142)]
    policy.apply_policy(session, transitions={**saved, "appDurationMs": 1, "brightness": 1},
                        backup_dir=tmp_path / "restore")
    assert session.patch.call_args.kwargs["json"] == {
        "transitionEffect": "Dim", "transitionDurationMs": 360}
    assert settings == CURRENT and session.patch.call_count == 2
    session.put.assert_not_called()


def test_effects_list_does_not_imply_transition_support(tmp_path, monkeypatch):
    session, settings = panel(monkeypatch, transitions=("Dim",))
    with pytest.raises(RuntimeError, match="advertise"):
        policy.apply_policy(session, transitions=policy.TARGET_SETTINGS, backup_dir=tmp_path)
    assert settings == CURRENT
    session.patch.assert_not_called()
    session.put.assert_not_called()
    assert not list(tmp_path.iterdir())


def test_scoped_noop_preserves_foreign_order_and_skips_all_writes(tmp_path, monkeypatch):
    session, _ = panel(monkeypatch)
    result = policy.apply_policy(session, transitions=CURRENT, backup_dir=tmp_path)
    assert not result.settings_changed and not result.order_changed
    assert not list(tmp_path.iterdir())
    session.patch.assert_not_called()
    session.put.assert_not_called()


@pytest.mark.parametrize("bad", [None, True, -1, 5001, "360", 123.4])
def test_broken_backup_never_reaches_patch(bad):
    with pytest.raises(ValueError):
        policy.transition_fields({**CURRENT, "transitionDurationMs": bad})


def test_inconsistent_order_readback_does_not_overwrite_an_external_change(tmp_path, monkeypatch):
    session, _ = panel(monkeypatch)
    policy.fetch_state.side_effect = [CUSTOM, policy.TARGET_STATE]
    with pytest.raises(RuntimeError, match="App order"):
        policy.apply_policy(session, transitions=policy.TARGET_SETTINGS, backup_dir=tmp_path)
    session.put.assert_not_called()
    assert len(list(tmp_path.glob("*.json"))) == 2
