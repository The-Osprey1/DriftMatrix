// Pixels, colour and drawing. No heap, no exceptions: the same code runs on
// the display, in the browser simulator and in the tests.
#pragma once
#include <cmath>
#include <cstdint>

#include "drift/art_types.h"

namespace drift {

constexpr int kWidth = 128;
constexpr int kHeight = 32;
constexpr float kPi = 3.14159265358979f;

struct Rgb {
  uint8_t r = 0, g = 0, b = 0;
};
inline bool operator==(Rgb a, Rgb b) { return a.r == b.r && a.g == b.g && a.b == b.b; }

constexpr Rgb hex(uint32_t c) {
  return {uint8_t(c >> 16), uint8_t(c >> 8), uint8_t(c)};
}
inline float clampf(float v, float lo = 0.f, float hi = 1.f) {
  return v < lo ? lo : (v > hi ? hi : v);
}
inline float lerpf(float a, float b, float t) { return a + (b - a) * t; }
inline float ease(float t) {
  t = clampf(t);
  return t * t * (3.f - 2.f * t);
}
// 0 below lo, 1 above hi, smooth between.
inline float ramp(float v, float lo, float hi) { return ease((v - lo) / (hi - lo)); }
inline uint8_t to8(float v) { return uint8_t(clampf(v, 0.f, 255.f) + 0.5f); }

inline Rgb mix(Rgb a, Rgb b, float t) {
  t = clampf(t);
  return {to8(a.r + (b.r - a.r) * t), to8(a.g + (b.g - a.g) * t), to8(a.b + (b.b - a.b) * t)};
}
inline Rgb scale(Rgb a, float k) { return {to8(a.r * k), to8(a.g * k), to8(a.b * k)}; }
inline Rgb tint(Rgb a, float r, float g, float b) { return {to8(a.r * r), to8(a.g * g), to8(a.b * b)}; }
inline Rgb plus(Rgb a, Rgb b) { return {to8(float(a.r) + b.r), to8(float(a.g) + b.g), to8(float(a.b) + b.b)}; }
inline float luma(Rgb c) { return (c.r * 0.30f + c.g * 0.59f + c.b * 0.11f) / 255.f; }

// Ordered dither, 0..1 exclusive. Fixed to the screen, so nothing shimmers.
float bayer(int x, int y);
// Repeatable hash noise, 0..1.
float noise1(int32_t n);
float noise2(int32_t x, int32_t y);
// Smooth one-dimensional value noise, 0..1.
float drift1(float t, int32_t lane);

// Small repeatable random source.
struct Rand {
  uint32_t s = 0x9E3779B9u;
  uint32_t next() {
    s ^= s << 13;
    s ^= s >> 17;
    s ^= s << 5;
    return s;
  }
  float unit() { return float(next() >> 8) / 16777216.f; }
  float range(float a, float b) { return a + (b - a) * unit(); }
  int below(int n) { return int(next() % uint32_t(n)); }
};

struct Look {
  bool flip = false;         // face the other way
  float alpha = 1.f;         // how solid it is
  float r = 1.f, g = 1.f, b = 1.f;  // light falling on it
  float glow = 1.f;          // strength of self-lit ink
  // A travelling bend for swimmers: rows moved per column, growing with
  // distance from the head.
  float bend = 0.f, waves = 0.f, phase = 0.f, stiff = 0.f;
  int rows = 0;              // draw only the first rows, 0 for all
};

struct Canvas {
  Rgb px[kHeight][kWidth];
  uint8_t lit[kHeight][kWidth];  // 255 where ink makes its own light
  int clip0 = 0, clip1 = kWidth;  // columns text may use

  void clear(Rgb c = {});
  bool inside(int x, int y) const { return unsigned(x) < unsigned(kWidth) && unsigned(y) < unsigned(kHeight); }
  void set(int x, int y, Rgb c) {
    if (inside(x, y)) px[y][x] = c, lit[y][x] = 0;
  }
  void glow(int x, int y, Rgb c) {
    if (inside(x, y)) px[y][x] = c, lit[y][x] = 255;
  }
  void over(int x, int y, Rgb c, float a) {
    if (inside(x, y)) px[y][x] = mix(px[y][x], c, a);
  }
  void light(int x, int y, Rgb c, float a) {
    if (inside(x, y)) px[y][x] = plus(px[y][x], scale(c, a));
  }
  // Quiets a patch of scenery so words can be read over it, with soft edges.
  void veil(int x0, int y0, int x1, int y1, float strength);
  void span(int x0, int x1, int y, Rgb c);
  void sprite(const art::Sprite& s, int frame, int x, int y, const Look& look = {});
  // Text returns the column after the last dot.
  int text(const art::Font& font, int x, int y, const char* utf8, Rgb c, float alpha = 1.f, int gap = 1);
  // Darkens what is behind the text so it reads on any scenery.
  void shade_text(const art::Font& font, int x, int y, const char* utf8, float strength, int gap = 1);
};

int text_width(const art::Font& font, const char* utf8, int gap = 1);
const art::Glyph* find_glyph(const art::Font& font, uint32_t code);
uint32_t next_code(const char*& p);

}  // namespace drift
