#include "mail.h"

#include "freertos/queue.h"

namespace mail {

namespace {
constexpr int kRoom = 16;
QueueHandle_t box;
}  // namespace

void begin() { box = xQueueCreate(kRoom, sizeof(Letter)); }

bool post(const Letter& letter) { return xQueueSend(box, &letter, pdMS_TO_TICKS(100)); }

void open_all(drift::Display& display) {
  // Never more than one full box, so a busy sender cannot hold up the frame.
  static Letter letter;
  for (int i = 0; i < kRoom && xQueueReceive(box, &letter, 0); i++) letter.read(letter.words, display);
}

}  // namespace mail
