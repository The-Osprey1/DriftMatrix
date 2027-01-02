// Calendar arithmetic and the day's fixed points: sunrise, sunset, moonrise,
// moonset and the next full moon.
#pragma once
#include "drift/world.h"

namespace drift {

struct Civil {
  int year = 1970, month = 1, day = 1, hour = 0, minute = 0, second = 0;
  int weekday = 4;  // 0 is Sunday
};
Civil civil(double unix_s, int utc_offset);
double unix_of(int year, int month, int day, int hour = 0, int minute = 0, int second = 0);  // read as UTC

struct Almanac {
  double sunrise = 0, sunset = 0;    // the next of each; 0 when there is none
  double moonrise = 0, moonset = 0;
  double full = 0;                   // the next full moon, to the minute
  double made = 0;                   // when and where all of it was worked out
  float lat = 0, lon = 0;

  // Cheap to call every frame: it only works when something has passed.
  void refresh(double now, const Settings& set);
};

extern const char* const kDays[7];     // "Sun" ..
extern const char* const kMonths[12];  // "Jan" ..

// Writes "4:49 PM" or "16:49"; returns the length.
int write_clock(char* out, int size, double unix_s, const Settings& set, bool suffix = true);

}  // namespace drift
