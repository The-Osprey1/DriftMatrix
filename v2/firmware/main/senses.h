// What the display can feel: the knob, the light in the room, a person at the
// desk, warmth and humidity. Each part may be missing. It is looked for at the
// start and now and then after that, and nothing ever waits for it.
#pragma once

namespace senses {

struct State {
  bool knob = false, light = false, presence = false, climate = false, clock = false;
  float celsius = 0, humidity = 0;  // when `climate`
  float lux = 0;                    // when `light`
  bool someone = false;             // when `presence`
};

void begin();        // sets the time from the clock chip, if there is one
State state();
void write_clock();  // the network has told the time: remember it in the chip

}  // namespace senses
