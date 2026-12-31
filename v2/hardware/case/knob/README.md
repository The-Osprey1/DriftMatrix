# The knob

A control knob for the clock, 28 mm wide and 16 mm high, cut from 30 mm round bar.
Its grip is diamond knurling, engraved line by line with a V-shaped bit while the
4th axis of a Makera Z1 turns the bar. The bore is a second setup, on the machine
without the 4th axis.

![The knob on the clock](../knob.jpg)

It fits the 15 mm shaft of the [Arduino Modulino Knob](https://store-usa.arduino.cc/products/modulino-knob),
which sits under a plate in the top of the case. The plate slides out, so another knob or
another board can take its place later.

**This is a plan, not a proven program.** Nobody has cut it yet. Have someone who
knows machining check it, look at the simulation, and make a first pass in the air.
The white plastic knob that comes with the board works until then.

| File | What it is |
| --- | --- |
| `knob-before-knurling.step` | The knob as a solid, without the knurl. The tool paths need this one and the lines below |
| `knob-finished.stl` | The finished knob with its knurl, made of triangles. It is for looking at and for comparing a simulation with, not for tool paths |
| `knurl-lines.dxf` | The 96 lines of the knurl, laid out flat, for a wrapped tool path |
| `holding-collar.stl` | A printed block that holds the knob upside down in the vise. PETG, 6 walls, 100% infill |

## The knurl in numbers

| | |
| --- | --- |
| Lines | 48 leaning one way, then 48 leaning the other way |
| Angle | 30 degrees from the bar's axis |
| Cutter | V-shaped, 90 degrees, 0.1 mm tip |
| Depth | 0.6 mm, which makes each groove 1.3 mm wide |
| Diamonds | About 1.8 mm wide and 3.2 mm tall |
| Flat left on top of each | About 0.3 mm, so it grips but is not sharp |

A shallower cut leaves larger flats and a softer feel. Do not go deeper than
0.7 mm: the flats then almost disappear, and the points get sharp.

## Before you start

- **Check your chuck.** Makera gives the 4th axis as
  [80 mm across and 150 mm long](https://www.makera.com/products/makera-z1-4th-axis-module),
  but does not say what size of bar its chuck grips. It has to take 30 mm.
- **Check your bits.** You need the 90 degree bit for metal. The 60 degree one also
  works. At the same depth it makes grooves about 0.8 mm wide, with larger flats.
- **Measure the shaft** of your knob board, with its white knob pulled off. The bore is drawn
  at 6.05 mm for a 6 mm shaft. Fit the plate and measure how far the shaft stands out of the
  case, too. It should be about 10 mm, with a flat of about 7 mm at its end. If it is shorter
  or longer, change the bore's depth and the height of the set screw's hole before you cut.
- **Print the collar** and try it on the bar once it is cut to 28 mm. The knob
  should slide in by hand.
- **Try the knurl on scrap first.** A piece of the same bar, or plastic, is enough
  to see whether the lines meet and to feel the depth.
- Wear safety glasses, keep the lid closed, and stay with the machine.

**Metal:** make the first one in aluminum 6061. Brass looks and feels heavier, about 72 g
against 23 g, but it cuts at half the depth, so it takes two to three times as
long.

## Room for every cutter

Check this against your own bits before you make any tool path. No tool paths are included here, on purpose.
The sizes are from the drawing, and Makera's 2 mm bit has 8 mm of edge under a
[3.175 mm shank](https://core-electronics.com.au/makera-spiral-o-single-flute-bit-for-metal-3-175mm-shank-2mm-x-8mm.html).

| Cut | Cutter | What could touch | Room |
| --- | --- | --- | --- |
| Ring under the knurl | 2 mm flat | 0.8 mm deep, so only the edge goes in | 7.2 mm of edge above it |
| Knurl | 90 degree V, 0.1 mm tip | Its cut is 1.3 mm wide at 0.6 mm deep, and it starts in the ring, which is 2 mm wide | 0.35 mm on each side |
| Set screw's hole, wide part | 2 mm flat | 5.5 mm deep, less than the 8 mm of edge | 2.5 mm of edge above it |
| Set screw's hole, narrow part | 2 mm flat | 11.5 mm deep, so 3.5 mm of the shank goes into the wide part. Circling a 2.5 mm hole, the shank sweeps 3.675 mm | 0.26 mm on each side in 4.2 mm. In the earlier 3.6 mm it would have rubbed |
| Bore | 3.175 mm flat, 12 mm of edge | 10 mm deep. The shank is no wider than the cutter | 2 mm of edge above it |
| Neck | 3.175 mm flat, 12 mm of edge | 10 mm deep in a groove 4.5 mm wide | 2 mm of edge above it |

⚠ **Still to check on your machine:** how far each bit stands out of its holder. For the set screw's hole and the neck the holder has to
clear the bar, and for the bore it has to clear the collar and the vise. Run the simulation with your real holder and chuck in it.

## Cutters and speeds

These are Makera's own starting values from
[its speeds and feeds page](https://wiki.makera.com/speeds-and-feeds), written for
its own bits. It says to start testing from the lower limit.

All of them run at 12,000 turns a minute. Each cell gives the feed, then the plunge, in
millimeters a minute, then the depth of one pass.

| Cutter for metal | Aluminum | Brass |
| --- | --- | --- |
| Flat, 3.175 mm (1/8 inch), 12 mm of edge | 500, 200, 0.2 mm | 300, 100, 0.1 mm |
| Ball nose, 3.175 mm, 10 mm of edge | 500, 200, 0.2 mm | 500, 200, 0.1 mm |
| Flat, 2 mm, 8 mm of edge | 500, 200, 0.15 mm | 300, 100, 0.1 mm |
| **V-shaped, 90 degrees, 0.1 mm tip** (listed as chamfering) | 600, 200, 0.2 mm | 500, 200, 0.1 mm |
| V-shaped, 60 degrees, 0.1 mm tip (listed as engraving, metal) | 500, 200, 0.2 mm | 300, 100, 0.1 mm |

You also need an M3 tap, a hacksaw, a brass brush, and an M3 × 5 set screw.

## Setup 1: on the 4th axis

Grip the bar with about 35 mm sticking out. The domed top of the knob is the free
end. Zero on the bar's axis and on its end.

1. **Outside.** Flat 1/8 inch cutter, with the bar turning. Take it from 30 to
   28 mm over a length of 22 mm. The knurl is only as even as this surface, so
   finish with a light pass.
2. **Dome and soft edge.** Ball nose, bar turning. The top is a gentle dome, so the
   cutter's shank stays clear while it points straight down.
3. **Ring under the knurl.** Flat 2 mm cutter, bar turning. 2 mm wide and 0.8 mm
   deep, from 3.4 to 5.4 mm above the underside. The V-shaped bit starts its lines
   in this ring, so the plain foot below stays clean. The probe and the collar
   need that foot.
4. **Knurl.** V-shaped bit, pointing straight down at the bar's axis. Each line
   starts in the ring and runs off the top edge, so the bit only ever plunges in air.
   Cut all 48 lines one way, then all 48 the other way. Take 3 passes in aluminum
   or 6 in brass. Go over it with the brass brush afterwards.
5. **Set screw's hole.** Flat 2 mm cutter, in circles, 7 mm up from the
   underside. First 4.2 mm wide and 5.5 mm deep, then 2.5 mm wide to 11.5 mm deep. The first part has to be this wide: see
   [Room for every cutter](#room-for-every-cutter).
6. **Neck.** Flat 1/8 inch cutter, bar turning. A groove 4.5 mm wide behind the
   knob, 10 mm deep, which leaves about 8 mm in the middle. Leave 0.3 mm of extra
   metal on the underside.
7. **Stop the machine,** take the bar out, and saw through the neck by hand. Never
   let the cutter part it off, because the knob would fly.

### Making the knurl's tool path

The way to do it is a wrapped tool path: flat lines that the software rolls around
the bar.

- **Fusion 360** can
  [wrap a 2D contour around a cylinder](https://www.autodesk.com/products/fusion-360/blog/4th-axis-wrapping-fusion-360/).
  Line up the X axis with the bar, import `knurl-lines.dxf`, wrap onto the 28 mm
  face of `knob-before-knurling.step`, and set the depth to 0.6 mm with no sideways
  offset. In the file, X is the height above the knob's underside, and Y is the
  distance around the bar. The gray box shows the knob's side, and is not a cut. Its
  height of 87.96 mm is one full turn.
- **Makera CAM** (the newer Makera Studio was not checked): [its guide](https://wiki.makera.com/software/MakeraCAM_userguide)
  describes one kind of 4th axis path, which follows the whole surface of a 3D model.
  It does not mention wrapped lines. Following the whole surface would take far
  longer and leave softer diamonds.

⚠ **Not checked:** which Fusion post processor suits the Z1's 4th axis, and
whether your Fusion plan includes wrapped paths. Look at the first lines of the
program. The A axis should turn about 26 degrees along each line.

## Setup 2: upside down in the vise

![The knob in its collar](collar.png)

The bore cannot be cut on the 4th axis, because there the spindle always points at
the side of the bar.

1. Put the knob in the collar, dome down. Clamp the collar in the vise so that the
   jaws close its slit. The collar grips the plain foot, not the knurl, and the foot stands 1.2 mm above the block.
2. Find the middle by probing the foot at four places. The probe has about 1.5 mm of foot to touch before the underside is cut.
3. Mill the stub and the underside flat, to a height of 16 mm.
4. Mill the bore with the flat 1/8 inch cutter in circles, 6.05 mm wide and
   10 mm deep. Cut it 0.1 mm small first, try the shaft, and only then cut to
   size. Do not unclamp in between.
5. Bevel the edge of the foot by 0.6 mm and the edge of the bore by 0.4 mm.

## Finish

Tap the side hole M3 by hand, with a drop of oil. Take the sharp edges off with a
fine file, and run a thumb over the knurl with care the first time. Fit it with
the set screw on the flat of the shaft, **1.5 mm clear of the case**, and tighten gently. Press it: it has to click before it
touches. The switch moves [0.2 to 0.8 mm](https://www.mouser.com/catalog/specsheets/Bourns_06062023_PEC11J_datasheet.pdf), by the data sheet of
the Bourns part that this kind of board uses. Try it on yours.

The knurl should take about 15 minutes in aluminum and 30 in brass. The whole knob
is roughly an hour and a quarter in aluminum and three in brass, without the time to
set up.
