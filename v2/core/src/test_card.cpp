#include "drift/test_card.h"

#include <cmath>

#include "art.h"

namespace drift {

void test_card(Canvas& c, double seconds) {
  const Rgb white = {255, 255, 255};
  constexpr int kPanel = 64, kTop = 8, kBar = (kHeight - kTop) / 3;
  const struct {
    Rgb colour;
    const char* name;
    Rgb ink;
  } bars[] = {{{255, 0, 0}, "RED", white}, {{0, 255, 0}, "GREEN", {}}, {{0, 0, 255}, "BLUE", white}};
  c.clear();
  for (int x = 0; x < kWidth; x += kPanel) {
    // An arrow to the top edge, then the panel's number.
    for (int i = 0; i < 3; i++) c.span(x + 4 - i, x + 4 + i, i, white);
    for (int y = 3; y < 7; y++) c.set(x + 4, y, white);
    c.text(art::small, x + 12, 1, x ? "UP PANEL 2" : "UP PANEL 1", white);
    for (int i = 0; i < 3; i++) {
      int y = kTop + i * kBar;
      for (int row = 0; row < kBar; row++) c.span(x, x + kPanel - 1, y + row, bars[i].colour);
      c.text(art::small, x + 12, y + 1, bars[i].name, bars[i].ink);
    }
  }
  int line = int(std::fmod(seconds * 32, kWidth));
  for (int y = 0; y < kHeight; y++) c.set(line, y, white);
}

}  // namespace drift
