#include "drift/gfx.h"

namespace drift {

float bayer(int x, int y) {
  static const uint8_t m[4][4] = {{0, 8, 2, 10}, {12, 4, 14, 6}, {3, 11, 1, 9}, {15, 7, 13, 5}};
  return (m[y & 3][x & 3] + 0.5f) / 16.f;
}

float noise1(int32_t n) {
  uint32_t h = uint32_t(n) * 0x9E3779B1u;
  h ^= h >> 15;
  h *= 0x85EBCA77u;
  h ^= h >> 13;
  h *= 0xC2B2AE3Du;
  h ^= h >> 16;
  return float(h >> 8) / 16777216.f;
}

// Unsigned, because these are meant to wrap around: the time is one of the inputs.
float noise2(int32_t x, int32_t y) { return noise1(int32_t(uint32_t(x) * 7919u + uint32_t(y) * 104729u + 17u)); }

float drift1(float t, int32_t lane) {
  float f = floorf(t);
  uint32_t i = uint32_t(int32_t(f)) + uint32_t(lane) * 4096u;
  return lerpf(noise1(int32_t(i)), noise1(int32_t(i + 1)), ease(t - f));
}

void Canvas::clear(Rgb c) {
  for (int y = 0; y < kHeight; y++)
    for (int x = 0; x < kWidth; x++) px[y][x] = c, lit[y][x] = 0;
}

void Canvas::span(int x0, int x1, int y, Rgb c) {
  if (y < 0 || y >= kHeight) return;
  if (x0 < 0) x0 = 0;
  if (x1 >= kWidth) x1 = kWidth - 1;
  for (int x = x0; x <= x1; x++) px[y][x] = c, lit[y][x] = 0;
}

void Canvas::veil(int x0, int y0, int x1, int y1, float strength) {
  if (strength <= 0) return;
  for (int y = y0 - 3; y <= y1 + 3; y++)
    for (int x = x0 - 5; x <= x1 + 5; x++) {
      if (!inside(x, y)) continue;
      float ox = x < x0 ? (x0 - x) / 6.f : x > x1 ? (x - x1) / 6.f : 0;
      float oy = y < y0 ? (y0 - y) / 4.f : y > y1 ? (y - y1) / 4.f : 0;
      float a = strength * clampf(1.f - ox) * clampf(1.f - oy);
      px[y][x] = mix(px[y][x], scale({to8(luma(px[y][x]) * 255), to8(luma(px[y][x]) * 255), to8(luma(px[y][x]) * 300)}, 0.45f), a);
    }
}

void Canvas::sprite(const art::Sprite& s, int frame, int x, int y, const Look& look) {
  frame = ((frame % s.frames) + s.frames) % s.frames;
  const uint8_t* dots = s.dots + frame * s.width * s.height;
  int left = x - (look.flip ? s.width - 1 - s.ax : s.ax);
  int top = y - s.ay;
  int rows = look.rows > 0 && look.rows < s.height ? look.rows : s.height;
  Rgb inks[64];
  Rgb self[64];
  int count = s.inks > 63 ? 63 : s.inks;
  for (int i = 0; i < count; i++) {
    inks[i] = tint(hex(s.ink[i]), look.r, look.g, look.b);
    self[i] = scale(hex(s.ink[i]), look.glow);
  }
  for (int c = 0; c < s.width; c++) {
    int sx = left + (look.flip ? s.width - 1 - c : c);
    if (sx < 0 || sx >= kWidth) continue;
    int shift = 0;
    if (look.bend != 0.f) {
      float back = float(s.width - 1 - c) / float(s.width);  // art faces right
      float k = back <= look.stiff ? 0.f : (back - look.stiff) / (1.f - look.stiff);
      shift = int(lroundf(look.bend * k * sinf(look.phase - back * look.waves)));
    }
    for (int r = 0; r < rows; r++) {
      uint8_t d = dots[r * s.width + c];
      if (!d) continue;
      int sy = top + r + shift;
      if (sy < 0 || sy >= kHeight) continue;
      int ink = (d & 63) - 1;
      bool own = d & 64;
      Rgb c = own ? self[ink] : inks[ink];
      px[sy][sx] = look.alpha < 1.f ? mix(px[sy][sx], c, look.alpha) : c;
      lit[sy][sx] = own ? 255 : 0;
    }
  }
}

uint32_t next_code(const char*& p) {
  uint8_t a = uint8_t(*p);
  if (!a) return 0;
  p++;
  int more = a >= 0xF0 ? 3 : a >= 0xE0 ? 2 : a >= 0xC0 ? 1 : 0;
  uint32_t code = more == 3 ? a & 7u : more == 2 ? a & 15u : more == 1 ? a & 31u : a;
  while (more-- && (uint8_t(*p) & 0xC0) == 0x80) code = code << 6 | (uint8_t(*p++) & 63u);
  return code;
}

const art::Glyph* find_glyph(const art::Font& font, uint32_t code) {
  int lo = 0, hi = font.count - 1;
  while (lo <= hi) {
    int mid = (lo + hi) / 2;
    if (font.glyphs[mid].code == code) return &font.glyphs[mid];
    if (font.glyphs[mid].code < code) lo = mid + 1;
    else hi = mid - 1;
  }
  return nullptr;
}

namespace {
// Letters a font lacks: accents fall back to their base letter, then "?".
const art::Glyph* glyph_for(const art::Font& font, uint32_t code) {
  if (const art::Glyph* g = find_glyph(font, code)) return g;
  if (code >= 'a' && code <= 'z') {
    if (const art::Glyph* g = find_glyph(font, code - 32)) return g;
  }
  static const char kBase[] =
      "AAAAAAACEEEEIIIIDNOOOOOxOUUUUYPsaaaaaaaceeeeiiiidnooooo/ouuuuypy";
  if (code >= 0xC0 && code <= 0xFF) return glyph_for(font, uint32_t(uint8_t(kBase[code - 0xC0])));
  if (code == 0x2018 || code == 0x2019) return find_glyph(font, '\'');
  if (code == 0x201C || code == 0x201D) return find_glyph(font, '"');
  if (code == 0x2013 || code == 0x2014) return find_glyph(font, '-');
  return find_glyph(font, '?');
}
}  // namespace

int text_width(const art::Font& font, const char* p, int gap) {
  int w = 0;
  while (uint32_t code = next_code(p)) {
    if (const art::Glyph* g = glyph_for(font, code)) w += g->width + gap;
  }
  return w > 0 ? w - gap : 0;
}

int Canvas::text(const art::Font& font, int x, int y, const char* p, Rgb c, float alpha, int gap) {
  while (uint32_t code = next_code(p)) {
    const art::Glyph* g = glyph_for(font, code);
    if (!g) continue;
    if (x + g->width > clip0 && x < clip1) {
      for (int r = 0; r < font.height; r++)
        for (int k = 0; k < g->width; k++)
          if (g->rows[r] >> k & 1 && x + k >= clip0 && x + k < clip1 && inside(x + k, y + r)) {
            px[y + r][x + k] = mix(px[y + r][x + k], c, alpha);
            lit[y + r][x + k] = 255;
          }
    }
    x += g->width + gap;
  }
  return x;
}

void Canvas::shade_text(const art::Font& font, int x, int y, const char* p, float strength, int gap) {
  // Collect the ink first, then darken each neighbour once.
  static uint32_t ink[kHeight + 2][(kWidth + 2 + 31) / 32];
  for (auto& row : ink)
    for (auto& word : row) word = 0;
  auto mark = [&](int cx, int cy) {
    if (cx >= -1 && cx <= kWidth && cy >= -1 && cy <= kHeight) ink[cy + 1][(cx + 1) >> 5] |= 1u << ((cx + 1) & 31);
  };
  auto has = [&](int cx, int cy) {
    if (cx < -1 || cx > kWidth || cy < -1 || cy > kHeight) return false;
    return (ink[cy + 1][(cx + 1) >> 5] >> ((cx + 1) & 31) & 1) != 0;
  };
  int end = x;
  while (uint32_t code = next_code(p)) {
    const art::Glyph* g = glyph_for(font, code);
    if (!g) continue;
    for (int r = 0; r < font.height; r++)
      for (int k = 0; k < g->width; k++)
        if (g->rows[r] >> k & 1) mark(end + k, y + r);
    end += g->width + gap;
  }
  for (int sy = y - 1; sy <= y + font.height; sy++) {
    if (sy < 0 || sy >= kHeight) continue;
    for (int sx = x - 1; sx <= end; sx++) {
      if (sx < clip0 - 1 || sx > clip1 || sx < 0 || sx >= kWidth || has(sx, sy)) continue;
      bool side = has(sx - 1, sy) || has(sx + 1, sy) || has(sx, sy - 1) || has(sx, sy + 1);
      bool corner = has(sx - 1, sy - 1) || has(sx + 1, sy - 1) || has(sx - 1, sy + 1) || has(sx + 1, sy + 1);
      if (side || corner) px[sy][sx] = scale(px[sy][sx], 1.f - strength * (side ? 1.f : 0.6f));
    }
  }
}

}  // namespace drift
