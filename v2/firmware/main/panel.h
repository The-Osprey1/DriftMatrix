// The two LED panels: brightness, the current limit and the way out.
#pragma once
#include "drift/gfx.h"

namespace panel {

bool begin(int chip);  // one of config::kPanelChips
// For panels that hang upside down, or that have green and blue the other way
// round. Counts from the next picture.
void arrange(bool turned, bool swapped);
// Prepares a picture. `brightness` is 0..1 as the eye sees it; 0 is dark.
void paint(const drift::Rgb (&picture)[drift::kHeight][drift::kWidth], float brightness);
// Shows what was painted and waits until the picture before it is off the panel.
void flip();
// Stops every signal to the panels, and starts them again. The last picture
// must be a dark one. For measuring what the signals do to the radio.
void rest();
void wake();
// What the last picture draws, an estimate in amperes.
float amps();

}  // namespace panel
