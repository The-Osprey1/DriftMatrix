// Everything below the surface: the canyon walls, the reef on its ledges, the
// open water between them, and the abyss with its vents.
#include "art.h"
#include "drift/world.h"

namespace drift {

namespace {

struct Edge {
  int16_t row, x;
};

// How far the left wall reaches into the window, row by row. Two dots of rock
// overhang wherever the wall falls away beneath a ledge.
constexpr Edge kLeft[] = {{36, 47}, {39, 49}, {42, 44}, {46, 33}, {50, 25}, {58, 19}, {62, 27}, {64, 28},
                          {68, 20}, {74, 13}, {82, 9},  {87, 18}, {89, 19}, {93, 12}, {100, 10}, {110, 16}};
constexpr Edge kRight[] = {{39, 27}, {42, 29}, {45, 25}, {50, 17}, {55, 21}, {57, 22}, {61, 14}, {70, 9},
                           {76, 17}, {78, 18}, {82, 11}, {92, 7},  {99, 9},  {110, 14}};

template <int N>
float reach(const Edge (&edge)[N], float row) {
  if (row < edge[0].row) return -1.f;
  for (int i = 1; i < N; i++)
    if (row < edge[i].row)
      return lerpf(edge[i - 1].x, edge[i].x, (row - edge[i - 1].row) / float(edge[i].row - edge[i - 1].row));
  return edge[N - 1].x;
}

// Ledges are not billiard tables.
float bump(int x) { return 1.6f * drift1(x / 9.f, 21) + 0.7f * drift1(x / 4.f, 22); }

bool carve(int x, int wy) {
  if (wy >= kFloor - 5 + int(bump(x + 300) * 1.3f)) return true;
  float row = wy - bump(x);
  float jag = 2.2f * drift1(wy / 3.f, 23) - 1.1f;
  if (x < reach(kLeft, row) + jag) return true;
  float right = reach(kRight, row);
  return right > 0 && kWidth - 1 - x < right + jag;
}

// The walls never change, so they are carved once and then only read.
constexpr int kRockTop = 28, kRockRows = 88;
bool solid(int x, int wy) {
  static uint32_t rock[kRockRows][kWidth / 32];
  static bool carved = false;
  if (!carved) {
    for (int r = 0; r < kRockRows; r++)
      for (int c = 0; c < kWidth; c++)
        if (carve(c, r + kRockTop)) rock[r][c >> 5] |= 1u << (c & 31);
    carved = true;
  }
  if (wy < kRockTop) return false;
  if (wy >= kRockTop + kRockRows) return true;
  x = x < 0 ? 0 : x >= kWidth ? kWidth - 1 : x;
  return rock[wy - kRockTop][x >> 5] >> (x & 31) & 1;
}

// Distant pinnacles, drawn once by hand as heights and moved against the
// camera so the water has room in it.
constexpr uint8_t kPeaks[2][32] = {
    {3, 4, 6, 9, 14, 19, 21, 20, 14, 8, 5, 4, 3, 3, 4, 5, 7, 8, 7, 5, 4, 6, 10, 15, 17, 16, 11, 7, 5, 4, 3, 3},
    {9, 7, 5, 4, 4, 5, 6, 8, 12, 17, 24, 27, 26, 19, 12, 9, 7, 6, 5, 6, 9, 13, 14, 12, 8, 6, 6, 9, 14, 18, 17, 12}};

float peak(int layer, float x) {
  int i = int(floorf(x / 4.f));
  return lerpf(kPeaks[layer][i & 31], kPeaks[layer][(i + 1) & 31], ease(x / 4.f - i));
}

}  // namespace

int ground(int x, int from) {
  for (int wy = from; wy < kFloor + 4; wy++)
    if (solid(x, wy)) return wy;
  return kFloor;
}

void paint_far_rock(Scene& s) {
  const Conditions& k = s.k;
  if (s.top + kHeight < 20) return;
  // The water behind, and the darker water the rock is made of, by row.
  Rgb behind[kHeight], rock[kHeight], rim[kHeight];
  for (int y = 0; y < kHeight; y++) {
    float depth = float(y + s.top) + k.tide;
    behind[y] = water_colour(k, depth < 0 ? 0 : depth);
    rock[y] = scale(water_colour(k, depth + 26 < 0 ? 0 : depth + 26), 0.9f);
    rim[y] = water_colour(k, depth - 6 < 0 ? 0 : depth - 6);
  }
  // Each layer stands on the reef's horizon and again on the abyssal plain.
  for (int layer = 0; layer < 2; layer++) {
    float slide = 0.55f + 0.20f * layer;  // how much it moves with the camera
    float shift = layer ? 38.f : 0.f;
    for (int stand = 0; stand < 2; stand++) {
      float home = stand ? kPlaceRow[4] : kPlaceRow[3];
      float foot = 31.f - (s.cam - home) * slide;  // screen row of the foot
      if (foot < 2 || foot > kHeight + 26) continue;
      for (int x = 0; x < kWidth; x++) {
        int top = int(foot - peak(layer, x + shift + stand * 57.f));
        for (int y = top < 0 ? 0 : top; y < kHeight && y <= foot; y++) {
          float depth = float(y + s.top) + k.tide;
          // The feet dissolve, so the layers never end in a hard line.
          float solidity = (layer ? 0.42f : 0.26f) * (1 - ramp(float(y), foot - 9.f, foot));
          Rgb c = mix(behind[y], rock[y], solidity);
          if (y == top) c = mix(c, rim[y], 0.9f * solidity);
          if (depth > 6) s.c.px[y][x] = c, s.c.lit[y][x] = 255;
        }
      }
    }
  }
}

void paint_canyon(Scene& s) {
  const Conditions& k = s.k;
  if (s.top + kHeight < 32) return;
  const uint8_t* tile = art::stone.dots;
  float sun = k.day * (1 - 0.6f * k.cloud) + 0.35f * k.gold;
  for (int x = 0; x < kWidth; x++) {
    int air = 0;  // rows since open water, going down
    for (int y = -4; y < kHeight; y++) {
      int wy = y + s.top;
      bool rock = solid(x, wy);
      air = rock ? air + 1 : 0;
      if (!rock || y < 0) continue;
      float deep = ramp(float(wy), 56, 88);
      Rgb c;
      if (air <= 2) {
        // Sand lies on the ledges, silt on the floor of the deep.
        static const uint32_t kSand[2] = {0xFFE9B4, 0xE0BC84};
        static const uint32_t kSilt[2] = {0x9FB4CC, 0x74889F};
        c = mix(hex(kSand[air - 1]), hex(kSilt[air - 1]), deep);
        if (noise2(x, wy) > 0.80f) c = scale(c, 0.84f);
        if (air == 1 && sun > 0.05f && wy < 60) {
          // Sunlight focused by the waves, wandering over the sand.
          float net = sinf(x * 0.55f + k.t * 0.9f) + sinf(x * 0.31f - k.t * 0.63f + 1.f);
          if (net > 0.95f) c = plus(c, scale(hex(0xFFFFFF), 0.55f * sun));
        }
      } else {
        int ink = tile[(wy & 15) * 32 + ((x + (wy >> 4) * 11) & 31)] - 1;
        c = hex(art::stone.ink[ink]);
        if (air == 3) c = scale(c, 0.62f);
        // The face that looks into the open water catches its light.
        bool face = !solid(x + 1, wy) || !solid(x - 1, wy);
        if (face) c = mix(c, hex(0xC5D3DC), 0.55f);
        else if (air > 9) c = scale(c, 0.78f);
        if (wy < 58 && noise2(x >> 1, wy >> 1) > 0.80f) c = mix(c, hex(0x6FA35A), 0.55f);  // weed
      }
      s.c.px[y][x] = c;
      s.c.lit[y][x] = 0;
    }
  }
}

void paint_specks(Scene& s) {
  // What drifts in the water: bright motes near the sun, marine snow below it,
  // and now and then a spark from something alive.
  const Conditions& k = s.k;
  if (s.top + kHeight < 4) return;
  for (int i = 0; i < 46; i++) {
    float near_us = 0.35f + 0.65f * noise2(i, 91);
    float x = fmodf(noise2(i, 92) * 140.f + k.t * (0.7f + near_us) + 3.f * sinf(k.t * 0.23f + i), 140.f) - 6.f;
    float row = fmodf(noise2(i, 93) * 40.f + k.t * (0.35f + 0.5f * near_us) - s.cam * near_us + 4000.f, 40.f) - 4.f;
    int y = int(row), wy = y + s.top;
    if (wy < 5) continue;
    float deep = ramp(float(wy), 30, 70);
    float a = (0.10f + 0.24f * near_us) * (0.55f + 0.45f * deep) * (0.35f + 0.65f * (deep > k.day ? deep : k.day));
    Rgb c = mix(hex(0xBFF2E6), hex(0x9DB8D8), deep);
    if (s.c.inside(int(x), y) && s.c.lit[y][int(x)] == 255) s.c.light(int(x), y, c, a);
  }
  if (s.top + kHeight > 66) {
    for (int i = 0; i < 7; i++) {
      float cycle = 7.f + 5.f * noise2(i, 94);
      float at = k.t / cycle + noise2(i, 95);
      int turn = int(at);
      float f = (at - turn) * cycle;
      if (f > 1.6f) continue;
      int x = int(noise2(i + turn * 7, 96) * kWidth);
      int wy = 66 + int(noise2(i + turn * 7, 97) * 36);
      float a = f < 0.2f ? f / 0.2f : 1 - (f - 0.2f) / 1.4f;
      Rgb c = i % 3 ? hex(0x4FF0E0) : hex(0x7FA8FF);
      int y = wy - s.top;
      if (!s.c.inside(x, y) || s.c.lit[y][x] != 255) continue;
      s.c.light(x, y, c, a);
      s.c.light(x + 1, y, c, a * 0.25f);
      s.c.light(x - 1, y, c, a * 0.25f);
      s.lamp(x + 0.5f, wy + 0.5f, 5, 0.35f * a, c);
    }
  }
}

void paint_smoke(Scene& s, float x, float wy, float heat, int seed) {
  // Black smoke is dark, so it is drawn as what it hides and what lights it:
  // warm at the mouth, cooling to slate as it climbs and leans.
  const Conditions& k = s.k;
  int puffs = int(8 + 16 * heat);
  for (int i = 0; i < puffs; i++) {
    float speed = 3.0f + 3.0f * heat + 1.5f * noise2(i, seed);
    float tall = 15.f + 15.f * heat;
    float up = fmodf(noise2(i, seed + 1) * tall + k.t * speed, tall);
    float f = up / tall;
    float px = x + sinf(up * 0.33f + k.t * 0.6f + i) * (0.5f + 2.4f * f) + f * f * 6.f;
    int y = int(wy - up) - s.top, cx = int(px);
    Rgb c = f < 0.12f ? hex(0xFFB35A) : f < 0.26f ? hex(0xA8583C) : mix(hex(0x5A6078), hex(0x2C3550), f);
    float a = (f < 0.26f ? 0.9f : 0.75f * (1 - f)) * (0.6f + 0.4f * heat);
    int fat = f > 0.35f ? 2 : 1;
    for (int dx = 0; dx < fat; dx++)
      for (int dy = 0; dy < fat; dy++)
        if (s.c.inside(cx + dx, y + dy) && bayer(cx + dx, y + dy) < a + 0.15f) {
          s.c.px[y + dy][cx + dx] = mix(s.c.px[y + dy][cx + dx], c, a);
          s.c.lit[y + dy][cx + dx] = 255;
        }
  }
  float beat = 0.85f + 0.15f * sinf(k.t * 2.1f + seed);
  s.lamp(x, wy, 17, (0.55f + 0.5f * heat) * beat, hex(0xFF7A3A));
}

}  // namespace drift
