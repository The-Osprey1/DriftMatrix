// The display's own engine, compiled for a web page. The page supplies time,
// signals and gestures; every pixel comes from the same code as the device.
#include <cstring>

#include "drift/display.h"
#include "drift/feeds.h"

#define API(name) extern "C" __attribute__((export_name(#name)))

namespace {
drift::Display d;
char words[4096];
uint8_t rgb[drift::kWidth * drift::kHeight * 3];
}  // namespace

API(drift_words) char* drift_words() { return words; }
API(drift_words_size) int drift_words_size() { return int(sizeof words); }
API(drift_begin) void drift_begin(double now) { d.begin(now); }
API(drift_signal) int drift_signal(int size, double now) {
  return size >= 0 && size <= int(sizeof words) && drift::apply_signal(words, size_t(size), now, d.set.utc_offset, d.sig);
}
API(drift_frame) const uint8_t* drift_frame(double now, float dt) {
  memcpy(rgb, d.frame(now, dt).c.px, sizeof rgb);
  return rgb;
}
API(drift_view) const uint8_t* drift_view(double now, int top) {
  memcpy(rgb, d.view(now, top).c.px, sizeof rgb);
  return rgb;
}
API(drift_turn) void drift_turn(int steps) { d.turn(steps); }
API(drift_press) void drift_press() { d.press(); }
API(drift_hold) void drift_hold() { d.hold(); }
API(drift_near) void drift_near(int near) { d.someone(near != 0); }
API(drift_lux) void drift_lux(float lux) { d.ambient(lux); }
API(drift_brightness) float drift_brightness() { return d.brightness(); }
API(drift_story) int drift_story() { return int(d.story()); }
API(drift_place) int drift_place() { return int(d.place()); }
API(drift_camera) float drift_camera() { return d.camera(); }
API(drift_quiet) int drift_quiet() { return d.quiet(); }
API(drift_sun) float drift_sun(double now) { return drift::sun_at(now, d.set.lat, d.set.lon).elevation; }
// 0 latitude, 1 longitude, 2 offset from universal time in seconds, 3 metric,
// 4 24 hour clock, 5 still, 6 wander, 7 quiet hours on
API(drift_set) void drift_set(int key, double v) {
  switch (key) {
    case 0: d.set.lat = float(v); break;
    case 1: d.set.lon = float(v); break;
    case 2: d.set.utc_offset = int(v); break;
    case 3: d.set.metric = v != 0; break;
    case 4: d.set.clock24 = v != 0; break;
    case 5: d.set.still = v != 0; break;
    case 6: d.set.wander = int(v); break;
    case 7: d.set.quiet_from = v != 0 ? 21 * 60 + 30 : 0, d.set.quiet_to = v != 0 ? 7 * 60 : 0; break;
    default: break;
  }
}
