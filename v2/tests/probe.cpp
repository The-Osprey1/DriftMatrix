// Asks the engine one question at a time, for the Python tests. Each line on
// standard input is a question; each gets one line of JSON back. Texts travel
// as hexadecimal, so that any byte can be asked about.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "art.h"
#include "drift/almanac.h"
#include "drift/astro.h"
#include "drift/feeds.h"
#include "drift/json.h"
using namespace drift;

namespace {

// Exactly as many bytes as were sent, so that reading one more is noticed.
struct Body {
  char* data;
  size_t size;
  explicit Body(const char* hex) : data(nullptr), size(strlen(hex) / 2) {  // "-" is an empty text
    data = static_cast<char*>(malloc(size ? size : 1));
    for (size_t i = 0; i < size; i++) {
      char pair[3] = {hex[2 * i], hex[2 * i + 1], 0};
      data[i] = char(strtol(pair, nullptr, 16));
    }
  }
  ~Body() { free(data); }
};

std::string quoted(const char* s) {
  std::string out = "\"";
  for (; *s; s++) {
    char t[8];
    if (*s == '"' || *s == '\\' || uint8_t(*s) < 0x20) snprintf(t, sizeof t, "\\u%04x", uint8_t(*s)), out += t;
    else out += *s;
  }
  return out + "\"";
}

Signals sig;
TideTable tides;

void show_signals(double now) {
  const Weather& w = sig.weather;
  printf("{\"weather\":{\"ok\":%d,\"at\":%.0f,\"sky\":%d,\"cloud\":%.3f,\"rain\":%.3f,\"wind\":%.2f,\"temp\":%.2f,\"has_hours\":%d,\"hours_from\":%.0f,\"temps\":[",
         sig.weather_ok(now), w.at, int(w.sky), w.cloud, w.rain, w.wind, w.temp, w.has_hours, w.hours_from);
  for (int i = 0; i < 24; i++) printf("%s%d", i ? "," : "", w.hour_temp[i]);
  printf("],\"rains\":[");
  for (int i = 0; i < 24; i++) printf("%s%d", i ? "," : "", w.hour_rain[i]);
  printf("]},\"tide\":{\"ok\":%d,\"at\":%.0f,\"level\":%.4f,\"rising\":%d,\"next\":%.0f,\"next_high\":%d}", sig.tide_ok(now), sig.tide.at,
         sig.tide.level, sig.tide.rising, sig.tide.next, sig.tide.next_high);
  printf(",\"air\":{\"ok\":%d,\"at\":%.0f,\"index\":%d}", sig.air_ok(now), sig.air.at, sig.air.index);
  printf(",\"media\":{\"ok\":%d,\"at\":%.0f,\"playing\":%d,\"title\":%s,\"artist\":%s,\"position\":%.1f,\"length\":%.1f,\"colours\":[%u,%u]}",
         sig.media_ok(now), sig.media.at, sig.media.playing, quoted(sig.media.title.s).c_str(), quoted(sig.media.artist.s).c_str(),
         sig.media.position, sig.media.length, sig.media.label, sig.media.label2);
  printf(",\"event\":{\"ok\":%d,\"starts\":%.0f,\"title\":%s}", sig.event_ok(now), sig.event.starts, quoted(sig.event.title.s).c_str());
  printf(",\"focus\":{\"ok\":%d,\"started\":%.0f,\"length\":%.0f,\"rest\":%d}", sig.focus_ok(now), sig.focus.started, sig.focus.length, sig.focus.rest);
  printf(",\"note\":{\"at\":%.0f,\"text\":%s}", sig.note.at, quoted(sig.note.text.s).c_str());
  printf(",\"message\":{\"at\":%.0f,\"from\":%s,\"text\":%s,\"colour\":%u}", sig.message.at, quoted(sig.message.from.s).c_str(),
         quoted(sig.message.text.s).c_str(), sig.message.colour);
  printf(",\"alert\":{\"ok\":%d,\"level\":%d,\"at\":%.0f,\"until\":%.0f,\"text\":%s}", sig.alert_ok(now), int(sig.alert.level), sig.alert.at,
         sig.alert.until, quoted(sig.alert.text.s).c_str());
  printf(",\"quake\":{\"ok\":%d,\"at\":%.0f,\"magnitude\":%.2f,\"away\":%d,\"place\":%s}", sig.quake_ok(now), sig.quake.at, sig.quake.magnitude,
         sig.quake.away, quoted(sig.quake.place.s).c_str());
  printf(",\"computer\":{\"ok\":%d,\"at\":%.0f,\"cpu\":%d,\"gpu\":%d,\"gpu_temp\":%d,\"memory\":%d}", sig.computer_ok(now), sig.computer.at,
         sig.computer.cpu, sig.computer.gpu, sig.computer.gpu_temp, sig.computer.memory);
  printf(",\"countdown\":{\"at\":%.0f,\"name\":%s}}\n", sig.countdown.at, quoted(sig.countdown.name.s).c_str());
}

// What a value looks like to a reader of it, all the way down.
void show_value(Json v) {
  if (v.is_object() || v.is_array()) {
    printf("[");
    bool more = false;
    for (Json c = v.first(); c.ok(); c = c.next()) {
      if (more) printf(",");
      show_value(c);
      more = true;
    }
    printf("]");
  } else if (v.is_string()) {
    static char text[8192];
    v.text(text, sizeof text);
    printf("%s", quoted(text).c_str());
  } else if (v.is_number()) {
    double n = v.number();
    if (std::isfinite(n)) printf("%.17g", n);
    else printf("\"huge\"");
  } else {
    printf("%s", v.is_null() ? "null" : v.truth() ? "true" : "false");
  }
}

}  // namespace

int main() {
  static char line[1 << 18];
  while (fgets(line, sizeof line, stdin)) {
    std::vector<char*> word;
    for (char* w = strtok(line, " \n"); w; w = strtok(nullptr, " \n")) word.push_back(w);
    if (word.empty()) continue;
    auto is = [&](const char* name) { return !strcmp(word[0], name); };
    auto num = [&](size_t i) { return i < word.size() ? atof(word[i]) : 0.0; };
    auto body = [&](size_t i) { return Body(i < word.size() ? word[i] : ""); };

    if (is("sky")) {  // time lat lon
      SkyBody sun = sun_at(num(1), float(num(2)), float(num(3)));
      MoonLook moon = moon_at(num(1), float(num(2)), float(num(3)));
      printf("[%.4f,%.4f,%.4f,%.4f,%.5f,%.5f,%.4f]\n", sun.elevation, sun.azimuth, moon.at.elevation, moon.at.azimuth, moon.phase, moon.lit, moon.eclipse);
    } else if (is("almanac")) {  // lat lon offset, then times to refresh at in turn
      Almanac a;
      Settings set;
      set.lat = float(num(1)), set.lon = float(num(2)), set.utc_offset = int(num(3));
      for (size_t i = 4; i < word.size(); i++) a.refresh(num(i), set);
      printf("[%.0f,%.0f,%.0f,%.0f,%.0f]\n", a.sunrise, a.sunset, a.moonrise, a.moonset, a.full);
    } else if (is("moved")) {  // time, then two places: the almanac after moving
      Almanac a;
      Settings set;
      for (size_t i = 2; i + 1 < word.size(); i += 2) {
        set.lat = float(num(i)), set.lon = float(num(i + 1));
        a.refresh(num(1), set);
      }
      printf("[%.0f,%.0f,%.0f,%.0f,%.0f]\n", a.sunrise, a.sunset, a.moonrise, a.moonset, a.full);
    } else if (is("civil")) {  // time offset
      Civil c = civil(num(1), int(num(2)));
      printf("[%d,%d,%d,%d,%d,%d,%d]\n", c.year, c.month, c.day, c.hour, c.minute, c.second, c.weekday);
    } else if (is("unix")) {
      printf("%.0f\n", unix_of(int(num(1)), int(num(2)), int(num(3)), int(num(4)), int(num(5)), int(num(6))));
    } else if (is("clock")) {  // time offset clock24 suffix
      Settings set;
      set.utc_offset = int(num(2)), set.clock24 = num(3) != 0;
      char t[16];
      int n = write_clock(t, sizeof t, num(1), set, num(4) != 0);
      printf("[%d,%s]\n", n, quoted(t).c_str());
    } else if (is("phase")) {
      printf("%s\n", quoted(phase_name(float(num(1)), float(num(2)))).c_str());
    } else if (is("iso")) {
      Body b = body(1);
      printf("%.0f\n", read_iso_time(std::string(b.data, b.size).c_str()));
    } else if (is("json")) {
      Body b = body(1);
      Json v = Json::parse(b.data, b.size);
      if (!v.ok()) printf("{\"ok\":0}\n");
      else printf("{\"ok\":1,\"value\":"), show_value(v), printf("}\n");
    } else if (is("number")) {  // text otherwise
      Body b = body(1);
      double v = Json::parse(b.data, b.size).number(num(2));
      if (std::isfinite(v)) printf("%.17g\n", v);
      else printf("\"huge\"\n");
    } else if (is("cut")) {  // text size: a string copied into a small space
      Body b = body(1);
      char out[64];
      int n = Json::parse(b.data, b.size).text(out, int(num(2)));
      printf("[%d,\"", n);
      for (int i = 0; i < n; i++) printf("%02x", uint8_t(out[i]));
      printf("\",%d]\n", out[n]);
    } else if (is("fit")) {  // text: Text<12>::set
      Body b = body(1);
      Text<12> t;
      t.set(std::string(b.data, b.size).c_str());
      printf("\"");
      for (const char* p = t.s; *p; p++) printf("%02x", uint8_t(*p));
      printf("\"\n");
    } else if (is("forget")) {
      sig = Signals{};
      tides = TideTable{};
      printf("1\n");
    } else if (is("signal")) {  // time offset text
      Body b = body(3);
      printf("%d\n", apply_signal(b.data, b.size, num(1), int(num(2)), sig));
    } else if (is("signals")) {  // time
      show_signals(num(1));
    } else if (is("forecast")) {  // time text
      Body b = body(2);
      int offset = 999;
      bool ok = read_open_meteo(b.data, b.size, num(1), sig.weather, &offset);
      printf("[%d,%d]\n", ok, offset);
    } else if (is("air")) {
      Body b = body(2);
      printf("%d\n", read_open_meteo_air(b.data, b.size, num(1), sig.air));
    } else if (is("tides")) {
      Body b = body(1);
      bool ok = read_noaa_tides(b.data, b.size, tides);
      printf("[%d,%d]\n", ok, tides.count);
    } else if (is("tide")) {  // time
      printf("%d\n", tides.now(num(1), sig.tide));
    } else if (is("alerts")) {
      Body b = body(2);
      printf("%d\n", read_weather_alerts(b.data, b.size, num(1), sig.alert));
    } else if (is("quakes")) {  // time lat lon metric text
      Body b = body(5);
      printf("%d\n", read_quakes(b.data, b.size, num(1), float(num(2)), float(num(3)), num(4) != 0, sig.quake));
    } else if (is("felt")) {
      printf("%.3f\n", felt_radius_km(float(num(1))));
    } else if (is("width")) {  // font text
      Body b = body(2);
      const art::Font& font = !strcmp(word[1], "small") ? art::small : !strcmp(word[1], "body") ? art::body : art::numerals;
      printf("%d\n", text_width(font, std::string(b.data, b.size).c_str()));
    } else {
      printf("\"unknown question\"\n");
    }
    fflush(stdout);
  }
}
