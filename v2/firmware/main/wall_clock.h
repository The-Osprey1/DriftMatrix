// The time of day: from the clock chip at start, then from the network.
#pragma once

namespace wall {

double now();               // Unix seconds, or seconds since start while unknown
bool known();
const char* source();       // "network", "chip" or "none"
void set_from_chip(double unix_s);

// Asks the time servers from now on. Safe to call again with other servers.
void follow(const char* first, const char* second);
// True once after each answer from the network, for writing the clock chip.
bool fresh();

// A zone such as "PST8PDT,M3.2.0,M11.1.0", which knows its own summer time.
bool zone_ok(const char* zone);
int offset_of(const char* zone, double unix_s);  // seconds east of universal time

}  // namespace wall
