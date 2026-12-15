"""Create an offline, word-by-word 32x8 outfit card sequence."""
from __future__ import annotations
import base64
from io import BytesIO
from PIL import Image
from visual_system import measure_text, draw_text, new_frame, PEARL
try:
    from . import outfit_advice
    from .outfit_settings import OutfitSettings
except ImportError:
    import outfit_advice
    from outfit_settings import OutfitSettings

# Preserve complete words; context-sensitive qualifier follows its garment.
WORDS = {
    "WARM COAT FOR COLD HOURS": ("WARM", "COAT", "WHEN", "COLD"),
    "JACKET FOR COOL HOURS": ("JACKET", "WHEN", "COOL"),
    "HAT/GLOVES": ("HAT", "GLOVES"),
}
TOMORROW_LIGHT = (168, 219, 255)
TOMORROW_SHADE = (91, 148, 215)

def card_words(advice):
    # Match the existing priority-first order without losing any clothing item.
    ordered = advice.text.removeprefix("TMRW  ")
    labels = ordered.split("  ")
    text = []
    for label in labels:
        key = {"WARM COAT COLD HOURS":"WARM COAT FOR COLD HOURS",
               "JACKET COOL HOURS":"JACKET FOR COOL HOURS"}.get(label, label)
        text.extend(WORDS.get(key, tuple(label.split())))
    return tuple(text)

def card_width(word):
    # Compact the repeated LL by one inter-letter pixel to fit UMBRELLA.
    return measure_text(word) - (1 if word == "UMBRELLA" else 0)

def card_frame(word, icon):
    width = card_width(word)
    if width > 32:
        raise ValueError("Card word exceeds display width")
    frame=new_frame()
    # Wider words use the full panel. The artwork remains on other cards.
    show_icon=width <= 23
    x0=9 if show_icon else 0
    # Hold the silhouette still. The cool tomorrow cue gives way to the
    # full-colour garment as the verdict appears, without a third GIF frame.
    cue = word == "TMRW"
    if show_icon:
        for y in range(8):
            for x in range(8):
                color = icon.getpixel((x, y))
                if cue and any(color):
                    color = TOMORROW_LIGHT if color[1] >= 181 else TOMORROW_SHADE
                frame[y][x] = color
    x = x0 + (32-x0-width)//2
    if word == "UMBRELLA":
        for i, ch in enumerate(word):
            x += draw_text(frame, ch, x, 1, PEARL)
            if i < len(word)-1 and i != 5:
                x += 1
    else:
        draw_text(frame, word, x, 1, TOMORROW_LIGHT if cue else PEARL)
    image=Image.new("RGB",(32,8))
    image.putdata([pixel for row in frame for pixel in row])
    return image

def build_frames(advice):
    icon=Image.open(BytesIO(base64.b64decode(outfit_advice.outfit_icon(advice.icon_kind)))).convert("RGB")
    words = card_words(advice)
    # Keep a multiword recommendation together, then establish the day.
    lead_label = advice.text.removeprefix("TMRW  ").split("  ")[0]
    lead_key = {"WARM COAT COLD HOURS":"WARM COAT FOR COLD HOURS",
                "JACKET COOL HOURS":"JACKET FOR COOL HOURS"}.get(lead_label, lead_label)
    lead_count = len(WORDS.get(lead_key, tuple(lead_label.split())))
    sequence = (*words[:lead_count], "TMRW", *words[lead_count:])
    return [card_frame(word, icon) for word in sequence]

def make_gif(advice, settings=None):
    settings=settings or OutfitSettings()
    frames=build_frames(advice)
    # Every duration is an exact multiple of 120 ms, the device rendering cadence.
    delay={"relaxed":3960,"normal":3000,"quick":2040}[settings.pace]
    stream=BytesIO()
    frames[0].save(stream,format="GIF",save_all=True,append_images=frames[1:],
                   duration=delay,loop=0,optimize=False,disposal=1)
    return stream.getvalue(),delay,len(frames)


def build_payload(advice, settings=None, now=None):
    """One time-limited page, with stationary word cards in a single GIF."""
    import json
    from datetime import datetime, timedelta
    settings = settings or OutfitSettings()
    now = now or datetime.now(advice.expires_at.tzinfo)
    if now.tzinfo is None:
        now = now.replace(tzinfo=advice.expires_at.tzinfo)
    remaining = int((advice.expires_at.timestamp()-now.timestamp())*1000)
    if remaining <= 0 or now.astimezone(advice.expires_at.tzinfo).date()+timedelta(days=1) != advice.forecast_date:
        raise ValueError("outfit forecast is no longer tomorrow")
    gif, delay, count = make_gif(advice, settings)
    payload = {"icon": base64.b64encode(gif).decode("ascii"), "backgroundColor": "#000000",
               "durationMs": delay * count, "lifetimeMs": min(900_000, remaining),
               "lifetimeExpiry": "remove"}
    # Include the modern firmware data-URL prefix in the conservative wire budget.
    if len(json.dumps(payload).encode("utf-8")) + 22 >= 2048:
        raise ValueError("Outfit card payload exceeds the 2 KB panel budget")
    return payload


def payload_for_panel(advice, settings, session, base_url, timeout, now=None):
    """Use animated cards only with measured contiguous memory headroom.

    Firmware decodes the full-width GIF into the shared heap. When the panel
    cannot prove the required space, keep the existing small-icon ticker.
    """
    import json
    import requests
    import firmware_compat
    def fallback():
        payload=outfit_advice.build_payload(advice, now)
        payload["scroll"]={**payload["scroll"],
                           "speed": {"relaxed":65,"normal":100,"quick":125}[settings.pace],
                           "holdMs": {"relaxed":2200,"normal":1600,"quick":1000}[settings.pace]}
        return payload
    try:
        candidate=build_payload(advice, settings, now)
        wire=firmware_compat.prepare_payload(base_url,candidate)
        byte_count=len(json.dumps(wire).encode("utf-8"))
        response=session.get(base_url.rstrip("/")+"/api/v1/device",timeout=timeout)
        response.raise_for_status()
        device=response.json()
        free=device.get("largestFreeBlockBytes") if isinstance(device, dict) else None
        if type(free) is not int or free < byte_count*10+4096:
            return fallback(), False
        return candidate, True
    except (ValueError, TypeError, KeyError, requests.RequestException):
        return fallback(), False


VERDICT_WORDS = {"boots":"BOOTS", "raincoat":"RAIN", "umbrella":"RAIN", "coat":"COAT", "tee":"TEE"}

def verdict_word(advice):
    if advice.icon_kind == "jacket":
        return "LAYER" if "LIGHT LAYER" in advice.items and not any(
            item in advice.items for item in ("WIND SHELL","LIGHT JACKET","JACKET FOR COOL HOURS")) else "JACKET"
    return VERDICT_WORDS[advice.icon_kind]

def build_verdict(advice, now=None):
    """Brief tomorrow label, then a large stationary weather decision."""
    import json
    from datetime import datetime, timedelta
    now=now or datetime.now(advice.expires_at.tzinfo)
    if now.tzinfo is None: now=now.replace(tzinfo=advice.expires_at.tzinfo)
    remaining=int((advice.expires_at.timestamp()-now.timestamp())*1000)
    if remaining <= 0 or now.astimezone(advice.expires_at.tzinfo).date()+timedelta(days=1)!=advice.forecast_date:
        raise ValueError("outfit forecast is no longer tomorrow")
    icon=Image.open(BytesIO(base64.b64decode(outfit_advice.outfit_icon(advice.icon_kind)))).convert("RGB")
    frames=[card_frame("TMRW",icon),card_frame(verdict_word(advice),icon)]
    stream=BytesIO()
    frames[0].save(stream,format="GIF",save_all=True,append_images=frames[1:],
                   duration=[1200,4800],loop=0,optimize=False,disposal=1)
    payload={"icon":base64.b64encode(stream.getvalue()).decode("ascii"),"backgroundColor":"#000000",
             "durationMs":6000,"lifetimeMs":min(900000,remaining),"lifetimeExpiry":"remove"}
    if len(json.dumps(payload).encode())+22 >= 2048: raise ValueError("verdict too large")
    return payload

def verdict_for_panel(advice, session, base_url, timeout, now=None):
    """Use the short two-card verdict when memory allows, or a static verdict."""
    import json
    import requests
    import firmware_compat
    def fallback():
        from datetime import datetime, timedelta
        stamp=now or datetime.now(advice.expires_at.tzinfo)
        if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=advice.expires_at.tzinfo)
        remaining=int((advice.expires_at.timestamp()-stamp.timestamp())*1000)
        if remaining<=0 or stamp.astimezone(advice.expires_at.tzinfo).date()+timedelta(days=1)!=advice.forecast_date:
            raise ValueError("outfit forecast is no longer tomorrow")
        return {"text":verdict_word(advice),"font":"small","textColor":"#EEE3CE",
                "icon":outfit_advice.outfit_icon(advice.icon_kind),"iconMode":"fixed",
                "durationMs":6000,"lifetimeMs":min(900000,remaining),"lifetimeExpiry":"remove"}
    try:
        candidate=build_verdict(advice,now)
        wire=firmware_compat.prepare_payload(base_url,candidate)
        size=len(json.dumps(wire).encode())
        r=session.get(base_url.rstrip("/")+"/api/v1/device",timeout=timeout); r.raise_for_status()
        data=r.json(); free=data.get("largestFreeBlockBytes") if isinstance(data,dict) else None
        if type(free) is int and free >= size*10+4096: return candidate,True
    except (ValueError,TypeError,KeyError,requests.RequestException):
        pass
    return fallback(),False
