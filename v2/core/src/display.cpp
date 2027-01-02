#include "drift/display.h"

#include <cstdio>
#include <cstring>

#include "art.h"

namespace drift {

namespace {

constexpr double kClockSet = 1.6e9;  // before this the device has only been counting since it started
constexpr uint32_t kPearl = 0xFFF7E8, kGold = 0xFFCF6B, kSky = 0x9FD3FF, kSea = 0x86F0D8, kRose = 0xFF9E8A;

float place_row(Place p) { return kPlaceRow[int(p)]; }

Place nearest_place(float cam) {
  int best = 0;
  for (int i = 1; i < kPlaces; i++)
    if (fabsf(cam - kPlaceRow[i]) < fabsf(cam - kPlaceRow[best])) best = i;
  return Place(best);
}

// "5:40 PM" today, "Thursday" this week, "31 Dec" after that.
void write_until(char* out, int size, double now, double then, const Settings& set) {
  static const char* const kFull[] = {"Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"};
  Civil a = civil(now, set.utc_offset), b = civil(then, set.utc_offset);
  if (a.day == b.day && then - now < 86400) write_clock(out, size, then, set);
  else if (then - now < 6 * 86400) snprintf(out, size, "%s", kFull[b.weekday]);
  else snprintf(out, size, "%d %s", b.day, kMonths[b.month - 1]);
}

void upper(Text<40>& t) {
  for (char* c = t.s; *c; c++)
    if (*c >= 'a' && *c <= 'z') *c = char(*c - 32);
}

const char* sky_word(const Weather& w, bool day) {
  switch (w.sky) {
    case Sky::Rain: return w.rain < 0.35f ? "drizzle" : w.rain > 0.75f ? "heavy rain" : "rain";
    case Sky::Storm: return "storm";
    case Sky::Snow: return "snow";
    case Sky::Fog: return "fog";
    case Sky::Cloudy: return w.cloud > 0.8f ? "overcast" : "cloudy";
    default: return w.cloud > 0.45f ? "part cloudy" : day ? "sunny" : "clear";
  }
}

// The part of a long text that fits in `room` dots, broken between words.
Text<128> page_of(const art::Font& font, const char* words, int room, int page) {
  Text<128> parts[8];
  int n = 0;
  while (*words && n < 8) {
    Text<128> fits;
    const char* rest = words;
    for (const char* p = words;; p++) {
      if (*p && *p != ' ') continue;
      Text<128> longer;
      longer.set(words);
      longer.s[p - words] = 0;
      if (text_width(font, longer.s) > room && !fits.empty()) break;
      fits = longer;
      rest = p;
      if (!*p) break;
    }
    parts[n++] = fits;
    words = rest;
    while (*words == ' ') words++;
  }
  return n ? parts[page % n] : Text<128>{};
}

}  // namespace

bool Caption::same(const Caption& o) const {
  return where == o.where && colour == o.colour && !strcmp(small.s, o.small.s) && !strcmp(words.s, o.words.s);
}

void Display::begin(double now) {
  now_ = page_at_ = life_ = now;
  story_at_ = now;
  scene_.cam = place_row(Place::Shore);
  scene_.top = int(floorf(scene_.cam));
  caption_in_ = 0;
}

void Display::turn(int steps) {
  touched_at_ = now_;
  if (quiet_ && level_ < 0.02f) return;  // the first touch at night only wakes it
  // During a dive the camera is wherever the minutes have taken it.
  int p = int(story_ == Story::Focus && held_until_ <= 0 ? nearest_place(scene_.cam) : heading_) + steps;
  p = p < 0 ? 0 : p >= kPlaces ? kPlaces - 1 : p;
  if (Place(p) != heading_) page_ = 0, page_at_ = now_;
  heading_ = chosen_ = Place(p);
  held_until_ = now_ + 60;
}

void Display::press() {
  touched_at_ = now_;
  if (quiet_ && level_ < 0.02f) return;
  // A press answers what is on the screen first; then it turns the page.
  switch (story_) {
    case Story::Alert: seen_alert_ = sig.alert.at; return;
    case Story::Quake: seen_quake_ = sig.quake.at; return;
    case Story::Message: put_away(); return;
    case Story::Welcome: welcome_until_ = 0; return;
    default: break;
  }
  page_++;
  page_at_ = now_;
  if (held_until_ > 0) held_until_ = now_ + 60;
}

void Display::hold() {
  touched_at_ = now_;
  if (quiet_ && level_ < 0.02f) return;
  if (running(now_)) {
    sig.focus = Focus{};
  } else {
    sig.focus.started = now_;
    sig.focus.length = 25 * 60;
    sig.focus.rest = false;
    held_until_ = 0;
  }
}

void Display::someone(bool near) {
  if (near == near_) return;
  near_ = near;
  if (near) {
    // Back after a while: say what matters, once.
    if (!quiet_ && ever_near_ && now_ - away_at_ > 30 * kMinute) welcome_until_ = now_ + 14;
    near_at_ = now_;
    ever_near_ = true;
  } else {
    away_at_ = now_;
  }
}

// The clock was wound: from counting since the start to the real time, or by
// hand. What was going on goes on.
void Display::rebase(double jump) {
  if (sig.focus_ok(now_) && sig.focus.started <= now_ + 1) sig.focus.started += jump;
  for (int i = 0; i < waiting_; i++)
    if (letters_[i].at <= now_ + 1) letters_[i].at += jump;
  if (story_ == Story::Message) told_ += jump;
  story_at_ += jump, page_at_ += jump;
  near_at_ += jump, away_at_ += jump, touched_at_ += jump;
  if (held_until_ > 0) held_until_ += jump;
  if (welcome_until_ > 0) welcome_until_ += jump;
}

void Display::ambient(float lux) { lux_ += (lux - lux_) * 0.15f; }

void Display::notice(const char* small, const char* words) {
  notice_.small.set(small);
  notice_.words.set(words);
}

// Letters wait their turn, so two that come together are both read.
void Display::take_letters(double now) {
  const Message& m = sig.message;
  if (m.at != taken_.at || strcmp(m.text.s, taken_.text.s) || strcmp(m.from.s, taken_.from.s)) {
    taken_ = m;
    if (m.at <= 0) waiting_ = 0;
    else if (now - m.at < 10 * kMinute) {
      if (waiting_ == 4) put_away();
      letters_[waiting_++] = m;
    }
  }
  while (waiting_ > 0 && now - letters_[0].at > 12 * kHour) put_away();
}

void Display::put_away() {
  for (int i = 1; i < waiting_; i++) letters_[i - 1] = letters_[i];
  if (waiting_ > 0) waiting_--;
}

Place Display::wander(double now) const {
  if (set.wander <= 0 || set.still) return Place::Shore;
  // A ten minute round. It follows the clock, so it is never a surprise.
  int cycle = set.wander > 1 ? 360 : 600;
  int s = int(fmod(now, cycle));
  float f = float(s) / cycle;
  if (f < 0.40f) return Place::Shore;
  if (f < 0.56f) return Place::Reef;
  if (f < 0.70f) return Place::Deep;
  if (f < 0.84f) return Place::Shore;
  if (f < 0.92f) return sig.weather_ok(now) && sig.weather.has_hours ? Place::Sky : Place::Shore;
  return scene_.k.moon.at.elevation > 4 && scene_.k.sun.elevation < -4 ? Place::Moon : Place::Shore;
}

void Display::choose(double now, float dt) {
  take_letters(now);
  // Focus sessions that ran to the end are kept as treasure for the day.
  Civil c = civil(now, set.utc_offset);
  if (c.day != dives_day_) dives_day_ = c.day, dives_ = 0;
  const Focus& f = sig.focus;
  if (f.started > 0 && !f.rest && now >= f.started + f.length && focus_done_ != f.started) {
    focus_done_ = f.started;
    dives_++;
  }

  int minute = c.hour * 60 + c.minute;
  quiet_ = set.quiet_from == set.quiet_to || now < kClockSet ? false
           : set.quiet_from < set.quiet_to ? minute >= set.quiet_from && minute < set.quiet_to
                                           : minute >= set.quiet_from || minute < set.quiet_to;

  Story want = Story::Idle;
  double about = 0;
  if (!notice_.words.empty()) want = Story::Notice;
  else if (sig.alert_ok(now) && sig.alert.at != seen_alert_ && (sig.alert.level >= Level::Warning || now - sig.alert.at < 45)) want = Story::Alert, about = sig.alert.at;
  // The time of a quake is refined by a second or two after the first report.
  else if (sig.quake_ok(now) && fabs(sig.quake.at - seen_quake_) > 30) want = Story::Quake, about = sig.quake.at;
  // Letters wait until a dive is over and has said so. A rest is a good time for them.
  else if (waiting_ > 0 && (f.rest || !sig.focus_ok(now) || now > f.started + f.length + 12)) want = Story::Message, about = letters_[0].at;
  else if (sig.focus_ok(now)) want = Story::Focus;
  else if (sig.event_ok(now) && sig.event.starts - now < 10 * kMinute) want = Story::Event;
  else if (now < welcome_until_) want = Story::Welcome;
  else if (sig.media_ok(now)) want = Story::Media;
  bool another = fabs(about - told_) > (want == Story::Quake ? 30 : 0) || (want == Story::Media && strcmp(song_.s, sig.media.title.s));
  if (want != story_ || another) {
    story_ = want;
    told_ = about;
    if (want == Story::Media) song_ = sig.media.title;
    story_at_ = page_at_ = now;
    shown_for_ = 0;
    page_ = 0;
  }
  // Nothing is told to a dark room. It waits for a touch, or for the morning.
  if (quiet_ && level_ < 0.02f) story_at_ = now;
  else shown_for_ += dt;
  if (story_ == Story::Message && shown_for_ > 26) put_away();
  if (story_ == Story::Quake && shown_for_ > 90) seen_quake_ = sig.quake.at;
  // A warning says its piece and steps back. The lighthouse goes on turning
  // for as long as it lasts, and danger stays until someone has seen it.
  if (story_ == Story::Alert && sig.alert.level < Level::Danger && shown_for_ > 180) seen_alert_ = sig.alert.at;

  if (held_until_ > 0 && now > held_until_) held_until_ = 0, page_ = 0, page_at_ = now;
  bool urgent = story_ >= Story::Message;
  if (urgent) {
    heading_ = Place::Shore;
    if (held_until_ > 0) held_until_ += dt;  // the chosen place waits, and comes back afterwards
  } else if (held_until_ > 0) heading_ = chosen_;
  else if (story_ == Story::Focus) heading_ = Place::Shore;  // the dive steers itself
  else if (story_ == Story::Event || story_ == Story::Welcome) heading_ = Place::Shore;
  else heading_ = wander(now);
}

void Display::sail(float dt) {
  float goal = place_row(heading_);
  if (story_ == Story::Focus && held_until_ <= 0) {
    // Down through the whole sea as the session runs, back up at the end.
    float f = clampf(float((now_ - sig.focus.started) / sig.focus.length));
    goal = lerpf(place_row(Place::Shore), place_row(Place::Deep), sig.focus.rest ? 1 - ease(f) : ease(f));
    if (now_ > sig.focus.started + sig.focus.length) goal = place_row(Place::Shore);
  }
  if (set.still) {
    scene_.cam = goal;
    speed_ = 0;
  } else {
    // A spring with just enough damping to arrive without bouncing, and a
    // top speed that leaves time to look.
    float step = dt > 0.1f ? 0.1f : dt;
    const float w = 2.1f;
    speed_ += (w * w * (goal - scene_.cam) - 2 * w * speed_) * step;
    float top = 42.f;
    speed_ = speed_ > top ? top : speed_ < -top ? -top : speed_;
    scene_.cam += speed_ * step;
    if (fabsf(goal - scene_.cam) < 0.05f && fabsf(speed_) < 0.4f) scene_.cam = goal, speed_ = 0;
  }
  float shake = 0;
  if (story_ == Story::Quake && !set.still) {
    float s = float(now_ - story_at_);
    float size = clampf((sig.quake.magnitude - 2.f) / 4.f, 0.25f, 1.f);
    shake = s < 5 ? sinf(s * 38.f) * 2.6f * size * (1 - s / 5.f) : 0;
  }
  scene_.top = int(floorf(scene_.cam + shake + 0.5f));
}

int Display::facts(Place place, double now, Caption* out, int most) const {
  int n = 0;
  char a[48], b[96], t[16];
  auto add = [&](const char* small, const char* words, uint32_t accent, Caption::Where where = Caption::Beside) {
    if (n >= most) return;
    out[n] = Caption{};
    out[n].small.set(small);
    out[n].words.set(words);
    out[n].accent = accent;
    out[n].where = where;
    n++;
  };
  if (now < kClockSet) {  // no time, so no date, no sunset and no tides either
    add("hello", "finding the time", kSea);
    upper(out[0].small);
    return n;
  }
  const Conditions& k = scene_.k;
  Civil c = civil(now, set.utc_offset);
  bool wx = sig.weather_ok(now);
  int temp = int(lroundf(sig.weather.temp));
  auto until = [&](double at) {  // "12 MIN", "3 H", "2 DAYS"
    double left = at - now;
    if (left < 90 * kMinute) snprintf(b, sizeof b, "in %d min", int(left / kMinute) + 1);
    else if (left < 36 * kHour) snprintf(b, sizeof b, "in %d hours", int(left / kHour + 0.5));
    else snprintf(b, sizeof b, "in %d days", int(left / 86400 + 0.5));
  };

  switch (place) {
    case Place::Shore: {
      snprintf(a, sizeof a, "%s %d %s", kDays[c.weekday], c.day, kMonths[c.month - 1]);
      if (wx) snprintf(b, sizeof b, "%d° %s", temp, sky_word(sig.weather, k.day > 0.4f));
      else b[0] = 0;
      add(a, b, k.day > 0.6f && k.gold < 0.4f && k.cloud < 0.7f ? 0xFFE58F : kSky);  // yellow reads best on blue
      if (sig.event_ok(now) && sig.event.starts - now < 12 * kHour) {
        write_clock(t, sizeof t, sig.event.starts, set);
        add(t, sig.event.title.s, kGold);
      }
      if (sig.note.at > 0) add("you were at", sig.note.text.s, kSea, Caption::Water);
      if (sig.alert_ok(now)) add("alert", sig.alert.text.s, kRose);
      if (almanac_.sunset > 0 && almanac_.sunset - now < 4 * kHour) {
        write_clock(t, sizeof t, almanac_.sunset, set);
        add("sunset", t, kGold);
      }
      if (almanac_.sunrise > 0 && almanac_.sunrise - now < 5 * kHour) {
        write_clock(t, sizeof t, almanac_.sunrise, set);
        add("sunrise", t, kGold);
      }
      if (sig.tide_ok(now) && sig.tide.next > now) {
        write_clock(t, sizeof t, sig.tide.next, set);
        add(sig.tide.next_high ? "high tide" : "low tide", t, kSea);
      }
      if (sig.air_ok(now) && sig.air.index > 100) {
        snprintf(b, sizeof b, "%d %s", sig.air.index, sig.air.index > 150 ? "unhealthy" : "hazy");
        add("air quality", b, 0xE8B070);
      }
      if (sig.countdown.at > now - 86400 && !sig.countdown.name.empty()) {
        int days = int(ceil((sig.countdown.at - now) / 86400));
        if (days <= 0) snprintf(b, sizeof b, "today");
        else snprintf(b, sizeof b, "%d day%s", days, days == 1 ? "" : "s");
        if (days <= 60) add(sig.countdown.name.s, b, kRose);
      }
      break;
    }
    case Place::Sky: {
      if (!wx) {
        add("no forecast", "yet", kSky);
        break;
      }
      snprintf(a, sizeof a, "now %d°", temp);
      add(a, sky_word(sig.weather, k.day > 0.4f), kSky);
      if (sig.weather.has_hours) {
        // When it probably starts, or else the hour with the highest chance.
        // "Unlikely" is said only when every hour ahead is known.
        const uint8_t* chance = sig.weather.hour_rain;
        int from = int((now - sig.weather.hours_from) / kHour), rain = -1;
        bool all_known = true;
        for (int i = from < 0 ? 0 : from; i < 24; i++) {
          if (chance[i] == Weather::kUnknown) {
            all_known = false;
            continue;
          }
          if (rain < 0 || chance[i] > chance[rain]) rain = i;
          if (chance[i] >= 45) break;
        }
        if (rain >= 0 && chance[rain] >= 10) {
          double at = sig.weather.hours_from + rain * kHour;
          write_clock(t, sizeof t, at, set);
          snprintf(b, sizeof b, at > now ? "%d%% at %s" : "%d%% this hour", chance[rain], t);
          add("rain", b, kSky);
        } else if (rain >= 0 && all_known) {
          add("rain", "unlikely", kSky);
        }
      }
      snprintf(b, sizeof b, "%d %s", int(lroundf(sig.weather.wind)), set.metric ? "km/h" : "mph");
      add("wind", b, kSky);
      break;
    }
    case Place::Moon: {
      snprintf(b, sizeof b, "%d%% lit", int(lroundf(k.moon.lit * 100)));
      if (k.moon.eclipse > 0.02f) snprintf(b, sizeof b, "eclipse now");
      add(phase_name(k.moon.phase, k.moon.lit), b, 0xC6D2F2, Caption::Under);
      if (almanac_.full > now) {
        Civil f = civil(almanac_.full, set.utc_offset);
        snprintf(a, sizeof a, "full moon %s %d", kMonths[f.month - 1], f.day);
        until(almanac_.full);
        add(a, b, 0xC6D2F2, Caption::Under);
      }
      bool up = k.moon.at.elevation > 0;
      double at = up ? almanac_.moonset : almanac_.moonrise;
      if (at > 0) {
        write_clock(t, sizeof t, at, set);
        add(up ? "moonset" : "moonrise", t, 0xC6D2F2, Caption::Under);
      }
      break;
    }
    case Place::Reef: {
      if (sig.tide_ok(now) && sig.tide.next > now) {
        write_clock(t, sizeof t, sig.tide.next, set);
        snprintf(b, sizeof b, "%s %s", sig.tide.next_high ? "high" : "low", t);
        add(sig.tide.rising ? "tide rising" : "tide falling", b, kSea);
      }
      bool day = k.sun.elevation > 0;
      double at = day ? almanac_.sunset : almanac_.sunrise;
      if (at > 0) {
        write_clock(t, sizeof t, at, set);
        add(day ? "sunset" : "sunrise", t, kGold);
      }
      snprintf(a, sizeof a, "%s %d %s", kDays[c.weekday], c.day, kMonths[c.month - 1]);
      add(a, "", kSea);
      break;
    }
    case Place::Deep: {
      if (sig.computer_ok(now)) {
        snprintf(a, sizeof a, "computer");
        snprintf(b, sizeof b, "%d%% busy", sig.computer.cpu > sig.computer.gpu ? sig.computer.cpu : sig.computer.gpu);
        add(a, b, 0x8FB6E8);
        snprintf(b, sizeof b, "%d%%", sig.computer.cpu);
        add("processor", b, 0x8FB6E8);
        if (sig.computer.gpu_temp > 0) {
          snprintf(b, sizeof b, "%d%% %d°", sig.computer.gpu, sig.computer.gpu_temp);
          add("graphics", b, 0x8FB6E8);
        }
        snprintf(b, sizeof b, "%d%%", sig.computer.memory);
        add("memory", b, 0x8FB6E8);
      }
      if (dives_ > 0) {
        snprintf(b, sizeof b, "%d dive%s", dives_, dives_ == 1 ? "" : "s");
        add("focus today", b, kGold);
      }
      snprintf(a, sizeof a, "%s %d %s", kDays[c.weekday], c.day, kMonths[c.month - 1]);
      add(a, "", 0x8FB6E8);
      break;
    }
  }
  for (int i = 0; i < n; i++) upper(out[i].small);
  return n;
}

void Display::say(double now, float dt) {
  Caption want;
  char a[48], b[96];
  auto put = [&](const char* small, const char* words, uint32_t accent, Caption::Where where) {
    want.small.set(small);
    want.words.set(words);
    want.accent = accent;
    want.where = where;
    upper(want.small);
  };
  // Where the camera actually is decides which place is being described.
  Place here = nearest_place(scene_.cam);
  bool travelling = fabsf(speed_) > 6.f;

  switch (story_) {
    case Story::Notice: put(notice_.small.s, notice_.words.s, kSea, Caption::Water); break;
    case Story::Alert: {
      char t[16];
      write_until(t, sizeof t, now, sig.alert.until, set);
      snprintf(a, sizeof a, "until %s", t);
      put(a, sig.alert.text.s, sig.alert.level == Level::Danger ? 0xFF6A5A : kGold, Caption::Water);
      break;
    }
    case Story::Quake:
      snprintf(a, sizeof a, "quake M%d.%d", int(sig.quake.magnitude), int(sig.quake.magnitude * 10) % 10);
      snprintf(b, sizeof b, "%d %s, %s", sig.quake.away, set.metric ? "km" : "mi", sig.quake.place.s);
      put(a, b, 0xFF9A5A, Caption::Water);
      break;
    case Story::Message:
      // The words arrive with the letter.
      if (now - story_at_ > kCourierTime * 0.55f) put(letters_[0].from.s, letters_[0].text.s, letters_[0].colour, Caption::Water);
      break;
    case Story::Focus: {
      double left = sig.focus.started + sig.focus.length - now;
      if (left > 0) {
        int m = int(left / 60) + 1;
        snprintf(b, sizeof b, "%d min", m);
        put(sig.focus.rest ? "rest" : "focus", b, sig.focus.rest ? kGold : kSea, Caption::Beside);
      } else {
        put(sig.focus.rest ? "ready" : "well done", sig.focus.rest ? "dive again?" : "take a breath", kGold, Caption::Beside);
      }
      break;
    }
    case Story::Event: {
      double left = sig.event.starts - now;
      if (left > 0) snprintf(a, sizeof a, "in %d min", int(left / 60) + 1);
      else snprintf(a, sizeof a, "now");
      put(a, sig.event.title.s, kGold, Caption::Water);
      break;
    }
    case Story::Welcome:
      if (sig.note.at > 0) put("you were at", sig.note.text.s, kSea, Caption::Water);
      else if (sig.event_ok(now) && sig.event.starts - now < 12 * kHour) {
        write_clock(a, 16, sig.event.starts, set);
        put(a, sig.event.title.s, kGold, Caption::Water);
      }
      break;
    default: break;
  }
  if (story_ == Story::Media && page_ == 0 && held_until_ <= 0)
    put(sig.media.artist.s, sig.media.title.s, sig.media.label, here == Place::Shore ? Caption::Water : Caption::Beside);

  if (want.small.empty() && want.words.empty() && (story_ == Story::Idle || story_ == Story::Welcome || story_ == Story::Media)) {
    Caption list[9];
    int n = facts(here, now, list, 9);
    if (n > 0) {
      // Pages turn by themselves, slowly, and a press turns them at once.
      // While a song plays the first page is its title, and they lead back there.
      if (now - page_at_ > (held_until_ > 0 ? 7 : 11)) page_ = story_ == Story::Media && held_until_ <= 0 ? 0 : page_ + 1, page_at_ = now;
      want = list[page_ % n];
    }
  }
  if (travelling && story_ < Story::Message) want = Caption{};
  if (want.where == Caption::Water && here != Place::Shore) want.where = Caption::Beside;

  if (!want.same(next_)) next_ = want;
  if (!shown_.same(next_)) {
    caption_in_ -= dt * 5.f;
    if (caption_in_ <= 0) {
      caption_in_ = 0;
      shown_ = next_;
      words_for_ = 0;
    }
  } else {
    caption_in_ = clampf(caption_in_ + dt * 3.5f);
    words_for_ += dt;
  }
}

void Display::paint(double now) {
  Scene& s = scene_;
  Civil c = civil(now, set.utc_offset);
  bool festive = set.festive && c.month == 12;
  Level level = sig.alert_ok(now) ? sig.alert.level : Level::None;
  if (story_ == Story::Event && sig.event.starts - now < 90 && level == Level::None) level = Level::Advice;

  mood_.company += ((near_ ? 1.f : 0.f) - mood_.company) * 0.02f;
  float busy = sig.computer_ok(now) ? clampf((sig.computer.cpu > sig.computer.gpu ? sig.computer.cpu : sig.computer.gpu) / 100.f) : 0.22f;
  mood_.vents += (busy - mood_.vents) * 0.02f;
  mood_.note = sig.note.at > 0;
  mood_.treasure = dives_;
  double to_event = sig.event_ok(now) ? sig.event.starts - now : 1e9;
  mood_.boat = to_event < 30 * kMinute ? clampf(1.f - float(to_event / (30 * kMinute))) : -1.f;

  s.lamp_count = 0;
  int bottom = s.top + kHeight;
  bool air = s.top <= kHorizon + 6, water = bottom > -8;
  if (air) {
    paint_sky(s);
    if (s.top < -84) paint_moon_close(s);
    if (s.top > -84) {
      cast_sky(s, mood_);
      if (record_ > 0.01f) paint_record(s, sig.media, record_);
      paint_clouds(s);
    }
    paint_far_sea(s);
    paint_headland(s, level, festive);
    paint_mist(s);
    if (s.top > -84) paint_day_ribbon(s, sig, set, ribbon_);
  }
  if (water) {
    paint_water(s);
    paint_far_rock(s);
    cast_far(s, mood_);
    paint_canyon(s);
    cast_reef(s, mood_);
    cast_deep(s, mood_);
    paint_specks(s);
    light_water(s);
    if (air) {
      paint_surface(s);
      cast_sea(s, mood_);
    }
  }
  if (air) {
    paint_weather(s);
    if (story_ == Story::Message) cast_courier(s, float(now - story_at_));
  }
}

void Display::overlay(double now) {
  Scene& s = scene_;
  Canvas& c = s.c;
  // The time. Always there, always in the same place.
  char clock[16];
  write_clock(clock, sizeof clock, now, set, false);
  char face[16];
  strcpy(face, clock);
  char* colon = strchr(face, ':');
  float beat = 0.62f + 0.38f * cosf(2 * kPi * float(now - floor(now)));
  int x = 4, y = 3;
  Rgb ink = hex(kPearl);
  // Under water things swim behind the words, so the water there goes quiet.
  float wet = 0.62f * ramp(scene_.cam, -6, 6);
  if (now >= kClockSet) {
    c.veil(x, y, x + text_width(art::numerals, face) - 1, y + 10, wet);
    c.shade_text(art::numerals, x, y, face, 0.42f);
  }
  if (now < kClockSet) *face = 0, x = 0;  // it does not know the time yet
  else if (colon) {
    *colon = 0;
    x = c.text(art::numerals, x, y, face, ink) ;
    x = c.text(art::numerals, x, y, ":", ink, set.still ? 1.f : beat);
    x = c.text(art::numerals, x, y, colon + 1, ink);
  }
  if (night_ > 0.5f && story_ < Story::Message) return;
  if (caption_in_ <= 0.01f || (shown_.small.empty() && shown_.words.empty())) return;

  float in = ease(caption_in_);
  auto line = [&](const art::Font& font, int lx, int ly, int right, const char* words, Rgb colour, float shade, float show = 1.f) {
    float in = ease(caption_in_) * show;
    int wide = text_width(font, words), room = right - lx;
    c.clip0 = lx;
    c.clip1 = right;
    int at = lx;
    Text<128> piece;
    if (wide > room && set.still) {
      // Nothing slides, so long words are turned like pages, whole words at a time.
      piece = page_of(font, words, room, int(words_for_ / 4));
      words = piece.s;
    } else if (wide > room) {
      // Long words wait, then slide past and come round again.
      float run = wide + 18.f, go = words_for_ - 1.6f;
      float off = go > 0 ? fmodf(go * 19.f, run) : 0;
      if (go > 0 && off < 0.3f * 19.f && go * 19.f > run) off = 0;
      at = lx - int(off);
      c.shade_text(font, at + int(run), ly, words, shade * in);
      c.text(font, at + int(run), ly, words, colour, in);
    }
    c.shade_text(font, at, ly, words, shade * in);
    c.text(font, at, ly, words, colour, in);
    c.clip0 = 0;
    c.clip1 = kWidth;
  };
  auto quiet = [&](int lx, int ly, const art::Font& font, const char* t, int right, float strength) {
    int wide = text_width(font, t);
    if (wide > 0) c.veil(lx, ly, lx + wide - 1 < right ? lx + wide - 1 : right, ly + font.height - 2, strength * in);
  };
  Text<128> words = shown_.words;
  int right = scene_.cam < -84 ? 86 : scene_.cam > -48 && scene_.cam < 0 ? 107 : 125;
  int bx = x + 4;
  Rgb accent = hex(shown_.accent), body = hex(shown_.colour);
  // Colours come from strangers, such as the cover of a record: keep them light
  // enough to read.
  for (int i = 0; i < 6 && luma(accent) < 0.66f; i++) accent = mix(accent, hex(kPearl), 0.2f);
  if (shown_.where == Caption::Water) {
    // The sea is dark and wide: room for real words.
    if (aside_ > 0.01f) line(art::small, bx, 3, right, shown_.small.s, accent, 0.62f, aside_);
    quiet(4, 23, art::body, words.s, 124, 0.35f);
    line(art::body, 4, 23, 124, words.s, body, 0.55f);
  } else if (shown_.where == Caption::Under) {
    for (char* p = words.s; *p; p++)
      if (*p >= 'a' && *p <= 'z') *p = char(*p - 32);
    line(art::small, 4, 18, right, shown_.small.s, accent, 0.4f);
    line(art::small, 4, 25, right, words.s, body, 0.4f);
  } else {
    for (char* p = words.s; *p; p++)
      if (*p >= 'a' && *p <= 'z') *p = char(*p - 32);
    quiet(bx, words.empty() ? 9 : 3, art::small, shown_.small.s, right, wet);
    if (!words.empty()) quiet(bx, 9, art::small, words.s, right, wet);
    if (words.empty()) line(art::small, bx, 9, right, shown_.small.s, accent, 0.5f);
    else {
      line(art::small, bx, 3, right, shown_.small.s, accent, 0.5f);
      line(art::small, bx, 9, right, words.s, body, 0.5f);
    }
  }
}

const Scene& Display::view(double now, int top) {
  if (now_ == 0) begin(now);
  float cam = scene_.cam;
  int was = scene_.top;
  almanac_.refresh(now, set);
  scene_.k = conditions_at(now, t_, set, sig);
  scene_.k.life = life_;
  scene_.top = top;
  scene_.cam = float(top);
  paint(now);
  scene_.cam = cam;
  scene_.top = was;
  return scene_;
}

const Scene& Display::frame(double now, float dt) {
  if (now_ == 0) begin(now);
  double jump = now - now_ - dt;
  if (fabs(jump) > 10 * kMinute) rebase(jump);
  float passed = clampf(dt, 0.f, 600.f);
  dt = clampf(dt, 0.f, 0.25f);
  now_ = now;
  t_ += set.still ? dt * 0.25f : dt;
  if (t_ > 86400.f) t_ -= 86400.f;
  // Creatures live by elapsed time, so when the clock is set or wound forward
  // they carry on swimming instead of jumping.
  life_ += dt;
  almanac_.refresh(now, set);
  scene_.k = conditions_at(now, t_, set, sig);
  scene_.k.life = life_;
  choose(now, passed);
  sail(dt);
  say(now, dt);

  auto follow = [&](float& v, bool on, float rate) { v = clampf(v + (on ? dt : -dt) * rate); };
  // The record gets the sky to itself once it has said who is playing.
  follow(aside_, story_ != Story::Media || fmod(now - story_at_, 45) < 11, 1.5f);
  follow(ribbon_, heading_ == Place::Sky && fabsf(scene_.cam - place_row(Place::Sky)) < 10, 1.1f);
  follow(record_, sig.media_ok(now) && scene_.cam > -48 && scene_.cam < 0, 0.8f);

  paint(now);
  overlay(now);

  // Light. The room sets it; the night turns it down; a person brings it back.
  float awake = story_ == Story::Message ? 32 : 20;  // long enough to read it
  bool touched = now - touched_at_ < awake;
  bool danger = story_ == Story::Alert && sig.alert.level == Level::Danger;
  float goal = clampf(0.10f + 0.30f * log10f(1.f + lux_) / 1.0f, 0.10f, 1.f);
  if (danger) goal = goal < 0.7f ? 0.7f : goal;
  else if (quiet_ && story_ == Story::Notice) goal = 0.12f;
  else if (quiet_) goal = touched || (near_ && now - near_at_ < awake) ? 0.07f : set.quiet_dark ? 0.f : 0.04f;
  level_ += (goal - level_) * clampf(dt * (goal < level_ ? 0.8f : 3.f));
  if (goal == 0 && level_ < 0.004f) level_ = 0;
  // Woken at night it shows only the time, in a colour that lets you sleep.
  follow(night_, quiet_ && !danger && story_ != Story::Notice, 1.5f);
  if (night_ > 0 && now >= kClockSet) {
    float keep = story_ >= Story::Message ? 0.5f : 0.10f;
    for (int y = 0; y < kHeight; y++)
      for (int x = 0; x < kWidth; x++) scene_.c.px[y][x] = scale(scene_.c.px[y][x], lerpf(1.f, keep, night_));
    char face[16];
    write_clock(face, sizeof face, now, set, false);
    scene_.c.text(art::numerals, 4, 3, face, hex(0xFF5A2A), night_);
  }
  return scene_;
}

}  // namespace drift
