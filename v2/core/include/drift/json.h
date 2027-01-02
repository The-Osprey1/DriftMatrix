// Reads JSON where it lies: no copies, no heap. `Json::parse` checks the whole
// text first, so everything after that can walk it without fear.
#pragma once
#include <cstddef>
#include <cstdint>

namespace drift {

class Json {
 public:
  Json() = default;
  // An invalid value when the text is not one complete JSON value.
  static Json parse(const char* text, size_t size);

  bool ok() const { return p_ != nullptr; }
  bool is_object() const { return ok() && *p_ == '{'; }
  bool is_array() const { return ok() && *p_ == '['; }
  bool is_string() const { return ok() && *p_ == '"'; }
  bool is_number() const { return ok() && (*p_ == '-' || (*p_ >= '0' && *p_ <= '9')); }
  bool is_null() const { return ok() && *p_ == 'n'; }

  Json operator[](const char* key) const;  // invalid when missing
  Json at(int index) const;                // invalid past the end
  // Walk an array or object: for (Json v = a.first(); v.ok(); v = v.next())
  Json first() const;
  Json next() const;

  double number(double otherwise = 0) const;  // also reads "4.5" in quotes
  bool truth(bool otherwise = false) const;
  // Copies a string as UTF-8, whole characters only; returns its length.
  int text(char* out, int size) const;
  bool is(const char* word) const;         // a string equal to word

 private:
  Json(const char* p, const char* end) : p_(p), end_(end) {}
  const char* p_ = nullptr;
  const char* end_ = nullptr;
};

}  // namespace drift
