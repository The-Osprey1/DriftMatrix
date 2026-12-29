#include "config.h"

#include <cctype>
#include <cstring>
#include <iterator>
#include <mutex>

#include "drift/almanac.h"
#include "esp_log.h"
#include "esp_random.h"
#include "esp_rom_crc.h"
#include "mail.h"
#include "nvs_flash.h"
#include "panel.h"
#include "stage.h"
#include "wall_clock.h"
#include "writer.h"

namespace config {

namespace {

const char* kTag = "config";

// Two copies, written one after the other, so one of them is always whole.
// New settings are added at the end of Config: an older, shorter record then
// still loads and the new ones start with their usual values. Anything else
// needs a new kVersion.
constexpr uint16_t kVersion = 1;
constexpr const char* kCopies[] = {"config", "spare"};
struct Record {
  uint32_t sum = 0;
  uint16_t version = kVersion;
  uint16_t size = sizeof(Config);
  Config c;
};
static_assert(std::is_trivially_copyable_v<Record>);

uint32_t sum_of(const Record& r) {
  return esp_rom_crc32_le(0, reinterpret_cast<const uint8_t*>(&r) + sizeof r.sum, offsetof(Record, c) - sizeof r.sum + r.size);
}

std::mutex lock;
Record current;

bool load(nvs_handle_t flash, const char* copy) {
  Record r;
  size_t size = sizeof r;
  if (nvs_get_blob(flash, copy, &r, &size) != ESP_OK) return false;
  if (size < offsetof(Record, c) || r.version != kVersion || r.size > sizeof(Config) || size < offsetof(Record, c) + r.size) return false;
  if (sum_of(r) != r.sum) return false;
  r.size = sizeof(Config);
  current = r;
  return true;
}

void tell_display(const Config& c) {
  drift::Settings s;
  s.lat = c.lat;
  s.lon = c.lon;
  s.metric = c.metric;
  s.clock24 = c.clock24;
  s.still = c.still;
  s.wander = c.wander;
  s.festive = c.festive;
  s.quiet_from = c.quiet ? c.quiet_from : 0;
  s.quiet_to = c.quiet ? c.quiet_to : 0;
  s.quiet_dark = c.quiet_dark;
  s.utc_offset = *c.zone ? wall::offset_of(c.zone, wall::now()) : c.offset;
  mail::tell([s](drift::Display& d) {
    // What was true for another place, or was counted in other units, goes.
    if (s.lat != d.set.lat || s.lon != d.set.lon || s.metric != d.set.metric)
      d.sig.weather = {}, d.sig.air = {}, d.sig.tide = {}, d.sig.quake = {};
    d.set = s;
  });
  stage::ceiling(c.brightness);
  panel::arrange(c.panels_turned, c.panels_swapped);
}

// Each of these leaves `to` alone when the setting was not sent.
bool take(drift::Json j, bool& to) {
  if (!j.ok()) return true;
  bool yes = j.truth(true), no = j.truth(false);
  if (yes != no) return false;  // it was neither
  to = yes;
  return true;
}

template <class T>
bool take(drift::Json j, double lo, double hi, T& to) {
  if (!j.ok()) return true;
  double v = j.number(lo - 1);
  if (!j.is_number() || !(v >= lo && v <= hi)) return false;
  to = T(v);
  return true;
}

template <size_t N>
bool take(drift::Json j, char (&to)[N], bool (*allowed)(const char*)) {
  if (!j.ok()) return true;
  char text[N + 1];
  if (!j.is_string() || j.text(text, sizeof text) >= int(N) || !allowed(text)) return false;
  memcpy(to, text, N);
  return true;
}

bool take_time(drift::Json j, int& to) {
  if (!j.ok()) return true;
  char t[7];
  if (!j.is_string() || j.text(t, sizeof t) != 5 || t[2] != ':') return false;
  int h = 0, m = 0, used = 0;
  if (sscanf(t, "%2d:%2d%n", &h, &m, &used) != 2 || used != 5 || h < 0 || h > 23 || m < 0 || m > 59) return false;
  to = h * 60 + m;
  return true;
}

bool made_of(const char* s, const char* others) {
  for (; *s; s++)
    if (!islower(uint8_t(*s)) && !isdigit(uint8_t(*s)) && !strchr(others, *s)) return false;
  return true;
}
bool name_ok(const char* s) { return *s && *s != '-' && s[strlen(s) - 1] != '-' && made_of(s, "-"); }
bool server_ok(const char* s) { return *s && made_of(s, ".-"); }
bool station_ok(const char* s) { return strspn(s, "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ") == strlen(s); }
bool zone_ok(const char* s) { return !*s || wall::zone_ok(s); }

}  // namespace

void begin() {
  esp_err_t e = nvs_flash_init();
  if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
    ESP_ERROR_CHECK(nvs_flash_erase());
    e = nvs_flash_init();
  }
  ESP_ERROR_CHECK(e);
  nvs_handle_t flash;
  bool found = false;
  if (nvs_open("drift", NVS_READONLY, &flash) == ESP_OK) {
    for (const char* copy : kCopies) {
      found = load(flash, copy);
      if (found) break;
      ESP_LOGW(kTag, "the record \"%s\" is missing or damaged", copy);
    }
    nvs_close(flash);
  }
  if (!found) ESP_LOGI(kTag, "starting with the usual settings");
  if (!*current.c.key) {
    edit([](Config& c) { return make_key(c.key), true; });
  } else {
    tell_display(current.c);
  }
}

Config get() {
  std::lock_guard<std::mutex> hold(lock);
  return current.c;
}

bool edit(const std::function<bool(Config&)>& how) {
  std::lock_guard<std::mutex> hold(lock);
  Record r = current;
  if (!how(r.c)) return false;
  r.sum = sum_of(r);
  nvs_handle_t flash;
  if (nvs_open("drift", NVS_READWRITE, &flash) != ESP_OK) return false;
  bool saved = true;
  for (const char* copy : kCopies) saved = saved && nvs_set_blob(flash, copy, &r, sizeof r) == ESP_OK && nvs_commit(flash) == ESP_OK;
  nvs_close(flash);
  if (!saved) {
    ESP_LOGE(kTag, "the settings could not be stored");
    return false;
  }
  current = r;
  tell_display(r.c);
  return true;
}

void remind() {
  std::lock_guard<std::mutex> hold(lock);
  tell_display(current.c);
}

const char* change(drift::Json j, Config& c) {
  if (!j.is_object()) return "Send the settings as one JSON object.";
  if (!take(j["name"], c.name, name_ok)) return "The name may use up to 32 small letters, digits and hyphens.";
  if (!take(j["lat"], -90, 90, c.lat)) return "The latitude must be a number from -90 to 90.";
  if (!take(j["lon"], -180, 180, c.lon)) return "The longitude must be a number from -180 to 180.";
  if (j["lat"].ok() != j["lon"].ok()) return "Send the latitude and the longitude together.";
  if (j["lat"].ok()) c.placed = true;
  if (!take(j["zone"], c.zone, zone_ok)) return "The time zone must look like PST8PDT,M3.2.0,M11.1.0, or be empty.";
  if (!take(j["metric"], c.metric) || !take(j["clock24"], c.clock24) || !take(j["still"], c.still) || !take(j["festive"], c.festive) ||
      !take(j["alerts"], c.alerts) || !take(j["quakes"], c.quakes))
    return "Metric, clock24, still, festive, alerts and quakes must be true or false.";
  if (!take(j["wander"], 0, 2, c.wander)) return "Wander must be 0, 1 or 2.";
  if (!take(j["brightness"], 0.05, 1, c.brightness)) return "The brightness must be from 0.05 to 1.";
  if (!take(j["tide_station"], c.tide_station, station_ok)) return "A tide station is a number such as 9413450, or empty for none.";
  drift::Json quiet = j["quiet"];
  if (!take(quiet["on"], c.quiet) || !take(quiet["dark"], c.quiet_dark)) return "Quiet hours can be on or off, and dark or not.";
  if (!take_time(quiet["from"], c.quiet_from) || !take_time(quiet["to"], c.quiet_to)) return "Quiet hours need times such as 21:30.";
  drift::Json servers = j["time_servers"];
  if (servers.ok() && (!servers.at(1).ok() || !take(servers.at(0), c.time_servers[0], server_ok) || !take(servers.at(1), c.time_servers[1], server_ok)))
    return "Give two time servers, such as time.cloudflare.com and time.google.com.";
  drift::Json panels = j["panels"], chip = panels["chip"];
  if (!take(panels["turned"], c.panels_turned) || !take(panels["swapped"], c.panels_swapped)) return "The panels can be turned or not, and swapped or not.";
  if (chip.ok()) {
    int found = -1;
    for (int i = 0; i < int(std::size(kPanelChips)); i++)
      if (chip.is(kPanelChips[i])) found = i;
    if (found < 0) return "The panel chip is plain, fm6126a, icn2038s, mbi5124 or dp3246.";
    c.panel_chip = found;
  }
  return nullptr;
}

size_t write(const Config& c, char* to, size_t size) {
  Writer w(to, size);
  w.put("{\"name\":\"%s\"", c.name);
  if (c.placed) w.put(",\"lat\":%.4f,\"lon\":%.4f", c.lat, c.lon);
  w.put(",\"zone\":\"%s\",\"metric\":%s,\"clock24\":%s,\"still\":%s,\"wander\":%d,\"festive\":%s", c.zone, w.truth(c.metric),
        w.truth(c.clock24), w.truth(c.still), c.wander, w.truth(c.festive));
  w.put(",\"quiet\":{\"on\":%s,\"from\":\"%02d:%02d\",\"to\":\"%02d:%02d\",\"dark\":%s}", w.truth(c.quiet), c.quiet_from / 60, c.quiet_from % 60,
        c.quiet_to / 60, c.quiet_to % 60, w.truth(c.quiet_dark));
  w.put(",\"brightness\":%.2f,\"tide_station\":\"%s\",\"alerts\":%s,\"quakes\":%s", c.brightness, c.tide_station, w.truth(c.alerts), w.truth(c.quakes));
  w.put(",\"panels\":{\"turned\":%s,\"swapped\":%s,\"chip\":\"%s\"}", w.truth(c.panels_turned), w.truth(c.panels_swapped), kPanelChips[c.panel_chip]);
  w.put(",\"time_servers\":[\"%s\",\"%s\"],\"wifi\":{\"ssid\":", c.time_servers[0], c.time_servers[1]);
  w.text(c.ssid);
  w.put(",\"password_set\":%s}}", w.truth(*c.password));
  return w.ok ? w.at - to : 0;
}

void make_key(char (&key)[kKeyLength + 1]) {
  // 59 random bits, in letters and digits that cannot be mistaken for others.
  static const char kLetters[] = "23456789ABCDEFGHJKMNPQRSTUVWXYZ";
  for (int i = 0; i < kKeyLength; i++) key[i] = i % 5 == 4 ? '-' : kLetters[esp_random() % 31];
  key[kKeyLength] = 0;
}

}  // namespace config
