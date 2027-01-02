// One continuous world, seen through a 128 x 32 window that travels up and
// down it. Rows count downward from still water: sky is negative, sea positive.
#pragma once
#include "drift/astro.h"
#include "drift/gfx.h"
#include "drift/signals.h"

namespace drift {

constexpr int kHorizon = -5;   // where the far sea meets the sky
constexpr int kFloor = 108;    // the bottom of the deep

enum class Place : uint8_t { Moon, Sky, Shore, Reef, Deep };
constexpr int kPlaces = 5;
// The world row at the top of the window at each place.
constexpr float kPlaceRow[kPlaces] = {-128, -74, -21, 14, 77};

struct Settings {
  float lat = 36.6f, lon = -121.9f;
  int utc_offset = -8 * 3600;  // seconds, daylight saving included
  bool metric = false;
  bool clock24 = false;
  bool still = false;          // reduced motion: no camera journeys, calm water
  int quiet_from = 21 * 60 + 30, quiet_to = 7 * 60;  // minutes after midnight
  bool quiet_dark = true;      // go fully dark in quiet hours, not just dim
  int wander = 1;              // 0 stay home, 1 now and then, 2 often
  bool festive = true;         // lights on the headland in December
};

// What the light and weather are doing. Worked out once a frame.
struct Conditions {
  double now = 0;              // Unix seconds
  float t = 0;                 // seconds of animation time, wraps after a day
  double life = 0;             // the clock creatures live by; see Display::frame
  SkyBody sun;
  MoonLook moon;
  float day = 0;               // 0 night .. 1 full daylight
  float gold = 0;              // low, warm sun
  float dusk = 0;              // the violet half hour
  float sun_x = 64, sun_y = 0, moon_x = 64, moon_y = 0;  // world position
  float cloud = 0, rain = 0, snow = 0, fog = 0, wind = 0.3f;
  float flash = 0;             // lightning, right now
  float haze = 0;              // smoke or smog
  float tide = 0;              // rows the water stands above still level
  bool storm = false;
  bool south = false;          // seen from below the equator, the Moon stands on its head
};

struct Lamp {                  // a light under water
  float x, y, reach, power;
  Rgb colour;
};

struct Scene {
  Canvas c;
  Conditions k;
  float cam = kPlaceRow[2];
  int top = -21;               // cam rounded
  Lamp lamps[12];
  int lamp_count = 0;

  int screen(float world_y) const { return int(floorf(world_y)) - top; }
  void lamp(float x, float y, float reach, float power, Rgb colour) {
    if (lamp_count < 12) lamps[lamp_count++] = {x, y, reach, power, colour};
  }
  // Height of the near water at a column, in world rows (smaller is higher).
  float surface(float x) const;
};

// Painters, back to front.
Rgb sky_colour(const Conditions& k, float height, float x);
Rgb water_colour(const Conditions& k, float depth);
void paint_sky(Scene& s);
void paint_clouds(Scene& s);
void paint_far_sea(Scene& s);
void paint_mist(Scene& s);
void paint_headland(Scene& s, Level level, bool festive);
void paint_water(Scene& s);
void paint_far_rock(Scene& s);
void paint_canyon(Scene& s);
void paint_specks(Scene& s);
void paint_smoke(Scene& s, float x, float wy, float heat, int seed);
void light_water(Scene& s);
void paint_surface(Scene& s);
void paint_weather(Scene& s);
void paint_moon_close(Scene& s);
void paint_day_ribbon(Scene& s, const Signals& sig, const Settings& set, float show);
void paint_record(Scene& s, const Media& media, float show);
void paint_boat(Scene& s, float x, bool lamp);
void paint_bottle(Scene& s, float x);

// The first rock at or below a row, for things that stand on it.
int ground(int x, int from);

// Sunlight reaching a depth, as a colour multiplier.
void daylight(const Conditions& k, float depth, float& r, float& g, float& b);

Conditions conditions_at(double unix_s, float t, const Settings& set, const Signals& sig);

}  // namespace drift
