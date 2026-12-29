// How the display has been doing: one row a minute, for the last seven days.
// It is kept in external memory, so it starts again when the display does.
#pragma once
#include <cstdint>

namespace history {

struct Row {
  uint32_t up;                      // seconds since the start
  uint32_t time;                    // Unix seconds, 0 while unknown
  uint32_t free, least, largest;    // bytes of fast memory
  uint32_t outside;                 // bytes of external memory
  float rate, slowest_ms;           // pictures a second over the minute, and its slowest one
  uint16_t joins;
  int8_t signal;                    // in dBm, 0 when not joined
  uint8_t light;                    // brightness in percent
};

void step();                        // for the network task
// Up to `most` rows from after `up`, oldest first. Returns how many, and in
// `more` whether there are others behind them.
int copy(uint32_t up, Row* to, int most, bool& more);

}  // namespace history
