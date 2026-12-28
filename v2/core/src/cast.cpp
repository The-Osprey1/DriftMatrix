#include "drift/cast.h"

#include "art.h"

namespace drift {

Visit visit(double life, int kind, float every, float lasts, float chance) {
  Visit v;
  double shifted = life + noise1(kind * 131) * every;
  int32_t slot = int32_t(floor(shifted / every));
  v.seed = int32_t(uint32_t(slot) * 64u + uint32_t(kind));  // may wrap around
  if (noise2(slot, kind) >= chance) return v;
  float room = every - lasts;
  float into = float(shifted - double(slot) * every) - noise2(slot, kind + 500) * (room > 0 ? room : 0);
  if (into < 0 || into > lasts) return v;
  v.on = true;
  v.p = into / lasts;
  v.left = noise2(slot, kind + 900) > 0.5f;
  return v;
}

namespace {

float across(const Visit& v, float half) {
  float from = -half, to = kWidth + half;
  return v.left ? lerpf(to, from, v.p) : lerpf(from, to, v.p);
}

int beat(const Conditions& k, float fps, int seed) { return int(floorf(k.t * fps + noise1(seed) * 8.f)); }

void swim(Scene& s, const art::Sprite& a, int frame, float x, float wy, bool left, float alpha = 1.f) {
  Look look;
  look.flip = left;
  look.alpha = alpha;
  s.c.sprite(a, frame, int(floorf(x)), s.screen(wy), look);
}

void stand(Scene& s, const art::Sprite& a, int frame, int x, int from, bool flip = false) {
  int wy = ground(x, from);
  if (wy - s.top - a.height > kHeight || wy < s.top) return;
  Look look;
  look.flip = flip;
  s.c.sprite(a, frame, x, wy - s.top, look);
}

void bubbles(Scene& s, float x, float wy, int seed, float rate, float rise) {
  const Conditions& k = s.k;
  for (int i = 0; i < 3; i++) {
    float cycle = rate + 1.7f * noise2(seed, i);
    float f = fmodf(k.t + noise2(seed, i + 7) * cycle, cycle);
    float up = f * 7.f;
    if (up > rise) continue;
    int bx = int(x + sinf(f * 2.4f + i) * 1.4f), y = s.screen(wy - up);
    if (s.c.inside(bx, y)) s.c.over(bx, y, hex(0xD9FFF6), 0.62f), s.c.lit[y][bx] = 255;
  }
}

void splash(Scene& s, float x, float age) {
  if (age < 0 || age > 0.9f) return;
  for (int i = 0; i < 12; i++) {
    float vx = (noise2(i, 41) - 0.5f) * 20.f, vy = 9.f + 11.f * noise2(i, 42);
    float px = x + vx * age, py = -1.f - vy * age + 21.f * age * age;
    if (py > 1) continue;
    s.c.over(int(px), s.screen(py), hex(0xF2FFFA), 0.9f - 0.6f * age);
  }
}

// A shoal: a leader on a slow figure of eight and followers that cut corners.
void shoal(Scene& s, const art::Sprite& a, int count, float cx, float cy, float wide, float tall, float rate, int seed) {
  const Conditions& k = s.k;
  for (int i = 0; i < count; i++) {
    float lag = k.t * rate - i * 0.055f - noise2(i, seed) * 0.35f;
    float x = cx + wide * sinf(lag) + (noise2(i, seed + 1) - 0.5f) * 15.f;
    float y = cy + tall * sinf(lag * 2.f + 0.6f) + (noise2(i, seed + 2) - 0.5f) * 8.f + sinf(k.t * 1.3f + i) * 0.7f;
    float vx = cosf(lag);
    if (x < -6 || x > kWidth + 6) continue;
    swim(s, a, beat(k, 5.f, i), x, y, vx < 0);
  }
}

}  // namespace

void cast_sky(Scene& s, const Mood&) {
  const Conditions& k = s.k;
  if (s.top > 0 || s.top < -96) return;
  if (k.day > 0.35f && !k.storm) {
    for (int i = 0; i < 3; i++) {
      Visit v = visit(k.life, 10 + i, 70, 34, 0.55f);
      if (!v.on) continue;
      float x = across(v, 8), y = -15.f - noise1(v.seed) * 8.f + 1.6f * sinf(v.p * 14.f);
      Look look;
      look.flip = v.left;
      look.r = look.g = look.b = 0.62f + 0.38f * k.day;
      // Two beats, then a glide.
      static const uint8_t kFlap[] = {0, 1, 2, 1, 0, 1, 2, 1, 1, 1, 1, 1};
      s.c.sprite(art::gull, kFlap[beat(k, 7.f, v.seed) % 12], int(x), s.screen(y), look);
    }
  }
  Visit high = visit(k.life, 14, 150, 46, 0.6f);
  if (high.on && k.day > 0.3f) {
    float x = across(high, 14), y = -62.f + 5.f * sinf(high.p * 9.f);
    Look look;
    look.flip = high.left;
    int f = beat(k, 7.f, 3) % 30;
    if (f < 12) s.c.sprite(art::osprey, f % art::osprey.frames, int(x), s.screen(y), look);
    else s.c.sprite(art::osprey_glide, 0, int(x), s.screen(y), look);
  }
}

void cast_courier(Scene& s, float t) {
  if (t < 0 || t > kCourierTime || s.top > 2 || s.top < -48) return;
  const Conditions& k = s.k;
  // In from the left, a dip to the water where the letter falls, and away
  // behind the lighthouse.
  float p = t / kCourierTime;
  float x = lerpf(-14, 142, p);
  float y = -11.f + 6.5f * sinf(kPi * ramp(p, 0.10f, 0.85f)) - 5.f * ramp(p, 0.7f, 1.f);
  Look look;
  look.r = look.g = 0.55f + 0.45f * k.day;
  look.b = 0.66f + 0.34f * k.day;
  bool has_letter = p < 0.47f;
  s.c.sprite(has_letter ? art::osprey_carry : art::osprey, beat(k, 8.5f, 1), int(x), s.screen(y), look);
  if (!has_letter && p < 0.62f) {
    float f = (p - 0.47f) * kCourierTime;
    float lx = lerpf(-14, 142, 0.47f) + 6.f * f, ly = -3.5f + 9.f * f * f;
    int yy = s.screen(ly);
    Rgb c = hex(0xFFF3D0);
    for (int dx = 0; dx < 3; dx++)
      for (int dy = 0; dy < 2; dy++) s.c.set(int(lx) + dx, yy + dy, dy && dx == 1 ? hex(0xD9A25C) : c);
  }
  splash(s, 62.f, (p - 0.585f) * kCourierTime);
}

void paint_boat(Scene& s, float x, bool lamp) {
  const Conditions& k = s.k;
  if (x < -14 || x > kWidth + 14) return;
  Look look;
  float amb = 0.40f + 0.60f * k.day;
  look.r = amb * (1 + 0.15f * k.gold);
  look.g = amb;
  look.b = amb * 1.08f;
  float y = -1.4f - k.tide + 0.6f * sinf(k.t * 1.1f);
  int sy = s.screen(y);
  s.c.sprite(art::sailboat, beat(k, 0.7f, 2), int(x), sy, look);
  if (lamp || k.day < 0.4f) {
    s.c.glow(int(x) + 7, sy - 3, hex(0xFFD27A));
    s.c.light(int(x) + 8, sy - 3, hex(0xFFB04A), 0.35f);
    s.c.light(int(x) + 7, sy - 4, hex(0xFFB04A), 0.35f);
  }
}

void paint_bottle(Scene& s, float x) {
  float h = s.surface(x);
  float slope = s.surface(x + 4) - s.surface(x - 4);
  Look look;
  look.r = look.g = look.b = 0.55f + 0.45f * s.k.day;
  s.c.sprite(art::bottle, slope > 0 ? 1 : 0, int(x), s.screen(h), look);
}

void cast_sea(Scene& s, const Mood& mood) {
  const Conditions& k = s.k;
  if (s.top > 8 || s.top < -48) return;
  if (mood.boat >= 0) paint_boat(s, lerpf(-16, 74, mood.boat), true);
  if (k.day > 0.25f && !k.storm && mood.boat < 0) {
    Visit v = visit(k.life, 20, 95, 5.4f, 0.55f);
    if (v.on) {
      // Three leaps across the bay.
      float hop = v.p * 3.f;
      int n = int(hop);
      float f = hop - n;
      float from = 24.f + n * 21.f, x = v.left ? 100.f - (from + 15.f * f) : from + 15.f * f;
      float y = 6.f - 4.f * 13.5f * f * (1 - f);
      int pose = f < 0.36f ? 0 : f < 0.64f ? 1 : 2;
      Look look;
      look.flip = v.left;
      float amb = 0.5f + 0.5f * k.day;
      look.r = amb * (1 + 0.12f * k.gold), look.g = amb, look.b = amb;
      s.c.sprite(art::dolphin_leap, pose, int(x), s.screen(y), look);
      float enter = v.left ? 100.f - (from + 14.f) : from + 14.f, leave = v.left ? 100.f - (from + 1.5f) : from + 1.5f;
      splash(s, leave, (f - 0.08f) * 1.8f);
      splash(s, enter, (f - 0.86f) * 1.8f);
    }
  }
  if (mood.note) paint_bottle(s, 58 + 5.f * sinf(k.t * 0.05f));
}

void cast_far(Scene& s, const Mood&) {
  const Conditions& k = s.k;
  if (s.top + kHeight < 6) return;
  // The whale is the rarest sight: a few passes a day, in the open water
  // between the reef and the abyss.
  Visit w = visit(k.life, 30, 420, 34, 0.35f);
  if (w.on) {
    float x = across(w, 34), y = 89.f + 2.5f * sinf(w.p * 8.f) - 26.f * (noise1(w.seed) > 0.6f);
    swim(s, art::whale, beat(k, 3.f, 1), x, y, w.left);
    if (s.screen(y) > -16 && s.screen(y) < kHeight + 16) s.lamp(x, y, 40, 0.20f, hex(0x7FB4E8));
  }
  Visit m = visit(k.life, 31, 110, 26, 0.6f);
  if (m.on) {
    float x = across(m, 20), y = 24.f + 4.f * sinf(m.p * 7.f + 6.28f * noise1(m.seed));
    swim(s, art::manta, beat(k, 4.5f, m.seed), x, y, m.left);
  }
}

void cast_reef(Scene& s, const Mood& mood) {
  const Conditions& k = s.k;
  if (s.top + kHeight < 8 || s.top > 62) return;
  int wave = beat(k, 2.4f, 0);
  // The garden. The left ledge stays low, because the time stands above it;
  // the tall things grow on the right.
  stand(s, art::coral_soft, 0, 5, 30);
  stand(s, art::coral_brain, 0, 15, 30);
  stand(s, art::coral_table, 0, 45, 30);
  stand(s, art::anemone, wave, 33, 30);
  stand(s, art::starfish, 0, 24, 30);
  stand(s, art::kelp_a, wave + 2, 124, 30, true);
  stand(s, art::kelp_b, wave, 118, 30, true);
  stand(s, art::coral_fan, 0, 111, 30);
  stand(s, art::coral_tube, 0, 121, 30);
  stand(s, art::coral_stag, 0, 104, 30);
  // Lower ledges.
  stand(s, art::rock_b, 0, 21, 58);
  stand(s, art::coral_fan, 0, 14, 58, true);
  stand(s, art::coral_soft, 0, 112, 50);
  stand(s, art::grass_a, wave % 3, 29, 58);
  stand(s, art::grass_a, (wave + 1) % 3, 121, 50, true);

  // A crab keeps the ledge tidy.
  float walk = fmodf(k.t * 0.055f, 2.f);
  float cx = walk < 1 ? lerpf(8, 25, ease(walk)) : lerpf(25, 8, ease(walk - 1));
  bool moving = fabsf(fmodf(walk, 1.f) - 0.5f) < 0.42f;
  stand(s, art::crab, moving ? beat(k, 5.f, 4) : 0, int(cx), 30);

  // One clownfish keeps the anemone, the other likes the open water beside it.
  float home = k.t * 0.55f, out = k.t * 0.31f;
  swim(s, art::clownfish, beat(k, 6.f, 0), 35 + 6.f * sinf(home), 31.f + 1.2f * sinf(home * 1.7f), cosf(home) < 0);
  swim(s, art::clownfish, beat(k, 6.f, 1), 69 + 14.f * sinf(out), 39.f + 2.2f * sinf(out * 2.3f), cosf(out) < 0);
  shoal(s, art::silverling, k.day > 0.3f ? 14 : 7, 72, 22, 34, 5, 0.16f, 51);
  swim(s, art::seahorse, beat(k, 7.f, 2), 93 + 1.5f * sinf(k.t * 0.31f), 29 + 1.8f * sinf(k.t * 0.5f), true);

  Visit pass = visit(k.life, 40, 46, 24, 0.8f);
  if (pass.on) {
    float x = across(pass, 8), y = 21.f + noise1(pass.seed) * 9.f + 2.f * sinf(pass.p * 11.f);
    const art::Sprite& a = pass.seed & 64 ? art::bluetang : art::butterflyfish;
    swim(s, a, beat(k, 6.f, 5), x, y, pass.left);
    swim(s, a, beat(k, 6.f, 9), x + (pass.left ? 11 : -11), y + 4, pass.left);
  }
  Visit turtle = visit(k.life, 41, 88, 40, 0.75f);
  if (turtle.on) {
    float x = across(turtle, 14), y = 25.f + 4.f * sinf(turtle.p * 6.f + 6.28f * noise1(turtle.seed));
    // Four strokes, then a glide.
    int f = beat(k, 4.f, 6) % 26;
    swim(s, art::turtle, f < 16 ? f % 4 : 0, x, y, turtle.left);
    if (turtle.p > 0.3f && turtle.p < 0.8f) bubbles(s, x + (turtle.left ? -11 : 11), y - 2, 3, 4.f, 14);
  }
  if (k.day > 0.3f) {
    Visit lion = visit(k.life, 42, 130, 15, 0.45f);
    if (lion.on) {
      float x = across(lion, 16), y = 26.f - 9.f * sinf(lion.p * 6.3f);
      swim(s, art::sealion, beat(k, 6.f, 7), x, y, lion.left);
      bubbles(s, x, y - 3, 8, 1.6f, 12);
    }
    Visit pod = visit(k.life, 43, 140, 13, 0.45f);
    if (pod.on) {
      float x = across(pod, 30);
      for (int i = 0; i < 2; i++)
        swim(s, art::dolphin, beat(k, 6.f, i), x + (pod.left ? 19 : -19) * i, 20.f + 6.f * i + 3.f * sinf(pod.p * 9.f + i), pod.left);
    }
  }
  (void)mood;
}

void cast_deep(Scene& s, const Mood& mood) {
  const Conditions& k = s.k;
  if (s.top + kHeight < 44) return;
  // Moon jellies climb a little with every pulse and sink between them.
  for (int i = 0; i < 3; i++) {
    float cycle = 58.f + 17.f * i;
    float p = fmodf(k.t / cycle + noise2(i, 61), 1.f);
    float pulse = k.t * 0.62f + i * 1.7f;
    float beat_f = pulse - floorf(pulse);
    int f = int(beat_f * 6.f);
    float x = 40.f + 18.f * i + 6.f * sinf(k.t * 0.09f + i * 2.f);
    float push = beat_f < 0.65f ? ease(ramp(beat_f, 0.3f, 0.65f)) : 1 - ramp(beat_f, 0.65f, 1.f);
    float y = lerpf(100, 46, p) - 1.6f * push;
    float alpha = 0.88f * ramp(p, 0, 0.10f) * (1 - ramp(p, 0.90f, 1.f));
    swim(s, art::moonjelly, f, x, y, false, alpha);
    s.lamp(x, y - 3, 13, 0.34f * alpha, i & 1 ? hex(0xFF8AD8) : hex(0x9A8CFF));
  }
  // The floor.
  stand(s, art::vent_b, 0, 87, 96);
  stand(s, art::vent_a, 0, 99, 96);
  stand(s, art::anchor_old, 0, 27, 96);
  stand(s, art::rock_a, 0, 114, 96);
  stand(s, art::grass_a, beat(k, 2.2f, 6) % 3, 108, 96);
  stand(s, art::chest, mood.treasure > 0 ? beat(k, 0.6f, 3) : 0, 50, 96);
  if (mood.treasure > 0) {
    int gy = ground(50, 96);
    s.lamp(50, gy - 6.f, 9.f + 2.f * mood.treasure, 0.45f, hex(0xFFC64A));
    // A glint, now here, now there.
    int spark = beat(k, 9.f, 4), at = spark / 18;
    if (spark % 18 < 3) swim(s, art::glint, spark % 18, 45 + int(noise2(at, 71) * 11), gy - 6 - int(noise2(at, 72) * 3), false);
  }
  int ay = ground(99, 96), by = ground(87, 96);
  paint_smoke(s, 99, ay - art::vent_a.height + 1.f, mood.vents, 5);
  paint_smoke(s, 87, by - art::vent_b.height + 1.f, mood.vents * 0.6f, 9);

  // The octopus sits by its chest and gets livelier when there is company.
  int oy = ground(70, 96) - 8;
  swim(s, art::octopus, beat(k, 3.f + 2.5f * mood.company, 0), 70, oy, false);
  s.lamp(70, oy, 12, 0.22f + 0.16f * mood.company, hex(0xFFB49A));
  // The angler comes out of its hole with the lamp first.
  Visit a = visit(k.life, 50, 75, 38, 0.7f);
  if (a.on) {
    float out = ramp(a.p, 0, 0.25f) * (1 - ramp(a.p, 0.75f, 1.f));
    float x = lerpf(134, 84, out), y = 87.f + 1.8f * sinf(k.t * 0.5f);
    int f = beat(k, 3.f, 1);
    bool left = a.p < 0.72f;
    swim(s, art::anglerfish, f, x, y, left);
    // Where each drawing holds its lamp.
    static const float kLure[][2] = {{10.5f, -4.5f}, {10.5f, -3.5f}, {9.5f, -4.5f}, {9.5f, -5.5f}};
    const float* lure = kLure[f % 4];
    s.lamp(floorf(x) + (left ? -lure[0] : lure[0]), y + lure[1], 17, 0.85f + 0.12f * sinf(k.t * 3.1f), hex(0x7CFFD8));
  }
  for (int i = 0; i < 4; i++) {
    float t = k.t * (0.10f + 0.02f * i) + i * 1.9f;
    float x = 62 + 40.f * sinf(t), y = 72 + 6.f * i + 3.f * sinf(t * 2.3f);
    swim(s, art::lanternfish, beat(k, 4.f, i), x, y, cosf(t) < 0);
    s.lamp(x, y, 6, 0.28f, hex(0x5AD8FF));
  }
  // Bobbin. Peeks round the rock, stares, and hides if it is watched too long.
  Visit b = visit(k.life, 51, 60, 26, 0.55f);
  if (b.on) {
    float out = ramp(b.p, 0, 0.18f) * (1 - ramp(b.p, 0.86f, 0.95f));
    float x = lerpf(2, 34, out * (0.6f + 0.4f * ramp(b.p, 0.35f, 0.55f))), y = 80.f + 1.4f * sinf(k.t * 1.1f);
    int blink = int(k.t * 7.f) % 31;
    int f = blink == 0 || blink == 2 ? 1 : blink == 1 ? 2 : (b.p > 0.82f ? 3 : 0);
    swim(s, art::bobbin, f, x, y, b.p > 0.86f);
    s.lamp(x, y, 12, 0.5f, hex(0xFFC98A));
  }
}

}  // namespace drift
