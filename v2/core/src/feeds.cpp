#include "drift/feeds.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

#include "drift/almanac.h"
#include "drift/json.h"

namespace drift {

namespace {

template <int N>
void copy(Text<N>& to, Json from) {
  from.text(to.s, N);
}

bool number_between(Json j, double lo, double hi, double& out) {
  if (!j.is_number() && !j.is_string()) return false;
  double v = j.number(NAN);
  if (!(v >= lo && v <= hi)) return false;
  out = v;
  return true;
}

uint32_t colour(Json j, uint32_t otherwise) {
  char t[10];
  if (j.text(t, sizeof t) != 7 || t[0] != '#' || strspn(t + 1, "0123456789abcdefABCDEF") != 6) return otherwise;
  return uint32_t(strtoul(t + 1, nullptr, 16));
}

// A fact cannot be from the future; a sender with a wrong clock would
// otherwise keep it on the display for ever.
double stamp(Json j, double now) {
  double at = j.number(now);
  return at > now || at < 1e9 ? now : at;
}

float clamped(Json j, float lo, float hi, float otherwise) {
  double v = j.number(otherwise);
  return float(v < lo ? lo : v > hi ? hi : v);
}

int two(const char* s) { return s[0] >= '0' && s[0] <= '9' && s[1] >= '0' && s[1] <= '9' ? (s[0] - '0') * 10 + s[1] - '0' : -1; }

Sky sky_of_code(int code, float cloud) {
  if (code >= 95) return Sky::Storm;
  if ((code >= 71 && code <= 77) || code == 85 || code == 86) return Sky::Snow;
  if (code >= 51) return Sky::Rain;
  if (code == 45 || code == 48) return Sky::Fog;
  return cloud > 0.6f ? Sky::Cloudy : Sky::Clear;
}

}  // namespace

double read_iso_time(const char* s) {
  size_t n = strlen(s);
  if (n < 16 || s[4] != '-' || s[7] != '-' || (s[10] != 'T' && s[10] != ' ') || s[13] != ':') return 0;
  int c = two(s), y = two(s + 2), mo = two(s + 5), d = two(s + 8), h = two(s + 11), mi = two(s + 14);
  if (c < 0 || y < 0 || mo < 1 || mo > 12 || d < 1 || h < 0 || h > 23 || mi < 0 || mi > 59) return 0;
  if (civil(unix_of(c * 100 + y, mo, d), 0).month != mo) return 0;  // February has no 30th
  int sec = 0;
  const char* p = s + 16;
  if (*p == ':') {
    sec = two(p + 1);
    if (sec < 0) return 0;
    p += 3;
    if (*p == '.') do p++; while (*p >= '0' && *p <= '9');
  }
  int off = 0;
  if ((*p == '+' || *p == '-') && strlen(p) >= 6) {
    int oh = two(p + 1), om = two(p + 4);
    if (oh < 0 || om < 0) return 0;
    off = (oh * 60 + om) * (*p == '-' ? -60 : 60);
  }
  return unix_of(c * 100 + y, mo, d, h, mi, sec) - off;
}

bool apply_signal(const char* json, size_t size, double now, int utc_offset, Signals& out) {
  Json j = Json::parse(json, size);
  if (!j.is_object()) return false;
  Json type = j["type"];
  double v = 0;

  if (type.is("message")) {
    Message m;
    copy(m.from, j["from"]);
    copy(m.text, j["text"]);
    if (m.text.empty()) return false;
    if (m.from.empty()) m.from.set("message");
    m.at = stamp(j["at"], now);
    m.colour = colour(j["colour"], m.colour);
    out.message = m;
    return true;
  }
  if (type.is("media")) {
    Media m;
    m.playing = j["playing"].truth(true);
    copy(m.title, j["title"]);
    copy(m.artist, j["artist"]);
    if (m.playing && m.title.empty()) return false;
    m.position = clamped(j["position"], 0, 86400, 0);
    m.length = clamped(j["length"], 0, 86400, 0);
    m.at = stamp(j["at"], now);
    Json pair = j["colours"];
    m.label = colour(pair.at(0), m.label);
    m.label2 = colour(pair.at(1), m.label2);
    out.media = m;
    return true;
  }
  if (type.is("event")) {
    Event e;
    copy(e.title, j["title"]);
    if (number_between(j["starts"], 1e9, 1e11, v)) e.starts = v;
    else if (number_between(j["minutes"], 0, 60 * 24 * 14, v)) e.starts = now + v * kMinute;
    if (e.title.empty() || e.starts <= 0) return false;
    out.event = e;
    return true;
  }
  if (type.is("focus")) {
    if (j["stop"].truth()) return out.focus = Focus{}, true;
    if (!number_between(j["minutes"], 1, 240, v)) return false;
    out.focus.started = stamp(j["at"], now);
    out.focus.length = float(v * kMinute);
    out.focus.rest = j["rest"].truth();
    return true;
  }
  if (type.is("note")) {
    if (!j["text"].is_string()) return false;
    Note n;
    copy(n.text, j["text"]);
    n.at = n.text.empty() ? 0 : stamp(j["at"], now);
    out.note = n;
    return true;
  }
  if (type.is("alert")) {
    Alert a;
    Json level = j["level"];
    a.level = level.is("danger") ? Level::Danger : level.is("warning") ? Level::Warning : level.is("advice") ? Level::Advice : Level::None;
    if (a.level == Level::None) return level.is("none") ? (out.alert = Alert{}, true) : false;
    copy(a.text, j["text"]);
    if (a.text.empty()) return false;
    a.at = stamp(j["at"], now);
    if (number_between(j["until"], 1e9, 1e11, v)) a.until = v;
    else a.until = now + clamped(j["minutes"], 1, 60 * 72, 60) * kMinute;
    out.alert = a;
    return true;
  }
  if (type.is("quake")) {
    Quake q;
    if (!number_between(j["magnitude"], 0, 10, v)) return false;
    q.magnitude = float(v);
    q.away = int(clamped(j["away"], 0, 30000, 0));
    copy(q.place, j["place"]);
    q.at = stamp(j["at"], now);
    out.quake = q;
    return true;
  }
  if (type.is("computer")) {
    Computer c;
    if (!number_between(j["cpu"], 0, 100, v)) return false;
    c.cpu = int(v);
    c.gpu = int(clamped(j["gpu"], 0, 100, 0));
    c.gpu_temp = int(clamped(j["gpu_temp"], 0, 150, 0));
    c.memory = int(clamped(j["memory"], 0, 100, 0));
    c.at = stamp(j["at"], now);
    out.computer = c;
    return true;
  }
  if (type.is("weather")) {
    Weather w = out.weather;
    if (!number_between(j["temp"], -100, 150, v)) return false;
    w.temp = float(v);
    w.cloud = clamped(j["cloud"], 0, 1, 0);
    w.rain = clamped(j["rain"], 0, 1, 0);
    w.wind = clamped(j["wind"], 0, 200, 5);
    Json sky = j["sky"];
    w.sky = sky.is("storm") ? Sky::Storm : sky.is("rain") ? Sky::Rain : sky.is("snow") ? Sky::Snow : sky.is("fog") ? Sky::Fog : sky.is("cloudy") ? Sky::Cloudy : Sky::Clear;
    Json temps = j["temps"], rains = j["rains"];
    if (temps.is_array()) {
      int i = 0;
      for (Json t = temps.first(); t.ok() && i < 24; t = t.next(), i++) w.hour_temp[i] = int8_t(clamped(t, -100, 127, 0));
      w.has_hours = i == 24;
      i = 0;
      for (Json r = rains.first(); r.ok() && i < 24; r = r.next(), i++) w.hour_rain[i] = r.is_number() ? uint8_t(clamped(r, 0, 100, 0)) : Weather::kUnknown;
      for (; i < 24; i++) w.hour_rain[i] = Weather::kUnknown;
      w.hours_from = floor(now / kHour) * kHour;
    } else if (now - w.hours_from > 3 * kHour) {
      w.has_hours = false;  // hours heard long ago do not belong to news from now
    }
    w.at = stamp(j["at"], now);
    out.weather = w;
    return true;
  }
  if (type.is("tide")) {
    Tide t;
    if (!number_between(j["level"], -1.5, 1.5, v)) return false;
    t.level = float(v);
    t.rising = j["rising"].truth();
    if (number_between(j["next"], 1e9, 1e11, v)) t.next = v;
    t.next_high = j["next_high"].truth(t.rising);
    t.at = stamp(j["at"], now);
    out.tide = t;
    return true;
  }
  if (type.is("air")) {
    if (!number_between(j["index"], 0, 999, v)) return false;
    out.air.index = int(v);
    out.air.at = stamp(j["at"], now);
    return true;
  }
  if (type.is("countdown")) {
    Countdown c;
    copy(c.name, j["name"]);
    char day[20];
    if (j["on"].text(day, sizeof day) != 10) return false;
    strcpy(day + 10, "T00:00");
    double midnight = read_iso_time(day);
    if (midnight <= 0 || c.name.empty()) return false;
    c.at = midnight - utc_offset;
    out.countdown = c;
    return true;
  }
  if (type.is("clear")) {
    Json what = j["what"];
    if (what.is("message")) out.message = Message{};
    else if (what.is("media")) out.media = Media{};
    else if (what.is("event")) out.event = Event{};
    else if (what.is("focus")) out.focus = Focus{};
    else if (what.is("note")) out.note = Note{};
    else if (what.is("alert")) out.alert = Alert{};
    else if (what.is("quake")) out.quake = Quake{};
    else if (what.is("computer")) out.computer = Computer{};
    else if (what.is("countdown")) out.countdown = Countdown{};
    else if (what.is("tide")) out.tide = Tide{};
    else if (what.is("air")) out.air = AirQuality{};
    else if (what.is("weather")) out.weather = Weather{};
    else return false;
    return true;
  }
  return false;
}

bool read_open_meteo(const char* json, size_t size, double now, Weather& out, int* utc_offset) {
  Json j = Json::parse(json, size);
  Json current = j["current"], hourly = j["hourly"];
  double temp, code, cloud = 0, wind = 0;
  if (!number_between(current["temperature_2m"], -100, 150, temp) || !number_between(current["weather_code"], 0, 99, code)) return false;
  number_between(current["cloud_cover"], 0, 100, cloud);
  number_between(current["wind_speed_10m"], 0, 400, wind);
  Weather w;
  w.at = stamp(current["time"], now);
  if (now - w.at > 90 * kMinute) return false;  // yesterday's sky is no news
  w.temp = float(temp);
  w.cloud = float(cloud / 100);
  w.wind = float(wind);
  w.sky = sky_of_code(int(code), w.cloud);
  // Codes rank drizzle, rain and downpour.
  int c = int(code);
  bool light = c == 51 || c == 56 || c == 61 || c == 66 || c == 71 || c == 80 || c == 85;
  bool heavy = c == 55 || c == 57 || c == 65 || c == 67 || c == 75 || c == 82 || c == 86 || c == 99;
  if (w.sky == Sky::Rain || w.sky == Sky::Snow || w.sky == Sky::Storm) w.rain = heavy ? 1.f : light ? 0.3f : 0.6f;

  Json times = hourly["time"], temps = hourly["temperature_2m"], rains = hourly["precipitation_probability"];
  // A temperature is for its own moment, but a chance of rain is for the hour
  // before its time: the chance for this hour stands with the next one.
  Json t = times.first(), a = temps.first(), r = rains.first();
  if (r.ok()) r = r.next();
  double hour = floor(now / kHour) * kHour;
  int n = 0;
  while (t.ok() && a.ok() && n < 24) {
    double at = t.number(0);
    if (at >= hour) {
      if (n == 0) w.hours_from = at;
      if (a.is_null()) break;
      double v = a.number(0);
      w.hour_temp[n] = int8_t(lround(v < -100 ? -100 : v > 127 ? 127 : v));
      double p;
      w.hour_rain[n] = number_between(r, 0, 100, p) ? uint8_t(p) : Weather::kUnknown;
      n++;
    }
    t = t.next();
    a = a.next();
    if (r.ok()) r = r.next();
  }
  w.has_hours = n == 24;
  if (utc_offset && j["utc_offset_seconds"].is_number()) {
    double off = j["utc_offset_seconds"].number(0);
    if (off >= -50400 && off <= 50400) *utc_offset = int(off);
  }
  out = w;
  return true;
}

bool read_open_meteo_air(const char* json, size_t size, double now, AirQuality& out) {
  Json current = Json::parse(json, size)["current"];
  double v, at = stamp(current["time"], now);
  if (!number_between(current["us_aqi"], 0, 999, v) || now - at > 3 * kHour) return false;
  out.index = int(v);
  out.at = at;
  return true;
}

bool read_noaa_tides(const char* json, size_t size, TideTable& out) {
  Json list = Json::parse(json, size)["predictions"];
  if (!list.is_array()) return false;
  TideTable t;
  for (Json p = list.first(); p.ok() && t.count < 16; p = p.next()) {
    char when[24];
    p["t"].text(when, sizeof when);
    double at = read_iso_time(when);
    double height;
    Json type = p["type"];
    if (at <= 0 || !number_between(p["v"], -100, 100, height) || (!type.is("H") && !type.is("L"))) continue;
    if (t.count && at <= t.turns[t.count - 1].at) continue;
    t.turns[t.count].at = at;
    t.turns[t.count].height = float(height);
    t.turns[t.count].high = type.is("H");
    t.count++;
  }
  if (t.count < 2) return false;
  out = t;
  return true;
}

bool TideTable::now(double t, Tide& out) const {
  for (int i = 1; i < count; i++) {
    const Turn &a = turns[i - 1], &b = turns[i];
    // Turns come at most about a day apart; a wider gap means some are missing.
    if (t < a.at || t >= b.at || b.at - a.at > 36 * kHour) continue;
    // Between turns the water follows half a cosine, scaled by this table's
    // own highest and lowest waters.
    float lo = 1e9f, hi = -1e9f;
    for (int n = 0; n < count; n++) {
      if (turns[n].height < lo) lo = turns[n].height;
      if (turns[n].height > hi) hi = turns[n].height;
    }
    float f = float((t - a.at) / (b.at - a.at));
    float h = a.height + (b.height - a.height) * (0.5f - 0.5f * cosf(3.14159265f * f));
    out.level = hi - lo < 0.05f ? 0 : (h - lo) / (hi - lo) * 2 - 1;
    out.rising = b.height > a.height;
    out.next = b.at;
    out.next_high = b.high;
    out.at = t;
    return true;
  }
  return false;
}

bool read_weather_alerts(const char* json, size_t size, double now, Alert& out) {
  Json features = Json::parse(json, size)["features"];
  if (!features.is_array()) return false;
  Alert best;
  for (Json f = features.first(); f.ok(); f = f.next()) {
    Json p = f["properties"];
    Json severity = p["severity"];
    // Tests, exercises and cancelled alerts are not alerts.
    if (!p["status"].is("Actual") || p["messageType"].is("Cancel")) continue;
    Level level = severity.is("Extreme") ? Level::Danger : severity.is("Severe") ? Level::Warning : severity.is("Moderate") || severity.is("Minor") ? Level::Advice : Level::None;
    char t[40];
    double ends = 0;
    if (p["ends"].text(t, sizeof t)) ends = read_iso_time(t);
    if (ends <= 0 && p["expires"].text(t, sizeof t)) ends = read_iso_time(t);
    double starts = p["onset"].text(t, sizeof t) ? read_iso_time(t) : 0;
    if (level <= best.level || ends <= now || starts > now + 12 * kHour) continue;
    best.level = level;
    best.until = ends;
    best.at = p["sent"].text(t, sizeof t) ? read_iso_time(t) : now;
    if (best.at <= 0 || best.at > now) best.at = now;
    copy(best.text, p["event"]);
  }
  out = best;
  return true;
}

float felt_radius_km(float magnitude) {
  // 20 km at 2.5 and two and a half times farther for each whole step.
  return magnitude < 2.5f ? 0 : 20.f * powf(2.5f, magnitude - 2.5f);
}

bool read_quakes(const char* json, size_t size, double now, float lat, float lon, bool metric, Quake& out) {
  Json features = Json::parse(json, size)["features"];
  if (!features.is_array()) return false;
  Quake best;
  for (Json f = features.first(); f.ok(); f = f.next()) {
    Json p = f["properties"], at = f["geometry"]["coordinates"];
    double mag, ms, qlon, qlat;
    if (!number_between(p["mag"], -2, 10, mag) || !number_between(p["time"], 1e12, 1e14, ms)) continue;
    if (!number_between(at.at(0), -360, 360, qlon) || !number_between(at.at(1), -90, 90, qlat)) continue;
    if (p["type"].ok() && !p["type"].is("earthquake")) continue;
    double when = ms / 1000;
    if (when > now + 60 || now - when > 10 * kMinute || when <= best.at) continue;
    double rad = 3.14159265358979 / 180;
    double dlat = (qlat - lat) * rad, dlon = (qlon - lon) * rad;
    double h = sin(dlat / 2) * sin(dlat / 2) + cos(lat * rad) * cos(qlat * rad) * sin(dlon / 2) * sin(dlon / 2);
    double km = 2 * 6371 * asin(sqrt(h > 1 ? 1 : h));
    if (km > felt_radius_km(float(mag))) continue;
    best.at = when > now ? now : when;
    best.magnitude = float(mag);
    best.away = int(lround(metric ? km : km * 0.621371));
    // "9 km NE of Brea, CA" says the distance to a town nobody asked about.
    char place[80];
    p["place"].text(place, sizeof place);
    const char* of = place[0] >= '0' && place[0] <= '9' ? strstr(place, " of ") : nullptr;
    best.place.set(of ? of + 4 : place);
    if (char* comma = strchr(best.place.s, ',')) *comma = 0;
  }
  if (best.at > 0) out = best;
  return true;
}

}  // namespace drift
