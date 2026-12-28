#include "drift/almanac.h"

#include <cstdio>

namespace drift {

const char* const kDays[7] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"};
const char* const kMonths[12] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};

namespace {
// Howard Hinnant's day arithmetic: exact for every date we will ever show.
int64_t days_from_civil(int64_t y, int m, int d) {
  y -= m <= 2;
  int64_t era = (y >= 0 ? y : y - 399) / 400;
  int64_t yoe = y - era * 400;
  int64_t doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  return era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468;
}
}  // namespace

Civil civil(double unix_s, int utc_offset) {
  int64_t s = int64_t(floor(unix_s)) + utc_offset;
  int64_t days = s >= 0 ? s / 86400 : -((86399 - s) / 86400);
  int64_t left = s - days * 86400;
  Civil c;
  c.hour = int(left / 3600);
  c.minute = int(left / 60 % 60);
  c.second = int(left % 60);
  c.weekday = int(((days + 4) % 7 + 7) % 7);
  int64_t z = days + 719468;
  int64_t era = (z >= 0 ? z : z - 146096) / 146097;
  int64_t doe = z - era * 146097;
  int64_t yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
  int64_t doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
  int64_t mp = (5 * doy + 2) / 153;
  c.day = int(doy - (153 * mp + 2) / 5 + 1);
  c.month = int(mp < 10 ? mp + 3 : mp - 9);
  c.year = int(yoe + era * 400 + (c.month <= 2));
  return c;
}

double unix_of(int year, int month, int day, int hour, int minute, int second) {
  return double(days_from_civil(year, month, day) * 86400 + hour * 3600 + minute * 60 + second);
}

void Almanac::refresh(double now, const Settings& set) {
  // Everything is worked out again for a new place, for a clock that was put
  // back, and every few hours, in case something had no answer. Otherwise only
  // what has passed is, because on the chip each search takes a while.
  bool all = made == 0 || now < made || now - made > 6 * kHour || lat != set.lat || lon != set.lon;
  auto passed = [&](double at) { return all || (at > 0 && at <= now); };
  if (passed(sunrise)) sunrise = next_sun_cross(now, set.lat, set.lon, true);
  if (passed(sunset)) sunset = next_sun_cross(now, set.lat, set.lon, false);
  if (passed(moonrise)) moonrise = next_moon_cross(now, set.lat, set.lon, true);
  if (passed(moonset)) moonset = next_moon_cross(now, set.lat, set.lon, false);
  if (all) made = now, lat = set.lat, lon = set.lon;
  if (full > now && full < now + 30 * 86400) return;
  // Phase runs 0..1 and passes a half at full. Step by hours, then halve.
  double a = now;
  float before = moon_at(a, 0, 0).phase;
  for (int i = 1; i <= 31 * 4; i++) {
    double b = now + i * 6 * kHour;
    float p = moon_at(b, 0, 0).phase;
    if (before < 0.5f && p >= 0.5f) {
      for (int n = 0; n < 9; n++) {
        double mid = (a + b) / 2;
        (moon_at(mid, 0, 0).phase >= 0.5f ? b : a) = mid;
      }
      full = b;
      return;
    }
    before = p;
    a = b;
  }
}

int write_clock(char* out, int size, double unix_s, const Settings& set, bool suffix) {
  Civil c = civil(unix_s, set.utc_offset);
  if (set.clock24) return snprintf(out, size_t(size), "%02d:%02d", c.hour, c.minute);
  int h = c.hour % 12 ? c.hour % 12 : 12;
  return snprintf(out, size_t(size), suffix ? "%d:%02d %s" : "%d:%02d", h, c.minute, c.hour < 12 ? "AM" : "PM");
}

}  // namespace drift
