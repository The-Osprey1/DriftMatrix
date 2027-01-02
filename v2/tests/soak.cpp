// Two days in the life of the display, lived in a few seconds: random signals,
// gestures, settings and frame rates. After every frame it checks that the
// world is still in view, the lamps are sane, and the time can be read.
//
//   soak <hours> <seed>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "art.h"
#include "drift/display.h"
#include "drift/feeds.h"
using namespace drift;

namespace {

Display d;
Rand dice;
double now = 1798444800;  // midnight of 28 December 2026
double start = now;
long frames = 0, signals = 0, gestures = 0;
double settled = 0;  // for how long the lamps have been in one mood, day or night

void demand(bool fine, const char* what) {
  if (fine) return;
  fprintf(stderr, "%s, %ld frames and %.0f seconds in: story %d, camera %.1f, level %.3f\n", what, frames, now - start, int(d.story()), d.camera(), d.brightness());
  exit(1);
}

// Every dot of the digits has the colour of the digits.
void read_clock(const Scene& s, Rgb want) {
  char face[16];
  write_clock(face, sizeof face, now, d.set, false);
  int x = 4;
  for (const char* c = face; *c; c++) {
    const art::Glyph* g = find_glyph(art::numerals, uint32_t(*c));
    demand(g, "a digit has no drawing");
    for (int r = 0; r < art::numerals.height; r++)
      for (int k = 0; k < g->width; k++)
        if (*c != ':' && g->rows[r] >> k & 1) demand(s.c.px[3 + r][x + k] == want, "the time is hidden");
    x += g->width + 1;
  }
}

void frame(double dt) {
  static bool was_dimmed = false;
  now += dt;
  const Scene& s = d.frame(now, float(dt));
  frames++;
  // A quake may shake the window a little past its ends.
  demand(d.camera() >= kPlaceRow[0] - 1 && d.camera() <= kPlaceRow[kPlaces - 1] + 1, "left the world");
  demand(abs(s.top - int(floorf(d.camera() + 0.5f))) <= 3, "the window is not where the camera is");
  demand(d.brightness() >= 0 && d.brightness() <= 1, "impossible brightness");
  // At night the time is ember red, unless something matters more than sleep.
  bool danger = d.story() == Story::Alert && d.sig.alert.level == Level::Danger;
  bool dimmed = d.quiet() && !danger && d.story() != Story::Notice;
  if (dimmed != was_dimmed) settled = 0;
  was_dimmed = dimmed;
  settled += dt < 0.25 ? dt : 0.25;
  if (settled > 1.5) read_clock(s, dimmed ? hex(0xFF5A2A) : hex(0xFFF7E8));
}

void random_signal() {
  static const char* const kWords[] = {"Dinner at seven?", "Übermäßig größer Straßenlärm", "晩ご飯は七時です", "🍝🥗", "a", "The quick brown fox jumps over the lazy dog, twice, and then once more for luck", "50% off & \\\"more\\\""};
  static const char* const kSky[] = {"clear", "cloudy", "rain", "storm", "snow", "fog"};
  static const char* const kLevel[] = {"none", "advice", "warning", "danger"};
  static const char* const kKinds[] = {"message", "media", "event", "focus", "note", "alert", "quake", "computer", "weather", "tide", "air", "countdown"};
  const char* words = kWords[dice.below(7)];
  char text[1024], hours[400] = "", rains[400] = "";
  switch (dice.below(13)) {
    case 0: snprintf(text, sizeof text, R"({"type":"message","from":"%s","text":"%s","colour":"#%06X"})", kWords[dice.below(7)], words, dice.next() & 0xFFFFFF); break;
    case 1: snprintf(text, sizeof text, R"({"type":"media","playing":%s,"title":"%s","artist":"%s","position":%d,"length":%d})", dice.below(5) ? "true" : "false", words, kWords[dice.below(7)], dice.below(400), dice.below(400)); break;
    case 2: snprintf(text, sizeof text, R"({"type":"event","title":"%s","minutes":%d})", words, dice.below(40)); break;
    case 3: snprintf(text, sizeof text, R"({"type":"focus","minutes":%d,"rest":%s})", 1 + dice.below(30), dice.below(2) ? "true" : "false"); break;
    case 4: snprintf(text, sizeof text, R"({"type":"note","text":"%s"})", dice.below(3) ? words : ""); break;
    case 5: snprintf(text, sizeof text, R"({"type":"alert","level":"%s","text":"%s","minutes":%d})", kLevel[dice.below(4)], words, 1 + dice.below(90)); break;
    case 6: snprintf(text, sizeof text, R"({"type":"quake","magnitude":%.1f,"away":%d,"place":"%s"})", dice.range(0, 10), dice.below(300), words); break;
    case 7: snprintf(text, sizeof text, R"({"type":"computer","cpu":%d,"gpu":%d,"memory":%d,"gpu_temp":%d})", dice.below(101), dice.below(101), dice.below(101), dice.below(100)); break;
    case 8:
      for (int i = 0; i < 24; i++) {
        snprintf(hours + strlen(hours), 12, "%s%d", i ? "," : "", dice.below(228) - 100);
        snprintf(rains + strlen(rains), 12, "%s%d", i ? "," : "", dice.below(101));
      }
      snprintf(text, sizeof text, R"({"type":"weather","temp":%d,"sky":"%s","cloud":%.2f,"rain":%.2f,"wind":%d,"temps":[%s],"rains":[%s]})", dice.below(200) - 80, kSky[dice.below(6)], dice.unit(), dice.unit(), dice.below(150), hours, rains);
      break;
    case 9: snprintf(text, sizeof text, R"({"type":"tide","level":%.2f,"rising":true,"next":%.0f})", dice.range(-1.5f, 1.5f), now + dice.below(30000)); break;
    case 10: snprintf(text, sizeof text, R"({"type":"air","index":%d})", dice.below(1000)); break;
    case 11: snprintf(text, sizeof text, R"({"type":"countdown","name":"%s","on":"2027-01-%02d"})", words, 1 + dice.below(31)); break;
    default: snprintf(text, sizeof text, R"({"type":"clear","what":"%s"})", kKinds[dice.below(12)]);
  }
  if (!apply_signal(text, strlen(text), now, d.set.utc_offset, d.sig)) fprintf(stderr, "refused: %s\n", text), exit(1);
  signals++;
}

void random_gesture() {
  gestures++;
  switch (dice.below(8)) {
    case 0: case 1: case 2: d.turn(dice.below(9) - 4); break;
    case 3: case 4: d.press(); break;
    case 5: d.hold(); break;
    case 6: d.someone(dice.below(2)); break;
    default: d.ambient(powf(10.f, dice.range(-1, 5)));
  }
}

void random_setting() {
  Settings& s = d.set;
  switch (dice.below(9)) {
    case 0: s.metric = dice.below(2); break;
    case 1: s.clock24 = dice.below(2); break;
    case 2: s.still = !dice.below(4); break;
    case 3: s.wander = dice.below(3); break;
    case 4: s.lat = dice.range(-90, 90), s.lon = dice.range(-180, 180); break;
    case 5: s.utc_offset = (dice.below(105) - 48) * 900; break;
    case 6: s.quiet_from = dice.below(1440), s.quiet_to = dice.below(1440); break;
    case 7: s.quiet_dark = dice.below(2); break;
    default: d.notice("set me up", dice.below(6) ? "" : "Join the network DriftMatrix"); break;
  }
}

}  // namespace

int main(int argc, char** argv) {
  double end = start + (argc > 1 ? atof(argv[1]) : 48) * 3600;
  dice.s += uint32_t(argc > 2 ? atoi(argv[2]) : 0) * 7919;
  d.frame(now, 0);
  while (now < end) {
    if (!dice.below(3)) random_signal();
    if (!dice.below(3)) random_gesture();
    if (!dice.below(12)) random_setting();
    // A stretch at one frame rate, then sometimes a long pause, as when the
    // device was busy with an update or the clock was wound forward.
    double dt = 1.0 / (4 + dice.below(60));
    for (int n = 3 + dice.below(45); n > 0; n--) frame(dt);
    if (!dice.below(4)) frame(dice.range(1, 900));
    else frame(dice.range(0.2f, 90));
  }
  printf("%.0f hours, %ld frames, %ld signals, %ld gestures\n", (now - start) / 3600, frames, signals, gestures);
}
