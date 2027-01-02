// What the owner has chosen, kept in flash as one record.
#pragma once
#include <cstddef>
#include <functional>

#include "drift/display.h"
#include "drift/json.h"
#include "sdkconfig.h"

namespace config {

// The driver chip on the panels: 0 is the usual kind.
constexpr const char* kPanelChips[] = {"plain", "fm6126a", "icn2038s", "mbi5124", "dp3246"};
#if CONFIG_DRIFT_PANEL_CHIP_FM6126A
constexpr int kPanelChip = 1;
#elif CONFIG_DRIFT_PANEL_CHIP_ICN2038S
constexpr int kPanelChip = 2;
#elif CONFIG_DRIFT_PANEL_CHIP_MBI5124
constexpr int kPanelChip = 3;
#elif CONFIG_DRIFT_PANEL_CHIP_DP3246
constexpr int kPanelChip = 4;
#else
constexpr int kPanelChip = 0;
#endif
#if CONFIG_DRIFT_PANEL_INPUT_ON_LEFT
constexpr bool kPanelsTurned = true;
#else
constexpr bool kPanelsTurned = false;
#endif
#if CONFIG_DRIFT_PANEL_SWAP_GREEN_BLUE
constexpr bool kPanelsSwapped = true;
#else
constexpr bool kPanelsSwapped = false;
#endif

constexpr int kKeyLength = 14;  // "6FQ2-9KTM-XW4B"

struct Config {
  char name[33] = "driftmatrix";       // also its address: driftmatrix.local
  char key[kKeyLength + 1] = "";
  char ssid[33] = "", password[65] = "";  // only ever a network that worked
  bool placed = false;                 // the owner has said where this is
  float lat = 36.62f, lon = -121.90f;
  char zone[48] = "";                  // empty: the weather service knows the offset
  int offset = 0;                      // the last one it told, in seconds
  bool metric = false, clock24 = false, still = false, festive = true;
  int wander = 1;
  bool quiet = true, quiet_dark = true;
  int quiet_from = 21 * 60 + 30, quiet_to = 7 * 60;  // minutes after midnight
  float brightness = 1;
  char tide_station[12] = "";
  bool alerts = true, quakes = true;
  char time_servers[2][40] = {"time.cloudflare.com", "time.google.com"};
  int panel_chip = kPanelChip;         // an int, so that it starts where older records end
  bool panels_turned = kPanelsTurned, panels_swapped = kPanelsSwapped;
};

void begin();
Config get();
// Changes the record while nobody else can, stores it and tells the display.
// Returns false, with everything as it was, when `how` does or flash fails.
bool edit(const std::function<bool(Config&)>& how);
void remind();                         // tells the display again: summer time may have begun

// Applies the settings found in `j`. Returns a sentence for the owner when one
// of them cannot be right, and then `c` must be thrown away.
const char* change(drift::Json j, Config& c);
size_t write(const Config& c, char* to, size_t size);

void make_key(char (&key)[kKeyLength + 1]);

}  // namespace config
