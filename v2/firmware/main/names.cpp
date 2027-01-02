#include "names.h"

#include <atomic>
#include <cctype>
#include <cstdio>
#include <cstring>

#include "config.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/inet.h"
#include "lwip/sockets.h"
#include "wifi.h"

// Only what is needed of multicast DNS (RFC 6762): one name, one address. It
// does not first ask whether the name is free, so two displays in one home
// need two names, which the settings allow.

namespace names {

namespace {

constexpr uint16_t kMulticastPort = 5353;
constexpr int kTypeA = 1, kTypeAaaa = 28, kTypeNoOther = 47, kTypeAny = 255;

std::atomic<bool> address_is_new{false}, catching{false};

struct Packet {
  uint8_t b[512];
  int size = 0;
  void byte(int v) { if (size < int(sizeof b)) b[size++] = uint8_t(v); }
  void two(int v) { byte(v >> 8), byte(v); }
  void four(uint32_t v) { two(v >> 16), two(v & 0xFFFF); }
  int two_at(int i) const { return b[i] << 8 | b[i + 1]; }
};

// Reads a name as "driftmatrix.local". Returns the place after it, or 0 when
// the packet is broken.
int read_name(const Packet& p, int at, char (&name)[80]) {
  int n = 0, after = 0;
  for (int hops = 0; hops < 40; hops++) {
    if (at >= p.size) return 0;
    int length = p.b[at];
    if (length == 0) {
      name[n > 0 ? n - 1 : 0] = 0;
      return after ? after : at + 1;
    }
    if (length >= 0xC0) {  // the rest is elsewhere in the packet
      if (at + 1 >= p.size) return 0;
      if (!after) after = at + 2;
      at = (length & 0x3F) << 8 | p.b[at + 1];
      continue;
    }
    if (length > 63 || at + 1 + length > p.size) return 0;
    for (int i = 1; i <= length + 1 && n < int(sizeof name) - 1; i++) name[n++] = i <= length ? char(tolower(p.b[at + i])) : '.';
    at += length + 1;
  }
  return 0;
}

// "This name has this address, and no other kind of address."
void answer(Packet& p, const char* name, uint32_t ip, bool multicast) {
  int in_class = multicast ? 0x8001 : 1;  // the top bit means: forget older answers
  int seconds = multicast ? 120 : 10;
  int start = p.size;
  p.byte(strlen(name));
  for (const char* c = name; *c; c++) p.byte(*c);
  p.byte(5);
  for (char c : {'l', 'o', 'c', 'a', 'l'}) p.byte(c);
  p.byte(0);
  p.two(kTypeA), p.two(in_class), p.four(seconds), p.two(4), p.four(ntohl(ip));
  int again = 0xC000 | start;  // the same name, by reference
  p.two(again), p.two(kTypeNoOther), p.two(in_class), p.four(seconds), p.two(5), p.two(again), p.byte(0), p.byte(1), p.byte(0x40);
}

int open_socket(uint16_t port) {
  int s = socket(AF_INET, SOCK_DGRAM, 0);
  if (s < 0) return -1;
  int yes = 1;
  setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
  sockaddr_in here = {};
  here.sin_family = AF_INET;
  here.sin_port = htons(port);
  if (bind(s, reinterpret_cast<sockaddr*>(&here), sizeof here) == 0) return s;
  close(s);
  return -1;
}

sockaddr_in everyone() {
  sockaddr_in to = {};
  to.sin_family = AF_INET;
  to.sin_port = htons(kMulticastPort);
  to.sin_addr.s_addr = inet_addr("224.0.0.251");
  return to;
}

int open_multicast(uint32_t ip) {
  int s = open_socket(kMulticastPort);
  if (s < 0) return -1;
  ip_mreq group = {};
  group.imr_multiaddr = everyone().sin_addr;
  group.imr_interface.s_addr = ip;
  uint8_t hops = 255;
  setsockopt(s, IPPROTO_IP, IP_MULTICAST_TTL, &hops, sizeof hops);
  setsockopt(s, IPPROTO_IP, IP_MULTICAST_IF, &group.imr_interface, sizeof group.imr_interface);
  if (setsockopt(s, IPPROTO_IP, IP_ADD_MEMBERSHIP, &group, sizeof group) < 0) ESP_LOGW("names", "cannot listen for its own name");
  return s;
}

void announce(int s, const char* name, uint32_t ip) {
  Packet p;
  p.two(0), p.two(0x8400), p.two(0), p.two(1), p.two(0), p.two(1);
  answer(p, name, ip, true);
  sockaddr_in to = everyone();
  sendto(s, p.b, p.size, 0, reinterpret_cast<sockaddr*>(&to), sizeof to);
}

bool receive(int s, Packet& p, sockaddr_in& from) {
  socklen_t length = sizeof from;
  p.size = recvfrom(s, p.b, sizeof p.b, 0, reinterpret_cast<sockaddr*>(&from), &length);
  return p.size > 12;
}

void on_multicast(int s, const char* own, uint32_t ip) {
  Packet p;
  sockaddr_in from;
  if (!receive(s, p, from) || (p.two_at(2) & 0x8000)) return;  // someone else's answer
  char full[48], name[80];
  snprintf(full, sizeof full, "%s.local", own);
  int at = 12;
  for (int i = p.two_at(4); i > 0; i--) {
    int end = read_name(p, at, name);
    if (!end || end + 4 > p.size) return;
    int type = p.two_at(end);
    if (!strcmp(name, full) && (type == kTypeA || type == kTypeAaaa || type == kTypeAny)) {
      if (from.sin_port == htons(kMulticastPort)) {
        announce(s, own, ip);
      } else {
        // A simple resolver that wants an ordinary answer, question included.
        Packet back;
        back.two(p.two_at(0)), back.two(0x8400), back.two(1), back.two(1), back.two(0), back.two(1);
        for (int b = at; b < end + 4; b++) back.byte(p.b[b]);
        answer(back, own, ip, false);
        sendto(s, back.b, back.size, 0, reinterpret_cast<sockaddr*>(&from), sizeof from);
      }
      return;
    }
    at = end + 4;
  }
}

// On the setup network every name leads to the setup page.
void on_question(int s) {
  Packet p;
  sockaddr_in from;
  char name[80];
  if (!receive(s, p, from) || (p.two_at(2) & 0x8000) || p.two_at(4) != 1) return;
  int end = read_name(p, 12, name);
  if (!end || end + 4 > p.size) return;
  bool address = p.two_at(end) == kTypeA;
  Packet back;
  back.two(p.two_at(0)), back.two(0x8180), back.two(1), back.two(address), back.two(0), back.two(0);
  for (int b = 12; b < end + 4; b++) back.byte(p.b[b]);
  if (address) back.two(0xC00C), back.two(kTypeA), back.two(1), back.four(5), back.two(4), back.four(0xC0A80401);  // 192.168.4.1
  sendto(s, back.b, back.size, 0, reinterpret_cast<sockaddr*>(&from), sizeof from);
}

void answer_all(void*) {
  int multicast = -1, everything = -1, announcements = 0;
  uint32_t ip = 0;
  char own[33] = "";
  for (;;) {
    if (address_is_new.exchange(false) || strcmp(own, config::get().name)) {
      if (multicast >= 0) close(multicast);
      char text[16];
      ip = wifi::address(text) ? inet_addr(text) : 0;
      strlcpy(own, config::get().name, sizeof own);
      multicast = ip ? open_multicast(ip) : -1;
      announcements = 2;
    }
    if (announcements > 0 && multicast >= 0) announcements--, announce(multicast, own, ip);
    if (catching && everything < 0) everything = open_socket(53);
    if (!catching && everything >= 0) close(everything), everything = -1;

    fd_set waiting;
    FD_ZERO(&waiting);
    if (multicast >= 0) FD_SET(multicast, &waiting);
    if (everything >= 0) FD_SET(everything, &waiting);
    timeval second = {.tv_sec = 1, .tv_usec = 0};
    int highest = multicast > everything ? multicast : everything;
    if (highest < 0) vTaskDelay(pdMS_TO_TICKS(1000));
    else if (select(highest + 1, &waiting, nullptr, nullptr, &second) > 0) {
      if (multicast >= 0 && FD_ISSET(multicast, &waiting)) on_multicast(multicast, own, ip);
      if (everything >= 0 && FD_ISSET(everything, &waiting)) on_question(everything);
    }
  }
}

}  // namespace

void begin() { xTaskCreatePinnedToCore(answer_all, "names", 4096, nullptr, 3, nullptr, 0); }
void listen() { address_is_new = true; }
void catch_all(bool on) { catching = on; }

}  // namespace names
