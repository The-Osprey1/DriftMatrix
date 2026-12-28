#include "drift/world.h"

#include <cstdlib>

#include "art.h"

namespace drift {

namespace {

struct Stops {
  uint32_t c[5];  // horizon first, then up
};

// Sky by the height of the sun. Dark enough at the top for the clock.
constexpr float kSunAt[] = {-18, -10, -5, -0.8f, 5, 14, 35};
constexpr Stops kSky[] = {
    {{0x24386F, 0x1A2B5A, 0x121F46, 0x0C1533, 0x070D22}},  // night
    {{0x6A3B69, 0x44285F, 0x261E50, 0x141438, 0x090B22}},  // violet dusk
    {{0xF07F54, 0xB9506E, 0x713B78, 0x37296A, 0x171A47}},  // civil dusk
    {{0xFFC25C, 0xF5835A, 0xBE5C82, 0x67478F, 0x2A3277}},  // sun on the sea
    {{0xFFDD94, 0xF4B981, 0xB9A3B0, 0x6D8ABF, 0x2F5AA6}},  // gold
    {{0xB5DDF0, 0x82BFE8, 0x559FDE, 0x3079C6, 0x1C559F}},  // morning
    {{0x92CFF2, 0x62B1EA, 0x3C90DB, 0x216DC0, 0x154B96}},  // day
};
constexpr int kSkies = 7;

// Water by depth, for day, gold and night.
constexpr float kDepthAt[] = {0, 3, 8, 18, 38, 66, 104};
constexpr uint32_t kDay[] = {0x4FD6C2, 0x1FA5AB, 0x0F7C98, 0x0A5A86, 0x08426E, 0x062748, 0x041428};
constexpr uint32_t kGold[] = {0xF5A768, 0xB8686E, 0x744E7E, 0x43437C, 0x263462, 0x101D40, 0x060F24};
constexpr uint32_t kNight[] = {0x235F8E, 0x17497A, 0x103765, 0x0C2A53, 0x09203F, 0x06152C, 0x040D1E};

Rgb along(const uint32_t* table, const float* at, int n, float v) {
  if (v <= at[0]) return hex(table[0]);
  for (int i = 1; i < n; i++)
    if (v < at[i]) return mix(hex(table[i - 1]), hex(table[i]), (v - at[i - 1]) / (at[i] - at[i - 1]));
  return hex(table[n - 1]);
}

Rgb stop_colour(const Stops& s, float h) {
  float v = clampf(h) * 4.f;
  int i = v >= 4.f ? 3 : int(v);
  return mix(hex(s.c[i]), hex(s.c[i + 1]), v - i);
}

// Two swells and a chop that never line up the same way twice.
float swell(float x, float t) {
  return sinf(x * 0.115f - t * 0.55f + 1.7f) * 0.75f + sinf(x * 0.21f + t * 0.8f) * 0.45f + sinf(x * 0.47f - t * 1.7f) * 0.28f;
}

}  // namespace

Conditions conditions_at(double unix_s, float t, const Settings& set, const Signals& sig) {
  Conditions k;
  k.now = unix_s;
  k.t = t;
  k.sun = sun_at(unix_s, set.lat, set.lon);
  k.moon = moon_at(unix_s, set.lat, set.lon);
  float el = k.sun.elevation;
  k.day = ramp(el, -6, 12);
  k.gold = ramp(el, -5, 0) * (1 - ramp(el, 6, 16));
  k.dusk = ramp(el, -14, -8) * (1 - ramp(el, -5, -1));
  // How the sky stands to someone facing the equator. Looking south, east is
  // on the left. Looking north, from the southern hemisphere, it is on the right.
  k.south = set.lat < 0;
  auto column = [&](float az) {
    float off = !k.south ? az - 180.f : az > 180.f ? az - 360.f : az;
    return 64.f + off * (64.f / 122.f);
  };
  auto row = [](float elevation) { return kHorizon - 1 - elevation * 0.82f; };
  k.sun_x = column(k.sun.azimuth);
  k.sun_y = row(el);
  k.moon_x = column(k.moon.at.azimuth);
  k.moon_y = row(k.moon.at.elevation);
  if (sig.weather_ok(unix_s)) {
    const Weather& w = sig.weather;
    k.cloud = clampf(w.cloud);
    k.wind = clampf(w.wind / (set.metric ? 56.f : 35.f), 0.08f, 1.f);
    if (w.sky == Sky::Rain || w.sky == Sky::Storm) k.rain = clampf(w.rain, 0.25f, 1.f), k.cloud = clampf(k.cloud, 0.85f, 1.f);
    if (w.sky == Sky::Snow) k.snow = clampf(w.rain, 0.3f, 1.f), k.cloud = clampf(k.cloud, 0.85f, 1.f);
    if (w.sky == Sky::Fog) k.fog = 1;
    k.storm = w.sky == Sky::Storm;
    if (k.storm) {
      // A strike about every eleven seconds: bright, dark, then a softer echo.
      float slot = floorf(t / 11.f), into = t - slot * 11.f - 2.f - 6.f * noise1(int32_t(slot));
      if (into >= 0 && into < 0.10f) k.flash = 1.f;
      else if (into >= 0.20f && into < 0.55f) k.flash = 0.55f * (1 - (into - 0.20f) / 0.35f);
    }
  }
  if (sig.air_ok(unix_s)) k.haze = ramp(float(sig.air.index), 90, 190);
  if (sig.tide_ok(unix_s)) k.tide = sig.tide.level * 2.f;
  return k;
}

float Scene::surface(float x) const {
  float w = 0.45f + k.wind * 1.9f;
  return -k.tide + swell(x, k.t * (0.7f + k.wind)) * w;
}

Rgb sky_colour(const Conditions& k, float height, float x) {
  float el = k.sun.elevation;
  int i = 0;
  while (i < kSkies - 2 && el >= kSunAt[i + 1]) i++;
  float f = clampf((el - kSunAt[i]) / (kSunAt[i + 1] - kSunAt[i]));
  float h = clampf(height / 46.f);
  h = powf(h, 0.72f);
  Rgb c = mix(stop_colour(kSky[i], h), stop_colour(kSky[i + 1], h), f);
  // The low sun warms its own side of the sky and leaves the other cool.
  float low = k.gold + k.dusk * 0.8f;
  if (low > 0.01f) {
    float away = clampf(fabsf(x - k.sun_x) / 96.f);
    c = mix(c, stop_colour(kSky[1], h), away * away * 0.62f * low);
  }
  if (k.cloud > 0) {
    float grey = luma(c) * 255.f;
    Rgb dull = tint({to8(grey), to8(grey), to8(grey)}, 0.86f, 0.95f, 1.12f);
    c = mix(c, scale(dull, 0.82f), ramp(k.cloud, 0.35f, 1.f) * 0.85f);
  }
  if (k.haze > 0) c = mix(c, scale(hex(0xB9854F), 0.25f + 0.75f * k.day), k.haze * (0.75f - 0.35f * h));
  // Above the weather the sky thins out to black.
  if (height > 46.f) c = scale(c, 1.f - 0.92f * ramp(height, 46, 104));
  return c;
}

void paint_sky(Scene& s) {
  const Conditions& k = s.k;
  int horizon = s.screen(kHorizon);
  int rows = horizon < kHeight ? horizon : kHeight;
  // Bands two rows deep with a dithered seam, the way a painter would. Each
  // band is mixed once for every eight columns.
  constexpr int kBands = kHeight / 2 + 3;
  Rgb bands[kBands][kWidth / 8];
  int lowest = (horizon - rows + 1 - 2) >> 1;
  for (int b = 0; b < kBands; b++)
    for (int c = 0; c < kWidth / 8; c++) bands[b][c] = sky_colour(k, (lowest + b) * 2 + 1.f, c * 8 + 4.f);
  for (int y = 0; y < rows; y++) {
    float height = float(horizon - y);
    for (int x = 0; x < kWidth; x++) {
      int band = int(floorf((height + (bayer(x, y) - 0.5f) * 2.4f) / 2.f)) - lowest;
      band = band < 0 ? 0 : band >= kBands ? kBands - 1 : band;
      s.c.px[y][x] = bands[band][x >> 3];
      s.c.lit[y][x] = 0;
    }
  }
  // Stars: fixed places, so the sky is recognisable from one night to the next.
  float dark = 1.f - ramp(k.sun.elevation, -14, -6);
  for (int i = 0; i < 150; i++) {
    int x = int(noise2(i, 1) * kWidth);
    float up = 4.f + noise2(i, 2) * 128.f;
    int y = horizon - int(up);
    if (y < 0 || y >= rows) continue;
    float show = clampf(dark + ramp(up, 70, 110)) * (up < 60 ? 1.f - k.cloud * 0.95f : 1.f) * (1 - k.fog);
    float big = noise2(i, 3);
    float wink = 0.72f + 0.28f * sinf(k.t * (0.5f + big) + i * 2.1f);
    float power = show * wink * (big > 0.86f ? 1.f : 0.30f + 0.45f * big) * ramp(up, 2, 14);
    if (power < 0.08f) continue;
    static const uint32_t kStar[] = {0xDCE8FF, 0xFFFFFF, 0xFFE9C9, 0xB9D2FF, 0xFFD2A8};
    Rgb c = hex(kStar[i % 5]);
    s.c.light(x, y, c, power);
    if (big > 0.95f) {
      for (int d = -1; d <= 1; d += 2) {
        s.c.light(x + d, y, c, power * 0.22f);
        if (y + d < rows) s.c.light(x, y + d, c, power * 0.22f);
      }
    }
  }
  // The moon where it really is: nine dots across, lit on its true side.
  int mx = int(floorf(k.moon_x)), my = int(floorf(k.moon_y)) - s.top;
  if (k.moon.at.elevation > -2 && my > -10 && my < kHeight + 10 && k.cloud < 0.92f) {
    float shine = k.moon.lit * (1 - 0.7f * k.day) * (1 - k.cloud * 0.7f);
    Rgb halo = mix(hex(0xBFD2FF), hex(0xB8401E), k.moon.eclipse);
    static const uint8_t kHalf[9] = {2, 3, 4, 4, 4, 4, 4, 3, 2};
    for (int dy = -12; dy <= 12; dy++)
      for (int dx = -14; dx <= 14; dx++) {
        int x = mx + dx, y = my + dy;
        if (y < 0 || y >= rows || x < 0 || x >= kWidth) continue;
        bool on = dy >= -4 && dy <= 4 && abs(dx) <= kHalf[dy + 4];
        if (!on) {
          float d = sqrtf(float(dx * dx + dy * dy));
          float g = clampf(1 - (d - 4.f) / 9.f);
          g = floorf(g * 5.f + bayer(x, y)) / 5.f;
          s.c.light(x, y, halo, g * g * 0.28f * shine);
          continue;
        }
        float half = kHalf[dy + 4] + 0.5f;
        float edge = half * cosf(2 * kPi * k.moon.phase);
        int side = k.south ? -dx : dx;
        bool lit = k.moon.phase < 0.5f ? side > edge : side < -edge;
        static const char* kFace = "..mm.....|.mmm.mm..|.mm..mmm.|mm....mm.|mm.......|mmm......|.mm.h....|..m......|.........";
        char f = kFace[((k.south ? -dy : dy) + 4) * 10 + side + 4];
        Rgb face = f == 'm' ? hex(0xBCC4D6) : f == 'h' ? hex(0xFFFFFF) : hex(0xF3EFDF);
        Rgb c = lit ? face : mix(s.c.px[y][x], hex(0x2B3557), 0.75f * (1 - k.day));
        if (k.moon.eclipse > 0) c = mix(c, f == 'm' ? hex(0x7A2114) : hex(0xB43E22), k.moon.eclipse);
        s.c.px[y][x] = mix(s.c.px[y][x], c, lit ? 1.f - 0.45f * k.day : 1.f);
      }
  }
  // The sun, with a hard disc and stepped rings of glow.
  float sx = k.sun_x, sy = k.sun_y - s.top;
  if (k.sun.elevation > -7 && sy > -22 && sy < kHeight + 26) {
    float veil = 1.f - 0.92f * ramp(k.cloud, 0.45f, 1.f);
    float low = 1 - ramp(k.sun.elevation, 2, 22);
    Rgb core = mix(hex(0xFFFBE6), hex(0xFFE08A), low);
    Rgb ring = mix(hex(0xFFE9A6), hex(0xFF7A3C), low);
    float reach = 13.f + 12.f * low;
    for (int y = 0; y < rows; y++) {
      float dy = (y + 0.5f - sy) * 1.15f;
      if (fabsf(dy) > reach + 5) continue;
      for (int x = 0; x < kWidth; x++) {
        float dx = x + 0.5f - sx;
        float d = sqrtf(dx * dx * (low > 0.3f ? 0.55f : 1.f) + dy * dy);
        if (sqrtf(dx * dx + dy * dy) <= 5.3f) {
          s.c.px[y][x] = mix(s.c.px[y][x], core, 0.25f + 0.75f * veil);
          continue;
        }
        float g = clampf(1 - (d - 5.f) / reach);
        g = floorf(g * 6.f + (bayer(x, y) - 0.5f) * 0.9f + 0.5f) / 6.f;
        if (g > 0) s.c.light(x, y, ring, g * g * 0.55f * veil);
      }
    }
  }
  if (k.flash > 0)
    for (int y = 0; y < rows; y++)
      for (int x = 0; x < kWidth; x++) s.c.over(x, y, hex(0xD8E4FF), k.flash * 0.45f);
}

void paint_clouds(Scene& s) {
  const Conditions& k = s.k;
  if (k.cloud < 0.06f) return;
  int horizon = s.screen(kHorizon);
  if (horizon < 0) return;
  // Tones from the sky itself, so clouds belong to the hour.
  Rgb low_sky = sky_colour(k, 3, k.sun_x < 0 ? 0 : k.sun_x > 127 ? 127 : k.sun_x);
  Rgb high_sky = sky_colour(k, 30, 64);
  float heavy = ramp(k.cloud, 0.7f, 1.f) * (k.rain > 0 ? 1.f : 0.6f);
  Rgb top = mix(mix(hex(0xFFFFFF), low_sky, 0.25f + 0.5f * k.gold), high_sky, 0.75f * (1 - k.day));
  Rgb body = mix(top, high_sky, 0.42f);
  Rgb base = mix(scale(high_sky, 0.72f), low_sky, 0.55f * k.gold);
  top = scale(top, 1 - 0.35f * heavy);
  body = scale(body, 1 - 0.42f * heavy);
  base = scale(base, 1 - 0.45f * heavy);
  if (k.moon.at.elevation > 0) top = plus(top, scale(hex(0x35405F), k.moon.lit * (1 - k.day)));
  int count = 2 + int(k.cloud * 11.f);
  for (int layer = 0; layer < 2; layer++) {
    float speed = (layer ? 1.0f : 0.45f) * (0.4f + k.wind * 2.2f);
    for (int i = 0; i < count; i++) {
      int id = i * 2 + layer;
      float span = 190.f;
      float x = fmodf(noise2(id, 11) * span + k.t * speed, span) - 31.f;
      float base_up = (layer ? 15.f : 8.f) + noise2(id, 12) * (layer ? 34.f : 20.f);
      float size = (layer ? 9.f : 6.f) + noise2(id, 13) * (layer ? 9.f : 5.f);
      int by = horizon - int(base_up);
      if (by < -2 || by > kHeight + 14) continue;
      for (int cx = int(x - size * 1.7f); cx <= int(x + size * 1.7f); cx++) {
        if (cx < 0 || cx >= kWidth) continue;
        // The upper edge is the highest of four round puffs.
        float rise = 0;
        for (int p = 0; p < 4; p++) {
          float px = x + (p - 1.5f) * size * 0.72f + (noise2(id, 20 + p) - 0.5f) * size * 0.4f;
          float r = size * (0.34f + 0.30f * noise2(id, 30 + p)) * (p == 1 || p == 2 ? 1.25f : 0.8f);
          float dx = cx + 0.5f - px;
          if (fabsf(dx) < r) {
            float up = sqrtf(r * r - dx * dx) * 0.86f;
            if (up > rise) rise = up;
          }
        }
        int up = int(rise + 0.5f);
        if (up < 1) continue;
        for (int r = 0; r < up; r++) {
          int y = by - r;
          if (y < 0 || y >= kHeight || y >= horizon) continue;
          int from_top = up - 1 - r;
          Rgb c = from_top == 0 ? top : from_top <= 2 && r > 0 ? mix(top, body, 0.55f) : r <= 0 ? base : r <= 1 ? mix(base, body, 0.5f) : body;
          s.c.px[y][cx] = mix(s.c.px[y][cx], c, layer ? 0.94f : 0.8f);
        }
      }
    }
  }
  // A closed sky: a ragged ceiling that hides the top rows.
  float lid = ramp(k.cloud, 0.8f, 1.f);
  if (lid > 0) {
    for (int x = 0; x < kWidth; x++) {
      float sag = 24.f - 5.f * lid - 5.f * drift1((x + k.t * 2.f * (0.4f + k.wind)) / 13.f, 5) - 2.f * drift1((x + k.t * 3.f * (0.4f + k.wind)) / 5.f, 6);
      int edge = horizon - int(sag);
      for (int y = 0; y <= edge && y < kHeight; y++) {
        int from = edge - y;
        Rgb c = from == 0 ? base : from <= 2 ? mix(base, body, 0.5f) : mix(body, scale(high_sky, 0.7f), clampf(from / 14.f));
        s.c.px[y][x] = mix(s.c.px[y][x], c, 0.55f + 0.4f * lid);
      }
    }
  }
}

void paint_far_sea(Scene& s) {
  const Conditions& k = s.k;
  int y0 = s.screen(kHorizon);
  int y1 = s.screen(4 - k.tide);
  if (y1 < 0 || y0 >= kHeight) return;
  Rgb near_sea = mix(water_colour(k, 7), sky_colour(k, 24, 64), 0.45f);
  for (int y = y0 < 0 ? 0 : y0; y <= y1 && y < kHeight; y++) {
    float row = float(y - y0);
    // Still water mirrors the sky: low sky far out, higher sky close in.
    Rgb mirror[kWidth / 8];
    for (int c = 0; c < kWidth / 8; c++) mirror[c] = sky_colour(k, 2.f + row * 3.f, c * 8 + 4.f);
    for (int x = 0; x < kWidth; x++) {
      Rgb sky = mirror[x >> 3];
      Rgb c = mix(scale(sky, 0.80f), near_sea, 0.20f + 0.55f * ramp(row, 0, 5));
      // Ripples: short level strokes, longer as they come nearer.
      float len = 3.f + row * 2.2f;
      float move = k.t * (0.35f + row * 0.22f) * (0.5f + k.wind * 1.6f);
      float u = (x + move) / len + noise1(y * 31 + 7) * 9.f;
      float n = noise2(int32_t(floorf(u)), y - y0 + 40);
      if (n > 0.70f - k.wind * 0.12f) c = mix(c, sky, 0.62f);
      else if (n < 0.24f) c = scale(c, 0.82f);
      s.c.px[y][x] = c;
      s.c.lit[y][x] = 0;
    }
    // The path of light under the sun or the moon.
    auto path = [&](float at, float power, Rgb colour) {
      if (power < 0.03f) return;
      float wide = 3.5f + row * 2.4f;
      for (int x = int(at - wide - 6); x <= int(at + wide + 6); x++) {
        if (x < 0 || x >= kWidth) continue;
        float d = fabsf(x + 0.5f - at) / wide;
        float n = noise2((x + y * 5) >> 1, int32_t(k.t * 3.2f) + y * 13);
        float want = 1.25f - d;
        if (n < want * 0.78f) s.c.px[y][x] = mix(s.c.px[y][x], colour, clampf(power * (1.15f - d * 0.6f)));
      }
    };
    float open = 1 - ramp(k.cloud, 0.45f, 1.f) * 0.95f;
    path(k.sun_x, ramp(k.sun.elevation, -2.5f, 1.5f) * (0.35f + 0.65f * (1 - ramp(k.sun.elevation, 14, 40))) * open,
         mix(hex(0xFFF3C4), hex(0xFFB45A), 1 - ramp(k.sun.elevation, 1, 14)));
    path(k.moon_x, ramp(k.moon.at.elevation, 0, 5) * k.moon.lit * (1 - k.day) * open * 0.85f,
         mix(hex(0xCFDDFF), hex(0xC4552E), k.moon.eclipse));
  }
}

void paint_mist(Scene& s) {
  const Conditions& k = s.k;
  if (k.fog <= 0 && k.haze <= 0.3f) return;
  int y0 = s.screen(kHorizon);
  if (y0 < -14 || y0 > kHeight + 14) return;
  float thick = clampf(k.fog * 0.95f + k.haze * 0.4f);
  Rgb mist = mix(scale(hex(0xDDE4EA), 0.20f + 0.72f * k.day), hex(0xC79C68), k.haze * 0.6f * k.day);
  mist = mix(mist, sky_colour(k, 6, k.sun_x), 0.45f * k.gold);
  for (int y = 0; y < kHeight; y++) {
    // Long level banks that slide past each other, thickest on the sea.
    float d = (y - y0 + 1) / 11.f;
    float a = thick * clampf(1.12f - d * d);
    if (a <= 0) continue;
    int lane = (y + 64) / 3;
    float speed = (lane & 1) ? 2.2f : -1.3f;
    for (int x = 0; x < kWidth; x++) {
      float roll = drift1((x + k.t * speed) / 23.f, 40 + lane);
      float v = a * (0.30f + 0.85f * roll);
      s.c.over(x, y, mist, floorf(v * 7.f + bayer(x, y)) / 7.f);
    }
  }
}

void paint_headland(Scene& s, Level level, bool festive) {
  const Conditions& k = s.k;
  int y = s.screen(kHorizon + 4);
  if (y - 19 >= kHeight || y < 0) return;
  const int x0 = 92;  // the right edge of home
  // Moonlight is blue, sunset is warm, noon is plain.
  Rgb air = sky_colour(k, 14, 96);
  float amb = 0.34f + 0.60f * k.day;
  Look look;
  look.r = clampf(amb * (0.72f + 0.45f * k.gold) + air.r / 900.f, 0, 1.15f);
  look.g = clampf(amb * 0.88f + air.g / 900.f, 0, 1.1f);
  look.b = clampf(amb * (1.02f - 0.22f * k.gold) + air.b / 700.f, 0, 1.15f);
  s.c.sprite(art::headland, 0, x0, y, look);
  // The lamp. Off by day unless something needs you.
  bool calls = level != Level::None;
  float need = calls ? 1.f : 1 - ramp(k.sun.elevation, -4, 3);
  if (need <= 0.02f) return;
  Rgb lamp = level == Level::Danger ? hex(0xFF3B30) : level == Level::Warning ? hex(0xFFA028) : level == Level::Advice ? hex(0xFFD75E) : hex(0xFFEFC0);
  float lx = x0 + 19.f, ly = y - 16.f;
  // One turn in nine seconds, faster when it is calling.
  float turn = k.t * (calls ? 1.15f : 0.70f);
  float aim = cosf(turn), depth = sinf(turn);  // aim: left..right, depth: toward you
  for (int side = 0; side < 2; side++) {
    float a = side ? -aim : aim, dp = side ? -depth : depth;
    float reach = 74.f * fabsf(a);
    float power = need * (0.32f + 0.20f * dp);
    if (reach < 3 || power <= 0) continue;
    for (int d = 2; d < int(reach); d++) {
      int x = int(lx + (a > 0 ? d : -d - 1));
      if (x < 0 || x >= kWidth) continue;
      float half = 0.7f + d * 0.085f;
      float fade = clampf(1 - d / reach);
      for (int yy = int(ly - half); yy <= int(ly + half); yy++) {
        if (yy < 0 || yy >= s.screen(kHorizon) + 4) continue;
        float v = power * fade * (1 - fabsf(yy + 0.5f - ly - 0.5f) / (half + 1));
        v = floorf(v * 12.f + bayer(x, yy)) / 12.f;
        if (v <= 0) continue;
        s.c.light(x, yy, lamp, v);
        // By day added light would vanish, so a call colours the air instead.
        if (calls && s.c.inside(x, yy)) s.c.px[yy][x] = mix(s.c.px[yy][x], lamp, clampf(v * 1.5f * k.day));
      }
    }
  }
  float face = 0.55f + 0.45f * clampf(depth > 0 ? depth * depth : 0.f);
  for (int dy = -3; dy <= 3; dy++)
    for (int dx = -5; dx <= 5; dx++) {
      float d = sqrtf(float(dx * dx + dy * dy * 1.6f));
      float v = need * face * clampf(1 - d / 5.5f);
      int x = int(lx) + dx, yy = int(ly) + dy;
      s.c.light(x, yy, lamp, v * 0.5f);
      if (calls && s.c.inside(x, yy)) s.c.px[yy][x] = mix(s.c.px[yy][x], lamp, v * 0.85f * k.day);
    }
  for (int dy = 0; dy < 2; dy++)
    for (int dx = 0; dx < 2; dx++) s.c.glow(int(lx) + dx, int(ly) - 1 + dy, mix(lamp, hex(0xFFFFFF), 0.45f * face));
  // Someone is home.
  if (k.day < 0.35f) {
    s.c.glow(x0 + 28, y - 8, hex(0xFFC66B));
    s.c.glow(x0 + 28, y - 7, hex(0xE58B3A));
  }
  if (festive && k.day < 0.6f) {
    static const uint32_t kBulb[] = {0xFF4B4B, 0xFFD24A, 0x54E07A, 0x57B7FF};
    static const int8_t kLine[][2] = {{22, -13}, {23, -11}, {25, -10}, {15, -10}, {13, -8}, {11, -7}, {9, -6}, {33, -8}};
    for (int i = 0; i < 8; i++)
      if ((int(k.t * 0.8f) + i) % 4 != 0) s.c.glow(x0 + kLine[i][0], y + kLine[i][1], hex(kBulb[i % 4]));
  }
}

Rgb water_colour(const Conditions& k, float depth) {
  Rgb day = along(kDay, kDepthAt, 7, depth);
  Rgb gold = along(kGold, kDepthAt, 7, depth);
  Rgb night = along(kNight, kDepthAt, 7, depth);
  Rgb c = mix(night, day, k.day);
  c = mix(c, gold, clampf(k.gold * 0.72f + k.dusk * 0.25f));
  if (k.cloud > 0.4f) {
    float g = luma(c) * 255.f;
    c = mix(c, tint({to8(g), to8(g), to8(g)}, 0.72f, 0.98f, 1.10f), ramp(k.cloud, 0.4f, 1.f) * 0.55f);
  }
  return c;
}

void daylight(const Conditions& k, float depth, float& r, float& g, float& b) {
  float d = depth < 0 ? 0 : depth;
  float sun = 1.22f * k.day * (1 - 0.35f * k.cloud);
  float moon = 0.30f + 0.16f * k.moon.lit * (k.moon.at.elevation > 0 ? 1.f : 0.f);
  float base = moon * (1 - 0.6f * k.day) + sun;
  // Red goes first and blue last. The deep keeps a little cold light of its
  // own, so its walls and floor never vanish.
  float own = 0.10f + 0.12f * ramp(d, 40, 90);
  r = base * expf(-d / 42.f) * (1.f + 0.35f * k.gold) + own * 0.55f;
  g = base * expf(-d / 62.f) * (1.f - 0.06f * k.gold) + own * 0.85f;
  b = base * expf(-d / 86.f) * (1.f - 0.15f * k.gold) + own * 1.25f;
}

void paint_water(Scene& s) {
  const Conditions& k = s.k;
  float strong = (k.day * (1 - 0.8f * k.cloud) + k.gold * 0.5f) + 0.16f * k.moon.lit * (1 - k.day);
  float lean = clampf((k.sun_x - 64.f) / 64.f, -1, 1) * 0.55f;  // shafts lean away from the sun
  float line[kWidth];
  for (int x = 0; x < kWidth; x++) line[x] = s.surface(float(x));
  // One colour for every two rows of depth.
  constexpr int kBands = kHeight / 2 + 8;
  Rgb bands[kBands];
  int first = (s.top - 8) >> 1;
  if (first < 0) first = 0;
  for (int b = 0; b < kBands; b++) bands[b] = water_colour(k, (first + b) * 2 + 1.f);
  // The shafts of light, as a strip that is then leaned over.
  constexpr int kStrip = kWidth + 128;
  uint8_t shaft[kStrip];
  bool shafts = strong > 0.02f && s.top < 90;
  if (shafts)
    for (int i = 0; i < kStrip; i++) {
      float u = float(i - 64);
      float ray = sinf(u * 0.105f + k.t * 0.11f) + sinf(u * 0.043f - k.t * 0.07f + 2.f) + 0.6f * sinf(u * 0.21f + k.t * 0.19f);
      shaft[i] = to8(clampf((ray - 0.55f) / 1.6f) * 255.f);
    }
  Rgb beam = mix(hex(0x7FE3D2), hex(0xFFC07A), k.gold);
  for (int y = 0; y < kHeight; y++) {
    float wy = float(y + s.top);
    if (wy < -7) continue;
    float depth_mid = wy + k.tide;
    float fade = expf(-clampf(depth_mid, 0, 200) / 26.f);
    int slide = 64 + int(depth_mid * lean);
    bool lit = shafts && fade > 0.04f;
    for (int x = 0; x < kWidth; x++) {
      float depth = wy - line[x];
      if (depth < 0) continue;
      int band = int((depth + (bayer(x, y) - 0.5f) * 2.f) * 0.5f) - first;
      Rgb c = bands[band < 0 ? 0 : band >= kBands ? kBands - 1 : band];
      if (lit) {
        int i = x + slide;
        float v = floorf(shaft[i < 0 ? 0 : i >= kStrip ? kStrip - 1 : i] * (4.f / 255.f) + bayer(x, y)) / 4.f;
        if (v > 0) c = plus(c, scale(beam, v * fade * strong * 0.30f));
      }
      s.c.px[y][x] = c;
      s.c.lit[y][x] = 255;  // water is already the colour of its light
    }
  }
}

void light_water(Scene& s) {
  const Conditions& k = s.k;
  float line[kWidth];
  for (int x = 0; x < kWidth; x++) line[x] = floorf(s.surface(float(x)));
  for (int y = 0; y < kHeight; y++) {
    float wy = float(y + s.top);
    if (wy < -6) continue;
    float r, g, b;
    daylight(k, wy + k.tide, r, g, b);
    // Only the lamps that reach this row, and how far along it they reach.
    struct Reach { const Lamp* lamp; int from, to; float dy2; } near_row[12];
    int near_count = 0;
    for (int i = 0; i < s.lamp_count; i++) {
      const Lamp& l = s.lamps[i];
      float dy = wy + 0.5f - l.y, left = l.reach * l.reach - dy * dy;
      if (left <= 0) continue;
      float half = sqrtf(left);
      near_row[near_count++] = {&l, int(l.x - half - 1), int(l.x + half + 1), dy * dy};
    }
    for (int x = 0; x < kWidth; x++) {
      if (wy < line[x]) continue;
      bool self = s.c.lit[y][x] == 255;
      float lr = 0, lg = 0, lb = 0;
      for (int i = 0; i < near_count; i++) {
        if (x < near_row[i].from || x > near_row[i].to) continue;
        const Lamp& l = *near_row[i].lamp;
        float dx = x + 0.5f - l.x;
        float d2 = dx * dx + near_row[i].dy2;
        if (d2 > l.reach * l.reach) continue;
        float v = 1 - sqrtf(d2) / l.reach;
        v = l.power * v * v;
        v = floorf(v * 10.f + bayer(x, y)) / 10.f;
        lr += v * l.colour.r;
        lg += v * l.colour.g;
        lb += v * l.colour.b;
      }
      Rgb c = s.c.px[y][x];
      if (self) {
        if (lr + lg + lb > 0) s.c.px[y][x] = {to8(c.r + lr * 0.30f), to8(c.g + lg * 0.30f), to8(c.b + lb * 0.30f)};
      } else {
        s.c.px[y][x] = {to8(c.r * (r + lr / 210.f)), to8(c.g * (g + lg / 210.f)), to8(c.b * (b + lb / 210.f))};
      }
    }
  }
}

void paint_surface(Scene& s) {
  const Conditions& k = s.k;
  int y0 = s.screen(-7);
  if (y0 >= kHeight || s.top > 7) return;
  Rgb foam = mix(mix(hex(0x7FA6D6), hex(0xF2FFFA), k.day), hex(0xFFE6B8), k.gold * 0.75f);
  foam = scale(foam, 1 - 0.22f * k.cloud);
  Rgb under = mix(water_colour(k, 0), foam, 0.30f);
  for (int x = 0; x < kWidth; x++) {
    float h = s.surface(float(x));
    int y = s.screen(h);
    float cover = 1.f - (h - floorf(h));  // how much of the top dot is water
    float slope = s.surface(x + 1.5f) - s.surface(x - 1.5f);
    bool crest = s.surface(x + 3.f) > h + 0.05f && s.surface(x - 3.f) > h + 0.05f;
    // The side of a swell that faces the light is brighter.
    float lee = clampf(0.45f - slope * (k.sun_x > 64 ? 0.55f : -0.55f));
    float bright = crest ? 1.f : 0.30f + 0.55f * lee;
    if (s.c.inside(x, y)) {
      s.c.px[y][x] = mix(s.c.px[y][x], mix(under, foam, bright), 0.35f + 0.65f * cover);
      s.c.lit[y][x] = 255;
    }
    s.c.over(x, y + 1, mix(under, foam, bright * 0.5f), 0.70f - 0.35f * cover);
    if (crest && k.wind > 0.55f) {
      s.c.over(x, y - 1, foam, 0.55f * (k.wind - 0.35f) * (noise2(x, int32_t(k.t * 6)) > 0.35f));
      s.c.over(x, y + 1, foam, 0.5f);
    }
  }
}

void paint_weather(Scene& s) {
  const Conditions& k = s.k;
  int sea = s.screen(0 - k.tide);
  if (sea <= 0 || s.top < -96) return;
  if (k.rain > 0) {
    int drops = int(26 + 110 * k.rain);
    float slant = 0.12f + k.wind * 0.5f;
    Rgb c = mix(hex(0x6F8FC0), hex(0xD5E6F5), 0.35f + 0.5f * k.day);
    for (int i = 0; i < drops; i++) {
      float speed = 34.f + 22.f * noise2(i, 71);
      float run = 44.f;
      float fall = fmodf(noise2(i, 72) * run + k.t * speed, run);
      float x = noise2(i, 73) * 150.f + fall * slant;
      x = fmodf(x + int(k.t * speed / run) * 37.f * noise2(i, 74), 150.f) - 14.f;
      int y = int(fall) - 6;
      bool near_drop = noise2(i, 75) > 0.6f;
      for (int d = 0; d < (near_drop ? 3 : 2); d++) {
        int yy = y - d;
        if (yy >= 0 && yy < sea) s.c.over(int(x - d * slant), yy, c, near_drop ? 0.62f - d * 0.14f : 0.34f);
      }
      if (near_drop && int(fall) - 6 >= sea - 1 && int(fall) - 6 < sea + 2) {
        s.c.over(int(x) - 1, sea - 1, c, 0.5f);
        s.c.over(int(x) + 1, sea - 1, c, 0.5f);
      }
    }
  }
  if (k.snow > 0) {
    int flakes = int(24 + 60 * k.snow);
    for (int i = 0; i < flakes; i++) {
      float run = 40.f, speed = 4.f + 4.f * noise2(i, 81);
      float fall = fmodf(noise2(i, 82) * run + k.t * speed, run);
      float x = fmodf(noise2(i, 83) * 140.f + k.t * k.wind * 7.f + 3.f * sinf(k.t * 0.9f + i) + 140.f, 140.f) - 6.f;
      int y = int(fall) - 4;
      if (y >= 0 && y < sea) s.c.over(int(x), y, hex(0xF2F7FF), noise2(i, 84) > 0.5f ? 0.95f : 0.5f);
    }
  }
}

}  // namespace drift
