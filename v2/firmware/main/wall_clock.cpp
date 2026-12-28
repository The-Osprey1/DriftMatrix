#include "wall_clock.h"

#include <sys/time.h>

#include <atomic>
#include <cctype>
#include <cstdlib>
#include <cstring>
#include <ctime>

#include "drift/almanac.h"
#include "esp_netif_sntp.h"

namespace wall {

namespace {
constexpr double kSensible = 1767225600;  // the start of 2026: no clock is right before that
std::atomic<bool> from_network{false}, news{false};
char servers[2][40];
}  // namespace

double now() {
  timeval t;
  gettimeofday(&t, nullptr);
  return double(t.tv_sec) + t.tv_usec / 1e6;
}

bool known() { return now() >= kSensible; }

const char* source() { return from_network ? "network" : known() ? "chip" : "none"; }

void set_from_chip(double unix_s) {
  if (unix_s < kSensible) return;
  timeval t = {.tv_sec = time_t(unix_s), .tv_usec = 0};
  settimeofday(&t, nullptr);
}

void follow(const char* first, const char* second) {
  esp_netif_sntp_deinit();
  strlcpy(servers[0], first, sizeof servers[0]);
  strlcpy(servers[1], second, sizeof servers[1]);
  esp_sntp_config_t set = ESP_NETIF_SNTP_DEFAULT_CONFIG_MULTIPLE(2, ESP_SNTP_SERVER_LIST(servers[0], servers[1]));
  set.wait_for_sync = false;
  set.sync_cb = [](timeval*) { from_network = news = true; };
  esp_netif_sntp_init(&set);
}

bool fresh() { return news.exchange(false); }

bool zone_ok(const char* zone) {
  // A name of letters, or anything in angle brackets, then an offset. The C
  // library takes nonsense for universal time without a word.
  const char* p = zone;
  if (*p == '<') {
    while (*p && *p != '>') p++;
    if (!*p++) return false;
  } else {
    while (isalpha(uint8_t(*p))) p++;
    if (p - zone < 3) return false;
  }
  if (*p == '+' || *p == '-') p++;
  if (!isdigit(uint8_t(*p))) return false;
  for (; *p; p++)
    if (!isalnum(uint8_t(*p)) && !strchr("+-,./:<>", *p)) return false;
  return true;
}

int offset_of(const char* zone, double unix_s) {
  setenv("TZ", zone, 1);
  tzset();
  time_t t = time_t(unix_s);
  tm local;
  localtime_r(&t, &local);
  return int(drift::unix_of(local.tm_year + 1900, local.tm_mon + 1, local.tm_mday, local.tm_hour, local.tm_min, local.tm_sec) - double(t));
}

}  // namespace wall
