#include "web.h"

#include <cstring>
#include <iterator>

#include "board.h"
#include "config.h"
#include "device.h"
#include "drift/feeds.h"
#include "drift/json.h"
#include "esp_app_desc.h"
#include "esp_app_format.h"
#include "esp_heap_caps.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_timer.h"
#include "feeds.h"
#include "history.h"
#include "lwip/sockets.h"
#include "mail.h"
#include "senses.h"
#include "stage.h"
#include "wall_clock.h"
#include "wifi.h"
#include "writer.h"

using drift::Json;

extern const uint8_t page_start[] asm("_binary_index_html_gz_start");
extern const uint8_t page_end[] asm("_binary_index_html_gz_end");

// Which board this firmware is for, at a fixed place near the start of the
// image, so that an update for the other board can be refused.
struct BoardMark {
  char name[32];
};
extern const BoardMark kBoardMark;
__attribute__((section(".rodata_custom_desc"), used)) const BoardMark kBoardMark = [] {
  BoardMark mark = {};
  for (int i = 0; kBoard.name[i]; i++) mark.name[i] = kBoard.name[i];
  return mark;
}();

namespace web {

namespace {

const char* kTag = "web";
constexpr size_t kLongest = 4096;  // a request body, firmware excepted
constexpr int kMostSignals = 16;

// One request is answered at a time, so they can share this memory.
char body[kLongest + 1];
char reply[3072];

// ---- answers ---------------------------------------------------------------

esp_err_t send(httpd_req_t* req, const char* status, const char* type, const void* what, size_t size) {
  httpd_resp_set_status(req, status);
  httpd_resp_set_type(req, type);
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  httpd_resp_set_hdr(req, "X-Content-Type-Options", "nosniff");
  return httpd_resp_send(req, static_cast<const char*>(what), size);
}

esp_err_t say(httpd_req_t* req, const char* json) { return send(req, HTTPD_200, "application/json", json, strlen(json)); }
esp_err_t done(httpd_req_t* req) { return send(req, HTTPD_204, "application/json", nullptr, 0); }

esp_err_t refuse(httpd_req_t* req, const char* status, const char* sentence) {
  Writer w(reply, sizeof reply);
  w.put("{\"error\":");
  w.text(sentence);
  w.put("}");
  return send(req, status, "application/json", reply, strlen(reply));
}

// ---- who is asking ---------------------------------------------------------

// The requester is on the setup network, which only someone who has read the
// password off the display can be.
bool setting_up(httpd_req_t* req) {
  sockaddr_storage here;  // the server listens on IPv6 sockets, where IPv4 comes at the end
  socklen_t size = sizeof here;
  if (!wifi::own_network() || wifi::joined() || getsockname(httpd_req_to_sockfd(req), reinterpret_cast<sockaddr*>(&here), &size) < 0) return false;
  uint32_t ip = here.ss_family == AF_INET6 ? reinterpret_cast<sockaddr_in6*>(&here)->sin6_addr.un.u32_addr[3] : reinterpret_cast<sockaddr_in*>(&here)->sin_addr.s_addr;
  return ip == inet_addr("192.168.4.1");
}

// A page on another site can make a browser send requests here under a name of
// its own. They are recognised by that name.
bool called_by_name(httpd_req_t* req) {
  char host[72], name[40], ip[16] = "";
  if (httpd_req_get_hdr_value_str(req, "Host", host, sizeof host) != ESP_OK) return false;
  if (char* port = strchr(host, ':')) *port = 0;
  snprintf(name, sizeof name, "%s.local", config::get().name);
  wifi::address(ip);
  return !strcasecmp(host, name) || (*ip && !strcmp(host, ip)) || (wifi::own_network() && !strcmp(host, "192.168.4.1"));
}

bool has_key(httpd_req_t* req) {
  char given[32] = "", right[32] = "";
  if (httpd_req_get_hdr_value_str(req, "Authorization", given, sizeof given) != ESP_OK) return false;
  snprintf(right, sizeof right, "Bearer %s", config::get().key);
  // Every byte is looked at, so the time taken says nothing about the key.
  int different = 0;
  for (size_t i = 0; i < sizeof given; i++) different |= given[i] ^ right[i];
  return different == 0;
}

// ---- requests ----------------------------------------------------------------

esp_err_t get_page(httpd_req_t* req) {
  httpd_resp_set_hdr(req, "Content-Encoding", "gzip");
  httpd_resp_set_hdr(req, "Content-Security-Policy", "frame-ancestors 'none'");
  httpd_resp_set_hdr(req, "Referrer-Policy", "no-referrer");
  return send(req, HTTPD_200, "text/html; charset=utf-8", page_start, page_end - page_start);
}

esp_err_t get_hello(httpd_req_t* req) {
  Writer w(reply, sizeof reply);
  w.put("{\"name\":\"%s\",\"version\":\"%s\",\"api\":1", config::get().name, esp_app_get_description()->version);
  if (setting_up(req)) w.put(",\"setup\":true,\"trouble\":\"%s\"", wifi::trouble());
  w.put("}");
  return say(req, reply);
}

// Cuts a list that is known to be good JSON into the text of its entries,
// because the engine reads one signal at a time. Returns how many there are.
struct Piece {
  const char* text;
  size_t size;
};
int cut(const char* text, size_t size, Piece (&pieces)[kMostSignals]) {
  int depth = 0, n = 0;
  bool quoted = false;
  const char* from = nullptr;
  for (const char* p = text; p < text + size; p++) {
    if (quoted) {
      if (*p == '\\') p++;
      else if (*p == '"') quoted = false;
      continue;
    }
    bool ends = depth == 1 && (*p == ',' || *p == ']');
    if (ends && from) {
      if (n < kMostSignals) pieces[n] = {from, size_t(p - from)};
      n++;
    }
    if (*p == '"') quoted = true;
    if (*p == '[' || *p == '{') depth++;
    if (*p == ']' || *p == '}') depth--;
    if (ends || (depth == 1 && !from)) from = p + 1;
  }
  return n;
}

esp_err_t post_signal(httpd_req_t* req) {
  size_t size = strlen(body);
  Json j = Json::parse(body, size);
  Piece pieces[kMostSignals] = {{body, size}};
  int n = 1;
  if (j.is_array()) n = j.at(0).ok() ? cut(body, size, pieces) : 0;
  else if (!j.is_object()) return refuse(req, HTTPD_400, "Send one signal as a JSON object, or a list of them.");
  if (n > kMostSignals) return refuse(req, HTTPD_400, "Send at most 16 signals at once.");
  int bad = -1;
  bool answered = mail::ask([&](drift::Display& d) {
    static drift::Signals next;
    next = d.sig;
    for (int i = 0; i < n && bad < 0; i++)
      if (!drift::apply_signal(pieces[i].text, pieces[i].size, wall::now(), d.set.utc_offset, next)) bad = i;
    if (bad < 0) d.sig = next;
  });
  if (!answered) return refuse(req, "503 Service Unavailable", "The display is busy. Try again in a second.");
  if (bad < 0) return done(req);
  char sentence[80];
  snprintf(sentence, sizeof sentence, "Signal %d was not understood, so nothing has changed.", bad + 1);
  return refuse(req, HTTPD_400, sentence);
}

esp_err_t post_gesture(httpd_req_t* req) {
  Json j = Json::parse(body, strlen(body)), what = j["do"];
  if (what.is("press")) {
    mail::tell([](drift::Display& d) { d.press(); });
  } else if (what.is("hold")) {
    mail::tell([](drift::Display& d) { d.hold(); });
  } else if (what.is("turn")) {
    double steps = j["steps"].number(0);
    if (steps != int(steps) || steps == 0 || steps < -20 || steps > 20) return refuse(req, HTTPD_400, "Turn by a whole number of steps, from -20 to 20.");
    mail::tell([steps = int(steps)](drift::Display& d) { d.turn(steps); });
  } else {
    return refuse(req, HTTPD_400, "The gestures are turn, press and hold.");
  }
  return done(req);
}

const char* const kTests[] = {"none", "panels", "white", "dark", "off"};

esp_err_t post_test(httpd_req_t* req) {
  Json j = Json::parse(body, strlen(body)), what = j["show"], minutes = j["minutes"];
  double m = minutes.ok() ? minutes.number(0) : 5;
  if (!(m >= 0.1 && m <= 60)) return refuse(req, HTTPD_400, "A test lasts from 0.1 to 60 minutes.");
  for (int i = 0; i < int(std::size(kTests)); i++) {
    if (!what.is(kTests[i])) continue;
    stage::test(stage::Test(i), float(m * 60));
    return done(req);
  }
  return refuse(req, HTTPD_400, "The tests are panels, white, dark, off, and none to stop.");
}

// One row a minute, as many as fit in one answer.
esp_err_t get_history(httpd_req_t* req) {
  static history::Row rows[30];
  char query[32] = "", after[12] = "0";
  if (httpd_req_get_url_query_str(req, query, sizeof query) == ESP_OK) httpd_query_key_value(query, "after", after, sizeof after);
  bool more = false;
  int n = history::copy(strtoul(after, nullptr, 10), rows, std::size(rows), more);
  Writer w(reply, sizeof reply);
  w.put("{\"start\":%u,\"more\":%s,\"rows\":[", unsigned(device::starts().all), w.truth(more));
  for (int i = 0; i < n; i++) {
    const history::Row& r = rows[i];
    w.put("%s[%u,%u,%u,%u,%u,%u,%.1f,%.1f,%d,%u,%u]", i ? "," : "", unsigned(r.up), unsigned(r.time), unsigned(r.free), unsigned(r.least), unsigned(r.largest),
          unsigned(r.outside), r.rate, r.slowest_ms, r.signal, unsigned(r.joins), unsigned(r.light));
  }
  w.put("]}");
  return say(req, reply);
}

esp_err_t get_state(httpd_req_t* req) {
  static const char* const kStories[] = {"idle", "welcome", "media", "event", "focus", "message", "quake", "alert", "notice"};
  static const char* const kPlaces[] = {"moon", "sky", "shore", "reef", "deep"};
  drift::Story story = {};
  drift::Place place = {};
  bool quiet = false, metric = false, diving = false;
  mail::ask([&](drift::Display& d) { story = d.story(), place = d.place(), quiet = d.quiet(), metric = d.set.metric, diving = d.diving(); });
  stage::Health h = stage::health();
  senses::State s = senses::state();

  Writer w(reply, sizeof reply);
  w.put("{\"name\":\"%s\",\"version\":\"%s\",\"board\":\"%s\",\"uptime\":%d,\"reset\":\"%s\"", config::get().name,
        esp_app_get_description()->version, kBoard.name, int(esp_timer_get_time() / 1000000), device::why());
  if (device::plain()) w.put(",\"safe\":true");
  if (wall::known()) w.put(",\"time\":%.0f", wall::now());
  w.put(",\"clock\":\"%s\",\"story\":\"%s\",\"place\":\"%s\",\"diving\":%s,\"brightness\":%.2f,\"quiet\":%s", wall::source(), kStories[int(story)], kPlaces[int(place)],
        w.truth(diving), h.brightness, w.truth(quiet));
  device::Starts starts = device::starts();
  w.put(",\"starts\":{\"all\":%u,\"bad\":%u,\"last_bad\":\"%s\"}", unsigned(starts.all), unsigned(starts.bad), starts.last_bad);
  if (h.test != stage::Test::None) w.put(",\"test\":\"%s\"", kTests[int(h.test)]);
  w.put(",\"amps\":%.1f,\"frames\":{\"rate\":%.1f,\"slowest_ms\":%.1f}", h.amps, h.rate, h.slowest_ms);
  if (wifi::joined()) w.put(",\"wifi\":{\"signal\":%d,\"joins\":%d}", wifi::signal(), wifi::joins());
  constexpr uint32_t kInside = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
  w.put(",\"memory\":{\"free\":%u,\"least\":%u,\"largest\":%u,\"outside\":%u}", unsigned(heap_caps_get_free_size(kInside)), unsigned(heap_caps_get_minimum_free_size(kInside)),
        unsigned(heap_caps_get_largest_free_block(kInside)), unsigned(heap_caps_get_free_size(MALLOC_CAP_SPIRAM)));
  if (s.climate || s.light || s.presence) {
    w.put(",\"room\":{");
    const char* comma = "";
    if (s.climate) w.put("\"temp\":%.1f,\"humidity\":%.0f", metric ? s.celsius : s.celsius * 1.8f + 32, s.humidity), comma = ",";
    if (s.light) w.put("%s\"light\":%.0f", comma, s.lux), comma = ",";
    if (s.presence) w.put("%s\"someone\":%s", comma, w.truth(s.someone));
    w.put("}");
  }
  w.put(",\"senses\":{\"knob\":%s,\"light\":%s,\"presence\":%s,\"climate\":%s,\"clock\":%s},\"feeds\":", w.truth(s.knob), w.truth(s.light),
        w.truth(s.presence), w.truth(s.climate), w.truth(s.clock));
  feeds::write_state(w);
  w.put("}");
  return say(req, reply);
}

esp_err_t get_screen(httpd_req_t* req) {
  static auto* picture = static_cast<drift::Rgb(*)[drift::kHeight][drift::kWidth]>(heap_caps_malloc(sizeof(drift::Rgb[drift::kHeight][drift::kWidth]), MALLOC_CAP_SPIRAM));
  static_assert(sizeof *picture == 128 * 32 * 3);
  if (!picture) return refuse(req, HTTPD_500, "The display is out of memory. Restart it.");
  stage::copy(*picture);
  return send(req, HTTPD_200, "application/octet-stream", picture, sizeof *picture);
}

esp_err_t get_settings(httpd_req_t* req) {
  config::write(config::get(), reply, sizeof reply);
  return say(req, reply);
}

esp_err_t put_settings(httpd_req_t* req) {
  Json j = Json::parse(body, strlen(body)), net = j["wifi"], ssid = net["ssid"], password = net["password"];
  char new_ssid[34] = "", new_password[66] = "";
  bool new_key = j["new_key"].truth(), guest = setting_up(req);
  if (net.ok() && (!ssid.is_string() || ssid.text(new_ssid, sizeof new_ssid) > 32 || !*new_ssid)) return refuse(req, HTTPD_400, "A network name has 1 to 32 characters.");
  if (password.ok()) {
    int n = password.is_string() ? password.text(new_password, sizeof new_password) : -1;
    if (n < 0 || n > 63 || (n > 0 && n < 8)) return refuse(req, HTTPD_400, "A Wi-Fi password has 8 to 63 characters, or none for an open network.");
  }

  const char* wrong = nullptr;
  int chip = config::get().panel_chip;
  config::Config now;
  bool stored = config::edit([&](config::Config& c) {
    wrong = config::change(j, c);
    if (!wrong && new_key) config::make_key(c.key);
    now = c;
    return !wrong;
  });
  if (wrong) return refuse(req, HTTPD_400, wrong);
  if (!stored) return refuse(req, HTTPD_500, "The settings could not be stored. Try again.");
  // The settings as they are read back name the network too. That changes nothing.
  if (net.ok() && (password.ok() || strcmp(new_ssid, now.ssid))) wifi::try_network(new_ssid, new_password);

  if (now.panel_chip != chip) device::restart();  // the panels learn of their chip at the start

  size_t size = config::write(now, reply, sizeof reply);
  if (new_key || guest) snprintf(reply + size - 1, sizeof reply - size, ",\"key\":\"%s\"}", now.key);
  return say(req, reply);
}

esp_err_t get_networks(httpd_req_t* req) {
  static wifi::Network found[20];
  int n = wifi::scan(found, 20);
  Writer w(reply, sizeof reply);
  w.put("[");
  for (int i = 0; i < n; i++) {
    w.put("%s{\"ssid\":", i ? "," : "");
    w.text(found[i].ssid);
    w.put(",\"signal\":%d,\"locked\":%s}", found[i].signal, w.truth(found[i].locked));
  }
  w.put("]");
  return say(req, reply);
}

esp_err_t post_restart(httpd_req_t* req) {
  device::restart();
  return done(req);
}

// ---- a new firmware ----------------------------------------------------------

// Reads up to `most` bytes of the request, 0 when the sender has gone quiet.
int receive(httpd_req_t* req, char* to, size_t most) {
  for (int tries = 0; tries < 3; tries++) {
    int n = httpd_req_recv(req, to, most);
    if (n != HTTPD_SOCK_ERR_TIMEOUT) return n > 0 ? n : 0;
  }
  return 0;
}

// The first bytes of an image say what it is.
const char* unfit(const char* image) {
  esp_app_desc_t app;
  constexpr size_t kAt = sizeof(esp_image_header_t) + sizeof(esp_image_segment_header_t);
  memcpy(&app, image + kAt, sizeof app);
  if (uint8_t(image[0]) != ESP_IMAGE_HEADER_MAGIC || app.magic_word != ESP_APP_DESC_MAGIC_WORD || strncmp(app.project_name, "driftmatrix", sizeof app.project_name))
    return "That file is not a DriftMatrix firmware. Choose the file driftmatrix.bin.";
  if (strncmp(image + kAt + sizeof app, kBoardMark.name, sizeof kBoardMark.name)) return "That firmware is for another board.";
  return nullptr;
}

esp_err_t post_update(httpd_req_t* req) {
  const esp_partition_t* slot = esp_ota_get_next_update_partition(nullptr);
  size_t left = req->content_len;
  if (device::on_trial()) return refuse(req, "409 Conflict", "The last update is still being tried out. Wait two minutes.");
  if (left > slot->size) return refuse(req, "413 Content Too Large", "That file is too large for this display.");
  size_t have = 0;  // enough of it to see what it is
  while (have < 1024 && have < left) {
    int n = receive(req, body + have, kLongest - have < left - have ? kLongest - have : left - have);
    if (!n) return refuse(req, HTTPD_408, "The file did not arrive whole. Nothing has changed.");
    have += n;
  }
  if (const char* why = have < 1024 ? "That file is too small to be a firmware." : unfit(body)) return refuse(req, HTTPD_400, why);

  ESP_LOGI(kTag, "writing a new firmware of %u bytes", unsigned(left));
  stage::notice("a new version", "keep it plugged in", 180);
  esp_ota_handle_t update;
  bool good = esp_ota_begin(slot, OTA_WITH_SEQUENTIAL_WRITES, &update) == ESP_OK, begun = good;
  while (good && have > 0) {
    good = esp_ota_write(update, body, have) == ESP_OK;
    left -= have;
    have = good && left > 0 ? receive(req, body, left < kLongest ? left : kLongest) : 0;
  }
  bool whole = left == 0;
  if (good && whole) good = esp_ota_end(update) == ESP_OK && esp_ota_set_boot_partition(slot) == ESP_OK;
  else if (begun) esp_ota_abort(update);
  if (good && whole) {
    device::restart();
    return done(req);
  }
  stage::notice("", "", 0.1f);
  return whole || good ? refuse(req, HTTPD_400, "The file is damaged or did not arrive whole. Nothing has changed.")
                       : refuse(req, HTTPD_500, "The new firmware could not be written. Nothing has changed.");
}

// ---- the door ------------------------------------------------------------------

struct Route {
  const char* path;
  httpd_method_t method;
  bool open;  // to those without the key
  esp_err_t (*answer)(httpd_req_t* req);
};
const Route kRoutes[] = {
    {"/", HTTP_GET, true, get_page},
    {"/hello", HTTP_GET, true, get_hello},
    {"/signal", HTTP_POST, false, post_signal},
    {"/gesture", HTTP_POST, false, post_gesture},
    {"/state", HTTP_GET, false, get_state},
    {"/history", HTTP_GET, false, get_history},
    {"/test", HTTP_POST, false, post_test},
    {"/screen", HTTP_GET, false, get_screen},
    {"/settings", HTTP_GET, false, get_settings},
    {"/settings", HTTP_PUT, false, put_settings},
    {"/networks", HTTP_GET, false, get_networks},
    {"/update", HTTP_POST, false, post_update},
    {"/restart", HTTP_POST, false, post_restart},
};

esp_err_t answer(httpd_req_t* req) {
  bool guest = setting_up(req);
  if (!called_by_name(req)) {
    if (!guest) return refuse(req, "403 Forbidden", "Use the address that the display shows, or its name ending in .local.");
    // A phone that looks for the internet finds the setup page instead.
    httpd_resp_set_hdr(req, "Location", "http://192.168.4.1/");
    return send(req, "302 Found", "text/plain", nullptr, 0);
  }

  size_t length = strcspn(req->uri, "?");
  const Route* route = nullptr;
  bool known = false;
  for (const Route& r : kRoutes) {
    if (strlen(r.path) != length || strncmp(r.path, req->uri, length)) continue;
    known = true;
    if (r.method == req->method) route = &r;
  }
  if (!known) return refuse(req, HTTPD_404, "There is nothing here. The requests are listed in docs/protocol.md.");
  if (!route) return refuse(req, "405 Method Not Allowed", "That cannot be done here. The requests are listed in docs/protocol.md.");
  if (!route->open && !guest && !has_key(req)) return refuse(req, "401 Unauthorized", "That needs the display's key.");
  if (route->answer == post_update) return post_update(req);  // which reads for itself

  if (req->content_len > kLongest) return refuse(req, "413 Content Too Large", "That is too much at once. Send at most 4096 bytes.");
  size_t have = 0;
  while (have < req->content_len) {
    int n = receive(req, body + have, req->content_len - have);
    if (!n) return ESP_FAIL;
    have += n;
  }
  body[have] = 0;
  return route->answer(req);
}

// What is left of a refused request is read and thrown away, so that the
// sender gets to see the answer. Not for ever, though.
esp_err_t answer_and_tidy(httpd_req_t* req) {
  esp_err_t e = answer(req);
  return req->content_len > 8 * 1024 * 1024 ? ESP_FAIL : e;
}

}  // namespace

void begin() {
  httpd_config_t set = HTTPD_DEFAULT_CONFIG();
  set.stack_size = 8192;
  set.core_id = 0;
  set.task_priority = 5;
  set.max_open_sockets = 7;
  set.lru_purge_enable = true;  // a new visitor is worth more than an idle one
  set.keep_alive_enable = true;  // notices the ones that left without a word
  set.uri_match_fn = httpd_uri_match_wildcard;
  httpd_handle_t server;
  ESP_ERROR_CHECK(httpd_start(&server, &set));
  static const httpd_uri_t everything = {.uri = "/*", .method = httpd_method_t(HTTP_ANY), .handler = answer_and_tidy, .user_ctx = nullptr};
  ESP_ERROR_CHECK(httpd_register_uri_handler(server, &everything));
}

}  // namespace web
