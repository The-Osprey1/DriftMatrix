"""Works out where the Sun and Moon really are, for test_sky.py to compare with.

    python3 -m venv /tmp/sky && /tmp/sky/bin/pip install astropy
    /tmp/sky/bin/python v2/tests/make_sky_reference.py

Only needed when the places or dates change. The numbers come from astropy and
its built-in positions, so nothing is downloaded.
"""

import json
import random
import warnings
from pathlib import Path

import astropy
import astropy.units as u
import numpy as np
from astropy.coordinates import AltAz, EarthLocation, GeocentricTrueEcliptic, get_body
from astropy.time import Time
from astropy.utils import iers

iers.conf.auto_download = False
iers.conf.iers_degraded_accuracy = "ignore"  # under a second, for years to come
warnings.simplefilter("ignore")

PLACES = {
    "Monterey": (36.62, -121.90),
    "Reykjavik": (64.15, -21.94),
    "Singapore": (1.35, 103.82),
    "Sydney": (-33.87, 151.21),
    "Quito": (-0.18, -78.47),
    "Longyearbyen": (78.22, 15.65),  # polar day and polar night
}
START, END = Time("2024-01-01").unix, Time("2036-01-01").unix
HOURS = 26  # how far ahead the engine looks for a rising or setting
MOON_KM, EARTH_KM, SUN_KM = 1737.4, 6378.14, 695700.0


def look(body, times, place):
    """Height and direction as seen from the ground, without air, and distance."""
    here = EarthLocation(lat=PLACES[place][0] * u.deg, lon=PLACES[place][1] * u.deg)
    at = get_body(body, times, here).transform_to(AltAz(obstime=times, location=here, pressure=0 * u.hPa))
    return at.alt.deg, at.az.deg, at.distance.km


def refraction(height):
    """Saemundsson's formula, in degrees, for a height without air."""
    return np.where(height > -1.5, 1.02 / np.tan(np.radians(height + 10.3 / (height + 5.11))) / 60, 0)


def crossings(place, start):
    """The next sunrise, sunset, moonrise and moonset, 0 for none in time."""
    steps = start + np.arange(0, HOURS * 3600 + 1, 300.0)
    times = Time(steps, format="unix")
    sun = look("sun", times, place)[0] + 0.8333
    height, _, km = look("moon", times, place)
    moon = height + 34 / 60 + np.degrees(np.arcsin(MOON_KM / km))
    out = []
    for edge in (sun, moon):
        for sign in (1, -1):
            v = edge * sign
            hits = np.nonzero((v[:-1] < 0) & (v[1:] >= 0))[0]
            i = hits[0] if len(hits) else None
            out.append(0 if i is None else round(float(steps[i] - 300 * v[i] / (v[i + 1] - v[i]))))
    return out


def along(times):
    """Ecliptic longitude and latitude of the Moon, longitude of the Sun, and
    both distances, all from the middle of the Earth."""
    frame = GeocentricTrueEcliptic(obstime=times, equinox=times)
    moon, sun = (get_body(b, times).transform_to(frame) for b in ("moon", "sun"))
    return moon.lon.deg, moon.lat.deg, sun.lon.deg, moon.distance.km, sun.distance.km


def full_moons():
    steps = np.arange(START, END, 6 * 3600.0)
    ahead = []
    for part in np.array_split(steps, 20):
        moon, _, sun, _, _ = along(Time(part, format="unix"))
        ahead.append((moon - sun) % 360 - 180)
    ahead = np.concatenate(ahead)
    out = []
    for i in np.nonzero((ahead[:-1] < 0) & (ahead[1:] >= 0) & (ahead[1:] < 90))[0]:
        fine = np.linspace(steps[i], steps[i + 1], 73)
        moon, _, sun, _, _ = along(Time(fine, format="unix"))
        out.append(round(float(np.interp(0, (moon - sun) % 360 - 180, fine))))
    return out


def eclipse(full):
    """When the Moon meets the dark part of the Earth's shadow, if it does."""
    steps = np.arange(full - 3 * 3600, full + 3 * 3600, 60.0)
    lon, lat, sun, moon_km, sun_km = along(Time(steps, format="unix"))
    off = np.degrees(np.arccos(np.cos(np.radians(lat)) * np.cos(np.radians(lon - sun - 180))))
    parallax = np.degrees(np.arcsin(0.99834 * EARTH_KM / moon_km))
    # The air makes the shadow a little larger than the Earth alone would.
    shadow = 1.01 * parallax + np.degrees(EARTH_KM / sun_km) - np.degrees(np.arcsin(SUN_KM / sun_km))
    radius = np.degrees(np.arcsin(MOON_KM / moon_km))
    depth = (shadow + radius - off) / (2 * radius)
    if depth.max() < 0.02:
        return None
    touched, whole = np.nonzero(depth > 0)[0], np.nonzero(depth >= 1)[0]
    return {
        "deepest": int(steps[depth.argmax()]),
        "depth": round(float(depth.max()), 3),
        "partial": [int(steps[touched[0]]), int(steps[touched[-1]])],
        "total": [int(steps[whole[0]]), int(steps[whole[-1]])] if len(whole) else None,
    }


def main():
    dice = random.Random(7)
    positions, events = [], []
    for place in PLACES:
        moments = sorted(round(dice.uniform(START, END)) for _ in range(60))
        times = Time(moments, format="unix")
        sun, sun_az, _ = look("sun", times, place)
        moon, moon_az, _ = look("moon", times, place)
        lon, lat, sun_lon, moon_km, sun_km = along(times)
        apart = np.arccos(np.cos(np.radians(lat)) * np.cos(np.radians(lon - sun_lon)))
        angle = np.arctan2(sun_km * np.sin(apart), moon_km - sun_km * np.cos(apart))
        columns = (sun + refraction(sun), sun_az, moon + refraction(moon), moon_az, (lon - sun_lon) % 360 / 360, (1 + np.cos(angle)) / 2)
        for i, moment in enumerate(moments):
            positions.append([place, moment] + [round(float(c[i]), 4) for c in columns])
        for i in range(48):  # every season, over twelve years
            start = round(START + (i + dice.random()) * (END - START) / 48)
            events.append([place, start] + crossings(place, start))
    fulls = full_moons()
    out = {
        "made_with": f"astropy {astropy.__version__}, built-in positions",
        "places": PLACES,
        "positions": positions,
        "events": events,
        "full_moons": fulls,
        "eclipses": [e for e in map(eclipse, fulls) if e],
    }
    # One entry on a line, so that a change can be read.
    lines = []
    for key, value in out.items():
        if isinstance(value, list) and isinstance(value[0], (list, dict)):
            lines.append(f"{json.dumps(key)}: [\n" + ",\n".join(json.dumps(v) for v in value) + "\n]")
        else:
            lines.append(f"{json.dumps(key)}: {json.dumps(value)}")
    path = Path(__file__).parent / "data" / "sky.json"
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n")
    print(f"{path}: {len(positions)} positions, {len(events)} days, {len(fulls)} full moons, {len(out['eclipses'])} eclipses")


if __name__ == "__main__":
    main()
