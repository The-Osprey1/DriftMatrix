# The case

An enclosure for the LED clock, for a desk **and** for the top of a monitor. On the desk it is a plain box. For the monitor, a base
slides out from under it and a stand folds down from its back, by hand. Nothing stays on the monitor, and there is no loose part.
Everything is 3D printed: the front and the back are one piece
each, and every part has a printed place. No foam tape is used anywhere.
The white front that softens the lamps comes out with a fingernail, so it is easy to try another.
Two spaces in the top take plates that slide out, and every screw that opens the case goes
into brass, so parts can be swapped later.

![On a desk](front.jpg)
![On a monitor](on-a-monitor.jpg)
![Swapping the front](front-swap.jpg)

The case is 334 mm wide, 94 mm high and 57 mm deep. On a desk it stands
104 mm high, and about 120 mm with the knob. It weighs about 950 g.

**Nobody has built this yet.** Its fit, strength and balance are calculated, not
tried. Have someone qualified check the design and the wiring before you make it.

| File | What it is |
| --- | --- |
| `*.jpg` | Pictures drawn from the model |
| `whole-clock.step` | Everything, for CAD software. The front is drawn there without its small walls |
| `print/` | One STL for each printed part, already lying the right way, and the same parts laid out on three plates (3MF), with the white front apart. `test-pieces.3mf` holds six pieces to try first |
| `knob/` | The machined knob: its shape, two printed blocks that hold it, and the [set-up sheet](knob/README.md) |
| `source/` | The Partdown files that the shapes come from |

## How it comes apart

![The parts, pulled apart](exploded.jpg)

The front of the case holds the white front with its thin frame, the LED panels and the electronics. The back carries the knob, the
light sensor, the speaker and the folding stand. Pull out the supply's plug, undo nine screws, and
the back lifts off. The sliding base stays under the front. Two small plugs inside, the sensor's and
the speaker's, then set it free. With the back off, the knob's plate and the plain
plate beside it slide out of the top.

## What holds what

| Part | Lined up by | Held by |
| --- | --- | --- |
| LED panels | Thin ribs round the front's opening. Together the two panels have 1.4 mm of room from end to end | Three screws each, with printed washers, from behind, into the panels' own threads |
| Main board | An opening in the front with the board's shape | Its socket on the panel's pins, and two hollow posts on the back that stand over the heads of its two power screws |
| Light sensor | A shelf with rails, two lips and a springy tongue that clicks up in front of it | The same |
| Knob board | A plate with four posts, which slides into the right space on top | Four screws into brass threads, close to the shaft, so that a press does not bend the board |
| Both plates | V-shaped grooves in the top | The front, once the case is closed. They cannot lift out |
| White printed front, 328.2 × 88.2 mm | Its own walls, which sit between the lamps. It lies in a recess of 328.8 × 88.8 mm, on the ledge round the panels | The front frame |
| Front frame | The same recess | Ten thin springs along its edge, which press on the sides of the recess |
| Speaker | A frame | Two hooks that snap over its ends |
| Speaker's wires | Three clips along the back | The same |
| Long pair of power wires | Slots in the front | Four small cable ties or bits of string |
| Front and back | Ten tongues and pockets | Nine screws from behind, into brass threads. Four of them sit beside the two rails, where the base pulls |
| Sliding base | Two dovetail rails under the front | The same rails. Two short screws in its slots stop it at both ends, and small bumps click |
| Folding stand | A groove in the back, where it lies flush | Two printed pins that snap into the back. Squeeze its arms to put it in |
| Stand's catch | Saw teeth round both pins, 80 in a circle | The springy arms press the teeth together. It swings down freely and cannot swing back until you squeeze the arms |
| Rubber | Grooves in the base's lip and top, in the stand's bar and in the two short feet at the back | 3 mm rubber cord, pressed in without glue |
| Supply's plug | An opening in the left end | The board's own USB-C port. A hard tug pulls it out and leaves the clock where it is |

19 of these screws are M3 × 12 mm with a pan head, and the two that stop the base are M3 × 6 mm. The six for the panels go into the
panels' own threads, and the other fifteen into brass. The board's two power screws come with the board.

The brass threads are M3, 4 mm long and 4.2 mm across, melted in with a soldering iron. Their holes are drawn at
3.9 mm. If the maker of yours gives another size, set `insert_d` in `front_tray` first. Try
one in the test piece.

Each panel has more threads than are used here. One of the left panel's corners is under the main
board, so that panel is held at three others.

## The panels sit upside down

A panel's input is on the right when it stands upright. The board plugs onto that
input, and it has to sit at the left end for the supply's plug to reach it. So
both panels are turned round, input to the left, and the firmware turns the picture
back (`DRIFT_PANEL_INPUT_ON_LEFT`, on by default). This is worked out from how such
panels are driven. Check it on the table with one panel before you close the case.

## The wires

![The front, seen from behind](inside-front.jpg)

![The back, seen from the inside](inside-back.jpg)

| Wire | Use |
| --- | --- |
| Ribbon, first panel to second | 15 cm or longer, folded. The panels come with one |
| Power, board to left panel | 20 cm |
| Power, board to right panel | 35 cm |
| Four thin wires, board to light sensor | 10 cm on each side of a plug and socket, so that the back can be laid down |
| Light sensor to knob board | 30 cm, ready-made with a small plug at both ends |
| Speaker to board | 25 cm. Its own lead may be shorter, then lengthen it |

The board has no screw terminals. The two threaded nuts near its edge are its plus
and minus for the panels, so each power wire ends in an M3 ring there. In the maker's
photo, plus is marked **5V**, next to the USB ports, and minus is marked **GND**. Check it
with a meter. ⚠ The circuit diagram calls the nuts M3 and the drawing
calls them M2.5, so try a screw. Use the board's own screws or M3 × 6: longer ones
could reach the panel. The two hollow posts reach over these screws with 0.6 mm to
spare, and only plastic can touch them.

The panels' own power leads can be cut to these lengths. Some older light sensor
boards have holes in place of the two small sockets: solder the wires on there.

The main board's outline, socket, ports and screws follow
[its maker's drawing](https://github.com/waveshareteam/ESP32-S3-RGB-Matrix/tree/main/hardware/dimensions).
Where the input sits on the panel is still a guess, and the board follows it.

## Print

About 430 g of PETG, 0.2 mm layers. Only the folding stand's two pins, a few spots on the sliding base and the round recess in the knob's plate need supports. The front and the back are 334 mm
long, so they lie at 45 degrees, where each takes 298 × 298 mm. They are laid out for a
Bambu Lab H3C (330 × 320 mm); a smaller bed will not take them. Keep them at 45
degrees in the slicer, and add a 5 mm brim, since such long parts can lift at the corners.

| Plate | Holds |
| --- | --- |
| `test-pieces.3mf` | Six pieces, about 160 g: the lower edge of the front over its full width (also as `full-width-strip.stl`), three cut from the real front, the real back and the space for the knob, and **one hinge of the stand with its arm** |
| `clock-parts-plate-1.3mf` | The front of the case, the knob's plate and three washers |
| `clock-parts-plate-2.3mf` | The sliding base, the folding stand and the front frame |
| `clock-parts-plate-3.3mf` | The back, the plain cover plate and three washers |
| `soft-tiles.stl` | **Print this first for the look:** six small white fronts to hold on a lit panel, about 18 g |
| `grid-strip.stl` | The white front's walls over the full width, but only 8 lamps high, about 7 g |
| `front-soft.stl` | The white front, about 31 g |
| `front-frame.stl` | The frame that holds any front, black, about 8 g. The same as on plate 2 |
| `front-plain.stl`, `test-tiles.stl` | The other look: a dark plain front, and its own test tiles |
| `grid-tile.stl` | A trial with black walls, 32 by 16 lamps, about 3 g |

**Print the test pieces first.** They cover the sizes that are still a guess.

- **The long strip** is the lower edge of the front over its full width of 334 mm. It lies at 45 degrees like the real front, so
  it shrinks and bends the same way. Lay both panels in it. They have to drop in without force and meet in the middle. Measure
  the room that is left at the ends: it should be about 1.4 mm in all. If it is less than 0.4 mm, raise `end_room` in `front_tray`.
- **The left end of the front:** try the panel, the board and the plug in it.
- **The left end of the back** is for the light sensor.
- **The space for the knob:** slide the knob's plate in, melt in a brass thread, and put the
real knob board on.
- **The hinge:** squeeze the arm a little and push its pin up the slope until it snaps in. It should click as it swings down, hold when
  you push it back, and let go when you press the arm away from the teeth. If it is stiff, lower `pin` in `stand` by 0.2 mm.

The 3MF plates carry the walls and infill of each part. With the STL files, set them
yourself:

- back, flat on its back: 3 walls, 15%
- front, flat on its back: 4 walls, 15%. The base hangs on it
- sliding base, upside down: 4 walls, 60%
- folding stand, flat on its back: 6 walls, solid. Anything less is too weak
- knob's plate and cover plate, lying on their top faces: 4 walls, 30%. The knob's plate needs support, only inside its round recess. The knob hides that face
- washers and front frame: solid
- white front, soft tiles and strip: 1 wall, solid

Print the front of the case, the front frame and the sliding base in black, and the front in white. The back can be any
color, and the folding stand and the two plates on top look best in the same one. The plates of the 3MF files are sorted by size, not by color.

### The white front

One white piece: a thin face with a low white wall round every lamp, like a small ice cube tray. A white 16 × 16 clock on
[MakerWorld](https://makerworld.com/en/models/3782454-wi-fi-controlled-16x16-rgb-led-matrix-esp32) gave the idea. This is an own drawing
for our lamps, which are four times closer together, so everything is smaller:

| | That clock, measured from its file | V2 |
| --- | --- | --- |
| From lamp to lamp | 9.9 mm | 2.5 mm |
| Face | 2 mm | 0.6 mm |
| Walls | 3 mm high, 0.9 mm wide | 0.8 mm high, 0.42 mm wide, one line of a 0.4 mm nozzle |

White walls keep the colors of neighbors apart but pass a little light, so the squares stay soft. They also waste less light:
by the same rough calculation black walls let out about half as much as white ones.

![Six looks, calculated](front-looks.jpg)

*Calculated, not photographed. Nobody has held any of these over a real panel yet.*

**Know this before you choose white.** A white face also shows the light of the room. In a bright room black looks light gray, so the
night and deep sea scenes lose some of their darkness. The dark plain front is better at that, and shows a softer, less clear picture.

**Find your look, in this order:**

1. Print `soft-tiles.stl` once, in white, faces down, in 0.2 mm layers, the first layer too. Set the line width to 0.42 mm and the
   wall generator to Arachne. In the slicer's preview every wall must be one unbroken line.
2. Lay the tiles on a lit panel, walls down, and slide each until its walls drop between the lamps. Do not press. A longer
   outer wall holds every tile at its own distance.
3. Look from your chair, by day and in the dark. The holes in the tab give the tile's number:

   | Holes | Face | From the lamps to the face |
   | --- | --- | --- |
   | 1, 2, 3 | 0.4, 0.6, 0.8 mm | 1.2 mm |
   | 4, 5, 6 | 0.4, 0.6, 0.8 mm | 2 mm |

   Higher numbers in a row are softer, and so is the second row. By calculation tile 1 or 2 comes closest to the MakerWorld clock.
4. Print `grid-strip.stl` and lay it across both lit panels. A print this long comes out a little short, and this shows whether
   the walls still miss the lamps at both ends. If they do not, raise `pitch` in `source/grid_strip.part.txt` a little and try again,
   then set the same number in `front_grid`.
5. Print `front-soft.stl`. It is drawn like tile 2. For another tile, set `thick` and `gap` in `source/front_sheet.part.txt` to the numbers in
   the table.

Use a clean bed with a fine texture, because the side on the bed is the side you see. Let it cool
before you lift it, and do not fold it.

**Swap it.** Hook a fingernail into one of the two notches at the bottom of the black frame, pull the frame out, and change the front.
Every front carries its own distance in its thicker margin, so the same frame holds them all. No screws, and the clock can stay where it stands.
Pull the plug first. The springs press about 0.4 mm into the sides. Whether that grip is right is an estimate: if the frame is loose, raise
`out` in `source/front_frame.part.txt` by 0.1 mm, and if it is stiff, lower it.

**Other fronts**

- `front-plain.stl`: no walls, 2 mm off the lamps. Start in black and change to a light color at layer 2. To choose its thickness, print
  `test-tiles.stl` twice, once all light and once with the first layer black. The holes count the layers.
- `grid-tile.stl`: a light face with black walls, for hard, clean squares. Change to black at layer 3. Somebody did this on a
  [64 × 64 panel](https://hackaday.com/2026/09/04/parchment-paper-paired-with-3d-printed-grid-gives-a-nice-glow/).
- The bought dark sheet, 3 mm thick, is held by the same frame printed 1.4 mm high: set `high` in `source/front_frame.part.txt`.

The lamps on panels like this are usually about 2 mm wide, and Waveshare does not give their size. If the walls touch them, print with a
0.2 mm nozzle and `line` = 0.22 mm.

## Measure these on the real parts before you print

Each is a size at the top of the file named here, in `source/`.

| Measure | File | Drawn as |
| --- | --- | --- |
| Panel: width, height, thickness, screw holes and how deep they go | `front_tray` | 160 × 80 × 14.5 mm |
| Panel: middle of the input socket, from the panel's end and from its middle line | `front_tray`: `header_in`, `header_up` | 28 mm and 0, a guess |
| Board: how far off the panel it ends up when plugged in | `front_tray`: `lift` | 2.5 mm, a guess |
| Board: which of its two USB-C ports is marked POWER | `front_tray`: `port` | the one nearer the middle, from the maker's photo |
| Light sensor board | `back_tub`: `light_w`, `light_d`, `light_t` | from Adafruit's page |
| Knob board: height of the round part's body above the board, and its collar | `knob_plate`: `body_h`, `collar` | 7 mm and 9 mm, a guess |
| Knob board: length of the bare shaft, and of its flat side | `shaft`, `knob` | 15 mm and 7 mm, read from the maker's drawing |
| Knob board: where its two sockets sit | `knob_board` | at the two short ends, from photos |
| Brass threads | `front_tray`: `insert_d`, `insert_l` | 3.9 mm hole for a 4.2 mm thread, 4 mm long |
| Speaker | `back_tub`: `spk_w`, `spk_h`, `spk_d` | 40 × 20 × 6 mm, a guess |

Waveshare links a drawing of its panel from
[this page](https://docs.waveshare.com/RGB-Matrix-Px-64x32/Resources-And-Documents).

## Put it together

1. Run everything on the table first, with no case: follow the
   [table test](../../docs/table-test/table-test.md).
2. Melt in the seventeen brass threads: nine in the back edge of the front, four in the two rails underneath it
   and four in the knob's plate. Set the iron to about 230 °C, let its weight do the work, and stop when
   the brass is level. Work in fresh air.
3. Slide the light sensor onto its shelf until the tongue clicks. Press the speaker
   into its frame until both hooks snap, and lay its wires in their clips.
4. Pull the white knob off the knob board. Screw the board under its plate, shaft up. Push the metal
   knob on until its top stands 16.5 mm above the plate, and tighten its set screw on the flat of the shaft. Its foot
   then hangs 1.5 mm over the floor of the round recess, so that it can be pressed.
5. Slide both plates into the top, the knob to the right as seen from the front and the plain one in the middle. Plug in the cable and
   press it into the clips.
6. Cut rubber cord: two pieces of 13 mm for the short feet under the back and 98 mm for the bar of the stand. Press them into their grooves.
7. Squeeze the stand's arms together and push it up into the back from below, until both pins snap in.
8. Lay in the two panels, input side to the left as seen from the front. Screw them on
   from behind, with a printed washer under each head. The screws must not reach the
   bottom of the holes in the panels: print a thicker washer if they do.
9. Plug in the board, its ports to the left end, and then the ribbon.
10. Put the panels' power wires under the board's two screws, both red ones on 5V and
    both black ones on GND, and tie the long pair down. Check with a meter. Join the board
    to the light sensor through a plug, and test everything again.
11. Join the two plugs, slide the back on, and close it with nine screws. If it does
    not close by hand, stop and look.
12. Press 228 mm of cord into the base's lip and 150 mm into its top. Slide the base onto the rails from the front, and turn the two
    M3 × 6 mm screws into the rear pair of threads until they just touch. They stop the base. They do not clamp it.
13. Once everything works, lay the white front in, walls inward, and slide it until they sit between the lamps. Do not
    force it. Press the black frame in over it, evenly all round, until it touches the front.
14. Put the supply's plug in at the left end.

Two air slots near the left end are a little wider at the top. A thin wooden stick
reaches the board's **BOOT** and **RESET** buttons through them. BOOT works like the knob's push:
a short press tells more, and holding it starts a focus dive.

The [3D model](https://claude.ai/artifact/LP262kDBtWyRE1Lg4z46b1) shows every
step (private until shared). `source/build_it.tab.txt` has the full text.

## Change something later

The white front comes out from the outside: see [swap it](#the-white-front). For everything else, open the case.

Undo the nine screws, pull the two small plugs apart, and lay the back down. The plate for the knob and the
plain plate slide out towards the front. To put something new on top, start from `cover_plate` in
`source/`: it is the plain plate, 43.8 mm wide with a V down each side. A new sensor plugs into
the free end of the chain. Check first that its address is not taken: see
[the list](../README.md#wiring).

## On a desk

Base in, stand folded: it stands on the lip of the base and two short feet at the back. It stands upright.

**Being this compact has a price: it tips more easily than before.** By calculation a steady pull of about 2 newtons, 200 g, at the top edge
tips it toward you, and about 2.6 newtons, 260 g, tips it backward. With the old feet it took 290 g. In the simulation a quick bump
of 3 newtons rocks it and it settles again, and a firm shove of 6 newtons knocks it over. Pull the base out and it takes about 420 g
toward you. Keep it out of reach of small children.

## On a monitor

![From the desk to the monitor](desk-to-monitor.png)
![From behind](from-behind.jpg)

1. Pull the base forward until it stops. Swing the stand straight down.
2. Hook the lip over the monitor's front edge and let the base rest on top. Lift the back of the clock a little and push the stand in until it
   touches the monitor's back, then one click more.
3. Let go. Pull lightly at the top to check.

For the desk: lift it off, squeeze the stand's two arms, fold it up, and push the base in.

**It rests by its own weight. It is not locked.** Calculated with a physics simulation, [with twelve shapes of monitor](stability_simulation.py):

| Steady pull that takes it off | At the top | At the knob |
| --- | --- | --- |
| Flat monitor, toward you | 260 to 410 g | 210 to 340 g |
| Curved monitor (radius 1000 and 1500 mm), toward you | 190 to 380 g | 130 to 280 g |
| Little grip and a monitor that leans forward 5 degrees | 150 to 360 g | 90 to 280 g |
| Sideways | | 660 g or more, but 340 g on the 1000 mm curve |

On flat monitors a push from the front with 24 newtons, or the same on the knob from above, did not move it. On the 1000 mm curve, about 8 to 10 newtons
from the front take it off, and quick shaking moves it by 2 mm. This is less than the 480 g that the first sketch promised, because the real lip sits closer to the clock.

**Corrected on 2 January 2027.** The first simulation had rounded off the lower edge of the stand. With its real, square edge, two things are different, and neither is
fixed in the drawing yet:

- **The stand's rubber touches only on monitors about 50 mm thick or more.** On thinner ones the hard plastic edge touches first. It could scratch the monitor's back.
- A strongly curved monitor holds the clock less well than this page said.

**What it fits**

| Thickness at the top edge | |
| --- | --- |
| 10 to 55 mm | Yes, as built |
| 6 to 10 mm | It stays on, but the plastic is loaded a little more than planned: see [the table below](#what-was-calculated) |
| 15 to 62 mm | Yes, after moving the two stop screws to the front pair of threads, which lets the base out 6 mm further. Not on a strongly curved monitor with a thin edge: there it can lean far forward and slide when shaken |

Not for a rounded or slanted top edge, or for a frame round the picture of less than about 4 mm, since the lip covers 3.4 mm of it.

The stand clicks every 4.5 degrees, so the clock ends upright or leaning a little toward you: 3 to 5 degrees on most monitors, 10 at worst.

**Try it low first.** Before it goes above a screen you care about, hook it over something of the same thickness, over a cushion. Pull at the
top with a kitchen scale or a luggage scale: it should hold 200 g. Look again after a week.

Adding a steel bar of about 190 g low in the back should raise these figures by nearly half. It is not in the design.

## What was calculated

Rough estimates by the CAD tool, with printed layers counted as weaker. The second number is the margin aimed for, chosen before the
calculation. 10 newtons are about the weight of 1 kg.

| Load | Margin | Aim |
| --- | --- | --- |
| On a thin monitor, the clock pushed back with 10 newtons at its top: the folding stand | 2.7 | 2 |
| The same: the back, at its two hinges | 2.7 | 2 |
| The same: the lip of the sliding base | 2.9 | 2.5 |
| The same: the two rails under the front | 2.55 | 2.5 |
| The stand's steady squeeze, 11 newtons for ten years at 40 °C | 2.5 | 2 |
| On a desk, 50 newtons down on the clock: the base | 3.5 | 2.5 |
| A hand pressing on the closed case with 50 newtons | 2.6 | 2 |
| 50 newtons pressed on the knob, felt by the back | 2.8 | 2 |
| 50 newtons pressed on the knob, felt by its plate | 8.5 | 2 |

These hold for monitors 10 mm thick or more. On a thinner edge, with the stand one click further, the steady squeeze is a third higher. Calculated again with that, its
margin is 1.9, just under the aim of 2. By proportion the lip and the rails fall to about 2.1 there, under the aim of 2.5.

The rails are the closest. With layers that stick badly they would break under that push, so dry the filament first. How hard the stand's arms must be squeezed, and how
the teeth wear, was not calculated: that is what the hinge test piece is for.

## The first two hours

Stay with it. The back should get no more than warm. If it is hot to touch, or
smells, pull the plug.
