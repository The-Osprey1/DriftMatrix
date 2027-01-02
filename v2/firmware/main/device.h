// The device itself: why it started, whether it keeps crashing, and whether a
// new firmware may stay.
#pragma once
#include <cstdint>

namespace device {

void begin();              // first of all: counts crashes
void remember();           // the start itself, in flash; after config::begin
struct Starts {
  uint32_t all = 0, bad = 0;     // in the life of this board; bad ones were not asked for
  char last_bad[16] = "";        // as `why` puts it
};
Starts starts();
bool plain();              // three crashes in a row, each soon after a start
const char* why();         // it started: "power", "restart", "crash", ...
void step();               // for the network task
void restart();            // in half a second, so that an answer can still go out
bool on_trial();           // this firmware is new and has not proved itself

}  // namespace device
