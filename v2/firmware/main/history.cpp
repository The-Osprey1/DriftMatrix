#include "history.h"

#include <mutex>

#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "stage.h"
#include "wall_clock.h"
#include "wifi.h"

namespace history {

namespace {

constexpr int kRoom = 7 * 24 * 60;
constexpr int64_t kEvery = 60 * 1000000LL;

std::mutex lock;  // for the three below
Row* rows;
int first = 0, count = 0;

Row look() {
  static uint32_t drawn = 0;
  static int64_t since = 0;
  constexpr uint32_t kInside = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
  int64_t now = esp_timer_get_time();
  stage::Health h = stage::health();
  Row r = {};
  r.up = uint32_t(now / 1000000);
  r.time = wall::known() ? uint32_t(wall::now()) : 0;
  r.free = heap_caps_get_free_size(kInside);
  r.least = heap_caps_get_minimum_free_size(kInside);
  r.largest = heap_caps_get_largest_free_block(kInside);
  r.outside = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
  r.rate = float((h.drawn - drawn) * 1e6 / double(now - since));
  r.slowest_ms = h.slowest_ms;
  r.joins = uint16_t(wifi::joins());
  r.signal = int8_t(wifi::signal());
  r.light = uint8_t(h.brightness * 100 + 0.5f);
  drawn = h.drawn;
  since = now;
  return r;
}

}  // namespace

void step() {
  static int64_t next = 0;
  if (!next) look(), next = esp_timer_get_time() + kEvery;  // counting starts here
  if (esp_timer_get_time() < next) return;
  next = esp_timer_get_time() + kEvery;
  Row r = look();
  std::lock_guard<std::mutex> hold(lock);
  if (!rows) rows = static_cast<Row*>(heap_caps_malloc(kRoom * sizeof(Row), MALLOC_CAP_SPIRAM));
  if (!rows) return;
  rows[(first + count) % kRoom] = r;
  if (count < kRoom) count++;
  else first = (first + 1) % kRoom;
}

int copy(uint32_t up, Row* to, int most, bool& more) {
  std::lock_guard<std::mutex> hold(lock);
  int low = 0, high = count;  // the first row after `up` is in here
  while (low < high) {
    int middle = (low + high) / 2;
    if (rows[(first + middle) % kRoom].up > up) high = middle;
    else low = middle + 1;
  }
  int n = count - low < most ? count - low : most;
  for (int i = 0; i < n; i++) to[i] = rows[(first + low + i) % kRoom];
  more = low + n < count;
  return n;
}

}  // namespace history
