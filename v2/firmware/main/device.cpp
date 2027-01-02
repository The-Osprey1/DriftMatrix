#include "device.h"

#include <atomic>
#include <cstring>

#include "esp_attr.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "nvs.h"
#include "stage.h"
#include "wifi.h"

namespace device {

namespace {

const char* kTag = "device";
constexpr uint32_t kMark = 0xD21F7A11;

// Survives everything but a loss of power, which leaves noise behind.
RTC_NOINIT_ATTR struct {
  uint32_t mark, crashes;
} memory;

esp_reset_reason_t reason;
bool safe = false;
Starts count;
std::atomic<double> restart_at{0};  // seconds since start, 0 for not planned

double uptime() { return esp_timer_get_time() / 1e6; }

bool crashed() {
  switch (reason) {
    case ESP_RST_PANIC:
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT:
    case ESP_RST_CPU_LOCKUP:
    case ESP_RST_BROWNOUT: return true;
    default: return false;
  }
}

}  // namespace

void begin() {
  reason = esp_reset_reason();
  if (memory.mark != kMark || !crashed()) memory = {kMark, 0};
  if (crashed()) memory.crashes++;
  safe = memory.crashes >= 3;
  ESP_LOGI(kTag, "started by %s, %u crashes in a row%s", why(), unsigned(memory.crashes), safe ? ", so only the clock runs" : "");
}

void remember() {
  nvs_handle_t flash;
  if (nvs_open("drift", NVS_READWRITE, &flash) != ESP_OK) return;
  size_t size = sizeof count;
  if (nvs_get_blob(flash, "starts", &count, &size) != ESP_OK || size != sizeof count) count = {};
  count.all++;
  if (crashed()) {
    count.bad++;
    strlcpy(count.last_bad, why(), sizeof count.last_bad);
  }
  if (nvs_set_blob(flash, "starts", &count, sizeof count) == ESP_OK) nvs_commit(flash);
  nvs_close(flash);
}

Starts starts() { return count; }

bool plain() { return safe; }

const char* why() {
  switch (reason) {
    case ESP_RST_POWERON: return "power";
    case ESP_RST_SW: return "restart";
    case ESP_RST_PANIC:
    case ESP_RST_CPU_LOCKUP: return "crash";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return "watchdog";
    case ESP_RST_BROWNOUT:
    case ESP_RST_PWR_GLITCH: return "low voltage";
    case ESP_RST_EXT:
    case ESP_RST_USB:
    case ESP_RST_JTAG: return "button or cable";
    default: return "unknown";
  }
}

bool on_trial() {
  esp_ota_img_states_t state;
  return esp_ota_get_state_partition(esp_ota_get_running_partition(), &state) == ESP_OK && state == ESP_OTA_IMG_PENDING_VERIFY;
}

void step() {
  static bool trial = on_trial();
  double now = uptime();
  if (now > 120) memory.crashes = 0;
  if (restart_at > 0 && now >= restart_at) esp_restart();
  if (!trial) return;
  if (now > 60 && wifi::joined() && stage::health().seconds >= 60) {
    ESP_LOGI(kTag, "the new firmware draws and reaches the network, so it stays");
    esp_ota_mark_app_valid_cancel_rollback();
    trial = false;
  } else if (now > 600) {
    ESP_LOGE(kTag, "the new firmware never reached the network, going back");
    esp_ota_mark_app_invalid_rollback_and_reboot();
    trial = false;  // only when there is nothing to go back to
  }
}

void restart() { restart_at = uptime() + 0.5; }

}  // namespace device
