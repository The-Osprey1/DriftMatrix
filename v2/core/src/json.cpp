#include "drift/json.h"

#include <cstring>
#include <initializer_list>

namespace drift {

namespace {

const char* blank(const char* p, const char* end) {
  while (p < end && (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r')) p++;
  return p;
}

bool digit(char c) { return c >= '0' && c <= '9'; }
int hex_digit(char c) {
  if (digit(c)) return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

// Each returns the place after what it read, or null.
const char* skip_string(const char* p, const char* end) {
  if (p >= end || *p != '"') return nullptr;
  for (p++; p < end; p++) {
    if (*p == '"') return p + 1;
    if (uint8_t(*p) < 0x20) return nullptr;
    if (*p == '\\') {
      if (++p >= end) return nullptr;
      if (*p == 'u') {
        for (int i = 1; i <= 4; i++)
          if (p + i >= end || hex_digit(p[i]) < 0) return nullptr;
        p += 4;
      } else if (!strchr("\"\\/bfnrt", *p) || !*p) {
        return nullptr;
      }
    }
  }
  return nullptr;
}

const char* skip_number(const char* p, const char* end) {
  if (p < end && *p == '-') p++;
  if (p >= end || !digit(*p)) return nullptr;
  if (*p == '0') p++;
  else while (p < end && digit(*p)) p++;
  if (p < end && *p == '.') {
    if (++p >= end || !digit(*p)) return nullptr;
    while (p < end && digit(*p)) p++;
  }
  if (p < end && (*p == 'e' || *p == 'E')) {
    p++;
    if (p < end && (*p == '+' || *p == '-')) p++;
    if (p >= end || !digit(*p)) return nullptr;
    while (p < end && digit(*p)) p++;
  }
  return p;
}

const char* skip_word(const char* p, const char* end) {
  for (const char* w : {"true", "false", "null"}) {
    size_t n = strlen(w);
    if (size_t(end - p) >= n && !strncmp(p, w, n)) return p + n;
  }
  return nullptr;
}

// Nesting is counted, not recursed into, so hostile input cannot use up the
// stack.
const char* skip_value(const char* p, const char* end) {
  constexpr int kDeep = 24;
  char open[kDeep];
  int depth = 0;
  p = blank(p, end);
  for (;;) {
    if (p >= end) return nullptr;
    if (*p == '{' || *p == '[') {
      if (depth == kDeep) return nullptr;
      char kind = open[depth++] = *p;
      p = blank(p + 1, end);
      if (p >= end) return nullptr;
      if (*p == (kind == '{' ? '}' : ']')) {
        p++;
        depth--;
      } else {
        if (kind == '{') {
          p = skip_string(p, end);
          if (!p) return nullptr;
          p = blank(p, end);
          if (p >= end || *p != ':') return nullptr;
          p = blank(p + 1, end);
        }
        continue;
      }
    } else if (*p == '"') {
      p = skip_string(p, end);
    } else if (*p == '-' || digit(*p)) {
      p = skip_number(p, end);
    } else {
      p = skip_word(p, end);
    }
    if (!p) return nullptr;
    // A value has just ended: close or continue what holds it.
    for (;;) {
      if (depth == 0) return p;
      p = blank(p, end);
      if (p >= end) return nullptr;
      char kind = open[depth - 1];
      if (*p == (kind == '{' ? '}' : ']')) {
        p++;
        depth--;
        continue;
      }
      if (*p != ',') return nullptr;
      p = blank(p + 1, end);
      if (kind == '{') {
        p = skip_string(p, end);
        if (!p) return nullptr;
        p = blank(p, end);
        if (p >= end || *p != ':') return nullptr;
        p = blank(p + 1, end);
      }
      break;
    }
  }
}

int put_utf8(uint32_t c, char* out) {
  if (c < 0x80) return out[0] = char(c), 1;
  if (c < 0x800) return out[0] = char(0xC0 | c >> 6), out[1] = char(0x80 | (c & 63)), 2;
  if (c < 0x10000) return out[0] = char(0xE0 | c >> 12), out[1] = char(0x80 | (c >> 6 & 63)), out[2] = char(0x80 | (c & 63)), 3;
  out[0] = char(0xF0 | c >> 18), out[1] = char(0x80 | (c >> 12 & 63)), out[2] = char(0x80 | (c >> 6 & 63)), out[3] = char(0x80 | (c & 63));
  return 4;
}

uint32_t hex4(const char* p) {
  uint32_t v = 0;
  for (int i = 0; i < 4; i++) v = v << 4 | uint32_t(hex_digit(p[i]));
  return v;
}

}  // namespace

Json Json::parse(const char* text, size_t size) {
  if (!text) return {};
  const char* end = text + size;
  const char* p = blank(text, end);
  const char* after = p < end ? skip_value(p, end) : nullptr;
  if (!after || blank(after, end) != end) return {};
  return Json(p, end);
}

Json Json::first() const {
  if (!is_object() && !is_array()) return {};
  const char* p = blank(p_ + 1, end_);
  if (*p == '}' || *p == ']') return {};
  if (*p_ == '{') p = blank(blank(skip_string(p, end_), end_) + 1, end_);
  return Json(p, end_);
}

Json Json::next() const {
  if (!ok()) return {};
  const char* p = blank(skip_value(p_, end_), end_);
  if (p >= end_ || *p != ',') return {};
  p = blank(p + 1, end_);
  if (*p == '"') {
    // A name and a colon mean this is an object's member.
    const char* q = blank(skip_string(p, end_), end_);
    if (q < end_ && *q == ':') p = blank(q + 1, end_);
  }
  return Json(p, end_);
}

Json Json::operator[](const char* key) const {
  if (!is_object()) return {};
  size_t n = strlen(key);
  const char* p = blank(p_ + 1, end_);
  while (*p == '"') {
    const char* q = skip_string(p, end_);
    bool hit = size_t(q - p) == n + 2 && !strncmp(p + 1, key, n);
    p = blank(blank(q, end_) + 1, end_);
    if (hit) return Json(p, end_);
    p = blank(skip_value(p, end_), end_);
    if (*p != ',') break;
    p = blank(p + 1, end_);
  }
  return {};
}

Json Json::at(int index) const {
  if (!is_array() || index < 0) return {};
  Json v = first();
  while (v.ok() && index-- > 0) v = v.next();
  return v;
}

double Json::number(double otherwise) const {
  if (!ok()) return otherwise;
  const char* p = p_;
  if (*p == '"') {
    p++;
    const char* after = skip_number(p, end_);
    if (!after || *after != '"') return otherwise;  // "12 apples" is not 12
  } else if (!is_number()) {
    return otherwise;
  }
  // By hand, because the standard reader needs the text to end in a zero and
  // follows the machine's language.
  bool minus = *p == '-';
  if (minus) p++;
  double v = 0;
  while (p < end_ && digit(*p)) v = v * 10 + (*p++ - '0');
  if (p < end_ && *p == '.') {
    double unit = 0.1;
    for (p++; p < end_ && digit(*p); p++, unit *= 0.1) v += (*p - '0') * unit;
  }
  if (p < end_ && (*p == 'e' || *p == 'E')) {
    p++;
    bool down = p < end_ && *p == '-';
    if (p < end_ && (*p == '-' || *p == '+')) p++;
    int e = 0;
    while (p < end_ && digit(*p)) e = e < 400 ? e * 10 + (*p - '0') : e, p++;
    while (e-- > 0) v = down ? v / 10 : v * 10;
  }
  return minus ? -v : v;
}

bool Json::truth(bool otherwise) const {
  if (!ok()) return otherwise;
  if (*p_ == 't') return true;
  if (*p_ == 'f') return false;
  return otherwise;
}

int Json::text(char* out, int size) const {
  if (size <= 0) return 0;
  out[0] = 0;
  if (!is_string()) return 0;
  int n = 0;
  for (const char* p = p_ + 1; *p != '"';) {
    char piece[4];
    int m = 0;
    if (*p == '\\') {
      p++;
      if (*p == 'u') {
        uint32_t c = hex4(p + 1);
        p += 5;
        if (c >= 0xD800 && c < 0xDC00 && p[0] == '\\' && p[1] == 'u') {
          uint32_t low = hex4(p + 2);
          if (low >= 0xDC00 && low < 0xE000) c = 0x10000 + ((c - 0xD800) << 10) + (low - 0xDC00), p += 6;
        }
        if (c >= 0xD800 && c < 0xE000) c = '?';
        if (c < 0x20) c = ' ';
        m = put_utf8(c, piece);
      } else {
        char c = *p++;
        piece[0] = c == 'n' || c == 't' || c == 'r' || c == 'b' || c == 'f' ? ' ' : c;
        m = 1;
      }
    } else {
      do piece[m++] = *p++;
      while (m < 4 && (uint8_t(*p) & 0xC0) == 0x80);
    }
    if (n + m >= size) break;
    memcpy(out + n, piece, size_t(m));
    n += m;
  }
  out[n] = 0;
  return n;
}

bool Json::is(const char* word) const {
  if (!is_string()) return false;
  size_t n = strlen(word);
  const char* after = skip_string(p_, end_);
  return size_t(after - p_) == n + 2 && !strncmp(p_ + 1, word, n);
}

}  // namespace drift
