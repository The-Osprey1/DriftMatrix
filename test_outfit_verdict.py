from datetime import datetime,timedelta,timezone
from io import BytesIO
import base64
import pytest
from PIL import Image
from weather.outfit_advice import OutfitAdvice
from weather import outfit_cards, outfit_cache

NOW=datetime(2026,11,14,12,tzinfo=timezone.utc); END=datetime(2026,11,15,tzinfo=timezone.utc)
def advice(*items): return OutfitAdvice(END.date(),END,40,70,items,())

@pytest.mark.parametrize("items,expected",[(('TEE','PANTS','JACKET FOR COOL HOURS'),'JACKET'),
    (('TEE','PANTS','UMBRELLA'),'RAIN'),(('TEE','PANTS','RAIN SHELL'),'RAIN'),
    (('WARM LAYERS','WINTER COAT','GRIP BOOTS'),'BOOTS'),(('TEE','PANTS','LIGHT LAYER'),'LAYER'),
    (('TEE','SHORTS'),'TEE'),(('SWEATER','PANTS','COAT'),'COAT')])
def test_verdict_is_short_and_matches_highest_priority(items,expected):
    a=advice(*items); assert outfit_cards.verdict_word(a)==expected
    body=outfit_cards.build_verdict(a,NOW)
    assert body["durationMs"]==6000 and body["lifetimeExpiry"]=="remove"
    with Image.open(BytesIO(base64.b64decode(body["icon"]))) as image:
        assert image.size==(32,8) and image.n_frames==2
        frames=[]
        for index,duration in enumerate((1200,4800)):
            image.seek(index); assert image.info["duration"]==duration
            frames.append(image.convert("RGB").copy())
        assert list(frames[0].getdata())!=list(frames[1].getdata())
        icon=Image.open(BytesIO(base64.b64decode(__import__("weather.outfit_advice",fromlist=["outfit_icon"]).outfit_icon(a.icon_kind)))).convert("RGB")
        assert list(frames[0].getdata())==list(outfit_cards.card_frame("TMRW",icon).getdata())
        assert list(frames[1].getdata())==list(outfit_cards.card_frame(expected,icon).getdata())

def test_verdict_expires_at_midnight():
    a=advice("TEE")
    assert outfit_cards.build_verdict(a,END-timedelta(seconds=3))["lifetimeMs"]==3000
    with pytest.raises(ValueError): outfit_cards.build_verdict(a,END)

def test_cache_roundtrip_freshness_and_wrong_date(tmp_path):
    path=tmp_path/outfit_cache.FILENAME; a=advice("TEE","PANTS")
    outfit_cache.save(path,a,NOW)
    assert outfit_cache.load(path,NOW+timedelta(minutes=10))==a
    with pytest.raises(ValueError): outfit_cache.load(path,NOW+timedelta(minutes=16))
    with pytest.raises(ValueError): outfit_cache.load(path,END)
    path.write_text("{")
    with pytest.raises(ValueError): outfit_cache.load(path,NOW)

def test_low_memory_still_shows_short_verdict():
    from unittest.mock import Mock
    session=Mock(); session.get.return_value.json.return_value={"largestFreeBlockBytes":1}
    body,animated=outfit_cards.verdict_for_panel(advice("TEE","PANTS","UMBRELLA"),session,"http://clock",3,NOW)
    assert not animated and body["text"]=="RAIN" and body["durationMs"]==6000
