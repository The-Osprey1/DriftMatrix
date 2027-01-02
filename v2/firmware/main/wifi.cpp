#include "wifi.h"

#include <atomic>
#include <cstdio>
#include <cstring>
#include <mutex>

#include "config.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "names.h"
#include "stage.h"

namespace wifi {

namespace {

const char* kTag = "wifi";
constexpr double kAttempt = 30;       // seconds to join and get an address
constexpr double kGoodbye = 20;       // the setup page stays up to say it worked
constexpr double kReminder = 10;      // the password or the key on the USB cable, for a panel that stays dark
constexpr double kTalkative = 10 * 60;  // the key only that long after a start or a new network
constexpr double kLonely = 10 * 60;   // an unused setup network closes again

esp_netif_t *station, *point;
char own_password[9];

// What the radio has told us, picked up by step().
std::atomic<int> dropped{0};          // the reason, 0 for nothing new
std::atomic<bool> got_address{false}, guest{false};
// What others have asked for.
std::atomic<bool> want_setup{false}, want_trial{false};

std::atomic<bool> is_joined{false}, is_own{false}, on_trial{false};
std::atomic<int> join_count{0};

std::mutex lock;                      // for the two below
char trial_ssid[33], trial_password[65];
std::atomic<const char*> problem{""};

// Only step() uses these. Times are in seconds since start, 0 for never.
int misses = 0;                       // in a row
double connect_at = 0, give_up_at = 0, close_at = 0, key_at = 0, lonely_since = 0, remind_at = 0, talk_until = kTalkative;

double now() { return esp_timer_get_time() / 1e6; }

void on_event(void*, esp_event_base_t base, int32_t id, void* data) {
  if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) got_address = true;
  else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) dropped = static_cast<wifi_event_sta_disconnected_t*>(data)->reason;
  else if (base == WIFI_EVENT && id == WIFI_EVENT_AP_STACONNECTED) guest = true;
}

// The radio refuses while it is busy joining.
bool aim_at(const char* ssid, const char* password) {
  wifi_config_t set = {};
  memcpy(set.sta.ssid, ssid, strnlen(ssid, sizeof set.sta.ssid));
  memcpy(set.sta.password, password, strnlen(password, sizeof set.sta.password));
  set.sta.threshold.authmode = *password ? WIFI_AUTH_WPA2_PSK : WIFI_AUTH_OPEN;
  set.sta.sae_pwe_h2e = WPA3_SAE_PWE_BOTH;
  set.sta.scan_method = WIFI_ALL_CHANNEL_SCAN;  // the strongest, where one name has several stations
  set.sta.sort_method = WIFI_CONNECT_AP_BY_SIGNAL;
  return esp_wifi_set_config(WIFI_IF_STA, &set) == ESP_OK;
}

void aim_at_home() {
  config::Config c = config::get();
  aim_at(c.ssid, c.password);
}

void connect_in(double seconds) {
  connect_at = now() + seconds;
  give_up_at = 0;
}

void show_setup() {
  char words[40];
  snprintf(words, sizeof words, "password %s", own_password);
  stage::notice("wi-fi DriftMatrix", words);
}

void start_setup() {
  ESP_LOGI(kTag, "opening the setup network");
  on_trial = is_joined = false;
  connect_at = give_up_at = close_at = key_at = 0;
  lonely_since = now();
  guest = false;
  is_own = true;
  esp_wifi_disconnect();
  wifi_config_t set = {};
  memcpy(set.ap.ssid, "DriftMatrix", 11);
  set.ap.ssid_len = 11;
  memcpy(set.ap.password, own_password, 8);
  set.ap.authmode = WIFI_AUTH_WPA2_PSK;
  set.ap.max_connection = 4;
  set.ap.channel = 1;
  esp_wifi_set_mode(WIFI_MODE_APSTA);
  esp_wifi_set_config(WIFI_IF_AP, &set);
  names::catch_all(true);
  show_setup();
}

void close_setup() {
  names::catch_all(false);
  esp_wifi_set_mode(WIFI_MODE_STA);
  is_own = false;
  close_at = 0;
}

const char* sentence_for(int reason) {
  switch (reason) {
    case WIFI_REASON_AUTH_EXPIRE:
    case WIFI_REASON_AUTH_FAIL:
    case WIFI_REASON_MIC_FAILURE:
    case WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT:
    case WIFI_REASON_HANDSHAKE_TIMEOUT: return "That password did not work.";
    case WIFI_REASON_NO_AP_FOUND: return "No network with that name is in reach.";
    case WIFI_REASON_NO_AP_FOUND_W_COMPATIBLE_SECURITY:
    case WIFI_REASON_NO_AP_FOUND_IN_AUTHMODE_THRESHOLD: return "That network's security is too old, or it needs a password.";
    default: return "That network did not let the display in.";
  }
}

void end_trial(const char* why) {
  on_trial = false;
  problem = why;
  connect_at = give_up_at = 0;
  misses = 0;
  ESP_LOGW(kTag, "%s", why);
  stage::notice("wi-fi", why, 8);  // the setup words come back after it
  if (!is_own) {
    aim_at_home();
    connect_in(0);
  }
}

void on_dropped(int reason) {
  // Our own doing. A router may give the same reason, but only to a display
  // that is in.
  if (reason == WIFI_REASON_ASSOC_LEAVE && !is_joined) return;
  if (is_joined.exchange(false)) ESP_LOGW(kTag, "the network is gone, reason %d", reason);
  misses++;
  if (on_trial) {
    if (misses >= 3) end_trial(sentence_for(reason));
    else connect_in(1);
  } else if (!is_own || close_at > 0) {
    // Never back to setup: the world stays on show and we knock for ever,
    // less and less often, up to about once a minute.
    int pause = misses > 5 ? 60 : 1 << misses;
    connect_in(pause * (0.75 + esp_random() % 512 / 1024.0));
  }
}

void on_joined() {
  is_joined = true;
  join_count++;
  misses = 0;
  connect_at = give_up_at = 0;
  if (on_trial.exchange(false)) {
    problem = "";
    config::edit([](config::Config& c) {
      std::lock_guard<std::mutex> hold(lock);
      strlcpy(c.ssid, trial_ssid, sizeof c.ssid);
      strlcpy(c.password, trial_password, sizeof c.password);
      return true;
    });
    if (is_own) {
      close_at = key_at = now() + kGoodbye;
      talk_until = key_at + kTalkative;
      stage::notice("", "");
    }
    say_address();
  }
  char ip[16] = "";
  address(ip);
  ESP_LOGI(kTag, "joined, address %s", ip);
  names::listen();
}

}  // namespace

void choose_password() {
  for (int i = 0; i < 8; i++) own_password[i] = char('0' + esp_random() % 10);
}

void begin() {
  ESP_ERROR_CHECK(esp_netif_init());
  ESP_ERROR_CHECK(esp_event_loop_create_default());
  station = esp_netif_create_default_wifi_sta();
  point = esp_netif_create_default_wifi_ap();
  wifi_init_config_t usual = WIFI_INIT_CONFIG_DEFAULT();
  ESP_ERROR_CHECK(esp_wifi_init(&usual));
  ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));  // we keep our own record
  ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, nullptr));
  ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, nullptr));

  // Tells phones where the setup page is, so it opens by itself.
  static char page[] = "http://192.168.4.1";
  esp_netif_dhcps_stop(point);
  esp_netif_dhcps_option(point, ESP_NETIF_OP_SET, ESP_NETIF_CAPTIVEPORTAL_URI, page, strlen(page));
  esp_netif_dhcps_start(point);

  config::Config c = config::get();
  esp_netif_set_hostname(station, c.name);
  ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
  ESP_ERROR_CHECK(esp_wifi_start());
  esp_wifi_set_ps(WIFI_PS_NONE);  // it is on mains power; answer at once
  if (*c.ssid) {
    aim_at_home();
    connect_in(0);
  } else {
    want_setup = true;
  }
}

// The same words again and again, so that a PC on the USB cable cannot miss them.
static void remind(double t) {
  if (t < remind_at) return;
  if (is_own && !is_joined) {
    ESP_LOGI(kTag, "setup network DriftMatrix, password %s", own_password);
  } else if (is_joined && key_at == 0 && t < talk_until) {
    char ip[16] = "";
    address(ip);
    ESP_LOGI(kTag, "joined, address %s", ip);
    ESP_LOGI(kTag, "setup is done, the key is %s", config::get().key);
  } else {
    return;
  }
  remind_at = t + kReminder;
}

void step() {
  double t = now();
  if (want_setup.exchange(false)) start_setup();
  if (want_trial.exchange(false)) {
    // Whatever it was joining before, or even had joined, is let go first.
    misses = 0;
    on_trial = true;
    problem = "";
    is_joined = got_address = false;
    dropped = 0;
    connect_at = give_up_at = close_at = key_at = 0;
    esp_wifi_disconnect();
    bool aimed;
    {
      std::lock_guard<std::mutex> hold(lock);
      aimed = aim_at(trial_ssid, trial_password);
    }
    if (aimed) {
      stage::notice("wi-fi", "trying to join", kAttempt);
      connect_in(1);  // long enough for the web page to hear that we are trying
    } else {
      want_trial = true;
    }
  }
  if (int reason = dropped.exchange(0)) on_dropped(reason);
  if (got_address.exchange(false)) on_joined();
  if (connect_at > 0 && t >= connect_at) {
    connect_at = 0;
    give_up_at = t + kAttempt;
    esp_wifi_connect();
  }
  if (give_up_at > 0 && t >= give_up_at) {  // it is in, but was given no address
    give_up_at = 0;
    esp_wifi_disconnect();
    if (on_trial) end_trial("That network gave the display no address.");
    else on_dropped(WIFI_REASON_UNSPECIFIED);
  }

  if (key_at > 0 && t >= key_at) {  // the one time it is shown
    key_at = 0;
    stage::notice("your key, write it down", config::get().key, 60);
  }
  remind(t);

  if (!is_own) return;
  if (guest.exchange(false) && !on_trial && !is_joined) stage::notice("open on your phone", "192.168.4.1");
  if (close_at > 0 && t >= close_at) close_setup();
  if (is_joined || on_trial) return;
  wifi_sta_list_t guests = {};
  esp_wifi_ap_get_sta_list(&guests);
  if (guests.num) lonely_since = t;
  if (t - lonely_since > kLonely && *config::get().ssid) {
    // Setup was opened by hand and nobody came. Back to the known network.
    stage::notice("", "");
    close_setup();
    aim_at_home();
    connect_in(0);
  }
}

bool joined() { return is_joined; }
bool own_network() { return is_own; }
void open_setup() { want_setup = true; }
bool trying() { return on_trial || want_trial; }
const char* trouble() { return problem; }
int joins() { return join_count; }

void try_network(const char* ssid, const char* password) {
  std::lock_guard<std::mutex> hold(lock);
  strlcpy(trial_ssid, ssid, sizeof trial_ssid);
  strlcpy(trial_password, password, sizeof trial_password);
  want_trial = true;
}

int signal() {
  wifi_ap_record_t home;
  return is_joined && esp_wifi_sta_get_ap_info(&home) == ESP_OK ? home.rssi : 0;
}

bool address(char (&to)[16]) {
  esp_netif_ip_info_t ip;
  if (!is_joined || esp_netif_get_ip_info(station, &ip) != ESP_OK) return false;
  esp_ip4addr_ntoa(&ip.ip, to, sizeof to);
  return true;
}

void say_address() {
  char ip[16], site[40];
  config::Config c = config::get();
  if (address(ip)) {
    snprintf(site, sizeof site, "%s.local", c.name);
    stage::notice(site, ip, kGoodbye);
  } else if (*c.ssid) {
    stage::notice("looking for wi-fi", c.ssid, 10);
  }
}

int scan(Network* to, int most) {
  if (esp_wifi_scan_start(nullptr, true) != ESP_OK) return 0;
  int n = 0;
  wifi_ap_record_t found;
  while (esp_wifi_scan_get_ap_record(&found) == ESP_OK) {
    const char* ssid = reinterpret_cast<const char*>(found.ssid);
    bool seen = !*ssid || n == most;
    for (int i = 0; i < n && !seen; i++) seen = !strcmp(to[i].ssid, ssid);
    if (seen) continue;
    strlcpy(to[n].ssid, ssid, sizeof to[n].ssid);
    to[n].signal = found.rssi;
    to[n].locked = found.authmode != WIFI_AUTH_OPEN;
    n++;
  }
  esp_wifi_clear_ap_list();
  return n;
}

}  // namespace wifi
