#include "drift/astro.h"

#include <cmath>

// Formulas: Meeus, Astronomical Algorithms, 2nd edition, chapters 13, 22, 25,
// 47 and 48, cut to the terms that move a body by more than a few arc minutes.
//
// The chip is fast with single precision and slow with double. Time needs
// double, because the bodies have turned many thousands of degrees since the
// year 2000. Once a turn is taken out, single precision is plenty.
namespace drift {
namespace {

constexpr float kRad = 0.01745329252f;
float wrap360(double d) {
  d = fmod(d, 360.0);
  return float(d < 0 ? d + 360.0 : d);
}
float sind(float d) { return sinf(d * kRad); }
float cosd(float d) { return cosf(d * kRad); }

struct Equatorial {
  float ra, dec;  // degrees
};

double centuries(double unix_s) { return (unix_s / 86400.0 + 2440587.5 - 2451545.0) / 36525.0; }

Equatorial to_equatorial(float lon, float lat, double T) {
  float e = float(23.439291 - 0.0130042 * T);
  float ra = atan2f(sind(lon) * cosd(e) - tanf(lat * kRad) * sind(e), cosd(lon)) / kRad;
  float dec = asinf(sind(lat) * cosd(e) + cosd(lat) * sind(e) * sind(lon)) / kRad;
  return {wrap360(ra), dec};
}

SkyBody to_horizon(Equatorial q, double unix_s, float lat, float lon, float parallax) {
  double T = centuries(unix_s);
  double jd = unix_s / 86400.0 + 2440587.5;
  float sidereal = wrap360(280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * T * T);
  float hour = sidereal + lon - q.ra;
  float s = sind(lat) * sind(q.dec) + cosd(lat) * cosd(q.dec) * cosd(hour);
  float el = asinf(s < -1 ? -1 : s > 1 ? 1 : s) / kRad;
  float az = atan2f(sind(hour), cosd(hour) * sind(lat) - tanf(q.dec * kRad) * cosd(lat)) / kRad + 180.f;
  el -= parallax * cosd(el);
  if (el > -1.5f) el += 1.02f / tanf((el + 10.3f / (el + 5.11f)) * kRad) / 60.f;
  return {el, wrap360(az)};
}

float sun_long(double T) {
  float L = wrap360(280.46646 + 36000.76983 * T), M = wrap360(357.52911 + 35999.05029 * T);
  float C = float(1.914602 - 0.004817 * T) * sind(M) + 0.019993f * sind(2 * M) + 0.000289f * sind(3 * M);
  return wrap360(L + C - 0.00569f);
}

struct MoonGeo {
  float lon, lat, parallax;
};

MoonGeo moon_geo(double T) {
  float L = wrap360(218.3164477 + 481267.88123421 * T);
  float D = wrap360(297.8501921 + 445267.1114034 * T);
  float M = wrap360(357.5291092 + 35999.0502909 * T);
  float P = wrap360(134.9633964 + 477198.8675055 * T);
  float F = wrap360(93.2720950 + 483202.0175233 * T);
  float lon = L + 6.288774f * sind(P) + 1.274027f * sind(2 * D - P) + 0.658314f * sind(2 * D) +
              0.213618f * sind(2 * P) - 0.185116f * sind(M) - 0.114332f * sind(2 * F) +
              0.058793f * sind(2 * D - 2 * P) + 0.057066f * sind(2 * D - M - P) + 0.053322f * sind(2 * D + P) +
              0.045758f * sind(2 * D - M) - 0.040923f * sind(M - P) - 0.034720f * sind(D) - 0.030383f * sind(M + P);
  float lat = 5.128122f * sind(F) + 0.280602f * sind(P + F) + 0.277693f * sind(P - F) + 0.173237f * sind(2 * D - F) +
              0.055413f * sind(2 * D - P + F) + 0.046271f * sind(2 * D - P - F) + 0.032573f * sind(2 * D + F);
  float par = 0.950724f + 0.051818f * cosd(P) + 0.009531f * cosd(2 * D - P) + 0.007843f * cosd(2 * D) + 0.002824f * cosd(2 * P);
  return {wrap360(lon), lat, par};
}

template <class Elevation>
double next_cross(double from, bool rising, int hours, Elevation el) {
  const double step = 600;
  float before = el(from);
  for (double t = from + step; t <= from + hours * 3600.0; t += step) {
    float now = el(t);
    if (rising ? (before < 0 && now >= 0) : (before >= 0 && now < 0)) {
      double lo = t - step, hi = t;
      for (int i = 0; i < 12; i++) {
        double mid = (lo + hi) / 2;
        ((el(mid) >= 0) == rising ? hi : lo) = mid;
      }
      return hi;
    }
    before = now;
  }
  return 0;
}

}  // namespace

SkyBody sun_at(double unix_s, float lat, float lon) {
  double T = centuries(unix_s);
  return to_horizon(to_equatorial(sun_long(T), 0, T), unix_s, lat, lon, 0.0024f);
}

MoonLook moon_at(double unix_s, float lat, float lon) {
  double T = centuries(unix_s);
  MoonGeo g = moon_geo(T);
  MoonLook out;
  out.at = to_horizon(to_equatorial(g.lon, g.lat, T), unix_s, lat, lon, g.parallax);
  float ahead = wrap360(g.lon - sun_long(T));
  float near = cosd(g.lat) * cosd(ahead);
  out.phase = ahead / 360.f;
  out.lit = (1 - near) / 2;
  // Distance from the centre of Earth's shadow, in degrees, against the
  // umbra's radius there.
  float off = near < 0 ? hypotf(g.lat, ahead - 180.f) : 180.f;
  float umbra = 1.0128f * g.parallax - 0.2664f + 0.0024f;
  float radius = 0.2725f * g.parallax;
  float depth = (umbra + radius - off) / (2 * radius);
  out.eclipse = depth <= 0 ? 0.f : depth >= 1 ? 1.f : depth;
  return out;
}

double next_sun_cross(double from, float lat, float lon, bool rising, int hours) {
  // The upper edge touches the horizon when the centre is 0.27 degrees below.
  return next_cross(from, rising, hours, [&](double t) { return sun_at(t, lat, lon).elevation + 0.27f; });
}

double next_moon_cross(double from, float lat, float lon, bool rising, int hours) {
  return next_cross(from, rising, hours, [&](double t) { return moon_at(t, lat, lon).at.elevation + 0.26f; });
}

const char* phase_name(float phase, float lit) {
  if (lit < 0.02f) return "New moon";
  if (lit > 0.98f) return "Full moon";
  if (lit > 0.46f && lit < 0.54f) return phase < 0.5f ? "First quarter" : "Last quarter";
  if (phase < 0.5f) return lit < 0.5f ? "Waxing crescent" : "Waxing gibbous";
  return lit < 0.5f ? "Waning crescent" : "Waning gibbous";
}

}  // namespace drift
