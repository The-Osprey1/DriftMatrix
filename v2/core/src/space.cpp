// Above the weather: the moon close enough to walk on, and the day ribbon,
// the next 24 hours drawn in the light they will have.
#include <cstdio>

#include "art.h"
#include "drift/almanac.h"
#include "drift/world.h"

namespace drift {

namespace {
constexpr float kMoonRow = -111;  // world row of the moon's middle
constexpr int kMoonColumn = 105;
}  // namespace

void paint_moon_close(Scene& s) {
  const Conditions& k = s.k;
  int cy = s.screen(kMoonRow), cx = kMoonColumn;
  if (cy < -32 || cy > kHeight + 32) return;
  const art::Sprite& face = art::moon_face;
  float eclipse = k.moon.eclipse;
  // Dust between here and there, very faint, so the black has depth. Worked
  // out for blocks of four by two and dithered between.
  for (int by = 0; by < kHeight / 2; by++)
    for (int bx = 0; bx < kWidth / 4; bx++) {
      float x = bx * 4 + 2.f, wy = float(((s.top >> 1) + by) * 2);
      float v = drift1((x + wy * 1.7f) / 21.f, 61) * drift1((x * 0.6f - wy * 1.3f) / 13.f, 62);
      v = clampf(v * 1.9f - 0.35f) * 5.f;
      float high = ramp(-wy, 78, 100) / 5.f * 0.62f;
      if (v <= 0.03f || high <= 0) continue;
      for (int i = 0; i < 8; i++) {
        int px = bx * 4 + (i & 3), py = by * 2 + (i >> 2);
        float step = floorf(v + bayer(px, py));
        if (step > 0) s.c.light(px, py, hex(0x24306E), step * high);
      }
    }
  Rgb halo = mix(hex(0x9FB6F0), hex(0xC0502A), eclipse);
  for (int dy = -26; dy <= 26; dy++)
    for (int dx = -28; dx <= 28; dx++) {
      int x = cx + dx, y = cy + dy;
      if (!s.c.inside(x, y)) continue;
      float d = sqrtf(float(dx * dx + dy * dy));
      if (d <= 14.5f || d > 27) continue;
      float g = clampf(1 - (d - 15.f) / 12.f);
      g = floorf(g * 5.f + bayer(x, y)) / 5.f;
      s.c.light(x, y, halo, g * g * 0.24f * (0.15f + 0.85f * k.moon.lit));
    }
  for (int r = 0; r < face.height; r++)
    for (int q = 0; q < face.width; q++) {
      uint8_t dot = face.dots[r * face.width + q];
      if (!dot) continue;
      int dx = q - face.ax, dy = r - face.ay;
      int x = k.south ? cx - dx : cx + dx, y = k.south ? cy - dy : cy + dy;
      if (!s.c.inside(x, y)) continue;
      Rgb c = hex(face.ink[(dot & 63) - 1]);
      // The terminator is an ellipse, two dots soft, with ragged high ground.
      float half = sqrtf(clampf(15.6f * 15.6f - dy * dy, 0, 400));
      float edge = half * cosf(2 * kPi * k.moon.phase);
      float in = k.moon.phase < 0.5f ? dx - edge : -dx - edge;
      in += (noise2(q, r) - 0.5f) * 1.6f;
      float lit = clampf(in / 2.6f + 0.5f);
      lit = floorf(lit * 3.f + bayer(x, y)) / 3.f;
      if (k.moon.lit > 0.985f) lit = 1;
      Rgb dark = tint(c, 0.085f, 0.115f, 0.21f);  // earthshine
      Rgb day = eclipse > 0 ? mix(c, tint(c, 0.78f, 0.27f, 0.15f), eclipse) : c;
      s.c.px[y][x] = mix(dark, day, lit);
    }
}

void paint_day_ribbon(Scene& s, const Signals& sig, const Settings& set, float show) {
  const Conditions& k = s.k;
  if (show <= 0.02f || !sig.weather_ok(k.now) || !sig.weather.has_hours) return;
  const Weather& w = sig.weather;
  const int x0 = 5, x1 = 122, base = 30;
  int lo = w.hour_temp[0], hi = lo, lo_x = x0, hi_x = x0;
  for (int i = 1; i < 24; i++) {
    int x = x0 + (i * (x1 - x0) + 11) / 23;
    if (w.hour_temp[i] < lo) lo = w.hour_temp[i], lo_x = x;
    if (w.hour_temp[i] > hi) hi = w.hour_temp[i], hi_x = x;
  }
  int spread = hi - lo < 8 ? 8 : hi - lo;
  int tops[kWidth];
  for (int x = x0; x <= x1; x++) {
    float h = (x - x0) / float(x1 - x0) * 23.f;
    int i = int(h) > 22 ? 22 : int(h);
    float temp = lerpf(w.hour_temp[i], w.hour_temp[i + 1], h - i);
    uint8_t r0 = w.hour_rain[i], r1 = w.hour_rain[i + 1];
    // Nobody knows, so no drops are drawn.
    float rain = r0 == Weather::kUnknown || r1 == Weather::kUnknown ? 0 : lerpf(r0, r1, h - i) / 100.f;
    tops[x] = base - 1 - int((temp - lo) / spread * 7.f + 0.5f);
    // The colour of each column is the colour of the sky at that hour.
    Conditions then = k;
    then.cloud = then.haze = 0;
    then.sun = sun_at(w.hours_from + h * kHour, set.lat, set.lon);
    then.day = ramp(then.sun.elevation, -6, 12);
    then.gold = then.dusk = 0;
    Rgb low = sky_colour(then, 4, 64), high = sky_colour(then, 22, 64);
    float rise = float(x - x0) / (x1 - x0);
    if (rise > show) break;
    for (int y = tops[x]; y <= base; y++) {
      float f = (y - tops[x]) / float(base - tops[x] + 1);
      Rgb c = mix(high, low, f);
      if (y == tops[x]) c = mix(mix(low, hex(0xFFFFFF), 0.55f), hex(0xFFF7E8), 0.3f);
      if (rain > 0.25f && ((x + y * 2 + int(k.t * 6)) % 5 == 0) && noise2(x, y) < rain) c = hex(0x9FD8FF);
      s.c.px[y][x] = c;
      s.c.lit[y][x] = 255;
    }
    // Midnight, six, noon, six.
    Civil at = civil(w.hours_from + h * kHour, set.utc_offset);
    Civil prev = civil(w.hours_from + (h - 23.f / (x1 - x0)) * kHour, set.utc_offset);
    if (at.hour != prev.hour && at.hour % 6 == 0) s.c.glow(x, base + 1, at.hour % 12 ? hex(0x7C8AA8) : hex(0xFFF7E8));
  }
  if (show < 0.98f) return;
  // You are here.
  float now_h = float((k.now - w.hours_from) / kHour);
  int nx = x0 + int(clampf(now_h / 23.f) * (x1 - x0));
  float beat = 0.6f + 0.4f * sinf(k.t * 2.6f);
  s.c.glow(nx, tops[nx] - 2, mix(hex(0xFFF7E8), hex(0xFFC857), beat));
  auto label = [&](int at, int temp) {
    char t[16];
    snprintf(t, sizeof t, "%d°", temp);
    int wide = text_width(art::small, t);
    int x = at - wide / 2;
    x = x < 2 ? 2 : x + wide > 126 ? 126 - wide : x;
    int y = tops[at] - 7;
    s.c.shade_text(art::small, x, y, t, 0.55f);
    s.c.text(art::small, x, y, t, hex(0xFFF7E8));
  };
  label(hi_x, hi);
  if (abs(hi_x - lo_x) > 18) label(lo_x, lo);
}

void paint_record(Scene& s, const Media& m, float show) {
  // Music is a second sun: the record rises out of the sea when a song starts,
  // crosses as it plays and sets when it ends.
  const Conditions& k = s.k;
  if (show <= 0.01f) return;
  float at = m.length > 0 ? clampf(float(m.position + (k.now - m.at)) / m.length) : 0.5f;
  float cx = lerpf(52, 84, at);
  float cy = s.screen(kHorizon) + 3.5f - 5.f * sinf(kPi * at) + (1 - ease(show)) * 16.f;
  int sea = s.screen(kHorizon);
  const float radius = 11.6f;
  Rgb a = hex(m.label), b = hex(m.label2);
  float turn = k.t * 1.9f;
  for (int y = int(cy - 22); y < sea; y++) {
    if (y < 0 || y >= kHeight) continue;
    for (int x = int(cx - 27); x <= int(cx + 27); x++) {
      if (x < 0 || x >= kWidth) continue;
      float dx = x + 0.5f - cx, dy = y + 0.5f - cy;
      float d = sqrtf(dx * dx + dy * dy);
      if (d > radius) {
        float g = clampf(1 - (d - radius) / 13.f);
        g = floorf(g * 6.f + bayer(x, y)) / 6.f;
        s.c.light(x, y, a, g * g * 0.55f * show);
        continue;
      }
      Rgb c;
      if (d < 1.3f) c = hex(0x0C0E16);
      else if (d < 4.6f) {
        // The label is two colours of the cover, so its turning can be seen.
        float ang = atan2f(dy, dx) - turn;
        c = sinf(ang) > 0 ? a : b;
        if (d > 3.7f) c = scale(c, 0.8f);
      } else {
        int groove = int(d * 1.0f);
        c = groove & 1 ? hex(0x1D2130) : hex(0x2B3045);
        if (d > radius - 1.1f) c = hex(0x4B5270);
        float gleam = cosf(2.f * (atan2f(dy, dx) - turn * 0.35f));
        if (gleam > 0.72f) c = mix(c, hex(0xAEB8DA), (gleam - 0.72f) * 2.0f);
      }
      s.c.px[y][x] = c;
      s.c.lit[y][x] = 0;
    }
  }
}

}  // namespace drift
