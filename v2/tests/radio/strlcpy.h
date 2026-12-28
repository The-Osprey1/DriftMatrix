// The device's C library has strlcpy. This is for computers that do not.
#pragma once
#ifdef __cplusplus
#include <cstring>
inline size_t copy_text(char* to, const char* from, size_t size) {
  size_t n = strlen(from);
  if (size) {
    size_t k = n < size ? n : size - 1;
    memcpy(to, from, k);
    to[k] = 0;
  }
  return n;
}
#define strlcpy copy_text
#endif
