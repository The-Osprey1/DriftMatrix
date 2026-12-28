// Writes JSON into a buffer of fixed size. Text that does not fit is cut and
// `ok` turns false; nothing is ever written past the end.
#pragma once
#include <cstdarg>
#include <cstdint>
#include <cstdio>

struct Writer {
  char* at;
  char* end;
  bool ok = true;

  Writer(char* to, size_t size) : at(to), end(to + size) { *at = 0; }

  __attribute__((format(printf, 2, 3))) void put(const char* format, ...) {
    va_list args;
    va_start(args, format);
    int n = vsnprintf(at, end - at, format, args);
    va_end(args);
    if (n < 0 || n >= end - at) ok = false, at = end - 1;
    else at += n;
  }

  // A string in quotes.
  void text(const char* s) {
    put("\"");
    for (; *s && ok; s++) {
      if (*s == '"' || *s == '\\') put("\\%c", *s);
      else if (uint8_t(*s) < 0x20) put("\\u%04x", *s);
      else put("%c", *s);
    }
    put("\"");
  }

  static const char* truth(bool b) { return b ? "true" : "false"; }
};
