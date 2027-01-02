// The emulator has a network cable instead of a radio. This stands in for
// wifi.cpp, so that everything above it runs as it will on the device.
#include <atomic>
#include <cstdio>

#include "config.h"
#include "esp_eth.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "names.h"
#include "stage.h"
#include "wifi.h"

namespace wifi {

namespace {
esp_netif_t* cable;
std::atomic<bool> is_joined{false}, got_address{false};
}  // namespace

void choose_password() {}

void begin() {
  ESP_ERROR_CHECK(esp_netif_init());
  ESP_ERROR_CHECK(esp_event_loop_create_default());
  esp_netif_config_t usual = ESP_NETIF_DEFAULT_ETH();
  cable = esp_netif_new(&usual);
  eth_mac_config_t mac = ETH_MAC_DEFAULT_CONFIG();
  eth_phy_config_t phy = ETH_PHY_DEFAULT_CONFIG();
  phy.autonego_timeout_ms = 100;
  esp_eth_config_t set = ETH_DEFAULT_CONFIG(esp_eth_mac_new_openeth(&mac), esp_eth_phy_new_dp83848(&phy));
  esp_eth_handle_t port;
  ESP_ERROR_CHECK(esp_eth_driver_install(&set, &port));
  ESP_ERROR_CHECK(esp_netif_attach(cable, esp_eth_new_netif_glue(port)));
  auto on_address = [](void*, esp_event_base_t, int32_t, void*) { got_address = true; };
  ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_ETH_GOT_IP, on_address, nullptr));
  ESP_ERROR_CHECK(esp_eth_start(port));
}

void step() {
  if (!got_address.exchange(false)) return;
  is_joined = true;
  char ip[16];
  address(ip);
  ESP_LOGI("wifi", "joined by cable, address %s", ip);
  names::listen();
}

bool joined() { return is_joined; }
bool own_network() { return false; }
void open_setup() {}
void try_network(const char*, const char*) {}
bool trying() { return false; }
const char* trouble() { return ""; }
int joins() { return is_joined; }
int signal() { return 0; }

bool address(char (&to)[16]) {
  esp_netif_ip_info_t ip;
  if (!is_joined || esp_netif_get_ip_info(cable, &ip) != ESP_OK) return false;
  esp_ip4addr_ntoa(&ip.ip, to, sizeof to);
  return true;
}

void say_address() {
  char ip[16];
  if (address(ip)) stage::notice("driftmatrix.local", ip, 20);
}

int scan(Network* to, int most) {
  if (most < 2) return 0;
  to[0] = {"Home \"upstairs\"", -52, true};
  to[1] = {"Cafe", -80, false};
  return 2;
}

}  // namespace wifi
