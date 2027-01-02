// Facts, not pictures. Everything the display learns from the outside arrives
// as one of these, carries the time it was true, and stops being shown when it
// is too old to believe. The display decides how a fact looks.
#pragma once
#include <cstdint>
#include <cstring>

namespace drift {

constexpr double kMinute = 60, kHour = 3600;

template <int N>
struct Text {
  char s[N] = {0};
  // Copies whole characters only, never half of an accented letter.
  void set(const char* from) {
    int n = 0;
    if (from) {
      while (from[n] && n < N - 1) n++;
      while (n > 0 && (uint8_t(from[n]) & 0xC0) == 0x80) n--;
      memmove(s, from, n);
    }
    s[n] = 0;
  }
  bool empty() const { return !s[0]; }
};

enum class Sky : uint8_t { Clear, Cloudy, Rain, Storm, Snow, Fog };

struct Weather {
  double at = 0;          // when it was observed; 0 means never
  Sky sky = Sky::Clear;
  float cloud = 0;        // 0..1 of the sky
  float rain = 0;         // 0..1, drizzle to downpour
  float wind = 0;         // miles or kilometres an hour, as the owner chose
  float temp = 0;         // in the units the owner chose
  int high = 0, low = 0;
  // The next 24 hours, one per hour from `hours_from`.
  double hours_from = 0;
  int8_t hour_temp[24] = {0};
  static constexpr uint8_t kUnknown = 255;
  uint8_t hour_rain[24] = {0};  // chance during that hour, 0..100, or kUnknown
  bool has_hours = false;
};

struct Tide {
  double at = 0;
  float level = 0;        // -1 low water .. 1 high water, now
  bool rising = false;
  double next = 0;        // time of the next high or low water
  bool next_high = false;
};

struct AirQuality {
  double at = 0;
  int index = 0;          // United States air quality index
};

struct Media {
  double at = 0;          // when position was true
  bool playing = false;
  Text<96> title, artist;
  float position = 0, length = 0;  // seconds
  uint32_t label = 0xE0503C, label2 = 0xF6C667;  // two colours of the cover
};

struct Event {
  double starts = 0;      // 0 for none
  Text<48> title;
};

struct Focus {
  double started = 0;     // 0 when no session runs
  float length = 0;       // seconds
  bool rest = false;
};

struct Note {
  double at = 0;          // when it was pinned; 0 for none
  Text<48> text;
};

struct Message {
  double at = 0;
  Text<24> from;
  Text<80> text;
  uint32_t colour = 0x5CC8FF;
};

enum class Level : uint8_t { None, Advice, Warning, Danger };

struct Alert {
  Level level = Level::None;
  double at = 0, until = 0;
  Text<64> text;
};

struct Quake {
  double at = 0;          // when it struck
  float magnitude = 0;
  int away = 0;           // distance in the owner's units
  Text<40> place;
};

struct Computer {
  double at = 0;
  int cpu = 0, gpu = 0, gpu_temp = 0, memory = 0;
};

struct Countdown {
  double at = 0;          // midnight at the start of the day itself
  Text<32> name;
};

struct Signals {
  Weather weather;
  Tide tide;
  AirQuality air;
  Media media;
  Event event;
  Focus focus;
  Note note;
  Message message;
  Alert alert;
  Quake quake;
  Computer computer;
  Countdown countdown;

  // How long each fact stays believable.
  bool weather_ok(double now) const { return weather.at > 0 && now - weather.at < 90 * kMinute; }
  bool tide_ok(double now) const { return tide.at > 0 && now - tide.at < 45 * kMinute; }
  bool air_ok(double now) const { return air.at > 0 && now - air.at < 3 * kHour; }
  bool media_ok(double now) const {
    return media.playing && media.at > 0 && now - media.at < (media.length > 0 ? media.length - media.position + 20 : 900);
  }
  bool computer_ok(double now) const { return computer.at > 0 && now - computer.at < 90; }
  bool event_ok(double now) const { return event.starts > 0 && now < event.starts + 5 * kMinute; }
  bool focus_ok(double now) const { return focus.started > 0 && now < focus.started + focus.length + 90; }
  bool alert_ok(double now) const { return alert.level != Level::None && alert.at > 0 && now < alert.until; }
  bool quake_ok(double now) const { return quake.at > 0 && now - quake.at < 10 * kMinute; }
};

}  // namespace drift
