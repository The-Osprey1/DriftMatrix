// Draws moments of the display for looking at and for tests of the pictures.
//
//   preview <commands on standard input>
//
// now <unix>          start the clock (required first)
// place <0..4>        turn the knob to a place
// run <seconds> [fps] let time pass
// json <signal>       one signal, as the network would send it
// press | hold | near | away
// notice <words>      the device speaking about itself
// lux <value>
// set <key> <value>   still, metric, clock24, wander, offset, lat, lon
// shot                write a 128 x 32 RGB frame to standard output
// film <seconds> <fps> write every frame
// view <row>          the bare world from a height
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "drift/display.h"
#include "drift/feeds.h"
using namespace drift;

int main() {
  static Display d;
  static char line[4096];
  double now = 0;
  auto shot = [&] { fwrite(d.frame(now, 0).c.px, 1, sizeof(Rgb) * kWidth * kHeight, stdout); };
  auto run = [&](double seconds, double fps, bool film) {
    int n = int(seconds * fps + 0.5);
    for (int i = 0; i < n; i++) {
      now += 1 / fps;
      const Scene& s = d.frame(now, float(1 / fps));
      if (film) fwrite(s.c.px, 1, sizeof(Rgb) * kWidth * kHeight, stdout);
    }
  };
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\n")] = 0;
    char word[16] = {0};
    int used = 0;
    if (sscanf(line, "%15s %n", word, &used) < 1) continue;
    const char* rest = line + used;
    if (!strcmp(word, "now")) now = atof(rest), d.frame(now, 0);
    else if (!strcmp(word, "place")) d.turn(-9), d.turn(atoi(rest));
    else if (!strcmp(word, "turn")) d.turn(atoi(rest));
    else if (!strcmp(word, "run")) {
      double a = 0, b = 20;
      sscanf(rest, "%lf %lf", &a, &b);
      run(a, b, false);
    } else if (!strcmp(word, "film")) {
      double a = 0, b = 20;
      sscanf(rest, "%lf %lf", &a, &b);
      run(a, b, true);
    } else if (!strcmp(word, "json")) {
      if (!apply_signal(rest, strlen(rest), now, d.set.utc_offset, d.sig)) fprintf(stderr, "refused: %s\n", rest);
    } else if (!strcmp(word, "press")) d.press();
    else if (!strcmp(word, "hold")) d.hold();
    else if (!strcmp(word, "notice")) d.notice("set me up", rest);
    else if (!strcmp(word, "near")) d.someone(true);
    else if (!strcmp(word, "away")) d.someone(false);
    else if (!strcmp(word, "lux")) for (int i = 0; i < 60; i++) d.ambient(float(atof(rest)));
    else if (!strcmp(word, "set")) {
      char key[16] = {0};
      double v = 0;
      sscanf(rest, "%15s %lf", key, &v);
      if (!strcmp(key, "still")) d.set.still = v != 0;
      else if (!strcmp(key, "metric")) d.set.metric = v != 0;
      else if (!strcmp(key, "clock24")) d.set.clock24 = v != 0;
      else if (!strcmp(key, "wander")) d.set.wander = int(v);
      else if (!strcmp(key, "offset")) d.set.utc_offset = int(v);
      else if (!strcmp(key, "lat")) d.set.lat = float(v);
      else if (!strcmp(key, "lon")) d.set.lon = float(v);
      else if (!strcmp(key, "quiet")) d.set.quiet_from = d.set.quiet_to = 0;
    } else if (!strcmp(word, "shot")) shot();
    else if (!strcmp(word, "view")) fwrite(d.view(now, atoi(rest)).c.px, 1, sizeof(Rgb) * kWidth * kHeight, stdout);
    else if (!strcmp(word, "info"))
      fprintf(stderr, "story %d place %d cam %.1f level %.3f caption [%s] [%s]\n", int(d.story()), int(d.place()), d.camera(), d.brightness(),
              d.caption().small.s, d.caption().words.s);
    else fprintf(stderr, "unknown command: %s\n", word);
  }
}
