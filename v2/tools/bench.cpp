// How long a frame takes at each place, for finding what to make cheaper.
#include <chrono>
#include <cstdio>

#include "drift/display.h"
using namespace drift;

int main() {
  static Display d;
  d.set.wander = 0;
  double now = 1798482240;
  d.sig.weather.at = now;
  d.sig.weather.cloud = 0.4f;
  d.sig.weather.wind = 9;
  d.begin(now);
  for (int place = 0; place < kPlaces; place++) {
    d.turn(-9);
    d.turn(place);
    for (int i = 0; i < 400; i++) d.frame(now += 1 / 60.0, 1 / 60.f);
    d.turn(0);
    auto a = std::chrono::steady_clock::now();
    const int n = 1500;
    for (int i = 0; i < n; i++) d.frame(now += 1 / 60.0, 1 / 60.f);
    double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - a).count() / n;
    printf("place %d  camera %6.1f  %6.0f us a frame\n", place, d.camera(), us);
  }
}
