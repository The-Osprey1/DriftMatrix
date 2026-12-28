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

struct Health {
  float rate = 0;         // pictures a second, over the last one
  float slowest_ms = 0;   // the slowest picture of the last minute
  float seconds = 0;      // since the first picture
  float brightness = 0;   // 0..1, as the eye sees it
  float amps = 0;         // what the panels draw, an estimate
};
Health health();

// The picture on the panel right now, before dimming.
void copy(drift::Rgb (&to)[drift::kHeight][drift::kWidth]);

}  // namespace stage
