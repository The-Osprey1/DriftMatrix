// The display task. It is the only code that touches the engine; everyone else
// writes to it through mail.h.
#pragma once
#include <cstdint>

#include "drift/gfx.h"

namespace stage {

// `plain` shows the clock and nothing else, for a device that keeps crashing.
void begin(bool plain);

// The device speaking about itself. Stays for `seconds`, and then the last
// notice without an end comes back. Empty words take that one away.
void notice(const char* small, const char* words, float seconds = 0);

// How bright the owner wants it, 0..1, on top of what the room asks for.
void ceiling(float brightness);

// Something to look at or to measure by, instead of the world.
enum class Test : uint8_t {
  None,
  Panels,  // which panel, which way up, which colour
  White,   // as much light as the current limit allows
  Dark,    // no light, but the panels are still being driven
  Off,     // no signal to the panels at all
};
void test(Test what, float seconds);  // and then back to the world

struct Health {
  float rate = 0;         // pictures a second, over the last one
  float slowest_ms = 0;   // the slowest picture of the last minute
  float seconds = 0;      // since the first picture
  float brightness = 0;   // 0..1, as the eye sees it
  float amps = 0;         // what the panels draw, an estimate
  uint32_t drawn = 0;     // pictures since the start
  Test test = Test::None;
};
Health health();

// The picture on the panel right now, before dimming.
void copy(drift::Rgb (&to)[drift::kHeight][drift::kWidth]);

}  // namespace stage
