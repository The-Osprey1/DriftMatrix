// Turns a knob board's count into clicks you can feel.
//
// Nobody writes down whether the Arduino knob counts one or two for a click, so
// this listens for it. A count that comes to rest on an odd step can only be
// one for a click. A few turns in a row by exactly two mean two.
#pragma once
#include <cstdint>

class Clicks {
 public:
  // Turns from before we looked do not count.
  void start(int16_t count) { *this = Clicks(), last_ = count; }

  // `t` is in seconds. Gives the clicks since the last call, clockwise is more.
  int read(int16_t count, double t) {
    int moved = int16_t(uint16_t(count) - uint16_t(last_));  // it wraps around
    last_ = count;
    if (moved) {
      turn_ += moved, owed_ += moved;
      moved_at_ = t, turning_ = true;
    } else if (turning_ && t - moved_at_ > kRest) {
      if (turn_ % 2) per_click_ = 1, twos_ = 0;
      else if ((turn_ == 2 || turn_ == -2) && ++twos_ >= 3) per_click_ = 2;
      turn_ = 0, turning_ = false;
    }
    int clicks = owed_ / per_click_;
    owed_ -= clicks * per_click_;
    return clicks;
  }

 private:
  static constexpr double kRest = 0.15;  // seconds without a move
  int16_t last_ = 0;
  int per_click_ = 1;
  int owed_ = 0;  // counted, but not yet a whole click
  int turn_ = 0;  // since the knob last came to rest
  int twos_ = 0;
  double moved_at_ = 0;
  bool turning_ = false;
};
