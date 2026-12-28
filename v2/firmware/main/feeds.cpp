#include "feeds.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <mutex>

#include "config.h"
#include "drift/almanac.h"
#include "drift/feeds.h"
#include "esp_app_desc.h"
#include "esp_crt_bundle.h"
#include "esp_heap_caps.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_random.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "mail.h"
#include "wall_clock.h"
#include "wifi.h"

using config::Config;
using drift::Display;

namespace feeds {

namespace {

const char* kTag = "feeds";
constexpr size_t kLongest = 128 * 1024;  // a day of bad weather can fill 100 KB

struct Feed {
  const char* name;
  int every;  // seconds
  bool (*wanted)(const Config& c);
  void (*address)(const Config& c, char* to, size_t size);
  bool (*read)(const Config& c, const char* json, size_t size);  // false when it makes no sense
  // In seconds since the start, so a change of the clock upsets nothing.
  double due = 0;
  double answered = 0;    // the last good answer, 0 for none
  int tries = 0;          // failures in a row
  char error[40] = "";
};

double uptime() { return esp_timer_get_time() / 1e6; }

drift::TideTable tides;

// Weather ----------------------------------------------------------------

bool placed(const Config& c) { return c.placed; }

// Two decimals, about a kilometre, are as much as any of them needs to know.
void weather_address(const Config& c, char* to, size_t size) {
  snprintf(to, size,
           "https://api.open-meteo.com/v1/forecast?latitude=%.2f&longitude=%.2f"
           "&current=temperature_2m,weather_code,cloud_cover,wind_speed_10m,precipitation"
           "&hourly=temperature_2m,precipitation_probability&forecast_hours=26&timeformat=unixtime&timezone=auto%s",
           c.lat, c.lon, c.metric ? "" : "&temperature_unit=fahrenheit&wind_speed_unit=mph");
}
bool weather_read(const Config& c, const char* json, size_t size) {
  drift::Weather w;
  int offset = c.offset;
  if (!drift::read_open_meteo(json, size, wall::now(), w, &offset)) return false;
  // Someone may have a thermometer in the garden. Theirs goes before ours for
  // as long as they keep sending. The same for the air and the tide.
  static double ours = 0;
  mail::tell([w, before = ours](Display& d) {
    if (!d.sig.weather_ok(wall::now()) || d.sig.weather.at == before) d.sig.weather = w;
  });
  ours = w.at;
  if (offset != c.offset) config::edit([offset](Config& now) { return now.offset = offset, true; });
  return true;
}

void air_address(const Config& c, char* to, size_t size) {
  snprintf(to, size, "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=%.2f&longitude=%.2f&current=us_aqi&timeformat=unixtime", c.lat, c.lon);
}
bool air_read(const Config&, const char* json, size_t size) {
  drift::AirQuality a;
  if (!drift::read_open_meteo_air(json, size, wall::now(), a)) return false;
  static double ours = 0;
  mail::tell([a, before = ours](Display& d) {
    if (!d.sig.air_ok(wall::now()) || d.sig.air.at == before) d.sig.air = a;
  });
  ours = a.at;
  return true;
}

// Tides ------------------------------------------------------------------

void tides_address(const Config& c, char* to, size_t size) {
  // From yesterday, because the water now lies between two turns.
  drift::Civil day = drift::civil(wall::now() - 86400, 0);
  snprintf(to, size,
           "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions&application=driftmatrix"
           "&station=%s&begin_date=%04d%02d%02d&range=92&datum=MLLW&time_zone=gmt&units=english&interval=hilo&format=json",
           c.tide_station, day.year, day.month, day.day);
}
void tell_tide() {
  drift::Tide t;
  static double ours = 0;
  if (!tides.now(wall::now(), t)) return;
  mail::tell([t, before = ours](Display& d) {
    if (!d.sig.tide_ok(wall::now()) || d.sig.tide.at == before) d.sig.tide = t;
  });
  ours = t.at;
}
bool tides_read(const Config&, const char* json, size_t size) {
  if (!drift::read_noaa_tides(json, size, tides)) return false;
  tell_tide();
  return true;
}

// Warnings ---------------------------------------------------------------

double our_alert = 0;  // when the one we passed on was sent, 0 for none

void alerts_address(const Config& c, char* to, size_t size) {
  snprintf(to, size, "https://api.weather.gov/alerts/active?point=%.2f,%.2f", c.lat, c.lon);
}
bool alerts_read(const Config&, const char* json, size_t size) {
  drift::Alert a;
  if (!drift::read_weather_alerts(json, size, wall::now(), a)) return false;
  double before = our_alert;
  our_alert = a.at;
  mail::tell([a, before](Display& d) {
    // A sender on the home network may have set an alert too. Ours never
    // clears it, and replaces it only when ours is as serious.
    const drift::Alert& shown = d.sig.alert;
    bool theirs = d.sig.alert_ok(wall::now()) && shown.at != before;
    if (!theirs || (a.level != drift::Level::None && a.level >= shown.level)) d.sig.alert = a;
  });
  return true;
}

// Quakes -----------------------------------------------------------------

void quakes_address(const Config& c, char* to, size_t size) {
  // The engine decides which of them could be felt here.
  snprintf(to, size,
           "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&eventtype=earthquake"
           "&latitude=%.2f&longitude=%.2f&maxradiuskm=1200&minmagnitude=2.5&orderby=time&limit=8",
           c.lat, c.lon);
}
bool quakes_read(const Config& c, const char* json, size_t size) {
  static double last = 0;
  drift::Quake q;
  if (!drift::read_quakes(json, size, wall::now(), c.lat, c.lon, c.metric, q)) return false;
  if (q.at > last + 30) {  // a later report of the same quake moves its time a little
    last = q.at;
    mail::tell([q](Display& d) { d.sig.quake = q; });
  }
  return true;
}

// ------------------------------------------------------------------------

Feed list[] = {
    {"weather", 15 * 60, placed, weather_address, weather_read},
    {"alerts", 3 * 60, [](const Config& c) { return c.placed && c.alerts; }, alerts_address, alerts_read},
    {"quakes", 90, [](const Config& c) { return c.placed && c.quakes; }, quakes_address, quakes_read},
    {"tides", 12 * 3600, [](const Config& c) { return *c.tide_station != 0; }, tides_address, tides_read},
    {"air", 3600, placed, air_address, air_read},
};
std::mutex lock;  // for the results in `list`, which the web server reports

// Gets one answer into `body`. Returns its length, or -1 with the reason.
int fetch(const char* address, char* body, char (&error)[40]) {
  char agent[64];
  snprintf(agent, sizeof agent, "driftmatrix/%s (desk display)", esp_app_get_description()->version);
  esp_http_client_config_t set = {};
#if CONFIG_DRIFT_QEMU
  char local[600];
  snprintf(local, sizeof local, "http://10.0.2.2:8000/%s", address + strlen("https://"));
  address = local;
#endif
  set.url = address;
  set.user_agent = agent;
  set.timeout_ms = 10000;
  set.buffer_size = 2048;
  set.buffer_size_tx = 1024;
  set.crt_bundle_attach = esp_crt_bundle_attach;
  // Slow is not stuck: every piece that comes in counts as a sign of life.
  set.event_handler = [](esp_http_client_event_t*) { return esp_task_wdt_reset(), ESP_OK; };
  esp_http_client_handle_t client = esp_http_client_init(&set);
  int size = -1;
  strlcpy(error, "no answer", sizeof error);
  esp_task_wdt_reset();
  if (client && esp_http_client_open(client, 0) == ESP_OK && esp_http_client_fetch_headers(client) >= 0) {
    esp_task_wdt_reset();
    int status = esp_http_client_get_status_code(client);
    if (status == 200) {
      // In small pieces, because each read waits until it has all it asked for.
      double end = uptime() + 60;
      int got = 0, n = 0;
      while (got < int(kLongest) && uptime() < end && (n = esp_http_client_read(client, body + got, std::min(1024, int(kLongest) - got))) > 0) got += n;
      if (got == int(kLongest)) strlcpy(error, "the answer is too long", sizeof error);
      else if (n < 0 || !esp_http_client_is_complete_data_received(client)) strlcpy(error, "the answer broke off", sizeof error);
      else size = got;
    } else {
      snprintf(error, sizeof error, "refused with status %d", status);
    }
  }
  if (client) esp_http_client_cleanup(client);
  esp_task_wdt_reset();
  return size;
}

double varied(double seconds) { return seconds * (0.9 + esp_random() % 1024 / 5120.0); }

void visit(Feed& feed, const Config& c) {
  static char* body = static_cast<char*>(heap_caps_malloc(kLongest, MALLOC_CAP_SPIRAM));
  if (!body) return;
  char address[512], error[40];
  feed.address(c, address, sizeof address);
  int size = fetch(address, body, error);
  if (size >= 0) {
    // The owner may have moved the display while we were waiting.
    Config latest = config::get();
    if (latest.lat != c.lat || latest.lon != c.lon || latest.metric != c.metric) return;
    if (!feed.read(c, body, size)) size = -1, strlcpy(error, "the answer makes no sense", sizeof error);
  }
  std::lock_guard<std::mutex> hold(lock);
  double now = uptime();
  if (size >= 0) {
    feed.answered = now;
    feed.tries = 0;
    feed.error[0] = 0;
    feed.due = now + varied(feed.every);
  } else {
    // Half a minute, one, two and so on, up to an hour. A service that says
    // "too many requests" is left alone for longer.
    if (strstr(error, "429") && feed.tries < 5) feed.tries = 5;
    feed.due = now + varied(feed.tries >= 7 ? 3600 : 30 << feed.tries);
    feed.tries++;
    strlcpy(feed.error, error, sizeof feed.error);
    ESP_LOGW(kTag, "%s: %s, next try in %d s", feed.name, error, int(feed.due - now));
  }
}

}  // namespace

void step() {
  static Config before;
  static double minute = 0;
  double now = uptime();
  if (!wall::known()) return;  // certificates have dates, so nothing can be trusted yet

  Config c = config::get();
  if (strcmp(c.tide_station, before.tide_station)) {
    tides = {};
    mail::tell([](Display& d) { d.sig.tide = {}; });
  }
  if (before.alerts && !c.alerts && our_alert > 0) {
    mail::tell([ours = our_alert](Display& d) { if (d.sig.alert.at == ours) d.sig.alert = {}; });
    our_alert = 0;
  }
  if (c.lat != before.lat || c.lon != before.lon || c.placed != before.placed || c.metric != before.metric || strcmp(c.tide_station, before.tide_station))
    for (Feed& feed : list) feed.due = 0;
  before = c;
  if (now - minute >= 60) {
    minute = now;
    tell_tide();
  }

  if (!wifi::joined()) return;
  Feed* next = nullptr;
  for (Feed& feed : list)
    if (feed.wanted(c) && feed.due <= now && (!next || feed.due < next->due)) next = &feed;
  if (next) visit(*next, c);
}

void write_state(Writer& w) {
  Config c = config::get();
  std::lock_guard<std::mutex> hold(lock);
  w.put("{");
  bool first = true;
  for (const Feed& feed : list) {
    if (!feed.wanted(c)) continue;
    w.put("%s\"%s\":{", first ? "" : ",", feed.name);
    if (feed.answered > 0) w.put("\"age\":%d,", int(uptime() - feed.answered));
    w.put("\"tries\":%d,\"error\":\"%s\"}", feed.tries, feed.error);
    first = false;
  }
  w.put("}");
}

}  // namespace feeds
