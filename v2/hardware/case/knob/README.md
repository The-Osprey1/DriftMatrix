# The knob

A control knob for the clock, 26 mm wide and 18 mm high, cut from **30 mm round aluminum bar** (6061).
Fine rings cover its top, as on a turned hi-fi knob, round an "OD" in the script of the Osprey Designs
lettering. The grip is fine diamond knurling, engraved line by line while the 4th axis of a Makera Z1
turns the bar. Its plain foot sits 1.5 mm deep in a round recess in the top of the case.

![The knob on the clock](../knob.jpg)

![The knob by itself](knob-close-up.jpg)

It fits the 15 mm shaft of the [Arduino Modulino Knob](https://store-usa.arduino.cc/products/modulino-knob),
which sits under a plate in the top of the case. The plate slides out, so another knob or
another board can take its place later.

**This is a plan, not a proven program.** Nobody has cut it yet. Have someone who
knows machining check it, look at the simulation, and make a first pass in the air.
The white plastic knob that comes with the board works until then. If it is wider than 26 mm, it does not go into the recess.

| File | What it is |
| --- | --- |
| `knob-before-knurling.step` | The knob as a solid, without the knurl, the rings and the letters. The tool paths need this one and the lines below |
| `knurl-lines.dxf` | The 128 lines of the knurl, laid out flat, for a wrapped tool path |
| `top-engraving.dxf` | The top: layer `RINGS` has the middle of each ring, to follow with the cutter on the line. Layer `LETTERS` has the outline of the O and the D, to clear inside. `EDGE_NOT_A_CUT` is the knob's edge |
| `od-letters.svg` | The O and the D alone, 15 mm wide |
| `knob-finished.stl` | The finished knob, made of triangles. It is for looking at and for comparing a simulation with, not for tool paths |
| `holding-collar.stl` | A printed block that holds the knob upside down in the vise, for the bore. PETG, 6 walls, 100% infill |
| `engraving-block.stl` | A printed block that holds the knob right way up, for the top. Printed the same way |

## How it comes out of a 30 mm bar

| | Width | What is cut off all round |
| --- | --- | --- |
| The bar | 30 mm | |
| Grip | 26 mm | 2 mm |
| Foot and cap | 25 mm | 2.5 mm |

So a bar that runs 0.5 mm off center in the chuck still cleans up. About 30 mm of bar is used per knob, and about 40 mm
more stays in the chuck or sticks out as spare. The knob weighs 23 g.

## The pattern in numbers

| | Knurl | Rings on the top | OD |
| --- | --- | --- | --- |
| Count | 64 lines each way | 34, 0.35 mm apart | 15 mm wide, 7.9 mm high |
| Cutter | V-shaped, 90 degrees, 0.1 mm tip | The same | V-shaped, 30 degrees, 0.2 mm flat tip |
| Depth | 0.35 mm | 0.08 mm | 0.4 mm |
| Width of a line | 0.8 mm | 0.26 mm | The thinnest stroke is 0.49 mm. The cutter needs 0.41 mm |
| Metal left between two lines | 0.3 mm, flat, so it grips but is not sharp | 0.09 mm | |

The knurl leans 30 degrees from the bar's axis. Do not cut it deeper than 0.4 mm: its points then get sharp.
The rings stop 0.3 mm short of the letters, which leaves a smooth border round them.

## Before you start

- **Check your chuck.** Makera gives the 4th axis as
  [80 mm across and 150 mm long](https://www.makera.com/products/makera-z1-4th-axis-module),
  but does not say what size of bar its chuck grips. It has to take 30 mm.
- **Measure the shaft** of your knob board, with its white knob pulled off. The bore is drawn
  at 6.05 mm for a 6 mm shaft. The shaft should stand 15 mm out of the round body, with a flat of about 7 mm at its end.
  If it is shorter or longer, change the bore's depth and the height of the set screw's hole before you cut.
- **Print both blocks** and try them on the bar once the foot is cut to 25 mm. The knob
  should slide in by hand.
- **Try the knurl, the rings and the letters on scrap first.** The rings are only 0.08 mm deep, so they show every
  fault in the height. If they come out uneven, mill the top flat again in the same clamping.
- Wear safety glasses, keep the lid closed, and stay with the machine.

Brass works too. It weighs about 73 g instead of 23 g, and cuts at half the depth, so it takes two to three times as long.

## Room for every cutter

Check this against your own bits before you make any tool path. No tool paths are included here, on purpose.
The sizes are from the drawing, and Makera's 2 mm bit has 8 mm of edge under a
[3.175 mm shank](https://core-electronics.com.au/makera-spiral-o-single-flute-bit-for-metal-3-175mm-shank-2mm-x-8mm.html).

| Cut | Cutter | What could touch | Room |
| --- | --- | --- | --- |
| Groove under the cap | 90 degree V | The groove has the cutter's own shape, 1.15 mm deep | The cap and the grip are cut before it |
| Knurl | 90 degree V, 0.1 mm tip | Its tip runs 12.65 mm from the middle. The foot and the cap are 12.5 mm | 0.15 mm under the tip at both ends, so each line starts and ends in air |
| Set screw's hole, wide part | 2 mm flat | 4 mm deep, less than the 8 mm of edge | 4 mm of edge above it |
| Set screw's hole, narrow part | 2 mm flat | 10 mm deep, so 2 mm of the shank goes into the wide part. Circling a 2.5 mm hole, the shank sweeps 3.675 mm | 0.26 mm on each side in 4.2 mm |
| Bore | 3.175 mm flat, 12 mm of edge | 10 mm deep. The shank is no wider than the cutter | 2 mm of edge above it |
| Neck | 3.175 mm flat, 12 mm of edge | 9 mm deep in a groove 4.5 mm wide | 3 mm of edge above it |
| Rings and letters | both V-shaped | The top is flat with nothing above it | Free |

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
| Flat, 2 mm, 8 mm of edge | 500, 200, 0.15 mm | 300, 100, 0.1 mm |
| **V-shaped, 90 degrees, 0.1 mm tip** (listed as chamfering) | 600, 200, 0.2 mm | 500, 200, 0.1 mm |
| V-shaped, 30 degrees, 0.2 mm flat tip | **Not listed.** The 60 degree one is: 500, 200, 0.2 mm. The 30 degree tip is weaker, so start at half of that | 300, 100, 0.1 mm for the 60 degree one. Start at half |

You also need an M3 tap, a hacksaw, a brass brush, and an M3 × 5 set screw.

## Setup 1: on the 4th axis

Grip the bar with about 35 mm sticking out. The top of the knob is the free
end. Zero on the bar's axis and on its end. Heights below are counted from the knob's underside.

1. **Outside.** Flat 1/8 inch cutter, with the bar turning. Take it from 30 to
   26 mm over a length of 24 mm. The knurl is only as even as this surface, so
   finish with a light pass. Then take the foot, from 0 to 5.8 mm, and the cap, from 16.7 mm to the end, down to 25 mm.
   Leave 0.3 mm of extra metal on the top. It comes off in Setup 3.
2. **Groove under the cap.** 90 degree V-shaped bit, pointing straight down at the bar's axis, bar turning.
   1.15 mm deep, measured from the grip, with its tip 16 mm up. About 6 passes.
3. **Knurl.** The same bit, without touching its height. Each line starts in the air over the foot and ends in the air over the groove.
   Cut all 64 lines one way, then all 64 the other way. Take 2 passes in aluminum
   or 4 in brass. Go over it with the brass brush afterwards.
4. **Set screw's hole.** Flat 2 mm cutter, in circles, 3.2 mm up. First 4.2 mm wide and 4 mm deep, then 2.5 mm wide to
   10 mm deep. Both depths count from the foot. The first part has to be this wide: see
   [Room for every cutter](#room-for-every-cutter).
5. **Neck.** Flat 1/8 inch cutter, bar turning. A groove 4.5 mm wide behind the
   knob, which leaves about 8 mm in the middle. Leave 0.3 mm of extra
   metal on the underside.
6. **Stop the machine,** take the bar out, and saw through the neck by hand. Never
   let the cutter part it off, because the knob would fly.

### Making the knurl's tool path

The way to do it is a wrapped tool path: flat lines that the software rolls around
the bar.

- **Fusion 360** can
  [wrap a 2D contour around a cylinder](https://www.autodesk.com/products/fusion-360/blog/4th-axis-wrapping-fusion-360/).
  Line up the X axis with the bar, import `knurl-lines.dxf`, wrap onto the 26 mm
  face of `knob-before-knurling.step`, and set the depth to 0.35 mm with no sideways
  offset. In the file, X is the height above the knob's underside, and Y is the
  distance around the bar. The gray box shows the knob's side, and is not a cut. Its
  height of 81.68 mm is one full turn.
- **Makera CAM** (the newer Makera Studio was not checked): [its guide](https://wiki.makera.com/software/MakeraCAM_userguide)
  describes one kind of 4th axis path, which follows the whole surface of a 3D model.
  It does not mention wrapped lines. Following the whole surface would take far
  longer and leave softer diamonds.

⚠ **Not checked:** which Fusion post processor suits the Z1's 4th axis, and
whether your Fusion plan includes wrapped paths. Look at the first lines of the
program. The A axis should turn about 27 degrees along each line.

## Setup 2: upside down, for the bore

![The knob in its two blocks](holding-blocks.jpg)

The bore cannot be cut on the 4th axis, because there the spindle always points at
the side of the bar.

1. Put the knob in the holding collar, top down. Clamp the collar in the vise so that the
   jaws close its slit. The collar grips the plain foot, not the knurl, and the foot stands 1.2 mm above the block.
2. Find the middle by probing the foot at four places.
3. Mill the stub and the underside flat, to a height of 18.3 mm.
4. Mill the bore with the flat 1/8 inch cutter in circles, 6.05 mm wide and
   10 mm deep. Cut it 0.1 mm small first, try the shaft, and only then cut to
   size. Do not unclamp in between.
5. Bevel the edge of the foot by 0.5 mm and the edge of the bore by 0.4 mm.

## Setup 3: right way up, for the top

Everything here happens in one clamping, so that the rings have the same depth all over.

1. Put the knob in the engraving block, underside down, and clamp it the same way.
2. Find the middle by probing the foot, where it stands 1.2 mm out of the block, or the edge of the cap.
3. Mill the top flat with the flat 1/8 inch cutter, down to a height of 18 mm. Bevel its edge by 0.3 mm with the 90 degree bit.
4. **Rings.** 90 degree bit, along the lines of layer `RINGS`, 0.08 mm deep, in one pass. Cut them all without stopping, from the inside out.
5. **Letters.** 30 degree bit with the 0.2 mm tip. Clear the inside of layer `LETTERS`, 0.4 mm deep, in at least 4 passes.
6. Wipe off the chips and look at it with a lens before you unclamp.

**To make the letters dark,** as in the pictures: rub black enamel paint into them, and wipe the top clean
along the rings before it dries. Without paint they are bright metal and show by their shadow.

## Finish

Tap the side hole M3 by hand, with a drop of oil. Take the sharp edges off with a
fine file, and run a thumb over the knurl with care the first time.

Slide it on the shaft until its top stands **16.5 mm above the plate**, turn the set screw toward the flat of the shaft, and
tighten it gently. The foot then hangs 1.5 mm over the floor of the recess. Press it: it has to click before it
touches. The switch moves [0.2 to 0.8 mm](https://www.mouser.com/catalog/specsheets/Bourns_06062023_PEC11J_datasheet.pdf), by the data sheet of
the Bourns part that this kind of board uses. Try it on yours. There is 0.7 mm of room all round the foot.

The knob turns without end, so the letters stop at any angle.
