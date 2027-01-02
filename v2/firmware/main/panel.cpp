#include "panel.h"

#include <atomic>
#include <cmath>

#include "board.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#if !CONFIG_DRIFT_QEMU
#include "ESP32-HUB75-MatrixPanel-I2S-DMA.h"
#endif

using drift::kHeight;
using drift::kWidth;

namespace panel {

namespace {

// Ten bits for each colour keep dark scenes smooth. At 16 MHz that refreshes
// the panels about 116 times a second.
constexpr int kBits = 10;
constexpr int kBlank = 8;                   // columns kept dark around each latch
constexpr int kColumns = kWidth - 2 * kBlank;  // lit columns at full brightness
constexpr int kFewest = 8;                  // fewer would spoil the lowest colour bits

// The controller chips on the panels draw something even when all is dark.
constexpr float kIdle = 0.2f;
constexpr float kWhite = CONFIG_DRIFT_PANEL_WHITE_MA / 1000.f;
constexpr float kLimit = CONFIG_DRIFT_PANEL_LIMIT_MA / 1000.f;

// The eye's own scale (CIE 1931 lightness) and back. The panel library applies
// the first of these to every pixel, so nothing here may do it a second time:
// only the change in brightness goes through both.
float light_of(float value) {
  float l = value * 100;
  if (l <= 8) return l / 902.3f;
  float t = (l + 16) / 116;
  return t * t * t;
}
float value_of(float light) { return light <= 0.008856f ? light * 9.023f : 1.16f * cbrtf(light) - 0.16f; }

uint16_t light[256];     // of each colour value, 65535 is full
uint8_t dimmed[256];     // each colour value after `share`
float share = -1;        // of the light, taken off in the picture
int columns = 0, next_columns = 0;  // lit columns, the coarse part of brightness
float estimate = 0;

std::atomic<bool> turned{false}, swapped{false};

#if !CONFIG_DRIFT_QEMU
MatrixPanel_I2S_DMA* matrix;
#endif

}  // namespace

bool begin(int chip) {
  for (int i = 0; i < 256; i++) light[i] = uint16_t(lroundf(65535 * light_of(i / 255.f)));
#if CONFIG_DRIFT_QEMU
  return chip >= 0;
#else
  HUB75_I2S_CFG set(64, 32, 2);
  const auto& pin = kBoard.hub75;
  set.gpio = {pin.r1, pin.g1, pin.b1, pin.r2, pin.g2, pin.b2, pin.a, pin.b, pin.c, pin.d, pin.e, pin.lat, pin.oe, pin.clk};
  // In the order of config::kPanelChips.
  constexpr HUB75_I2S_CFG::shift_driver kDrivers[] = {HUB75_I2S_CFG::SHIFTREG, HUB75_I2S_CFG::FM6126A, HUB75_I2S_CFG::ICN2038S, HUB75_I2S_CFG::MBI5124,
                                                      HUB75_I2S_CFG::DP3246};
  set.driver = kDrivers[chip];
  set.double_buff = true;
  set.i2sspeed = HUB75_I2S_CFG::HZ_16M;
  set.latch_blanking = kBlank;
  set.clkphase = false;
  set.min_refresh_rate = 100;
  set.setPixelColorDepthBits(kBits);
  matrix = new MatrixPanel_I2S_DMA(set);
  if (!matrix->begin()) return false;
  matrix->setBrightness8(0);
  ESP_LOGI("panel", "%d bits a colour, refreshed %d times a second by the library's own sum", kBits, matrix->calculated_refresh_rate);
  return true;
#endif
}

void paint(const drift::Rgb (&picture)[kHeight][kWidth], float brightness) {
  // Current. An LED draws in proportion to the light it is asked for, so
  //   amps = idle + (white - idle) x average light of all LEDs x brightness
  // This is an estimate: it trusts the data sheet for `white`, and real LEDs
  // of different colours do not draw quite the same.
  uint32_t sum = 0;  // at most 65535 x 3 x 4096, which fits
  for (const auto& row : picture)
    for (drift::Rgb p : row) sum += light[p.r] + light[p.g] + light[p.b];
  float average = sum / (65535.f * 3 * kWidth * kHeight);
  float lamps = light_of(drift::clampf(brightness));
  float most = (kLimit - kIdle) / ((kWhite - kIdle) * (average > 1e-6f ? average : 1e-6f));
  if (lamps > most) lamps = most;
  estimate = kIdle + (kWhite - kIdle) * average * lamps;

  // Brightness has a coarse part, how many columns of each line are lit, and a
  // fine part taken off the colours. At night the coarse part stays at its
  // lowest and the colours do the rest. The coarse part follows only when it
  // has to, because changing it can be seen for a hundredth of a second.
  float want = lamps * kColumns;
  int fit = int(ceilf(want));
  fit = want <= 0 ? 0 : fit < kFewest ? kFewest : fit;
  next_columns = fit == 0 || want > columns || want < columns * 0.85f ? fit : columns;
  float rest = next_columns ? want / next_columns : 0;
  if (fabsf(rest - share) > 0.002f || (rest == 0) != (share == 0)) {
    share = rest;
    for (int i = 0; i < 256; i++) dimmed[i] = uint8_t(lroundf(255 * value_of(light_of(i / 255.f) * share)));
  }
#if !CONFIG_DRIFT_QEMU
  bool turn = turned, swap = swapped;
  for (int y = 0; y < kHeight; y++)
    for (int x = 0; x < kWidth; x++) {
      drift::Rgb p = picture[y][x];
      if (swap) std::swap(p.g, p.b);
      matrix->drawPixelRGB888(turn ? kWidth - 1 - x : x, turn ? kHeight - 1 - y : y, dimmed[p.r], dimmed[p.g], dimmed[p.b]);
    }
#endif
}

void flip() {
#if !CONFIG_DRIFT_QEMU
  // Dimmer before the flip and brighter after it: the change can then only dip
  // for one refresh, never flash.
  uint8_t setting = uint8_t((next_columns * 255 + kColumns - 1) / kColumns);
  if (next_columns < columns) matrix->setBrightness8(setting);
  matrix->flipDMABuffer();
  if (next_columns > columns) matrix->setBrightness8(setting);
#endif
  columns = next_columns;
}

void arrange(bool turn, bool swap) { turned = turn, swapped = swap; }

void rest() {
#if !CONFIG_DRIFT_QEMU
  // The last lines sent were dark. Stopping sooner could leave one lit.
  vTaskDelay(pdMS_TO_TICKS(30));
  matrix->stopDMAoutput();
#endif
}

void wake() {
#if !CONFIG_DRIFT_QEMU
  matrix->resumeDMAoutput();
#endif
}

float amps() { return estimate; }

}  // namespace panel
