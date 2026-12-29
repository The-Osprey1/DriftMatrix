// The picture that shows whether the panels are wired and set up right.
#pragma once
#include "drift/gfx.h"

namespace drift {

// Each panel says which one it is, which way is up and what every colour
// should be. A white line crosses both, so a missing column shows.
void test_card(Canvas& c, double seconds);

}  // namespace drift
