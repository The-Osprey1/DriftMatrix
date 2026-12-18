from datetime import datetime, timedelta, timezone
from copy import deepcopy
import pytest
from weather import outfit_advice as advice
from weather.outfit_settings import OutfitSettings, load, save

NOW=datetime(2026,11,14,12,tzinfo=timezone.utc)
def source():
    tomorrow=(NOW+timedelta(days=1)).date()
    fields={"apparent_temperature":70, "precipitation_probability":0, "precipitation":0,
            "weather_code":0, "wind_speed_10m":5, "wind_gusts_10m":8, "uv_index":0}
    hourly={"time":[f"{tomorrow}T{h:02}:00" for h in range(24)]}
    hourly.update({key:[value]*24 for key,value in fields.items()})
    hourly["apparent_temperature"][7]=38
    return {"timezone":"UTC", "hourly":hourly,
            "hourly_units":{"apparent_temperature":"°F","wind_speed_10m":"mp/h",
                "wind_gusts_10m":"mp/h","precipitation":"mm","precipitation_probability":"%"}}

def test_custom_hours_use_only_selected_period():
    normal=advice.parse_outfit(source(),NOW)
    afternoon=advice.parse_outfit(source(),NOW,OutfitSettings(start_hour=12,end_hour=17))
    assert "WARM COAT FOR COLD HOURS" in normal.items
    assert "WARM COAT FOR COLD HOURS" not in afternoon.items
    assert afternoon.low_f==70 and "12:00-17:00" in afternoon.reasons[0]

def test_comfort_changes_clothing_but_not_the_reported_forecast():
    data=source(); data["hourly"]["apparent_temperature"]=[66]*24
    cold=advice.parse_outfit(data,NOW,OutfitSettings(comfort="cool"))
    warm=advice.parse_outfit(data,NOW,OutfitSettings(comfort="warm"))
    assert "LIGHT JACKET" in cold.items and "TEE" in warm.items
    assert cold.low_f==warm.low_f==66

def test_single_hour_and_incomplete_requested_window():
    data=source(); assert advice.parse_outfit(data,NOW,OutfitSettings(12,12)).low_f==70
    data["hourly"]["apparent_temperature"][12]=None
    assert advice.optional_outfit(data,NOW,OutfitSettings(12,12)) is None
    assert advice.optional_outfit(data,NOW,OutfitSettings(13,13)) is not None

@pytest.mark.parametrize("kwargs",[{"start_hour":-1},{"end_hour":24},{"start_hour":18,"end_hour":6},
 {"start_hour":True},{"comfort":"other"},{"pace":"other"}])
def test_invalid_values_rejected(kwargs):
    with pytest.raises(ValueError): OutfitSettings(**kwargs)

def test_save_load_and_fallback(tmp_path):
    path=tmp_path/"settings.json"; expected=OutfitSettings(8,18,"cool","relaxed")
    save(path,expected); assert load(path)==expected
    path.write_text("bad"); assert load(path)==OutfitSettings()
