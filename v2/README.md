# DriftMatrix V2

A display for a desk that shows one living world instead of a slideshow of
pages. The window is 128 by 32 lamps. The world behind it is 237 dots tall and
runs from the Moon down to the sea floor.

![The finished clock, drawn from the model of the case](hardware/case/front.jpg)

It is complete by itself: time, weather, tides, warnings, earthquakes, the Sun
and the Moon need no computer. A PC adds what only it knows, such as the song
that is playing.

**Nothing here has run on real hardware yet.** The engine runs on a PC and in
the browser, and the firmware runs in Espressif's emulator. See [What is not proven](#what-is-not-proven).

## Three gestures

- **Turn** the knob to rise or sink through the world.
- **Press** to hear more, or to say "seen" to a warning or a message.
- **Hold** to start a 25 minute focus dive, or to stop it.

Keys on a macro pad do the same through the [PC companion](bridge/README.md#keys-and-macros), and so do
the buttons on the settings page. The display also runs without a knob.

## What is where

| Folder | What it holds |
| --- | --- |
| `core/` | The engine: facts and time go in, a picture comes out. Plain C++17, the same code everywhere |
| `art/` | Every animal, plant and letter, drawn by hand as text |
| `firmware/` | The device: panels, Wi-Fi, feeds, sensors, settings page, updates |
| `bridge/` | The companion for a Windows PC: music, calendar, notifications, computer load |
| `sim/` | The engine in a web page |
| `hardware/` | Parts, wiring, and the case with files to print it |
| `docs/protocol.md` | How anything on the home network talks to the display |
| `tests/` | The suite |

## Try it without hardware

```
python v2/tools/build_art.py          # turns art/ into core/gen/
python v2/tools/simulator.py          # the display on http://127.0.0.1:8032/view
```

`simulator.py` needs Python 3.11 and a C++ compiler. To rebuild the web page:

```
WASI_SDK=/path/to/wasi-sdk v2/sim/build.sh v2/sim/drift.wasm
python v2/sim/page.py v2/sim/drift.wasm v2/sim/page.html
```

Run the tests with `cd v2 && python -m pytest`.

## How it thinks

Everything the display learns arrives as a **signal**: a typed fact with the
time it was true (`core/include/drift/signals.h`). Facts go stale by
themselves, so nothing has to be taken down when a sender dies.

`Display` picks one **story** at a time, most urgent first: a notice from the
device itself, a warning, an earthquake, a message, a focus dive, a meeting, a
welcome back, music, and otherwise the day as it is. Messages wait until a
running focus dive is over; warnings and earthquakes do not. A story moves the
camera and chooses the words. The painters then draw the world back to front, and the
clock goes on top, always in the same place.

Drawing uses no heap, no files and no network, and the same inputs always give
the same picture. That is what lets one engine run in the device, in the
browser and in the tests.

## Rules that keep it good

- The time is always visible in the top left corner, except when the device
  does not know it.
- One thing asks for attention: the lighthouse. Nothing else blinks.
- A fact becomes something in the world before it becomes a number on a page.
- Never show a guess as a fact. Stale or missing means not shown.
- Art follows `art/README.md`. If nobody can name the animal, redraw it.
- Quiet hours are dark. Only danger lights the lamps.

## What is not proven

1. Wi-Fi reception with the antenna behind two LED panels. Test this first,
   before making the case.
2. Drawing speed on the real chip. The target is 40 pictures a second.
3. Colour, softness and night brightness of the bare lamps, and through the printed
   front.
4. Power use. The firmware limits the current from an estimate, not a
   measurement.
5. The case. Its warmth, balance and fit are calculated, not tried. Its sliding base and folding stand
   for the [top of a monitor](hardware/case/#on-a-monitor) are drawn and calculated, and nobody has printed them.
