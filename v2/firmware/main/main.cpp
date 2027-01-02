// DriftMatrix: a small living world on two LED panels.
//
// The second core draws and does nothing else. On the first core one task looks
// after the network, one after the senses and one answers the web page. They
// speak to the display through mail.h only.
#include <cstring>

#include "bootloader_random.h"
#include "config.h"
#include "device.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "feeds.h"
#include "history.h"
#include "mail.h"
#include "names.h"
#include "selftest.h"
#include "senses.h"
#include "stage.h"
#include "wall_clock.h"
#include "web.h"
#include "wifi.h"

namespace {

// Everything that may have to wait for the network, one thing at a time.
void look_after_network(void*) {
  esp_task_wdt_add(nullptr);
  char servers[2][40] = {};
  int64_t minute = 0;
  for (;;) {
    esp_task_wdt_reset();
    wifi::step();
    if (!device::plain()) feeds::step();
    device::step();
    history::step();
    if (wall::fresh()) senses::write_clock(), config::remind();  // summer time depends on the date

    config::Config c = config::get();
    if (wifi::joined() && memcmp(servers, c.time_servers, sizeof servers)) {
      memcpy(servers, c.time_servers, sizeof servers);
      wall::follow(servers[0], servers[1]);
    }
    if (esp_timer_get_time() - minute > 60000000) {
      minute = esp_timer_get_time();
      config::remind();
    }
    vTaskDelay(pdMS_TO_TICKS(100));
  }
}

}  // namespace

extern "C" void app_main() {
  device::begin();
  mail::begin();
  // Real chance needs a source of noise. Until the radio runs, this is it.
  bootloader_random_enable();
  config::begin();
  device::remember();
  wifi::choose_password();
  bootloader_random_disable();
  if (!device::plain()) senses::begin();
  config::remind();  // the clock chip may have told the date
  stage::begin(device::plain());
  wifi::begin();
  names::begin();
  web::begin();
  xTaskCreatePinnedToCore(look_after_network, "network", 10240, nullptr, 4, nullptr, 0);
#if CONFIG_DRIFT_QEMU
  selftest();
#endif
}
