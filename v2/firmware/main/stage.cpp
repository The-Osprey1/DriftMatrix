#include "stage.h"

#include <cstdio>
#include <cstring>

#include "art.h"
#include "config.h"
#include "drift/display.h"
#include "drift/test_card.h"
#include "esp_heap_caps.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/task.h"
#include "mail.h"
#include "panel.h"
#include "wall_clock.h"

using drift::kHeight;
using drift::kWidth;

namespace stage {

namespace {

constexpr int kFrameMs = 25;  // 40 pictures a second

// Everything here belongs to the drawing task.
drift::Display display;
drift::Canvas* bare;          // the plain clock's own picture, only when it is needed
drift::Text<40> standing_small;  // the notice to go back to after a short one
drift::Text<128> standing;
double notice_until = 0;      // seconds since start, 0 for no short one
float limit = 1;
Test testing = Test::None;
double test_until = 0;
Health state;

// The two tasks pass one picture back and forth, so the next one can be drawn
// while the panel is still taking the last.
drift::Rgb picture[kHeight][kWidth];
float picture_light = 0;
bool picture_off = false;     // no signal at all
SemaphoreHandle_t ready, taken;

double uptime() { return esp_timer_get_time() / 1e6; }

const drift::Canvas& plain_clock(double now) {
  bare->clear();
  char face[16] = "";
  if (wall::known()) drift::write_clock(face, sizeof face, now, display.set, false);
  bare->text(drift::art::numerals, 4, 4, face, drift::hex(0xFFF7E8));
  bare->text(drift::art::body, 4, 20, standing.empty() ? "safe mode" : standing.s, drift::hex(0xFFCF6B));
  return *bare;
}

void count(float ms) {
  static int frames = 0;
  static double second = uptime(), minute = second, first = second;
  static float worst = 0, worst_before = 0;
  double now = uptime();
  frames++;
  state.drawn++;
  worst = ms > worst ? ms : worst;
  if (now - second >= 1) {
    state.rate = float(frames / (now - second));
    frames = 0;
    second = now;
  }
  if (now - minute >= 30) {  // two halves make the minute roll on
    worst_before = worst;
    worst = 0;
    minute = now;
  }
  state.slowest_ms = worst > worst_before ? worst : worst_before;
  state.seconds = float(now - first);
}

// Puts the test in the place of what was drawn.
void draw_test(double now) {
  static auto* card = static_cast<drift::Canvas*>(heap_caps_calloc(1, sizeof(drift::Canvas), MALLOC_CAP_SPIRAM));
  if (testing == Test::Panels && card) {
    drift::test_card(*card, now);
    memcpy(picture, card->px, sizeof picture);
  } else {
    memset(picture, testing == Test::White ? 255 : 0, sizeof picture);
  }
  bool lit = testing == Test::Panels || testing == Test::White;
  picture_light = state.brightness = lit ? 1 : 0;
}

void draw(void*) {
  esp_task_wdt_add(nullptr);
  display.begin(wall::now());
  TickType_t wake = xTaskGetTickCount();
  double last = uptime();
  for (;;) {
    if (!xTaskDelayUntil(&wake, pdMS_TO_TICKS(kFrameMs))) {
      // Late. Skip the lost pictures instead of racing after them.
      vTaskDelay(1);
      wake = xTaskGetTickCount();
    }
    double start = uptime();
    mail::open_all(display);
    if (notice_until > 0 && start > notice_until) {
      display.notice(standing_small.s, standing.s);
      notice_until = 0;
    }
    const drift::Canvas& drawn = bare ? plain_clock(wall::now()) : display.frame(wall::now(), float(start - last)).c;
    last = start;
    if (testing != Test::None && start > test_until) testing = Test::None;
    state.test = testing;
    state.brightness = (bare ? 0.4f : display.brightness()) * limit;

    xSemaphoreTake(taken, portMAX_DELAY);
    memcpy(picture, drawn.px, sizeof picture);
    picture_light = state.brightness;
    if (testing != Test::None) draw_test(start);
    picture_off = testing == Test::Off;
    state.amps = panel::amps();
    xSemaphoreGive(ready);
    count(float(uptime() - start) * 1000);
    esp_task_wdt_reset();
  }
}

void show(void*) {
  bool resting = false;
  for (;;) {
    xSemaphoreTake(ready, portMAX_DELAY);
    bool rest = picture_off;
    if (resting && !rest) panel::wake();
    if (!resting || !rest) panel::paint(picture, picture_light);
    xSemaphoreGive(taken);
    if (!resting || !rest) panel::flip();
    if (rest && !resting) panel::rest();
    resting = rest;
  }
}

}  // namespace

void begin(bool plain) {
  if (plain) bare = static_cast<drift::Canvas*>(heap_caps_calloc(1, sizeof(drift::Canvas), MALLOC_CAP_8BIT));
  ready = xSemaphoreCreateBinary();
  taken = xSemaphoreCreateBinary();
  xSemaphoreGive(taken);
  ESP_ERROR_CHECK(panel::begin(config::get().panel_chip) ? ESP_OK : ESP_ERR_NO_MEM);
  // Both on the second core, which nothing else uses.
  xTaskCreatePinnedToCore(show, "panel", 3072, nullptr, 11, nullptr, 1);
  xTaskCreatePinnedToCore(draw, "draw", 8192, nullptr, 10, nullptr, 1);
}

void notice(const char* small, const char* words, float seconds) {
  drift::Text<40> a;
  drift::Text<128> b;
  a.set(small);
  b.set(words);
  mail::tell([a, b, seconds](drift::Display& d) {
    d.notice(a.s, b.s);
    notice_until = seconds > 0 ? uptime() + seconds : 0;
    if (seconds <= 0) standing_small = a, standing = b;
  });
}

void ceiling(float brightness) {
  mail::tell([brightness](drift::Display&) { limit = brightness; });
}

void test(Test what, float seconds) {
  mail::tell([what, seconds](drift::Display&) { testing = what, test_until = uptime() + seconds; });
}

Health health() {
  Health h;
  mail::ask([&h](drift::Display&) { h = state; });
  return h;
}

void copy(drift::Rgb (&to)[kHeight][kWidth]) {
  mail::ask([&to](drift::Display&) { memcpy(to, picture, sizeof picture); });
}

}  // namespace stage
