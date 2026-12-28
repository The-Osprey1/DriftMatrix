// The one way into the engine. Other tasks write letters, which are small
// functions, and the display task opens them between frames. Nothing is locked
// while a picture is drawn, and too many letters are refused, not piled up.
#pragma once
#include <cstdint>
#include <cstring>
#include <type_traits>

#include "drift/display.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

namespace mail {

struct Letter {
  void (*read)(const void* words, drift::Display& display);
  alignas(8) uint8_t words[192];
};

void begin();
bool post(const Letter& letter);         // false when the box stayed full for a tenth of a second
void open_all(drift::Display& display);  // for the display task only

// Does this before the next frame. Returns at once.
template <class F>
bool tell(const F& what) {
  static_assert(std::is_trivially_copyable_v<F> && sizeof(F) <= sizeof(Letter::words) && alignof(F) <= 8);
  Letter letter;
  letter.read = [](const void* words, drift::Display& display) { (*static_cast<const F*>(words))(display); };
  memcpy(letter.words, &what, sizeof what);
  return post(letter);
}

// The same, and waits until it has been done, so `what` may write to the
// caller's own variables. Never call it from the display task.
template <class F>
bool ask(const F& what) {
  StaticSemaphore_t memory;
  SemaphoreHandle_t done = xSemaphoreCreateBinaryStatic(&memory);
  auto and_say_so = [&what, done](drift::Display& display) {
    what(display);
    xSemaphoreGive(done);
  };
  return tell(and_say_so) && xSemaphoreTake(done, portMAX_DELAY);
}

}  // namespace mail
