from datetime import datetime, timedelta, timezone
from io import BytesIO
import base64, json
from PIL import Image
from weather import outfit_advice as o

NOW=datetime(2026,11,14,12,tzinfo=timezone.utc)
EXPIRY=datetime(2026,11,15,tzinfo=timezone.utc)
def advice(*items):
    return o.OutfitAdvice(EXPIRY.date(),EXPIRY,48,76,items,())

def test_relevant_layer_comes_before_basics_and_preserves_all_recommendations():
    a=advice("TEE","PANTS","JACKET FOR COOL HOURS","SUN HAT")
    assert a.text == "TMRW  JACKET COOL HOURS  TEE  PANTS  SUN HAT"
    p=o.build_payload(a,NOW)
    assert p["scroll"]["speed"]==100 and p["scroll"]["holdMs"]==1600
    assert p["repeat"]==1 and "durationMs" not in p
    assert p["icon"]==o.outfit_icon("jacket")
    assert p["lifetimeMs"]==900000


def test_rain_snow_and_wind_are_first_and_all_items_remain():
    examples=[(("TEE","PANTS","UMBRELLA","SUN HAT"),"UMBRELLA","umbrella"),
              (("LONG SLEEVES","PANTS","LIGHT JACKET","RAIN SHELL"),"RAIN SHELL","raincoat"),
              (("WARM LAYERS","WINTER COAT","HAT/GLOVES","GRIP BOOTS"),"GRIP BOOTS","boots"),
              (("TEE","SHORTS","WIND SHELL"),"WIND SHELL","jacket")]
    for items,lead,kind in examples:
        a=advice(*items); p=o.build_payload(a,NOW)
        assert a.text.startswith("TMRW  "+lead+"  ")
        assert all(item in a.text for item in items)
        assert p["icon"]==o.outfit_icon(kind)
        assert len(json.dumps(p).encode()) < 2048
        with Image.open(BytesIO(base64.b64decode(p["icon"]))) as img:
            assert img.size==(8,8) and img.n_frames==1


def test_midnight_expiry():
    p=o.build_payload(advice("TEE"),EXPIRY-timedelta(seconds=10))
    assert p["lifetimeMs"]==10000
