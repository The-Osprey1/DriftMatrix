# The knob

A control knob for the clock, 28 mm wide and 16 mm high, cut from 30 mm round bar.
Twenty wave-shaped grooves give it grip. The first setup uses the 4th axis of a
Makera Z1, and the second uses the machine on its own.

![The knob on the clock](../knob.jpg)

**This is a plan, not a proven program.** Nobody has cut it yet. Make the tool
paths in Makera Studio or Fusion 360, look at the simulation, and make a first pass
in the air. Any 6 mm push-on knob, 28 mm wide or less, works on the clock until
then.

| File | What it is |
| --- | --- |
| `knob.step` | The knob as a solid, for the tool paths |
| `holding-collar.stl` | A printed block that holds the knob upside down in the vise. PETG, 6 walls, 100% infill |

## Before you start

- **Check your chuck.** Makera gives the 4th axis as
  [80 mm across and 150 mm long](https://www.makera.com/products/makera-z1-4th-axis-module),
  but does not say what size of bar its chuck grips. It has to take 30 mm.
- **Measure the shaft** of your knob board. The bore is drawn at 6.05 mm for a
  6 mm shaft. Measure how far it stands out of the case, too.
- **Print the collar** and try it on the bar once it is cut to 28 mm. The knob
  should slide in by hand.
- Wear safety glasses, keep the lid closed, and stay with the machine.

**Metal:** start with aluminum 6061. Brass looks and feels heavier, about 72 g
against 24 g, but it cuts at half the depth, so it takes two to three times as
long.

## Cutters and speeds

These are Makera's own starting values from
[its speeds and feeds page](https://wiki.makera.com/speeds-and-feeds), written for
its own bits with a 1/8 inch shank. It says to start testing from the lower limit.

All of them run at 12,000 turns a minute. Each cell gives the feed, then the plunge, in
millimeters a minute, then the depth of one pass.

| Cutter for metal | Aluminum | Brass |
| --- | --- | --- |
| Flat, 3.175 mm (1/8 inch), 12 mm of edge | 500, 200, 0.2 mm | 300, 100, 0.1 mm |
| Ball nose, 3.175 mm, 10 mm of edge | 500, 200, 0.2 mm | 500, 200, 0.1 mm |
| Flat, 2 mm, 8 mm of edge | 500, 200, 0.15 mm | 300, 100, 0.1 mm |

You also need an M3 tap, a hacksaw, and an M3 × 5 set screw.

## Setup 1: on the 4th axis

Grip the bar with about 35 mm sticking out. The domed top of the knob is the free
end. Zero on the bar's axis and on its end.

1. **Outside.** Flat 1/8 inch cutter, with the bar turning. Take it from 30 to
   28 mm over a length of 22 mm.
2. **Dome and soft edge.** Ball nose, bar turning. The top is a gentle dome, so the
   cutter's shank stays clear while it points straight down.
3. **Twenty waves.** The same ball nose, one groove at a time, 0.8 mm deep. Each
   groove runs off the top edge, and rises out of the metal before it reaches the
   plain foot. Keep that foot plain: the probe and the collar need it.
4. **Set screw's hole.** Flat 2 mm cutter, in circles, 6.5 mm up from the
   underside. First 3.6 mm wide and 5.5 mm deep, then 2.5 mm wide to 11.5 mm deep.
5. **Neck.** Flat 1/8 inch cutter, bar turning. A groove 4.5 mm wide behind the
   knob, 10 mm deep, which leaves about 8 mm in the middle. Leave 0.3 mm of extra
   metal on the underside.
6. **Stop the machine,** take the bar out, and saw through the neck by hand. Never
   let the cutter part it off, because the knob would fly.

## Setup 2: upside down in the vise

![The knob in its collar](collar.png)

The bore cannot be cut on the 4th axis, because there the spindle always points at
the side of the bar.

1. Put the knob in the collar, dome down. Clamp the collar in the vise so that the
   jaws close its slit. The plain foot stands 2.5 mm above the block.
2. Find the middle by probing the foot at four places.
3. Mill the stub and the underside flat, to a height of 16 mm.
4. Mill the bore with the flat 1/8 inch cutter in circles, 6.05 mm wide and
   11.5 mm deep. Cut it 0.1 mm small first, try the shaft, and only then cut to
   size. Do not unclamp in between.
5. Bevel the edge of the foot by 0.6 mm and the edge of the bore by 0.4 mm.

## Finish

Tap the side hole M3 by hand, with a drop of oil. Take the sharp edges off with a
fine file. Fit it with the set screw on the flat of the shaft, 1 mm clear of the
case, and tighten gently.

A rough estimate is one hour of cutting in aluminum and two to three in brass,
without the time to set up.
