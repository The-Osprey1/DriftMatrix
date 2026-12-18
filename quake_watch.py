"""Quake Watch for AWTRIX -- was that an earthquake?

Alert-only, and only while it matters (2026-11-28, the user's rule): a quake
shows while it is happening -- 15 minutes from its origin time -- and the
chance page shows only while a bigger one is a real possibility.  Most days
neither appears.

Felt, not merely near: a small quake counts only close by and a big one from
far away (``felt_radius_km``).  The newest felt quake is the one shown, and the
panel is asked to bring it forward once.  Quakes come from USGS's real-time
past-hour feed (regenerated every minute), polled every 60 s, or every 20 s
while a felt quake is under an hour old.  Every 5 minutes the biggest felt M4+
of the past week is checked against its USGS aftershock forecast; while the
one-week chance of an M5+ (after a smaller quake) or of one bigger than the
mainshock (after an M5 or more) is 10% or more, a second page (``quake1``)
shows it, until the forecast's week ends.

This is not an early warning: USGS posts a quake a minute or more after it
happens, long after the shaking has arrived.

    icon   magnitude-colored expanding rings
    lane   magnitude and distance in two held rows; one proximity rail

Distance is measured from the configured origin. The full description (place,
direction and age) goes to the log. A still fallback preserves both readings.

Data is USGS over HTTPS, public and keyless: the real-time GeoJSON summary
feed the "Latest Earthquakes" map uses, and the FDSN event service for the
week of forecast candidates and their forecasts.
"""

from __future__ import annotations

from dataclasses import dataclass
import base64
import io
import json
import logging
import math
from pathlib import Path
import struct
import subprocess
import threading
import time
from typing import Any, Callable, Iterable
import wave

from PIL import Image

from panel_scene import PresenceScene, encode_icon_gif, https_get, lane_payload, run_scene
from visual_system import (
    LANE_WIDTH, LEVEL_COLORS, PEARL, RGB, Frame,
    WIDTH, HEIGHT, draw_text, gamma_lerp, measure_text, measure_text_3x3, new_frame, put_pixel,
    render_glance_lane, scale_color,
)

APP_NAME = "quake0"
FORECAST_APP_NAME = "quake1"
HOME_LAT = 33.87529
HOME_LON = -117.56644
# An outer limit only; ``felt_radius_km`` decides what is shown.
DEFAULT_RADIUS_KM = 400.0
# Felt range: ~20 km for an M2.5, x2.5 per magnitude unit (80 km at M4,
# 200 km at M5).  Checked against 2026-11-28: the M5.0 and M4.6 ~82 km away
# were felt here; the M3.7s at the same spot were not.
FELT_RADIUS_AT_M25_KM = 20.0
# A quake is shown while it is happening: 15 minutes from its origin time,
# whatever its size (it used to grow to 12 hours for an M5).
SHOW_MINUTES = 15
POLL_SECONDS = 60.0
BURST_POLL_SECONDS = 20.0
BURST_WINDOW_MINUTES = 60  # the live feed covers the past hour
# A ShakeAlert origin ("ew...") and its catalogue event can both be listed
# for a minute or two with different ids and magnitudes.  Only reports from
# different networks are merged: a swarm puts real quakes a minute apart.
DUPLICATE_SECONDS = 10
DUPLICATE_KM = 50.0
SEQUENCE_RADIUS_KM = 30.0
FORECAST_MIN_MAGNITUDE = 4.0
FORECAST_LOOKBACK_DAYS = 7
FORECAST_REFRESH_SECONDS = 300.0
# Below this mainshock the page asks about an M5+; from it up, about a bigger quake.
BIG_ONE_MAGNITUDE = 5.0
# The chance page shows only while a bigger quake is a real possibility.  The
# typical California chance after an M5 is ~5% (2026-11-28 read 4-5%).
ELEVATED_CHANCE = 0.10
FORECAST_LABEL = "1 Week"
# PC alarm: strong shaking (Modified Mercalli VI: felt by all, furniture moves,
# slight damage) predicted at home.  Roughly M6.0 within 15 km, M7.0 within
# 47 km, M7.8 within 106 km.  Only a quake still on the panel sounds.
DANGER_MMI = 6.0
ALARM_MAX_AGE_MINUTES = SHOW_MINUTES
# The alarm unmutes its speaker and raises it to at least this level for the
# length of the alarm, then puts both back (the user asked for this,
# 2026-11-28, after a test played into a muted monitor).
ALARM_MIN_VOLUME = 0.8
# The alarm sound: a CC0 recording (sounds/CREDITS.md), chosen by the user
# 2026-11-28 over synthesized tones.  siren_wav() stands in if it is missing.
ALARM_SOUND_PATH = Path(__file__).resolve().parent / "sounds" / "evacuation-alarm-2.wav"
# Night wake: a dangerous quake lights a dark panel for 90 s at day brightness,
# then puts power and brightness back.  Nightkeeper reads the change as a manual
# override and holds until its next transition, so it does not fight back.
WAKE_SECONDS = 90.0
WAKE_BRIGHTNESS = 45
WAKE_RESTORE_GIVE_UP_SECONDS = 600.0
# The newest data: USGS's real-time past-hour feed, regenerated every minute
# and cached at most 60 s.  It covers the whole US; range is applied here.
LIVE_FEED_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson"
STALE_FEED_MINUTES = 5
FEED_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
FEED_TIMEOUT_SECONDS = 10
KM_PER_MILE = 1.609344
COMPASS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


@dataclass(frozen=True)
class Quake:
    event_id: str
    magnitude: float
    place: str
    time_ms: int
    lat: float
    lon: float
    depth_km: float


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(max(0.0, min(1.0, a))))


def validate_home(home):
    try:
        lat, lon = home
        if (any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                for v in (lat, lon)) or not -90 <= lat <= 90 or not -180 <= lon <= 180):
            raise ValueError()
        return float(lat), float(lon)
    except (TypeError, ValueError):
        raise ValueError('Earthquake origin requires finite latitude/longitude in range') from None


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(x, y)) % 360


def compass(deg: float) -> str:
    return COMPASS[int(((deg % 360) + 22.5) // 45) % 8]


def parse_quakes(document: dict[str, Any]) -> list[Quake]:
    if not isinstance(document, dict) or not isinstance(document.get('features'), list):
        raise ValueError('Earthquake feed must contain a features list')
    quakes = []
    for feature in document['features']:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") or {}
        geometry = feature.get('geometry') or {}
        if not isinstance(props, dict) or not isinstance(geometry, dict):
            continue
        coords = geometry.get('coordinates') or []
        if props.get("type", "earthquake") != "earthquake":
            continue  # quarry blasts and explosions are in the same feed
        if not isinstance(coords, (list, tuple)) or len(coords) < 2:
            continue
        try:
            magnitude, stamp = props.get('mag'), props.get('time')
            depth = coords[2] if len(coords) > 2 and coords[2] is not None else 0
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                   for v in (magnitude, stamp, depth)) or stamp <= 0:
                continue
            lat, lon = validate_home((coords[1], coords[0]))
            identifier = feature.get('id')
            if not isinstance(identifier, str) or not identifier.strip():
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        quakes.append(Quake(
            event_id=identifier,
            magnitude=float(magnitude),
            place=str(props.get("place") or ""),
            time_ms=int(stamp), lon=lon, lat=lat, depth_km=float(depth),
        ))
    return quakes


def window_minutes(magnitude: float) -> int:
    """How long a quake stays on the panel: while it is happening, whatever its size."""
    return SHOW_MINUTES


def magnitude_level(magnitude: float) -> str:
    if magnitude < 3.0:
        return "good"
    if magnitude < 4.0:
        return "fair"
    if magnitude < 5.0:
        return "poor"
    return "bad"


def magnitude_color(magnitude: float) -> RGB:
    return LEVEL_COLORS[magnitude_level(magnitude)]


def felt_radius_km(magnitude: float) -> float:
    """How far away a quake of this size is usually felt."""
    return FELT_RADIUS_AT_M25_KM * 10 ** (0.4 * (magnitude - 2.5))


def home_km(q: Quake, home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> float:
    return haversine_km(home[0], home[1], q.lat, q.lon)


def is_felt(q: Quake, radius_km: float = DEFAULT_RADIUS_KM,
            home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> bool:
    return home_km(q, home) <= min(felt_radius_km(q.magnitude), radius_km)


def network(q: Quake) -> str:
    """USGS ids start with the reporting network: "ci41581512", "ew1795894880"."""
    return q.event_id[:2].lower()


def same_event(a: Quake, b: Quake) -> bool:
    if a.event_id == b.event_id:
        return True
    return (network(a) != network(b)
            and abs(a.time_ms - b.time_ms) <= DUPLICATE_SECONDS * 1000
            and haversine_km(a.lat, a.lon, b.lat, b.lon) <= DUPLICATE_KM)


def merge_duplicates(quakes: Iterable[Quake]) -> list[Quake]:
    """One entry per quake, preferring the catalogue event over a ShakeAlert origin."""
    kept: list[Quake] = []
    for q in sorted(quakes, key=lambda q: q.event_id.startswith("ew")):
        if not any(same_event(q, k) for k in kept):
            kept.append(q)
    return kept


def is_live(q: Quake, now_ms: int) -> bool:
    return 0 <= now_ms - q.time_ms < window_minutes(q.magnitude) * 60_000


def active_quake(quakes: Iterable[Quake], now_ms: int) -> Quake | None:
    """The newest quake still inside its window; the bigger breaks a tie."""
    live = [q for q in quakes if is_live(q, now_ms)]
    return max(live, key=lambda q: (q.time_ms, q.magnitude), default=None)


def sequence_summary(quakes: Iterable[Quake], shown: Quake) -> tuple[int, Quake]:
    """How many listed quakes sit near ``shown``'s epicentre, and the biggest of them."""
    near = [q for q in quakes
            if haversine_km(q.lat, q.lon, shown.lat, shown.lon) <= SEQUENCE_RADIUS_KM]
    if shown not in near:
        near.append(shown)
    return len(near), max(near, key=lambda q: (q.magnitude, q.time_ms))


def forecast_reading(document: Any, mainshock: float,
                     label: str = FORECAST_LABEL) -> tuple[float, float, int] | None:
    """What the chance page says after a mainshock: (magnitude, chance, end of the week in ms).

    Below M5 the question is an M5+.  From M5 up it is a quake bigger than the
    mainshock, which USGS gives as ``aboveMainshockMag``: after an M5.8 the
    M5+ bin also counts quakes smaller than the mainshock (2026-11-30 review).
    The forecast's own ``timeEnd`` says when the answer stops being current.
    None when any of it is missing.
    """
    try:
        row = next(r for r in document["forecast"]
                   if isinstance(r, dict) and r.get("label") == label)
        end = row["timeEnd"]
        if isinstance(end, bool) or not isinstance(end, (int, float)) or not math.isfinite(end):
            return None
        if mainshock < BIG_ONE_MAGNITUDE:
            magnitude, chance = BIG_ONE_MAGNITUDE, forecast_chance(document, BIG_ONE_MAGNITUDE, label)
        else:
            above = row["aboveMainshockMag"]
            magnitude, chance = float(above["magnitude"]), float(above["probability"])
    except (StopIteration, KeyError, TypeError, ValueError, AttributeError):
        return None
    if (chance is None or not math.isfinite(magnitude) or not math.isfinite(chance)
            or not 0 <= chance <= 1):
        return None
    return magnitude, chance, int(end)


def forecast_label(magnitude: float) -> str:
    """"M5+" for a whole step, "M5.8+" for a mainshock's own magnitude."""
    return "M" + f"{magnitude:.1f}".removesuffix(".0") + "+"


def forecast_chance(document: Any, threshold: float, label: str = FORECAST_LABEL) -> float | None:
    """The chance of an M``threshold``+ in a USGS aftershock forecast.json, or None."""
    try:
        for row in document["forecast"]:
            if row.get("label") != label:
                continue
            for cell in row["bins"]:
                if abs(float(cell["magnitude"]) - threshold) < 1e-6:
                    chance = float(cell["probability"])
                    return chance if math.isfinite(chance) and 0 <= chance <= 1 else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    return None


def chance_text(chance: float) -> str:
    if chance == 0:
        return "0%"
    if chance == 1:
        return "100%"
    if chance < 0.001:
        return "<0.1%"
    if chance < 0.01:
        return f"{chance * 100:.1f}".removesuffix(".0") + "%"
    percent = round(chance * 100)
    return ">99%" if percent == 100 else f"{percent}%"



# ---------------------------------------------------------------- PC alarm

def predicted_mmi(magnitude: float, distance_km: float) -> float:
    """Expected shaking intensity (MMI) at a distance: Atkinson & Wald (2007), California.

    It predicts ~III at home for the 2026-11-28 M5.0 82 km away, which was
    felt but harmless.
    """
    r = math.hypot(distance_km, 14.0)
    beyond = max(0.0, math.log10(r / 30.0))
    m = magnitude - 6.0
    return (12.27 + 2.270 * m + 0.1304 * m * m - 1.30 * math.log10(r)
            - 0.0007070 * r + 1.95 * beyond - 0.577 * magnitude * math.log10(r))


def is_dangerous(q: Quake, home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> bool:
    return predicted_mmi(q.magnitude, home_km(q, home)) >= DANGER_MMI


COMPASS_WORDS = {"N": "north", "NE": "northeast", "E": "east", "SE": "southeast",
                 "S": "south", "SW": "southwest", "W": "west", "NW": "northwest"}


def alarm_message(q: Quake, now_ms: int, home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> str:
    miles = distance_miles(q, home)
    direction = COMPASS_WORDS[compass(bearing_deg(home[0], home[1], q.lat, q.lon))]
    where = f"{miles} mile{'s' if miles != 1 else ''} {direction}"
    place = near_place(q.place).title()
    if place:
        where += f", near {place}"
    minutes = max(0, (now_ms - q.time_ms) // 60_000)
    when = "just now" if minutes < 1 else f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    return (f"Strong earthquake. Magnitude {q.magnitude:.1f}, {where}, {when}. "
            "Strong shaking was likely here. Check for damage and expect aftershocks.")


def siren_wav(rate: int = 22_050) -> bytes:
    """A two-tone siren, 880/660 Hz in 0.3 s steps for 2.4 s, as a 16-bit mono WAV."""
    samples = []
    step = int(rate * 0.3)
    ramp = int(rate * 0.01)
    for i in range(8):
        freq = 880.0 if i % 2 == 0 else 660.0
        for n in range(step):
            edge = min(1.0, n / ramp, (step - 1 - n) / ramp)
            samples.append(int(0.8 * 32767 * edge * math.sin(2 * math.pi * freq * n / rate)))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buffer.getvalue()


NO_AUDIO_ENV = "DRIFTMATRIX_NO_AUDIO"


def _real_audio(what: str) -> None:
    """Refuse to touch the PC's speakers or volume while the test suite runs."""
    import os
    if os.environ.get(NO_AUDIO_ENV):
        raise RuntimeError(f"{what}: real audio is disabled ({NO_AUDIO_ENV} is set)")


def alarm_sound_wav(path: Path | None = None) -> bytes:
    """The recorded alarm as WAV bytes, or the synthesized siren if it cannot be read."""
    path = ALARM_SOUND_PATH if path is None else path
    try:
        data = path.read_bytes()
        with wave.open(io.BytesIO(data)) as check:
            if check.getnframes() == 0:
                raise ValueError("empty recording")
        return data
    except (OSError, EOFError, ValueError, wave.Error):
        return siren_wav()


def play_wav_windows(data: bytes) -> None:
    _real_audio("play_wav_windows")
    import winsound
    winsound.PlaySound(data, winsound.SND_MEMORY)


SPEAK_SCRIPT = ("$text = [Console]::In.ReadToEnd(); Add-Type -AssemblyName System.Speech; "
                "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$voice.Volume = 100; $voice.Rate = -1; $voice.Speak($text)")


def speak_windows(text: str, *, runner: Callable[..., Any] = subprocess.run) -> None:
    # The text (which carries a USGS place name) goes in on stdin, never into
    # the command line, so nothing in it can be run as PowerShell.
    if runner is subprocess.run:
        _real_audio("speak_windows")
    runner(["powershell", "-NoProfile", "-NonInteractive", "-Command", SPEAK_SCRIPT],
           input=text, text=True, timeout=60, check=False,
           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


SPEECH_WAV_SCRIPT = ("$text = [Console]::In.ReadToEnd(); Add-Type -AssemblyName System.Speech; "
                     "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                     "$voice.Volume = 100; $voice.Rate = -1; "
                     "$voice.SetOutputToWaveFile($env:QUAKE_ALARM_WAV); $voice.Speak($text); "
                     "$voice.Dispose()")


def speech_wav_windows(text: str, *, runner: Callable[..., Any] = subprocess.run) -> bytes:
    """The spoken message as WAV bytes, so it can be played on a chosen device."""
    import os
    import tempfile
    if runner is subprocess.run:
        _real_audio("speech_wav_windows")
    handle, path = tempfile.mkstemp(prefix="quake-alarm-", suffix=".wav")
    os.close(handle)
    try:
        # Text on stdin, the file path in the environment: nothing from USGS
        # reaches the command line.
        runner(["powershell", "-NoProfile", "-NonInteractive", "-Command", SPEECH_WAV_SCRIPT],
               input=text, text=True, timeout=60, check=False,
               env={**os.environ, "QUAKE_ALARM_WAV": path},
               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with open(path, "rb") as source:
            return source.read()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def find_output_device(name: str, devices: Iterable[Any], hostapis: list[Any]) -> int | None:
    """Index of the output whose name contains ``name`` (any case), WASAPI first."""
    devices, wanted = list(devices), name.casefold()
    matches = [i for i, d in enumerate(devices)
               if d["max_output_channels"] > 0 and wanted in d["name"].casefold()]
    wasapi = [i for i in matches if "WASAPI" in hostapis[devices[i]["hostapi"]]["name"]]
    return (wasapi or matches or [None])[0]


def play_wav_on_device(data: bytes, device_name: str) -> None:
    """Play WAV bytes on the named output; LookupError when it is not connected."""
    _real_audio("play_wav_on_device")
    import numpy as np
    import sounddevice as sd
    devices = list(sd.query_devices())
    hostapis = list(sd.query_hostapis())
    index = find_output_device(device_name, devices, hostapis)
    if index is None:
        raise LookupError(f"no audio output named {device_name!r}")
    with wave.open(io.BytesIO(data)) as source:
        rate, channels = source.getframerate(), source.getnchannels()
        frames = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")
    if channels > 1:
        frames = frames.reshape(-1, channels)
    extra = (sd.WasapiSettings(auto_convert=True)
             if "WASAPI" in hostapis[devices[index]["hostapi"]]["name"] else None)
    sd.play(frames, rate, device=index, blocking=True, extra_settings=extra)


# Core Audio (IAudioEndpointVolume) through PowerShell's Add-Type: read, raise
# (unmute + at least a level) or set one output's volume and mute.  Parameters
# travel in environment variables; the script itself is fixed.
AUDIO_ENDPOINT_SCRIPT = r"""$ErrorActionPreference = 'Stop'
$code = @'
using System;
using System.Runtime.InteropServices;

public static class QuakeAudioEndpoint {
  [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IMMDeviceEnumerator {
    int EnumAudioEndpoints(int dataFlow, int stateMask, out IMMDeviceCollection devices);
    int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint);
  }
  [Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IMMDeviceCollection { int GetCount(out int count); int Item(int index, out IMMDevice device); }
  [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IMMDevice {
    int Activate(ref Guid iid, int clsCtx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
    int OpenPropertyStore(int access, out IPropertyStore store);
  }
  [Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IPropertyStore { int GetCount(out int c); int GetAt(int i, out PropertyKey k); int GetValue(ref PropertyKey k, out PropVariant v); }
  [StructLayout(LayoutKind.Sequential)] struct PropertyKey { public Guid fmtid; public int pid; }
  [StructLayout(LayoutKind.Explicit)] struct PropVariant { [FieldOffset(0)] public short vt; [FieldOffset(8)] public IntPtr p; }
  [Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IAudioEndpointVolume {
    int RegisterControlChangeNotify(IntPtr n); int UnregisterControlChangeNotify(IntPtr n);
    int GetChannelCount(out int c); int SetMasterVolumeLevel(float l, ref Guid g); int SetMasterVolumeLevelScalar(float l, ref Guid g);
    int GetMasterVolumeLevel(out float l); int GetMasterVolumeLevelScalar(out float l);
    int SetChannelVolumeLevel(int c, float l, ref Guid g); int SetChannelVolumeLevelScalar(int c, float l, ref Guid g);
    int GetChannelVolumeLevel(int c, out float l); int GetChannelVolumeLevelScalar(int c, out float l);
    int SetMute([MarshalAs(UnmanagedType.Bool)] bool m, ref Guid g); int GetMute([MarshalAs(UnmanagedType.Bool)] out bool m);
  }
  [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class Enumerator {}

  static string Name(IMMDevice d) {
    IPropertyStore s; d.OpenPropertyStore(0, out s);
    var key = new PropertyKey { fmtid = new Guid("a45c254e-df1c-4efd-8020-67d146a850e0"), pid = 14 };
    PropVariant v; s.GetValue(ref key, out v);
    return Marshal.PtrToStringUni(v.p);
  }

  // action: "read", "raise" (unmute, volume to at least level) or "set" (volume = level, mute = muted)
  public static string Run(string wanted, string action, float level, bool muted) {
    var e = (IMMDeviceEnumerator)(new Enumerator());
    IMMDevice device = null;
    if (string.IsNullOrEmpty(wanted)) {
      e.GetDefaultAudioEndpoint(0, 1, out device);
    } else {
      IMMDeviceCollection all; e.EnumAudioEndpoints(0, 1, out all);
      int n; all.GetCount(out n);
      for (int i = 0; i < n && device == null; i++) {
        IMMDevice d; all.Item(i, out d);
        if (Name(d).IndexOf(wanted, StringComparison.OrdinalIgnoreCase) >= 0) device = d;
      }
      if (device == null) return "{\"found\": false}";
    }
    var iid = typeof(IAudioEndpointVolume).GUID; object o;
    Marshal.ThrowExceptionForHR(device.Activate(ref iid, 23, IntPtr.Zero, out o));
    var v = (IAudioEndpointVolume)o;
    float before; bool wasMuted; v.GetMasterVolumeLevelScalar(out before); v.GetMute(out wasMuted);
    var ctx = Guid.Empty;
    if (action == "raise") {
      if (before < level) Marshal.ThrowExceptionForHR(v.SetMasterVolumeLevelScalar(level, ref ctx));
      if (wasMuted) Marshal.ThrowExceptionForHR(v.SetMute(false, ref ctx));
    } else if (action == "set") {
      Marshal.ThrowExceptionForHR(v.SetMasterVolumeLevelScalar(level, ref ctx));
      Marshal.ThrowExceptionForHR(v.SetMute(muted, ref ctx));
    }
    return string.Format(System.Globalization.CultureInfo.InvariantCulture,
      "{{\"found\": true, \"name\": \"{0}\", \"volume\": {1:0.000}, \"muted\": {2}}}",
      Name(device).Replace("\\", "\\\\").Replace("\"", "\\\""), before, wasMuted ? "true" : "false");
  }
}
'@
Add-Type -TypeDefinition $code
$level = [float]::Parse($(if ($env:QUAKE_AUDIO_LEVEL) { $env:QUAKE_AUDIO_LEVEL } else { '0' }), [Globalization.CultureInfo]::InvariantCulture)
[QuakeAudioEndpoint]::Run($env:QUAKE_AUDIO_DEVICE, $env:QUAKE_AUDIO_ACTION, $level, $env:QUAKE_AUDIO_MUTED -eq 'true')"""


def audio_endpoint(device: str | None, action: str, level: float = 0.0, muted: bool = False, *,
                   runner: Callable[..., Any] = subprocess.run) -> dict[str, Any]:
    """Volume and mute of the named output (or the default) before ``action``."""
    import os
    if action not in ("read", "raise", "set"):
        raise ValueError(f"unknown audio action {action!r}")
    if runner is subprocess.run:
        _real_audio("audio_endpoint")
    encoded = base64.b64encode(AUDIO_ENDPOINT_SCRIPT.encode("utf-16-le")).decode("ascii")
    env = {**os.environ, "QUAKE_AUDIO_DEVICE": device or "", "QUAKE_AUDIO_ACTION": action,
           "QUAKE_AUDIO_LEVEL": f"{level:.3f}", "QUAKE_AUDIO_MUTED": "true" if muted else "false"}
    done = runner(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                  capture_output=True, text=True, timeout=30, check=False, env=env,
                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lines = [line for line in (done.stdout or "").splitlines() if line.strip()]
    if done.returncode != 0 or not lines:
        raise RuntimeError(f"audio endpoint {action} failed: {(done.stderr or '').strip()[:200]}")
    return json.loads(lines[-1])


class PcAlarm:
    """Siren then spoken message, twice, on the PC speakers, off the hub's tick."""

    def __init__(self, *, player: Callable[[bytes], None] = play_wav_windows,
                 speaker: Callable[[str], None] = speak_windows, threaded: bool = True,
                 logger: logging.Logger | None = None,
                 prepare: Callable[[], Any] | None = None,
                 restore: Callable[[Any], None] | None = None) -> None:
        self.player, self.speaker, self.threaded = player, speaker, threaded
        self.prepare, self.restore = prepare, restore
        self.logger = logger or logging.getLogger("awtrix.quake_watch")

    @classmethod
    def for_device(cls, device_name: str | None, *, threaded: bool = True,
                   logger: logging.Logger | None = None,
                   device_player: Callable[[bytes, str], None] = play_wav_on_device,
                   synthesizer: Callable[[str], bytes] = speech_wav_windows,
                   default_player: Callable[[bytes], None] = play_wav_windows,
                   default_speaker: Callable[[str], None] = speak_windows,
                   force_audible: bool = True,
                   endpoint: Callable[..., dict[str, Any]] = audio_endpoint) -> "PcAlarm":
        """Pin the alarm to one output, so it does not follow the Windows default.

        2026-11-28: the first live test played into the default device, a muted
        monitor.  A named device that is missing falls back to the default.
        """
        log = logger or logging.getLogger("awtrix.quake_watch")
        prepare = restore = None
        if force_audible:
            def prepare() -> Any:
                return endpoint(device_name or None, "raise", ALARM_MIN_VOLUME)

            def restore(before: Any) -> None:
                if not isinstance(before, dict) or not before.get("found"):
                    return
                if before["muted"] or before["volume"] < ALARM_MIN_VOLUME:
                    endpoint(device_name or None, "set", float(before["volume"]), bool(before["muted"]))
        if not device_name:
            return cls(player=default_player, speaker=default_speaker, threaded=threaded,
                       logger=log, prepare=prepare, restore=restore)

        def player(wav: bytes) -> None:
            try:
                device_player(wav, device_name)
            except LookupError as err:
                log.warning("Quake alarm: %s; using the Windows default output", err)
                default_player(wav)

        def speaker(text: str) -> None:
            try:
                device_player(synthesizer(text), device_name)
            except LookupError as err:
                log.warning("Quake alarm: %s; using the Windows default output", err)
                default_speaker(text)

        return cls(player=player, speaker=speaker, threaded=threaded, logger=log,
                   prepare=prepare, restore=restore)

    def __call__(self, quake: Quake, message: str) -> None:
        if self.threaded:
            threading.Thread(target=self._sound, args=(message,), name="quake-alarm",
                             daemon=True).start()
        else:
            self._sound(message)

    def _sound(self, message: str) -> None:
        before = None
        if self.prepare is not None:
            try:
                before = self.prepare()
                if isinstance(before, dict) and not before.get("found", True):
                    self.logger.warning("Quake alarm: speaker not found; volume left as is")
            except Exception as err:  # noqa: BLE001
                self.logger.warning("Quake alarm could not unmute the speaker: %s", err)
        try:
            siren = alarm_sound_wav()
            for _ in range(2):
                for step, run in (("siren", lambda: self.player(siren)),
                                  ("speech", lambda: self.speaker(message))):
                    try:
                        run()
                    except Exception as err:  # noqa: BLE001
                        self.logger.warning("Quake alarm %s failed: %s", step, err)
        finally:
            if self.restore is not None and before is not None:
                try:
                    self.restore(before)
                except Exception as err:  # noqa: BLE001
                    self.logger.warning("Quake alarm could not restore the speaker: %s", err)


def near_place(place: str) -> str:
    """"22 km ESE of Julian, CA" -> "JULIAN"; offshore and odd names pass through."""
    tail = place.split(" of ", 1)[1] if " of " in place else place
    return tail.split(",")[0].strip().upper()


def ago(minutes: int) -> str:
    if minutes < 1:
        return "JUST NOW"
    if minutes < 60:
        return f"{minutes} MIN AGO"
    hours = minutes // 60
    return f"{hours} HR AGO" if hours == 1 else f"{hours} HRS AGO"


def describe(q: Quake, now_ms: int, home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> str:
    miles = haversine_km(home[0], home[1], q.lat, q.lon) / KM_PER_MILE
    direction = compass(bearing_deg(home[0], home[1], q.lat, q.lon))
    parts = [f"M{q.magnitude:.1f}", f"{round(miles)} MI {direction}"]
    place = near_place(q.place)
    if place:
        parts.append(f"NEAR {place}")
    parts.append(ago(max(0, (now_ms - q.time_ms) // 60_000)))
    return "  ".join(parts)


def distance_miles(q: Quake, home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> int:
    return round(haversine_km(home[0], home[1], q.lat, q.lon) / KM_PER_MILE)


def distance_label(q: Quake, home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> str:
    miles = distance_miles(q, home)
    label = f"{miles} MI"
    # Three-digit distances only happen with a radius beyond ~160 km; drop the
    # space rather than scroll or clip.
    for candidate in (label, f'{miles}MI'):
        if max(measure_text(candidate), measure_text_3x3(candidate)) <= LANE_WIDTH:
            return candidate
    thousands = miles / 1000
    return f'{thousands:.1f}KMI' if thousands < 10 else f'{round(thousands)}KMI'


# ---------------------------------------------------------------- Icon

# Shockwave rings (2026-10-03, to the Now Playing standard): a bright
# epicentre with rings rippling smoothly outward and fading as they spread,
# like a stone dropped in water.  Colour is the magnitude; a quake of M3 or
# more sends a second ring half a cycle behind the first.  It replaced a
# scrolling seismograph trace that read thin and twitchy.
RING_FRAMES = 8
RING_REACH = 4.6
RING_WIDTH = 0.75
EPICENTRE = ((3, 3), (4, 3), (3, 4), (4, 4))


def ring_count(magnitude: float) -> int:
    return 1 if magnitude < 3.0 else 2


def magnitude_text(magnitude: float) -> str:
    if isinstance(magnitude, bool) or not math.isfinite(magnitude):
        raise ValueError('Magnitude must be finite')
    label = f'M{magnitude:.1f}'
    return label if measure_text_3x3(label) <= LANE_WIDTH else 'M?'


def icon_frames(magnitude: float) -> list[Frame]:
    color = magnitude_color(magnitude)
    # A bright advancing crest with a softer trailing edge. The secondary
    # wave is deliberately weaker, so large events keep an eight-beat rhythm.
    offsets = ((0.0, 1.0), (0.5, 0.72))[:ring_count(magnitude)]
    frames = []
    for t in range(RING_FRAMES):
        frame = new_frame()
        for y in range(8):
            for x in range(8):
                d = math.hypot(x - 3.5, y - 3.5)
                strength = 0.0
                for offset, power in offsets:
                    age = (t / RING_FRAMES + offset) % 1.0
                    delta = d - (0.8 + age * RING_REACH)
                    width = RING_WIDTH if delta > 0 else 1.12
                    strength = max(strength, (1 - abs(delta) / width) * (1 - 0.55 * age) * power)
                if strength > 0.16:
                    # Quantize light, not radius. Symmetric pixels share an
                    # ink and the double wave fits a 16-colour GIF table.
                    strength = round(strength * 12) / 12
                    if strength > 0.6:
                        pixel = gamma_lerp(color, PEARL, (strength - 0.6) * 1.35)
                    else:
                        pixel = scale_color(color, 0.38 + strength)
                    put_pixel(frame, x, y, pixel)
        light = (0.90, 0.70, 0.45, 0.32, 0.27, 0.32, 0.45, 0.70)[t]
        for x, y in EPICENTRE:
            put_pixel(frame, x, y, gamma_lerp(color, PEARL, light))
        frames.append(frame)
    return frames


def closeness(q: Quake, radius_km: float = DEFAULT_RADIUS_KM,
              home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> float:
    """1.0 at home, 0.0 at the edge of the range this quake is felt over."""
    if isinstance(radius_km, bool) or not math.isfinite(radius_km) or radius_km <= 0:
        raise ValueError('Earthquake radius must be finite and positive')
    home = validate_home(home)
    reach = min(felt_radius_km(q.magnitude), radius_km)
    return max(0.0, min(1.0, 1.0 - home_km(q, home) / reach))


def render_lane(q: Quake, radius_km: float = DEFAULT_RADIUS_KM, *,
                home: tuple[float, float] = (HOME_LAT, HOME_LON)) -> Frame:
    # One line in the full 3x5 font (2026-10-31): magnitude in white, how
    # close it was on the rail.  The two-line 3x3 split (M3.4 over 4 MI)
    # could not be read at a glance.
    return render_glance_lane(magnitude_text(q.magnitude),
                              meter=closeness(q, radius_km, home),
                              level=magnitude_level(q.magnitude))


def build_payload(q: Quake, radius_km: float = DEFAULT_RADIUS_KM, *,
                  home: tuple[float, float] = (HOME_LAT, HOME_LON), animated: bool = True) -> dict[str, Any]:
    frames = icon_frames(q.magnitude)
    if not animated:
        frames = [frames[3]]
    return lane_payload(render_lane(q, radius_km, home=home), encode_icon_gif(frames),
                        duration_ms=8_000, lifetime_ms=180_000)


def build_forecast_payload(threshold: float, chance: float, *, animated: bool = True) -> dict[str, Any]:
    value = chance_text(chance)
    label = forecast_label(threshold)
    result = new_frame()
    # Use the full 32 pixels for the result, including inequality signs.
    gap = min(3, WIDTH - measure_text(label) - measure_text(value))
    if gap < 1:
        label = label.removeprefix("M")
        gap = 1
    x = (WIDTH - measure_text(label) - gap - measure_text(value)) // 2
    draw_text(result, label, x, 1, magnitude_color(threshold))
    draw_text(result, value, x + measure_text(label) + gap, 1, PEARL)
    frames = [result]
    if animated:
        intro = render_glance_lane("7 DAY", level=magnitude_level(threshold))
        icon = icon_frames(threshold)[3]
        for y in range(HEIGHT):
            intro[y][:8] = icon[y][:8]
        frames.insert(0, intro)

    images = []
    for frame in frames:
        image = Image.new("RGB", (WIDTH, HEIGHT))
        image.putdata([pixel for row in frame for pixel in row])
        images.append(image)
    stream = io.BytesIO()
    images[0].save(stream, format="GIF", save_all=animated, append_images=images[1:],
                   duration=[1500, 4500] if animated else 6000, loop=0, disposal=1)
    return {"icon": base64.b64encode(stream.getvalue()).decode("ascii"),
            "backgroundColor": "#000000", "durationMs": 6000, "lifetimeMs": 180000,
            "lifetimeExpiry": "remove"}


# ---------------------------------------------------------------- Controller

@dataclass(frozen=True)
class QuakeWatchConfig:
    radius_km: float = DEFAULT_RADIUS_KM
    min_magnitude: float = 2.5
    poll_seconds: float = POLL_SECONDS
    burst_poll_seconds: float = BURST_POLL_SECONDS
    sound_alarm: bool = True
    alarm_device: str | None = None  # part of an output's name; None = Windows default
    unmute_for_alarm: bool = True
    wake_panel: bool = True
    lat: float = HOME_LAT
    lon: float = HOME_LON

    def __post_init__(self):
        validate_home((self.lat, self.lon))
        for name in ('radius_km', 'poll_seconds', 'burst_poll_seconds'):
            value = getattr(self, name)
            if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
                raise ValueError(name + ' must be finite and positive')


def fetch_feed(config: QuakeWatchConfig, *, getter: Callable[..., Any] | None = None,
               now_ms: int | None = None) -> list[Quake]:
    """The past hour's quakes in range, from USGS's real-time feed."""
    response = (getter or https_get)(LIVE_FEED_URL, timeout=FEED_TIMEOUT_SECONDS)
    response.raise_for_status()
    document = response.json()
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    generated = (document.get("metadata") or {}).get("generated") if isinstance(document, dict) else None
    if isinstance(generated, (int, float)) and now_ms - generated > STALE_FEED_MINUTES * 60_000:
        logging.getLogger("awtrix.quake_watch").warning(
            "USGS live feed is %d min old", (now_ms - generated) // 60_000)
    home = (config.lat, config.lon)
    return [q for q in parse_quakes(document)
            if q.magnitude >= config.min_magnitude and home_km(q, home) <= config.radius_km]


def fetch_forecast_candidates(config: QuakeWatchConfig, *, getter: Callable[..., Any] | None = None,
                              now_ms: int | None = None) -> list[Quake]:
    """M4+ quakes in range over the past week: the ones USGS may have a forecast for."""
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    start = time.strftime("%Y-%m-%dT%H:%M:%S",
                          time.gmtime(now_ms / 1000 - FORECAST_LOOKBACK_DAYS * 86_400))
    response = (getter or https_get)(FEED_URL, timeout=FEED_TIMEOUT_SECONDS, params={
        "format": "geojson", "latitude": config.lat, "longitude": config.lon,
        "maxradiuskm": config.radius_km,
        "minmagnitude": max(FORECAST_MIN_MAGNITUDE, config.min_magnitude),
        "starttime": start, "orderby": "magnitude",
    })
    response.raise_for_status()
    return parse_quakes(response.json())


def fetch_forecast(event_id: str) -> Any:
    """The event's USGS aftershock forecast (its ``oaf`` product), or None."""
    response = https_get(FEED_URL, timeout=FEED_TIMEOUT_SECONDS,
                         params={"eventid": event_id, "format": "geojson"})
    response.raise_for_status()
    products = (response.json().get("properties") or {}).get("products") or {}
    for product in products.get("oaf") or []:
        url = ((product.get("contents") or {}).get("forecast.json") or {}).get("url")
        if isinstance(url, str) and url.startswith("https://earthquake.usgs.gov/"):
            forecast = https_get(url, timeout=FEED_TIMEOUT_SECONDS)
            forecast.raise_for_status()
            return forecast.json()
    return None


class QuakeWatchController:
    def __init__(self, panel: Any, config: QuakeWatchConfig | None = None, *,
                 fetcher: Callable[[QuakeWatchConfig], list[Quake]] | None = None,
                 forecast_fetcher: Callable[[str], Any] | None = None,
                 candidate_fetcher: Callable[[QuakeWatchConfig], list[Quake]] | None = None,
                 alarm: Callable[[Quake, str], None] | None = None,
                 clock: Any = time, logger: logging.Logger | None = None) -> None:
        self.config = config or QuakeWatchConfig()
        self.panel = panel
        self.fetcher = fetcher or fetch_feed
        self.forecast_fetcher = forecast_fetcher or fetch_forecast
        self.candidate_fetcher = candidate_fetcher or fetch_forecast_candidates
        self.clock = clock
        self.logger = logger or logging.getLogger("awtrix.quake_watch")
        self.alarm = alarm or PcAlarm.for_device(self.config.alarm_device, logger=self.logger,
                                                 force_audible=self.config.unmute_for_alarm)
        self.alarmed: list[Quake] = []
        # Dangerous quakes the panel has been woken for.  Kept apart from
        # ``alarmed`` so a failed request retries the wake, never the siren.
        self.woken: list[Quake] = []
        # While the panel is lit for an emergency: when to restore, and what.
        self.wake: dict[str, Any] | None = None
        self.scene = PresenceScene(panel, APP_NAME, self.config.poll_seconds, clock, self.logger)
        self.forecast_scene = PresenceScene(panel, FORECAST_APP_NAME, self.config.poll_seconds,
                                            clock, self.logger)
        self.next_poll_at = 0.0
        self.bursting = False
        self.announced: list[Quake] = []
        # The chance page: (event_id, magnitude, chance, week end in ms) while
        # elevated, else None.
        self.next_forecast_at = 0.0
        self.forecast_state: tuple[str, float, float, int] | None = None

    @property
    def home(self) -> tuple[float, float]:
        return (self.config.lat, self.config.lon)

    def tick(self) -> Quake | None:
        # The hub ticks every few seconds; the feed is polled once a minute,
        # or every 20 s while a felt quake is recent.
        now = self.clock.monotonic()
        self._end_wake(now)
        try:
            return self._quake_tick(now)
        finally:
            # After the live check: a slow forecast server (up to three
            # requests) must not delay a fresh report or its alarm.
            self._forecast_tick(now)

    def _quake_tick(self, now: float) -> Quake | None:
        if now < self.next_poll_at:
            return None
        self.next_poll_at = now + (self.config.burst_poll_seconds if self.bursting
                                   else self.config.poll_seconds)
        try:
            quakes = merge_duplicates(self.fetcher(self.config))
        except Exception as err:  # noqa: BLE001
            self.logger.warning("USGS feed failed: %s", err)
            return None
        now_ms = int(self.clock.time() * 1000)
        felt = [q for q in quakes if is_felt(q, self.config.radius_km, self.home)]
        self.bursting = any(0 <= now_ms - q.time_ms < BURST_WINDOW_MINUTES * 60_000 for q in felt)
        if self.bursting:
            self.next_poll_at = min(self.next_poll_at, now + self.config.burst_poll_seconds)
        self._sound_alarm(felt, now_ms)
        quake = active_quake(felt, now_ms)
        if quake is None:
            self.scene.hide()
            return None
        self._show(quake, quakes, now_ms)
        forward = self._announce(quake, now_ms)
        if self.config.wake_panel and self.scene.showing:
            self._wake_tick(now, now_ms, forward)
        return quake

    def _wake_tick(self, now: float, now_ms: int, forward: bool = False) -> None:
        """Wake for each current dangerous quake until it works; finish a half-done wake.

        2026-11-30 review: a failed first push used to lose the wake for good,
        because the siren's bookkeeping also decided the wake.  ``forward``:
        the announcement already brought the page forward this tick.
        """
        pending = [q for q in self.alarmed
                   if 0 <= now_ms - q.time_ms < ALARM_MAX_AGE_MINUTES * 60_000
                   and not any(same_event(q, w) for w in self.woken)]
        if pending:
            if self._wake_panel(now, forward=forward):
                self.woken.extend(pending)
        elif self.wake is not None and self.wake["incomplete"] and now < self.wake["until"]:
            # Inside the window only: retrying after it would relight the panel.
            self._wake_panel(now, extend=False, forward=forward or self.wake.get("forward", False))

    def _forecast_tick(self, now: float) -> None:
        """Every 5 min, re-read the week's biggest felt M4+ and its USGS forecast.

        The page shows only while the one-week chance (``forecast_reading``) is
        at least ``ELEVATED_CHANCE``.  An error keeps the page, but only until
        the forecast's week ends.
        """
        now_ms = int(self.clock.time() * 1000)
        if now >= self.next_forecast_at:
            self.next_forecast_at = now + FORECAST_REFRESH_SECONDS
            try:
                candidates = [q for q in self.candidate_fetcher(self.config)
                              if q.magnitude >= FORECAST_MIN_MAGNITUDE
                              and is_felt(q, self.config.radius_km, self.home)]
                biggest = max(candidates, key=lambda q: (q.magnitude, q.time_ms), default=None)
                state = None
                if biggest is not None:
                    reading = forecast_reading(self.forecast_fetcher(biggest.event_id), biggest.magnitude)
                    if reading is None:
                        self.logger.info("Forecast for %s: unavailable", biggest.event_id)
                    else:
                        magnitude, chance, end_ms = reading
                        ended = end_ms <= now_ms
                        if not ended and chance >= ELEVATED_CHANCE:
                            state = (biggest.event_id, magnitude, chance, end_ms)
                        self.logger.info("Forecast for %s: %s within a week %s%s", biggest.event_id,
                                         forecast_label(magnitude), chance_text(chance),
                                         " (its week has ended)" if ended else "")
                self.forecast_state = state
            except Exception as err:  # noqa: BLE001
                self.logger.warning("USGS forecast check failed: %s", err)
        if self.forecast_state is not None and now_ms >= self.forecast_state[3]:
            self.logger.info("Forecast for %s: its week has ended", self.forecast_state[0])
            self.forecast_state = None
        if self.forecast_state is None:
            self.forecast_scene.hide()
            return
        event_id, magnitude, chance, _end_ms = self.forecast_state
        self.forecast_scene.show(
            (event_id, f"{forecast_label(magnitude)} WITHIN A WEEK {chance_text(chance)}"),
            lambda _rev: build_forecast_payload(magnitude, chance),
            static_build=lambda _rev: build_forecast_payload(magnitude, chance, animated=False))

    def _wake_panel(self, now: float, *, extend: bool = True, forward: bool = False) -> bool:
        """Light a dark panel and bring the quake page forward, quiet hours or not.

        Each change is recorded before it is sent, so ``_end_wake`` can undo it
        even if a later request fails.  True once the wake is under way; a
        step that failed after that is marked ``incomplete`` and retried
        inside the window.  ``extend`` (a new quake) restarts the 90 s.
        ``forward`` skips the activation: the page is already in front, and a
        second one within 10 s would only be refused by the Hub's cooldown.
        """
        started = True
        read = getattr(self.panel, "read_json", None)
        if read is not None and hasattr(self.panel, "set_power"):
            wake: dict[str, Any] = self.wake or {"power": False, "brightness": None,
                                                 "until": now + WAKE_SECONDS}
            if extend:
                wake["until"] = now + WAKE_SECONDS
                wake["forward"] = False
            wake["give_up"] = wake["until"] + WAKE_RESTORE_GIVE_UP_SECONDS
            wake["incomplete"] = False
            changed = False
            try:
                display = read("/api/v1/display", operation="read display")
            except Exception as err:  # noqa: BLE001
                self.logger.warning("Could not read the panel to wake it: %s", err)
                started = False
            else:
                try:
                    if display.get("power") is False:
                        wake["power"], changed = True, True
                        self.wake = wake
                        self.panel.set_power(True)
                    level = display.get("brightness")
                    if isinstance(level, int) and not isinstance(level, bool) and level < WAKE_BRIGHTNESS:
                        if wake["brightness"] is None:
                            wake["brightness"] = level
                        changed = True
                        self.wake = wake
                        self.panel.set_brightness(WAKE_BRIGHTNESS)
                except Exception as err:  # noqa: BLE001
                    self.logger.warning("Could not wake the panel: %s", err)
                    wake["incomplete"] = True
                if changed:
                    self.logger.warning("Panel woken for a dangerous quake (was power %s, "
                                        "brightness %s)", display.get("power"), display.get("brightness"))
        if forward:
            if self.wake is not None:
                self.wake["forward"] = True
            return started
        try:
            outcome = self.panel.activate_app(APP_NAME, ignore_quiet_hours=True)
            if outcome is not None and getattr(outcome, "sent", True) is False:
                # The Hub's shared client refuses within 10 s of another
                # service's activation without raising (2026-12-01).
                raise RuntimeError(f"refused ({getattr(outcome, 'reason', 'unknown')})")
        except Exception as err:  # noqa: BLE001
            self.logger.warning("Could not bring %s forward: %s", APP_NAME, err)
            if self.wake is None:
                started = False
            else:
                self.wake["incomplete"] = True
        else:
            if self.wake is not None:
                self.wake["forward"] = True
        return started

    def _end_wake(self, now: float) -> None:
        """Put power and brightness back once the wake is over; retry until it works.

        Each setting is put back on its own, so one failure cannot strand the other.
        """
        if self.wake is None or now < self.wake["until"]:
            return
        failure = None
        if self.wake["brightness"] is not None:
            try:
                self.panel.set_brightness(self.wake["brightness"])
                self.wake["brightness"] = None
            except Exception as err:  # noqa: BLE001
                failure = err
        if self.wake["power"]:
            try:
                self.panel.set_power(False)
                self.wake["power"] = False
            except Exception as err:  # noqa: BLE001
                failure = err
        if failure is None:
            self.logger.info("Panel returned to its schedule after the quake wake")
            self.wake = None
        elif now >= self.wake["give_up"]:
            self.logger.warning("Gave up restoring the panel after a quake wake: %s", failure)
            self.wake = None
        else:
            self.logger.warning("Could not restore the panel after a quake wake: %s", failure)

    def _show(self, quake: Quake, quakes: list[Quake], now_ms: int) -> None:
        text = describe(quake, now_ms, self.home)
        count, biggest = sequence_summary(quakes, quake)
        if count > 1:
            text += f"  {count} IN SEQUENCE"
            if biggest is not quake:
                text += f"  BIGGEST M{biggest.magnitude:.1f}"
        radius, home = self.config.radius_km, self.home
        self.scene.show((quake.event_id, text),
                        lambda _rev: build_payload(quake, radius, home=home),
                        static_build=lambda _rev: build_payload(quake, radius, home=home,
                                                               animated=False))

    def _sound_alarm(self, felt: list[Quake], now_ms: int) -> Quake | None:
        """Siren and speech on the PC, once per fresh quake strong enough to be dangerous here.

        Returns that quake (even with the sound switched off) so the panel can
        be woken for it.  Runs first and ignores the panel's quiet hours.
        """
        self.alarmed = [q for q in self.alarmed if now_ms - q.time_ms < 12 * 3600_000]
        self.woken = [q for q in self.woken if now_ms - q.time_ms < 12 * 3600_000]
        fresh = [q for q in felt
                 if 0 <= now_ms - q.time_ms < ALARM_MAX_AGE_MINUTES * 60_000
                 and is_dangerous(q, self.home)
                 and not any(same_event(q, a) for a in self.alarmed)]
        if not fresh:
            return None
        quake = max(fresh, key=lambda q: (q.magnitude, q.time_ms))
        self.alarmed.extend(fresh)
        message = alarm_message(quake, now_ms, self.home)
        self.logger.warning("EARTHQUAKE ALARM %s: %s", quake.event_id, message)
        if self.config.sound_alarm:
            try:
                self.alarm(quake, message)
            except Exception as err:  # noqa: BLE001
                self.logger.warning("Quake alarm could not sound: %s", err)
        return quake

    def _announce(self, quake: Quake, now_ms: int) -> bool:
        """Bring each new felt quake forward once; retry only a cooldown refusal.

        True when this call brought the page forward.
        """
        self.announced = [q for q in self.announced if now_ms - q.time_ms < 12 * 3600_000]
        if not self.scene.showing or any(same_event(quake, q) for q in self.announced):
            return False
        sent = False
        activate = getattr(self.panel, "activate_app", None)
        if activate is not None:
            try:
                outcome = activate(APP_NAME)
            except Exception as err:  # noqa: BLE001
                self.logger.warning("Could not bring %s forward: %s", APP_NAME, err)
            else:
                if (outcome is not None and not getattr(outcome, "sent", True)
                        and getattr(outcome, "reason", "") == "cooldown"):
                    return False
                sent = outcome is None or getattr(outcome, "sent", True) is not False
        self.announced.append(quake)
        return sent



if __name__ == "__main__":
    run_scene("Quake Watch: nearby earthquakes", lambda p: QuakeWatchController(p),
              QuakeWatchConfig().poll_seconds)
