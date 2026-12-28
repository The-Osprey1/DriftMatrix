// Answers to its own name: "driftmatrix.local" on the home network, and to
// every name on the setup network, so that phones open the setup page.
#pragma once

namespace names {

void begin();
void listen();              // the address on the home network is new
void catch_all(bool on);    // the setup network is open

}  // namespace names
