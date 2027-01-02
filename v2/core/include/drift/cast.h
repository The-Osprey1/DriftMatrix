// Who lives here. Every creature's place is a function of the clock, so the
// world carries on whether or not anyone is looking, and any moment of it can
// be drawn again exactly.
#pragma once
#include "drift/world.h"

namespace drift {

struct Mood {
  float vents = 0.25f;     // 0..1: how hard the computer is working
  float company = 0;       // 0..1: someone is near the display
  bool note = false;       // a pinned note is waiting: the bottle floats
  float boat = -1;         // 0..1 along its way in, below 0 for no boat
  int treasure = 0;        // focus sessions finished today
};

// One creature's pass through the window.
struct Visit {
  bool on = false;
  float p = 0;             // 0..1 along the way
  int seed = 0;
  bool left = false;       // travelling to the left
};
// Time is cut into slots of `every` seconds; some of them hold one visit that
// lasts `lasts` seconds.
Visit visit(double life, int kind, float every, float lasts, float chance);

void cast_sky(Scene& s, const Mood& mood);       // gulls, the osprey at rest
void cast_sea(Scene& s, const Mood& mood);       // dolphins, boat, bottle
void cast_far(Scene& s, const Mood& mood);       // whale and manta, behind the ledges
void cast_reef(Scene& s, const Mood& mood);
void cast_deep(Scene& s, const Mood& mood);
// The osprey brings a message: t is seconds since it was sent for.
void cast_courier(Scene& s, float t);
constexpr float kCourierTime = 6.5f;

}  // namespace drift
