// Just enough of Espressif's interfaces for firmware/main/wifi.cpp, with a
// radio that behaves as esp_wifi of ESP-IDF 5.5 documents. The test makes a
// header of each Espressif name that includes this one.
#pragma once
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>

typedef int esp_err_t;
enum { ESP_OK = 0, ESP_ERR_WIFI_STATE = 0x3006, ESP_ERR_WIFI_CONN = 0x3007 };
#define ESP_ERROR_CHECK(x) (void)(x)
inline bool on_cable = false;  // print what goes to the USB cable
#define ESP_LOGI(tag, ...) \
  do { if (on_cable) printf("{\"%s\":\"", tag), printf(__VA_ARGS__), puts("\"}"); } while (0)
#define ESP_LOGW(tag, ...) (void)(tag)
int64_t esp_timer_get_time();
inline uint32_t esp_random() { return 256; }

typedef const char* esp_event_base_t;
extern esp_event_base_t WIFI_EVENT, IP_EVENT;
enum { ESP_EVENT_ANY_ID = -1, IP_EVENT_STA_GOT_IP = 0, WIFI_EVENT_STA_DISCONNECTED = 5, WIFI_EVENT_AP_STACONNECTED = 14 };
typedef void (*esp_event_handler_t)(void*, esp_event_base_t, int32_t, void*);
inline esp_err_t esp_event_loop_create_default() { return ESP_OK; }
esp_err_t esp_event_handler_register(esp_event_base_t, int32_t, esp_event_handler_t, void*);

struct esp_netif_t {};
struct esp_ip4_addr_t { uint32_t addr; };
struct esp_netif_ip_info_t { esp_ip4_addr_t ip; };
enum { ESP_NETIF_OP_SET, ESP_NETIF_CAPTIVEPORTAL_URI };
inline esp_err_t esp_netif_init() { return ESP_OK; }
inline esp_netif_t* esp_netif_create_default_wifi_sta() { static esp_netif_t n; return &n; }
inline esp_netif_t* esp_netif_create_default_wifi_ap() { static esp_netif_t n; return &n; }
inline void esp_netif_dhcps_stop(void*) {}
inline void esp_netif_dhcps_start(void*) {}
inline void esp_netif_dhcps_option(void*, int, int, void*, uint32_t) {}
inline void esp_netif_set_hostname(void*, const char*) {}
inline esp_err_t esp_netif_get_ip_info(void*, esp_netif_ip_info_t* i) { return i->ip.addr = 0x0701A8C0, ESP_OK; }
inline char* esp_ip4addr_ntoa(const esp_ip4_addr_t* a, char* to, int size) {
  snprintf(to, size_t(size), "%u.%u.%u.%u", a->addr & 255, a->addr >> 8 & 255, a->addr >> 16 & 255, a->addr >> 24);
  return to;
}

enum { WIFI_AUTH_OPEN, WIFI_AUTH_WPA2_PSK = 3 };
enum { WPA3_SAE_PWE_BOTH = 2, WIFI_ALL_CHANNEL_SCAN = 1, WIFI_CONNECT_AP_BY_SIGNAL = 0 };
enum { WIFI_IF_STA, WIFI_IF_AP };
enum { WIFI_MODE_STA = 1, WIFI_MODE_APSTA = 3 };
enum { WIFI_STORAGE_RAM = 1, WIFI_PS_NONE = 0 };
struct wifi_config_t {
  struct {
    uint8_t ssid[32], password[64];
    struct { int authmode; } threshold;
    int sae_pwe_h2e, scan_method, sort_method;
  } sta;
  struct { uint8_t ssid[32], password[64]; int ssid_len, authmode, max_connection, channel; } ap;
};
struct wifi_init_config_t { int x; };
#define WIFI_INIT_CONFIG_DEFAULT() {0}
struct wifi_event_sta_disconnected_t { uint8_t reason; };
enum {
  WIFI_REASON_UNSPECIFIED = 1, WIFI_REASON_AUTH_EXPIRE = 2, WIFI_REASON_ASSOC_LEAVE = 8, WIFI_REASON_MIC_FAILURE = 14,
  WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT = 15, WIFI_REASON_BEACON_TIMEOUT = 200, WIFI_REASON_NO_AP_FOUND = 201, WIFI_REASON_AUTH_FAIL = 202,
  WIFI_REASON_HANDSHAKE_TIMEOUT = 204, WIFI_REASON_NO_AP_FOUND_W_COMPATIBLE_SECURITY = 210, WIFI_REASON_NO_AP_FOUND_IN_AUTHMODE_THRESHOLD = 211
};
struct wifi_sta_list_t { int num; };
struct wifi_ap_record_t { uint8_t ssid[33]; int8_t rssi; int authmode; };
inline esp_err_t esp_wifi_init(const wifi_init_config_t*) { return ESP_OK; }
inline esp_err_t esp_wifi_set_storage(int) { return ESP_OK; }
inline esp_err_t esp_wifi_start() { return ESP_OK; }
inline void esp_wifi_set_ps(int) {}
esp_err_t esp_wifi_set_mode(int mode);
esp_err_t esp_wifi_set_config(int which, wifi_config_t* set);
esp_err_t esp_wifi_connect();
esp_err_t esp_wifi_disconnect();
esp_err_t esp_wifi_ap_get_sta_list(wifi_sta_list_t* to);
esp_err_t esp_wifi_sta_get_ap_info(wifi_ap_record_t* to);
inline esp_err_t esp_wifi_scan_start(void*, bool) { return ESP_OK; }
inline esp_err_t esp_wifi_scan_get_ap_record(wifi_ap_record_t*) { return -1; }
inline void esp_wifi_clear_ap_list() {}
