// Lives through days of Wi-Fi in a moment, with the firmware's own wifi.cpp.
//
//   wifi_life <command>...
//
// known              starts with "Home" already stored; new starts without
// wait <seconds>     lets time pass
// drop <reason>      the router ends the connection
// off, on            the router goes away and comes back
// try <name> <password>
// cable                  print from now on what goes to the USB cable, or stop
// say                one line of JSON about how things stand
#include <cstdlib>
#include <map>
#include <string>

#include "config.h"
#include "names.h"
#include "radio.h"
#include "stage.h"
#include "wifi.h"

esp_event_base_t WIFI_EVENT = "wifi", IP_EVENT = "ip";

namespace {
double seconds = 1, done_at = 0;
esp_event_handler_t handler;
enum { Idle, Joining, In } radio = Idle;
std::string name, password;
int connects = 0, mode = WIFI_MODE_STA;
std::map<std::string, std::string> air = {{"Home", "rightpass"}, {"Upstairs", "otherpass"}};
bool powered = true;
config::Config kept;

void drop(int reason) {
  radio = Idle;
  wifi_event_sta_disconnected_t e = {uint8_t(reason)};
  handler(nullptr, WIFI_EVENT, WIFI_EVENT_STA_DISCONNECTED, &e);
}

void wait(double some) {
  for (double end = seconds + some; seconds < end; seconds += 0.1) {
    if (radio == Joining && seconds >= done_at) {
      auto found = air.find(name);
      if (!powered || found == air.end()) drop(WIFI_REASON_NO_AP_FOUND);
      else if (found->second != password) drop(WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT);
      else radio = In, handler(nullptr, IP_EVENT, IP_EVENT_STA_GOT_IP, nullptr);
    }
    wifi::step();
  }
}
}  // namespace

int64_t esp_timer_get_time() { return int64_t(seconds * 1e6); }
esp_err_t esp_event_handler_register(esp_event_base_t, int32_t, esp_event_handler_t h, void*) { return handler = h, ESP_OK; }
esp_err_t esp_wifi_set_mode(int m) { return mode = m, ESP_OK; }
esp_err_t esp_wifi_set_config(int which, wifi_config_t* set) {
  if (which == WIFI_IF_AP) return ESP_OK;
  if (radio == Joining) return ESP_ERR_WIFI_STATE;
  name.assign(reinterpret_cast<char*>(set->sta.ssid), strnlen(reinterpret_cast<char*>(set->sta.ssid), 32));
  password.assign(reinterpret_cast<char*>(set->sta.password), strnlen(reinterpret_cast<char*>(set->sta.password), 64));
  return ESP_OK;
}
esp_err_t esp_wifi_connect() {
  if (radio == Joining) return ESP_ERR_WIFI_CONN;
  connects++;
  radio = Joining;
  done_at = seconds + 4;
  return ESP_OK;
}
esp_err_t esp_wifi_disconnect() {
  if (radio != Idle) drop(WIFI_REASON_ASSOC_LEAVE);
  return ESP_OK;
}
esp_err_t esp_wifi_ap_get_sta_list(wifi_sta_list_t* to) { return to->num = mode == WIFI_MODE_APSTA, ESP_OK; }
esp_err_t esp_wifi_sta_get_ap_info(wifi_ap_record_t* to) { return to->rssi = -60, radio == In ? ESP_OK : -1; }

namespace config {
Config get() { return kept; }
bool edit(const std::function<bool(Config&)>& how) {
  Config c = kept;
  if (!how(c)) return false;
  kept = c;
  return true;
}
}  // namespace config
namespace names {
void listen() {}
void catch_all(bool) {}
}  // namespace names
namespace stage {
void notice(const char*, const char*, float) {}
}  // namespace stage

int main(int count, char** words) {
  strcpy(kept.key, "KEY-1");
  for (int i = 1; i < count; i++) {
    std::string w = words[i];
    if (w == "known" || w == "new") {
      if (w == "known") strcpy(kept.ssid, "Home"), strcpy(kept.password, "rightpass");
      wifi::choose_password();
      wifi::begin();
    } else if (w == "cable") on_cable = !on_cable;
    else if (w == "wait") wait(atof(words[++i]));
    else if (w == "drop") drop(atoi(words[++i]));
    else if (w == "off") powered = false, drop(WIFI_REASON_BEACON_TIMEOUT);
    else if (w == "on") powered = true;
    else if (w == "try") wifi::try_network(words[i + 1], words[i + 2]), i += 2;
    else if (w == "say")
      printf("{\"in\":%s,\"believes\":%s,\"own\":%s,\"radio\":\"%s\",\"stored\":\"%s\",\"password\":\"%s\",\"connects\":%d,\"trouble\":\"%s\"}\n",
             radio == In ? "true" : "false", wifi::joined() ? "true" : "false", wifi::own_network() ? "true" : "false", name.c_str(), kept.ssid,
             kept.password, connects, wifi::trouble());
    else return 2;
  }
}
