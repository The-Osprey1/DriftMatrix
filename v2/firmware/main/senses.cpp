#include "senses.h"

#include <atomic>
#include <cmath>
#include <cstring>
#include <mutex>

#include "board.h"
#include "clicks.h"
#include "drift/almanac.h"
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "mail.h"
#include "stage.h"
#include "wall_clock.h"
#include "wifi.h"

namespace senses {

namespace {

const char* kTag = "senses";

double uptime() { return esp_timer_get_time() / 1e6; }

std::mutex lock;  // for `felt`, which the web server reports
State felt;       // the readings; `state` adds which parts are there
std::atomic<bool> clock_is_due{false};

// ---- parts on the bus ----------------------------------------------------

i2c_master_bus_handle_t bus;

struct Part {
  const char* name;
  uint8_t address;
  bool (*start)(Part&);     // sets it up; false when it is not what we think
  bool (*read)(Part&);
  double every;             // seconds between readings
  std::atomic<bool> here{false};
  i2c_master_dev_handle_t line = nullptr;
  double due = 0;
  int misses = 0;

  bool send(std::initializer_list<uint8_t> bytes) { return i2c_master_transmit(line, bytes.begin(), bytes.size(), 20) == ESP_OK; }
  bool receive(uint8_t* to, size_t n) { return i2c_master_receive(line, to, n, 20) == ESP_OK; }
  bool registers(uint8_t from, uint8_t* to, size_t n) { return i2c_master_transmit_receive(line, &from, 1, to, n, 20) == ESP_OK; }
};

// ---- gestures ------------------------------------------------------------

// A short press on release, a hold after most of a second.
void on_button(bool down) {
  static double since = 0;     // when it went down, 0 while up
  static bool spent = false;   // this press has already done something
  static bool asked = false;   // this press may open setup
  double t = uptime();
  if (down && since == 0) {
    since = t;
    spent = false;
    asked = t < 10;
  }
  if (down && asked) {
    // Held from the start: twelve seconds of that open setup.
    double held = t - since;
    if (held > 2 && !spent) spent = true, stage::notice("wi-fi setup", "keep holding", 11);
    if (held > 12) asked = false, wifi::open_setup();
  } else if (down && !spent && t - since > 0.7) {
    spent = true;
    mail::tell([](drift::Display& d) { d.hold(); });
  } else if (!down && since > 0) {
    if (!spent && t < 30) wifi::say_address();
    else if (!spent) mail::tell([](drift::Display& d) { d.press(); });
    if (spent && asked) stage::notice("", "", 0.1f);
    since = 0;
  }
}

void on_turn(int steps) {
  if (steps) mail::tell([steps](drift::Display& d) { d.turn(steps); });
}

// ---- knob: Adafruit 5880, a rotary encoder with its own small processor ---

constexpr uint32_t kSwitch = 1u << 24;
bool knob_down = false;

// It needs a moment between the question and the answer.
bool knob_ask(Part& p, uint8_t group, uint8_t what, uint8_t* to, size_t n) {
  if (!p.send({group, what})) return false;
  esp_rom_delay_us(300);
  return p.receive(to, n);
}
bool knob_start(Part& p) {
  uint8_t turns[4];
  // The switch is an input held high; pressing pulls it low.
  bool ok = p.send({0x01, 0x03, 1, 0, 0, 0}) && p.send({0x01, 0x0B, 1, 0, 0, 0}) && p.send({0x01, 0x05, 1, 0, 0, 0});
  return ok && knob_ask(p, 0x11, 0x40, turns, 4);  // turns from before we looked do not count
}
bool knob_read(Part& p) {
  uint8_t b[4];
  if (!knob_ask(p, 0x11, 0x40, b, 4)) return false;
  // It counts clockwise as less. Clockwise sinks, as scrolling down does.
  on_turn(-int32_t(uint32_t(b[0]) << 24 | b[1] << 16 | b[2] << 8 | b[3]));
  if (!knob_ask(p, 0x01, 0x04, b, 4)) return false;
  knob_down = !((uint32_t(b[0]) << 24) & kSwitch);
  return true;
}

// ---- knob: Arduino Modulino Knob --------------------------------------------

Clicks clicks;

// It answers with what it is, its count (low byte first) and whether it is down.
bool modulino_ask(Part& p, int16_t* count, bool* down) {
  uint8_t b[4];
  if (!p.receive(b, 4) || (b[0] != 0x74 && b[0] != 0x76)) return false;
  *count = int16_t(b[1] | b[2] << 8);
  *down = b[3];
  return true;
}
bool modulino_start(Part& p) {
  int16_t count;
  bool ok = modulino_ask(p, &count, &knob_down);
  if (ok) clicks.start(count);
  return ok;
}
bool modulino_read(Part& p) {
  int16_t count;
  if (!modulino_ask(p, &count, &knob_down)) return false;
  on_turn(clicks.read(count, uptime()));
  return true;
}

// ---- light: VEML7700, or the analog sensor on the board -------------------

void on_light(float lux) {
  mail::tell([lux](drift::Display& d) { d.ambient(lux); });
  std::lock_guard<std::mutex> hold(lock);
  felt.lux = lux;
}

bool light_start(Part& p) { return p.send({0x00, 0x00, 0x00}); }  // on, gain 1, a tenth of a second
bool light_read(Part& p) {
  uint8_t b[2];
  if (!p.registers(0x04, b, 2)) return false;
  // At this setting one step is 0.0672 lux and the scale ends near 4,400, more
  // than any desk indoors.
  on_light((b[1] << 8 | b[0]) * 0.0672f);
  return true;
}

adc_oneshot_unit_handle_t meter;  // null on a board without one
adc_cali_handle_t meter_scale;
adc_channel_t meter_channel;

void analog_begin() {
  if (kBoard.light < 0) return;
  adc_unit_t unit;
  if (adc_oneshot_io_to_channel(kBoard.light, &unit, &meter_channel) != ESP_OK) return;
  adc_oneshot_unit_init_cfg_t set = {};
  set.unit_id = unit;
  if (adc_oneshot_new_unit(&set, &meter) != ESP_OK) return;
  adc_oneshot_chan_cfg_t channel = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
  adc_oneshot_config_channel(meter, meter_channel, &channel);
  adc_cali_curve_fitting_config_t scale = {.unit_id = unit, .chan = meter_channel, .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
  if (adc_cali_create_scheme_curve_fitting(&scale, &meter_scale) != ESP_OK) meter = nullptr;
}
void analog_read() {
  int millivolts;
  if (adc_oneshot_get_calibrated_result(meter, meter_scale, meter_channel, &millivolts) != ESP_OK) return;
  // A phototransistor over 10 kilohms: roughly 4 millivolts for each lux. Parts
  // differ, but the eye and the engine only care about large steps.
  on_light(millivolts / 4.f);
}

// ---- climate: SHTC3 --------------------------------------------------------

bool climate_start(Part& p) {
  bool ok = p.send({0x35, 0x17});  // wake
  esp_rom_delay_us(300);
  uint8_t id[3];
  ok = ok && p.send({0xEF, 0xC8}) && p.receive(id, 3) && (id[0] & 0x08) && (id[1] & 0x3F) == 0x07;
  return p.send({0xB0, 0x98}) && ok;  // sleep
}
bool climate_check(const uint8_t* b) {  // two bytes and their checksum
  uint8_t sum = 0xFF;
  for (int i = 0; i < 2; i++) {
    sum ^= b[i];
    for (int bit = 0; bit < 8; bit++) sum = sum & 0x80 ? sum << 1 ^ 0x31 : sum << 1;
  }
  return sum == b[2];
}
bool climate_read(Part& p) {
  uint8_t b[6];
  if (!p.send({0x35, 0x17})) return false;
  esp_rom_delay_us(300);
  if (!p.send({0x78, 0x66})) return false;  // measure, temperature first
  vTaskDelay(pdMS_TO_TICKS(16));
  bool ok = p.receive(b, 6) && climate_check(b) && climate_check(b + 3);
  p.send({0xB0, 0x98});
  if (!ok) return false;
  std::lock_guard<std::mutex> hold(lock);
  felt.celsius = -45 + 175 * (b[0] << 8 | b[1]) / 65536.f;
  felt.humidity = 100 * (b[3] << 8 | b[4]) / 65536.f;
  return true;
}

// ---- clock chip: PCF85063 --------------------------------------------------

int from_bcd(uint8_t v) { return (v >> 4) * 10 + (v & 15); }
uint8_t to_bcd(int v) { return uint8_t(v / 10 << 4 | v % 10); }

bool chip_start(Part& p) {
  uint8_t b[7];
  if (!p.registers(0x04, b, 7)) return false;
  // The top bit of the seconds says that the battery ran out.
  if (!wall::known() && !(b[0] & 0x80))
    wall::set_from_chip(drift::unix_of(2000 + from_bcd(b[6]), from_bcd(b[5] & 0x1F), from_bcd(b[3] & 0x3F), from_bcd(b[2] & 0x3F), from_bcd(b[1] & 0x7F), from_bcd(b[0])));
  return true;
}
bool chip_read(Part& p) {
  uint8_t second;
  if (!clock_is_due.exchange(false)) return p.registers(0x04, &second, 1);
  drift::Civil c = drift::civil(wall::now(), 0);
  return p.send({0x04, to_bcd(c.second), to_bcd(c.minute), to_bcd(c.hour), to_bcd(c.day), uint8_t(c.weekday), to_bcd(c.month), to_bcd(c.year % 100)});
}

// ---- presence: DFRobot C4001, a small radar ---------------------------------

constexpr int kNear = 200;     // centimetres: at the desk, not across the room
constexpr double kStill = 30;  // seconds; a person reading may vanish for a while

void on_presence(bool working, bool someone) {
  bool changed;
  {
    std::lock_guard<std::mutex> hold(lock);
    changed = someone != felt.someone || working != felt.presence;
    felt.someone = someone;
    felt.presence = working;
  }
  if (changed) mail::tell([someone](drift::Display& d) { d.someone(someone); });
}

bool radar_start(Part& p) {
  uint8_t status, now[6];
  if (!p.registers(0x00, &status, 1) || !p.registers(0x25, now, 6)) return false;
  if (status & 0x02) {  // it measures speed; ask for presence and look again later
    p.send({0x02, 0x3B});
    return false;
  }
  // From 30 cm to 240 cm, the shortest reach it takes, and woken within `kNear`.
  // It remembers, so this is written only once.
  const uint8_t want[6] = {30, 0, 240, 0, kNear & 255, kNear >> 8};
  if (memcmp(now, want, 6)) {
    if (!p.send({0x25, want[0], want[1], want[2], want[3], want[4], want[5]}) || !p.send({0x02, 0x5C})) return false;
    vTaskDelay(pdMS_TO_TICKS(500));
  }
  return true;
}
bool radar_read(Part& p) {
  static double heard = -kStill;
  uint8_t result;
  if (!p.registers(0x10, &result, 1)) return false;
  if (result & 1) heard = uptime();
  on_presence(true, uptime() - heard < kStill);
  return true;
}

// --------------------------------------------------------------------------

Part parts[] = {
    {"clock chip", 0x51, chip_start, chip_read, 10},
    {"knob", 0x36, knob_start, knob_read, 0.015},
    {"knob", 0x3A, modulino_start, modulino_read, 0.015},  // its papers give both
    {"knob", 0x3B, modulino_start, modulino_read, 0.015},
    {"light sensor", 0x10, light_start, light_read, 0.5},
    {"climate sensor", 0x70, climate_start, climate_read, 60},
    {"presence sensor", 0x2A, radar_start, radar_read, 0.25},
};
Part &clock_chip = parts[0], &light = parts[4], &climate = parts[5], &radar = parts[6];
bool is_knob(const Part& p) { return p.address == 0x36 || p.address == 0x3A || p.address == 0x3B; }

void look_for(Part& p) {
  p.here = p.start(p);
  p.misses = 0;
  p.due = uptime() + (p.here ? 0 : 20);
  if (p.here) ESP_LOGI(kTag, "found the %s", p.name);
}

void step_part(Part& p) {
  if (uptime() < p.due) return;
  if (!p.here) return look_for(p);
  p.due = uptime() + p.every;
  if (p.read(p)) {
    p.misses = 0;
  } else if (++p.misses >= 5) {
    ESP_LOGW(kTag, "lost the %s", p.name);
    p.here = false;
    if (is_knob(p)) knob_down = false;
    if (&p == &radar) on_presence(false, false);
    p.due = uptime() + 20;
    i2c_master_bus_reset(bus);  // in case it stopped in the middle of a word
  }
}

bool pressed(int8_t pin) { return pin >= 0 && gpio_get_level(gpio_num_t(pin)) == 0; }

void feel(void*) {
  bool up = false, down = false;
  double light_due = 0;
  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(10));
    for (Part& p : parts) step_part(p);
    on_button(knob_down || pressed(kBoard.press));
    if (pressed(kBoard.up) != up) up = !up, on_turn(up ? -1 : 0);
    if (pressed(kBoard.down) != down) down = !down, on_turn(down ? 1 : 0);
    if (meter && !light.here && uptime() >= light_due) light_due = uptime() + 0.5, analog_read();
  }
}

}  // namespace

void begin() {
  esp_log_level_set("i2c.master", ESP_LOG_NONE);  // a missing part is not an error here
  i2c_master_bus_config_t set = {};
  set.i2c_port = I2C_NUM_0;
  set.sda_io_num = gpio_num_t(kBoard.sda);
  set.scl_io_num = gpio_num_t(kBoard.scl);
  set.clk_source = I2C_CLK_SRC_DEFAULT;
  set.glitch_ignore_cnt = 7;
  set.flags.enable_internal_pullup = true;
  ESP_ERROR_CHECK(i2c_new_master_bus(&set, &bus));
  for (Part& p : parts) {
    i2c_device_config_t line = {};
    line.dev_addr_length = I2C_ADDR_BIT_LEN_7;
    line.device_address = p.address;
    line.scl_speed_hz = 100000;
    ESP_ERROR_CHECK(i2c_master_bus_add_device(bus, &line, &p.line));
  }
  for (int8_t pin : {kBoard.press, kBoard.up, kBoard.down})
    if (pin >= 0) {
      gpio_set_direction(gpio_num_t(pin), GPIO_MODE_INPUT);
      gpio_pullup_en(gpio_num_t(pin));
    }
  analog_begin();
  look_for(clock_chip);  // the time, before the first picture
  xTaskCreatePinnedToCore(feel, "senses", 4096, nullptr, 4, nullptr, 0);
}

State state() {
  std::lock_guard<std::mutex> hold(lock);
  State s = felt;
  s.clock = clock_chip.here;
  s.knob = false;
  for (const Part& p : parts) s.knob |= is_knob(p) && p.here;
  s.light = light.here || meter;
  s.climate = climate.here && s.humidity > 0;
  return s;
}

void write_clock() { clock_is_due = true; }

}  // namespace senses
