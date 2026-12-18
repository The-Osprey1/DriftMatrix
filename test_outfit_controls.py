from unittest.mock import Mock
import pytest
from weather import outfit_controls as controls
from weather.outfit_settings import load, OutfitSettings
from desk_controls import ControlsModel, DeskControls


def test_replay_shows_fresh_details_as_queued_notification(tmp_path):
    from datetime import datetime, timedelta, timezone
    from weather.outfit_cache import save, FILENAME
    from weather.outfit_advice import OutfitAdvice
    now=datetime.now(timezone.utc); end=datetime.combine((now+timedelta(days=1)).date(), datetime.min.time(),timezone.utc)
    advice=OutfitAdvice(end.date(),end,40,70,("TEE","PANTS","UMBRELLA"),())
    save(tmp_path/FILENAME,advice)
    session=Mock(); session.get.return_value.json.return_value={"version":"1.2.2","largestFreeBlockBytes":100000}
    controls.replay(session,"http://clock",tmp_path)
    session.post.assert_called_once()
    call=session.post.call_args
    assert call.args[0]=="http://clock/api/v1/notifications"
    assert call.kwargs["json"]["stack"] is True and call.kwargs["json"]["name"]=="outfitdetail"
    assert call.kwargs["json"]["durationMs"]>6000
    assert call.kwargs["json"]["icon"].startswith("data:image/gif;base64,")
    assert "lifetimeMs" not in call.kwargs["json"]
    session.put.assert_not_called()


def test_replay_refuses_missing_or_stale_cache(tmp_path):
    from datetime import datetime, timedelta, timezone
    from weather.outfit_cache import save, FILENAME
    from weather.outfit_advice import OutfitAdvice
    session=Mock()
    with pytest.raises(ValueError): controls.replay(session,"http://clock",tmp_path)
    now=datetime.now(timezone.utc); end=datetime.combine((now+timedelta(days=1)).date(),datetime.min.time(),timezone.utc)
    save(tmp_path/FILENAME,OutfitAdvice(end.date(),end,40,70,("TEE",),()),now-timedelta(minutes=16))
    with pytest.raises(ValueError): controls.replay(session,"http://clock",tmp_path)
    session.post.assert_not_called()


def test_outfit_tab_saves_preferences_and_demo_replay_is_offline(tmp_path,desktop_tk):
    import tkinter as tk
    root=tk.Toplevel(desktop_tk); root.withdraw()
    try:
        app=DeskControls(root,ControlsModel(tmp_path),demo=True); tab=app.outfit_controls
        tab["start"].set("9"); tab["end"].set("18")
        tab["comfort"].set("I get cold easily"); tab["pace"].set("Relaxed (4 seconds)")
        tab["save"]()
        assert load(tmp_path/"outfit_settings.json")==OutfitSettings(9,18,"cool","relaxed")
        tab["start"].set("23"); tab["end"].set("2"); tab["save"]()
        assert load(tmp_path/"outfit_settings.json")==OutfitSettings(9,18,"cool","relaxed")
        assert "hours" in tab["message"].get().lower()
        tab["replay"](); assert "demo" in tab["message"].get().lower()
    finally: root.destroy()
