// A plain C door into the engine, for simulator.py to call.
#include <cstring>

#include "drift/display.h"
#include "drift/feeds.h"
#include "drift/test_card.h"

#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C"
#endif

using drift::Display;

API Display* drift_new(double now) {
  auto* d = new Display;
  d->begin(now);
  return d;
}
API void drift_free(Display* d) { delete d; }

API void drift_frame(Display* d, double now, float dt, uint8_t* rgb) {
  memcpy(rgb, d->frame(now, dt).c.px, drift::kWidth * drift::kHeight * 3);
}

API void drift_test_card(double seconds, uint8_t* rgb) {
  static drift::Canvas card;
  drift::test_card(card, seconds);
  memcpy(rgb, card.px, sizeof card.px);
}

// All or nothing: the facts change only when every signal was understood.
API bool drift_signals(Display* d, const char* const* texts, int count, double now) {
  drift::Signals next = d->sig;
  for (int i = 0; i < count; i++)
    if (!drift::apply_signal(texts[i], strlen(texts[i]), now, d->set.utc_offset, next)) return false;
  d->sig = next;
  return true;
}

API void drift_turn(Display* d, int steps) { d->turn(steps); }
API void drift_press(Display* d) { d->press(); }
API void drift_hold(Display* d) { d->hold(); }
API void drift_near(Display* d, bool near) { d->someone(near); }
API void drift_lux(Display* d, float lux) { d->ambient(lux); }
API void drift_notice(Display* d, const char* small, const char* words) { d->notice(small, words); }

API float drift_brightness(const Display* d) { return d->brightness(); }
API int drift_story(const Display* d) { return int(d->story()); }
API int drift_place(const Display* d) { return int(d->place()); }
API bool drift_quiet(const Display* d) { return d->quiet(); }
API bool drift_diving(const Display* d) { return d->diving(); }

API void drift_offset(Display* d, int seconds) { d->set.utc_offset = seconds; }
API void drift_place_and_units(Display* d, float lat, float lon, bool metric, bool clock24) {
  d->set.lat = lat;
  d->set.lon = lon;
  d->set.metric = metric;
  d->set.clock24 = clock24;
}
API void drift_manner(Display* d, bool still, int wander, bool festive) {
  d->set.still = still;
  d->set.wander = wander;
  d->set.festive = festive;
}
// Minutes after midnight. The same time twice means no quiet hours.
API void drift_quiet_hours(Display* d, int from, int to, bool dark) {
  d->set.quiet_from = from;
  d->set.quiet_to = to;
  d->set.quiet_dark = dark;
}
