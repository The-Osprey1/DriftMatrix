// Turns what the network says into signals. Pure functions of text and time,
// so every one of them is tested against real answers without a network.
#pragma once
#include <cstddef>

#include "drift/signals.h"

namespace drift {

// One signal in the display's own words, such as
//   {"type":"message","from":"Ana","text":"Dinner at seven?"}
// Returns false and changes nothing when it cannot be understood.
bool apply_signal(const char* json, size_t size, double now, int utc_offset, Signals& out);

// Public services. Each returns false and changes nothing on a bad answer.
bool read_open_meteo(const char* json, size_t size, double now, Weather& out, int* utc_offset);
bool read_open_meteo_air(const char* json, size_t size, double now, AirQuality& out);
// High and low waters from the United States tide service, in universal time.
struct TideTable {
  struct Turn {
    double at = 0;
    float height = 0;
    bool high = false;
  };
  Turn turns[16];
  int count = 0;
  bool now(double t, Tide& out) const;  // false outside the table
};
bool read_noaa_tides(const char* json, size_t size, TideTable& out);
// The most serious active weather alert for a point; clears it when none.
bool read_weather_alerts(const char* json, size_t size, double now, Alert& out);
// The latest quake that was probably felt at home.
bool read_quakes(const char* json, size_t size, double now, float lat, float lon, bool metric, Quake& out);

double read_iso_time(const char* s);   // "2026-12-28T16:00:00-08:00", 0 if not a time
float felt_radius_km(float magnitude);

}  // namespace drift
