// How compiled drawings look in memory. The tables live in flash.
#pragma once
#include <cstdint>

namespace drift::art {

struct Glyph {
  uint16_t code;     // Unicode code point
  uint8_t width;     // columns, without the gap after it
  uint8_t rows[11];  // bit 0 is the left column
};

struct Font {
  uint8_t height;
  uint16_t count;
  const Glyph* glyphs;  // sorted by code
};

struct Sprite {
  uint8_t width, height, frames;
  int8_t ax, ay;  // the point that sits on the position it is drawn at
  uint8_t inks;
  const uint8_t* dots;  // 0 clear, else ink number; bit 6 marks self-lit ink
  const uint32_t* ink;  // 0xRRGGBB
};

}  // namespace drift::art
