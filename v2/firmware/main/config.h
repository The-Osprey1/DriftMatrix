// What the owner has chosen, kept in flash as one record.
#pragma once
#include <cstddef>
#include <functional>

#include "drift/display.h"
#include "drift/json.h"

namespace config {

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
