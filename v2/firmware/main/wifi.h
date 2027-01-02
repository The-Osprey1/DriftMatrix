// Joining the owner's network, and the display's own network for first setup.
#pragma once
#include <cstddef>

namespace wifi {

void choose_password();      // for the setup network, before begin
void begin();
void step();                 // a moment's work, for the network task
bool joined();
bool own_network();          // the setup network is up

// Opens the setup network. Happens by itself only while no network is known.
void open_setup();
// Joins this network, and keeps it only if that works. Otherwise the display
// goes back to where it was and `trouble` says why.
void try_network(const char* ssid, const char* password);
bool trying();
const char* trouble();       // a sentence, or "" when all is well

int joins();                 // since the start
int signal();                // in dBm, 0 when not joined
bool address(char (&to)[16]);
void say_address();          // on the display, for a while

struct Network {
  char ssid[33];
  int signal;
  bool locked;
};
int scan(Network* to, int most);  // takes two seconds or so; strongest first

}  // namespace wifi
