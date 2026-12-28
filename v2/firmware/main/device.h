// The device itself: why it started, whether it keeps crashing, and whether a
// new firmware may stay.
#pragma once

namespace device {

void begin();              // first of all: counts crashes
bool plain();              // three crashes in a row, each soon after a start
const char* why();         // it started: "power", "restart", "crash", ...
void step();               // for the network task
void restart();            // in half a second, so that an answer can still go out
bool on_trial();           // this firmware is new and has not proved itself

}  // namespace device
