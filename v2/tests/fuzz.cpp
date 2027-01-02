// Gives broken texts to everything that reads what the network says. The
// sanitizers stop it at the first byte read out of place; the rest is checked
// here: a refused text must change nothing, and what is accepted must be sane.
//
//   fuzz <cases> <good text>...
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "drift/feeds.h"
#include "drift/gfx.h"
#include "drift/json.h"
using namespace drift;

namespace {

constexpr double kNow = 1798483200;

const char* const kSignals[] = {
    R"({"type":"message","from":"Ana","text":"Dinner at \u0073even? caf\u00e9 \ud83c\udf5d","colour":"#7CE0FF"})",
    R"({"type":"media","playing":true,"title":"Clair de lune","artist":"Debussy","position":12.5,"length":301,"colours":["#E0503C","#F6C667"]})",
    R"({"type":"event","title":"Dentist","minutes":25})",
    R"({"type":"event","title":"Dentist","starts":1798486800})",
    R"({"type":"focus","minutes":25,"rest":false})",
    R"({"type":"note","text":"chapter four"})",
    R"({"type":"alert","level":"danger","text":"Tsunami warning","until":1798490000})",
    R"({"type":"quake","magnitude":4.6,"away":12,"place":"Pacific Grove"})",
    R"({"type":"computer","cpu":47,"gpu":"82","memory":60,"gpu_temp":71})",
    R"({"type":"weather","temp":56,"sky":"rain","cloud":0.9,"rain":0.5,"wind":12,"temps":[50,51,52,53,54,55,56,57,58,59,60,61,62,61,60,59,58,57,56,55,54,53,52,51],"rains":[0,5,10,60,90]})",
    R"({"type":"tide","level":-0.4,"rising":true,"next":1798490000,"next_high":true})",
    R"({"type":"air","index":42})",
    R"({"type":"countdown","name":"Summer","on":"2027-06-12"})",
    R"({"type":"clear","what":"note"})",
};
const char* const kPieces[] = {"\"", "\\", "{", "}", "[", "]", ",", ":", "null", "true", "-", "1e999", "-1e400", "99999999999999999999", "0.", "\\u", "\\ud800",
                               "\xC3", "\xE2\x82", "\xF0\x9F\x98\x80", "NaN", "\"\"", "2026-02-30T99:99", "\"9\"", " ", "\n", "1e-999", "-0"};

void demand(bool fine, const char* what, const std::string& text) {
  if (fine) return;
  fprintf(stderr, "%s:\n%s\n", what, text.c_str());
  exit(1);
}

// Visits every value the way the feeds do.
int walk(Json v, int depth = 0) {
  char out[24];
  int n = v.text(out, int(sizeof out));
  double x = v.number(0);
  int seen = 1 + (n > 0) + (x > 0) + v.truth() + v.is("H") + v["type"].ok() + v.at(3).ok();
  if (depth < 30)
    for (Json c = v.first(); c.ok(); c = c.next()) seen += walk(c, depth + 1);
  return seen;
}

std::string spoil(std::string t, Rand& dice) {
  int changes = 1 + dice.below(4);
  for (int i = 0; i < changes; i++) {
    size_t at = size_t(dice.below(int(t.size()) + 1)), n = size_t(1 + dice.below(12));
    switch (dice.below(6)) {
      case 0: t.insert(at, kPieces[dice.below(int(sizeof kPieces / sizeof *kPieces))]); break;
      case 1: t.erase(at, n); break;
      case 2: t.insert(at, t.substr(at, n)); break;
      case 3: if (at < t.size()) t[at] = char(dice.below(256)); break;
      case 4: if (at < t.size()) t[at] = char(t[at] ^ (1 << dice.below(8))); break;
      default: if (!dice.below(8)) t.resize(at);  // cut short
    }
  }
  return t;
}

bool sane(const Signals& s) {
  auto within = [](double v, double lo, double hi) { return v >= lo && v <= hi; };  // false for "not a number"
  return within(s.weather.temp, -100, 150) && within(s.weather.cloud, 0, 1) && within(s.weather.rain, 0, 1) && within(s.weather.wind, 0, 400) &&
         within(s.weather.at, 0, kNow) && within(s.tide.level, -1.5, 1.5) && within(s.tide.next, 0, 1e11) && within(s.air.index, 0, 999) &&
         within(s.media.position, 0, 86400) && within(s.media.length, 0, 86400) && within(s.event.starts, 0, 1e11) &&
         within(s.focus.length, 0, 14400) && within(s.alert.until, 0, 1e11) && within(s.quake.magnitude, 0, 10) && within(s.quake.away, 0, 30000) &&
         within(s.quake.at, 0, kNow) && within(s.computer.cpu, 0, 100) && within(s.computer.gpu, 0, 100) && within(s.computer.memory, 0, 100) &&
         within(s.countdown.at, 0, 1e12) && within(s.message.at, 0, kNow);
}

}  // namespace

int main(int argc, char** argv) {
  std::vector<std::string> good(kSignals, kSignals + sizeof kSignals / sizeof *kSignals);
  const int signals = int(good.size());
  for (int i = 2; i < argc; i++) {
    std::ifstream file(argv[i]);
    std::stringstream all;
    all << file.rdbuf();
    good.push_back(all.str());
  }
  Rand dice;
  int cases = atoi(argv[1]), parsed = 0, taken = 0;
  long visited = 0;
  static Signals now, before;
  for (int i = 0; i < cases; i++) {
    // Mostly signals, because they are short; every tenth is a whole answer.
    int which = i % 10 || int(good.size()) == signals ? dice.below(signals) : signals + dice.below(int(good.size()) - signals);
    std::string text = spoil(good[size_t(which)], dice);
    // A copy with nothing after it, so that reading past the end is caught.
    char* body = static_cast<char*>(malloc(text.size() ? text.size() : 1));
    memcpy(body, text.data(), text.size());
    size_t size = text.size();

    Json j = Json::parse(body, size);
    if (j.ok()) parsed++, visited += walk(j);
    auto check = [&](bool ok, const char* who) {
      if (ok) taken++;
      else demand(!memcmp(&now, &before, sizeof now), who, text);
      demand(sane(now), who, text);
      memcpy(&before, &now, sizeof now);
    };
    check(apply_signal(body, size, kNow, -28800, now), "signal");
    if (which >= signals) {
      int offset = 0;
      check(read_open_meteo(body, size, kNow, now.weather, &offset), "forecast");
      demand(offset >= -50400 && offset <= 50400, "offset", text);
      check(read_open_meteo_air(body, size, kNow, now.air), "air");
      check(read_weather_alerts(body, size, kNow, now.alert), "alerts");
      check(read_quakes(body, size, kNow, 36.62f, -121.9f, false, now.quake), "quakes");
      TideTable table;
      if (read_noaa_tides(body, size, table)) check(table.now(kNow, now.tide), "tides");
    }
    free(body);
  }
  printf("%d cases, %d still valid JSON with %ld values, %d believed\n", cases, parsed, visited, taken);
  return parsed && taken ? 0 : 1;
}
