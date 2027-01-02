#include "selftest.h"

#include "config.h"
#include "esp_log.h"
#include "wall_clock.h"

void selftest() {
  // The morning that the recorded answers in tests/data are from.
  if (!wall::known()) wall::set_from_chip(1798483200);
  ESP_LOGI("selftest", "the key is %s", config::get().key);
}
