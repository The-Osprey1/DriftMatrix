// The facts the display finds out by itself, from public services on the web.
#pragma once
#include "writer.h"

namespace feeds {

void step();                  // for the network task: fetches one thing when one is due
void write_state(Writer& w);  // {"weather":{"age":412,"tries":0,"error":""}, ...}

}  // namespace feeds
