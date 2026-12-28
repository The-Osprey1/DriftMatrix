// Everything that differs from one controller board to the next.
#pragma once
#include <cstdint>

#include "sdkconfig.h"

struct Board {
  const char* name;
  struct {
    int8_t r1, g1, b1, r2, g2, b2, a, b, c, d, e, lat, oe, clk;
  } hub75;
  int8_t sda, scl;        // the 3.3 V bus for the clock chip and all sensors
  int8_t press;           // a button that does what pressing the knob does
  int8_t up, down;        // buttons that turn it, -1 for none
  int8_t light;           // an analog light sensor, -1 for none
  int8_t radar;           // hears the serial output of the presence radar
};

#if CONFIG_DRIFT_BOARD_WAVESHARE
constexpr Board kBoard = {
    "waveshare-s3-matrix",
    {.r1 = 4, .g1 = 5, .b1 = 6, .r2 = 7, .g2 = 15, .b2 = 16, .a = 18, .b = 8, .c = 3, .d = 42, .e = 9, .lat = 40, .oe = 2, .clk = 41},
    .sda = 47, .scl = 48,
    .press = 0, .up = -1, .down = -1,
    .light = -1,
    .radar = 46,          // on the 4 pin header
};
#elif CONFIG_DRIFT_BOARD_MATRIXPORTAL
constexpr Board kBoard = {
    "matrixportal-s3",
    {.r1 = 42, .g1 = 41, .b1 = 40, .r2 = 38, .g2 = 39, .b2 = 37, .a = 45, .b = 36, .c = 48, .d = 35, .e = 21, .lat = 47, .oe = 14, .clk = 2},
    .sda = 16, .scl = 17,
    .press = 0, .up = 6, .down = 7,
    .light = 5,
    .radar = 8,           // marked RX
};
#endif
