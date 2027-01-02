// Reads "time count" lines and prints the clicks that each one gives, for
// test_knob.py. The first line is the count when the knob board is found.
#include <cstdio>

#include "clicks.h"

int main() {
  double t;
  int count;
  Clicks clicks;
  if (scanf("%lf %d", &t, &count) == 2) clicks.start(int16_t(count));
  while (scanf("%lf %d", &t, &count) == 2) printf("%d\n", clicks.read(int16_t(count), t));
}
