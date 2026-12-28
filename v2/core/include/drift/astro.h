// Where the sun and moon are, from the clock and the location alone.
// Good to about a tenth of a degree for the sun and half a degree for the
// moon, which is finer than one pixel of sky.
#pragma once
#include <cstdint>

namespace drift {

struct SkyBody {
  float elevation = 0;  // degrees above the horizon, with refraction near it
  float azimuth = 0;    // degrees clockwise from north
};

struct MoonLook {
  SkyBody at;
  float lit = 0;        // lit fraction, 0..1
  float phase = 0;      // 0 new, 0.25 first quarter, 0.5 full, 0.75 last quarter
  float eclipse = 0;    // lunar: 0 none .. 1 deep in the umbra, right now
};

SkyBody sun_at(double unix_s, float lat, float lon);
MoonLook moon_at(double unix_s, float lat, float lon);

// The next time a body crosses the horizon after `from`, or 0 within `hours`.
double next_sun_cross(double from, float lat, float lon, bool rising, int hours = 26);
double next_moon_cross(double from, float lat, float lon, bool rising, int hours = 26);

const char* phase_name(float phase, float lit);

}  // namespace drift
