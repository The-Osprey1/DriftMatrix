from datetime import datetime, timezone
from io import BytesIO
import pytest
from PIL import Image
from visual_system import measure_text
from weather.outfit_advice import OutfitAdvice
from weather.outfit_cards import card_words, build_frames, make_gif, card_width, build_payload
from weather.outfit_settings import OutfitSettings

END=datetime(2026,11,15,tzinfo=timezone.utc)
def example(*items): return OutfitAdvice(END.date(),END,40,70,items,())

@pytest.mark.parametrize("items,lead", [
    (("TEE","PANTS","JACKET FOR COOL HOURS","SUN HAT"), "JACKET"),
    (("TEE","PANTS","UMBRELLA"), "UMBRELLA"),
    (("WARM LAYERS","WINTER COAT","HAT/GLOVES","GRIP BOOTS"), "GRIP"),
    (("LONG SLEEVES","PANTS","LIGHT JACKET","RAIN SHELL"), "RAIN"),
])
def test_all_items_are_full_words_and_the_priority_item_leads(items,lead):
    a=example(*items); words=card_words(a)
    assert words[0]==lead
    assert all(card_width(word)<=32 for word in words)
    frames=build_frames(a)
    assert len(frames)==len(words)+1 and all(f.size==(32,8) for f in frames)
    data,delay,count=make_gif(a)
    with Image.open(BytesIO(data)) as image:
        assert image.n_frames==count
        for i in range(count):
            image.seek(i)
            assert image.info["duration"]==delay
            assert list(image.convert("RGB").getdata()) == list(frames[i].getdata())

@pytest.mark.parametrize("pace,delay",[("relaxed",3960),("normal",3000),("quick",2040)])
def test_pacing(pace,delay):
    data,ms,count=make_gif(example("TEE","PANTS"),OutfitSettings(pace=pace))
    assert ms==delay and ms%120==0 and count==3


def test_wire_size_and_lifetime_for_complicated_forecast():
    import json
    from datetime import timedelta
    a=example("WARM LAYERS","WINTER COAT","HAT/GLOVES","GRIP BOOTS")
    p=build_payload(a,OutfitSettings(),END-timedelta(minutes=10))
    assert len(json.dumps(p).encode())+22 < 2048
    assert p["lifetimeMs"]==600000
    assert p["durationMs"]==3000*len(build_frames(a))
    assert "text" not in p


def test_memory_guard_falls_back_when_space_unknown_or_low():
    from unittest.mock import Mock
    from datetime import timedelta
    from weather.outfit_cards import payload_for_panel
    a=example("TEE","PANTS")
    now=END-timedelta(hours=1)
    session=Mock()
    session.get.return_value.json.return_value={"largestFreeBlockBytes":500}
    low, enabled=payload_for_panel(a,OutfitSettings(),session,"http://clock",1,now)
    assert not enabled and low["text"]==a.text
    session.get.return_value.json.return_value={}
    missing,enabled=payload_for_panel(a,OutfitSettings(),session,"http://clock",1,now)
    assert not enabled and "text" in missing
    session.get.return_value.json.return_value={"largestFreeBlockBytes":100000}
    card,enabled=payload_for_panel(a,OutfitSettings(),session,"http://clock",1,now)
    assert enabled and "text" not in card and "durationMs" in card


def test_fallback_still_respects_reading_pace():
    from unittest.mock import Mock
    from datetime import timedelta
    from weather.outfit_cards import payload_for_panel
    session=Mock(); session.get.return_value.json.return_value={"largestFreeBlockBytes":1}
    a=example("TEE","PANTS")
    relaxed,_=payload_for_panel(a,OutfitSettings(pace="relaxed"),session,"http://clock",1,END-timedelta(hours=1))
    quick,_=payload_for_panel(a,OutfitSettings(pace="quick"),session,"http://clock",1,END-timedelta(hours=1))
    assert relaxed["scroll"]["speed"] < quick["scroll"]["speed"]
    assert relaxed["scroll"]["holdMs"] > quick["scroll"]["holdMs"]


def test_actual_weather_loop_delivers_card_page_and_preferences(tmp_path,monkeypatch):
    from datetime import timedelta
    from types import SimpleNamespace
    from unittest.mock import Mock
    from weather import weather_brief_push as worker
    from weather.outfit_settings import save
    now=datetime.now(timezone.utc); end=datetime.combine((now+timedelta(days=1)).date(),datetime.min.time(),timezone.utc)
    a=OutfitAdvice(end.date(),end,48,76,("TEE","PANTS","JACKET FOR COOL HOURS"),())
    settings=OutfitSettings(8,18,"cool","quick"); path=tmp_path/"prefs.json"; save(path,settings)
    session=Mock(); session.headers={}; session.get.return_value.json.return_value={"largestFreeBlockBytes":100000}
    monkeypatch.setattr(worker.requests,"Session",lambda:session)
    fetch=Mock(return_value=SimpleNamespace(outfit=a)); monkeypatch.setattr(worker,"fetch_weather",fetch)
    monkeypatch.setattr(worker,"read_panel_health",lambda *a,**kw:None)
    monkeypatch.setattr(worker,"choose_scene",lambda *a,**kw:SimpleNamespace(kind="current",icon_kind="clear",text="70",low_f=50,high_f=70))
    monkeypatch.setattr(worker,"build_payload",lambda *a,**kw:{"text":"CURRENT"})
    monkeypatch.setattr(worker,"push_payload",lambda *a,**kw:None)
    monkeypatch.setattr(worker,"deliver_extra_pages",lambda *a,**kw:None)
    monkeypatch.setattr(worker,"report_activity",lambda *a,**kw:None)
    sent=[]; monkeypatch.setattr(worker,"push_page",lambda s,u,n,p,**kw:sent.append((n,p)))
    worker.run(once=True,outfit_preferences_path=path)
    assert fetch.call_args.kwargs["outfit_preferences"]==settings
    assert len(sent)==1 and sent[0][0]=="tomorrowwear"
    from weather.outfit_cache import load as load_cache, FILENAME
    assert load_cache(path.parent/FILENAME) == a
    assert sent[0][1]["durationMs"]==6000
    assert "text" not in sent[0][1]
