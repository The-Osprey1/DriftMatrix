// The whole display: give it facts and time, get a picture.
//
// Three gestures are all there is to learn. Turn: rise or sink through the
// world. Press: tell me more. Hold: start a focus dive, or stop one.
#pragma once
#include "drift/almanac.h"
#include "drift/cast.h"
#include "drift/world.h"

namespace drift {

// What the display is busy with, most urgent last.
enum class Story : uint8_t { Idle, Welcome, Media, Event, Focus, Message, Quake, Alert, Notice };

struct Caption {
  Text<40> small;          // a quiet label
  Text<128> words;         // what it says
  uint32_t colour = 0xFFF7E8;
  uint32_t accent = 0x9FC4E8;
  enum Where : uint8_t { Beside, Under, Water } where = Beside;
  bool same(const Caption& o) const;
};

class Display {
 public:
  Settings set;
  Signals sig;

  void begin(double now);
  // Draws the moment `now`; dt is the time since the last frame, in seconds.
  const Scene& frame(double now, float dt);

  // The bare world with nothing written on it, from any height.
  const Scene& view(double now, int top);

  void turn(int steps);
  void press();
  void hold();
  void someone(bool near);        // from the presence sensor
  void ambient(float lux);        // from the light sensor
  // The device speaking about itself, such as how to join its network. Stays
  // until it is called with empty words.
  void notice(const char* small, const char* words);

  // 0..1 for the lamps, eased. 0 means the panel should be off.
  float brightness() const { return level_; }
  Story story() const { return story_; }
  Place place() const { return heading_; }
  float camera() const { return scene_.cam; }
  const Caption& caption() const { return shown_; }
  bool quiet() const { return quiet_; }
  int dives() const { return dives_; }
  bool diving() const { return running(now_); }  // a focus session or a rest is under way
  const Almanac& almanac() const { return almanac_; }

 private:
  bool running(double now) const { return sig.focus.started > 0 && now < sig.focus.started + sig.focus.length; }
  void rebase(double jump);
  void take_letters(double now);
  void put_away();                // the letter that was just read
  void choose(double now, float dt);
  void sail(float dt);
  void say(double now, float dt);
  void paint(double now);
  void overlay(double now);
  int facts(Place place, double now, Caption* out, int most) const;
  Place wander(double now) const;

  Scene scene_;
  Almanac almanac_;
  Mood mood_;
  double now_ = 0;
  float t_ = 0;
  double life_ = 0;
  // Camera
  Place heading_ = Place::Shore;
  Place chosen_ = Place::Shore;     // by hand, while `held_until_` lasts
  float speed_ = 0;
  double held_until_ = 0;         // the knob decides until then
  // Story
  Story story_ = Story::Idle;
  double story_at_ = 0;
  double told_ = 0;               // which warning, quake or letter the story is about
  float shown_for_ = 0;           // seconds this story has been up with the lamps on
  double seen_alert_ = 0, seen_quake_ = 0;
  Message letters_[4], taken_;    // waiting to be read, the first one first
  int waiting_ = 0;
  Text<96> song_;
  double welcome_until_ = 0, near_at_ = 0, away_at_ = 0, touched_at_ = -1e9;
  bool near_ = false, ever_near_ = false;
  double focus_done_ = 0;
  int dives_ = 0, dives_day_ = 0;
  // Words
  Caption shown_, next_, notice_;
  float caption_in_ = 0;
  float words_for_ = 0;           // how long these words have been up
  int page_ = 0;
  double page_at_ = 0;
  float ribbon_ = 0, record_ = 0, aside_ = 1;
  // Light
  bool quiet_ = false;
  float lux_ = 120, level_ = 0.5f, night_ = 0;
};

}  // namespace drift
