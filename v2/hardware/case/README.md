# The case

An enclosure for the LED desk clock, with two brackets that hold it on a desk. They can also hook over a
monitor, but [do not use them for that yet](../monitor-mounting.md). Everything is 3D printed: the front and the back are one piece
each, and every part inside has a printed place, so nothing in there hangs on tape.
Two spaces in the top take plates that slide out, and every screw that opens the case goes
into brass, so parts can be swapped later.

![On a desk](front.jpg)
![On top of a monitor](on-a-monitor.jpg)

The case is 334 mm wide, 94 mm high and 56 mm deep. On a desk it stands about
105 mm high with its brackets, and 120 mm with the knob. It weighs about 950 g.

**Nobody has built this yet.** Its fit, strength and balance are calculated, not
tried. Have someone qualified check the design and the wiring before you make it.

| File | What it is |
| --- | --- |
| `*.jpg` | Pictures drawn from the model |
| `whole-clock.step`, `clock-on-a-monitor.step` | Everything, for CAD software |
| `print/` | One STL for each printed part, already lying the right way, and the same parts laid out on four plates (3MF). `test-pieces-plate-1.3mf` and `test-pieces-plate-2.3mf` hold four pieces to try first. `blank-cover-plate.stl` closes a space in the top that nothing uses |
| `knob/` | The machined knob: its shape, a printed block that holds it, and the [set-up sheet](knob/README.md) |
| `source/` | The Partdown files that the shapes come from |

## How it comes apart

![The parts, pulled apart](exploded.jpg)

The front holds the dark front sheet, the LED panels and the electronics. The back carries the knob, the
light and presence sensors, the speaker and the brackets. Pull out the supply's plug, undo seven screws, and
the back lifts off, even with the brackets in place. Two small plugs inside, the sensor's and
the speaker's, then set it free. With the back off, the knob's plate and the presence
sensor's plate slide out of the top.

## What holds what

| Part | Lined up by | Held by |
| --- | --- | --- |
| LED panels | Thin ribs round the front's opening. Together the two panels have 1.4 mm of room from end to end | Three screws each, with printed washers, from behind, into the panels' own threads |
| Main board | An opening in the front with the board's shape | Its socket on the panel's pins, and two hollow posts on the back that stand over the heads of its two power screws |
| Light sensor | A shelf with rails, two lips and a springy tongue that clicks up in front of it | The same |
| Knob board | A plate with four posts, which slides into the right space on top | Four screws into brass threads, close to the shaft, so that a press does not bend the board |
| Presence sensor | Its black plate, which slides into the middle space on top | A springy strip that clicks in behind it. The front keeps the strip from bending |
| Both plates | V-shaped grooves in the top | The front, once the case is closed. They cannot lift out |
| Printed front, 328 × 88 × 0.6 mm | A recess of 328.8 × 88.8 mm in the front. The bought sheet fits it too | Thin foam tape on the ledge round the panels |
| Speaker | A frame | Two hooks that snap over its ends |
| Speaker's wires | Three clips along the back | The same |
| Long pair of power wires | Slots in the front | Four small cable ties or bits of string |
| Front and back | Ten tongues and pockets | Seven screws from behind, into brass threads |
| Brackets | Their hooks and screws | Two screws each, from below, into brass threads in thick blocks in the back |
| Legs | The ears on the brackets | One screw each, into a brass thread |
| Supply's plug | An opening in the left end | The board's own USB-C port. A hard tug pulls it out and leaves the clock where it is |

All 23 of these screws are M3 × 12 mm with a pan head. The six for the panels go into the panels' own
threads, and the other seventeen into brass. The board's two power screws come with the board.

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
| Knob board to presence sensor | 10 to 15 cm: the sensor's own cable joined to half of the short one that comes with the knob board. The two plugs have their wires in a different order, so go by the names: plus, minus, C to clock, D to data |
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

About 350 g of PETG, 0.2 mm layers, no supports. The front and the back are 334 mm
long, so they lie at 45 degrees, where each takes 298 × 298 mm. They are laid out for a
Bambu Lab H3C (330 × 320 mm); a smaller bed will not take them. Keep them at 45
degrees in the slicer, and add a 5 mm brim, since such long parts can lift at the corners.

| Plate | Holds |
| --- | --- |
| `test-pieces-plate-1.3mf` | The long strip: the lower edge of the front over its full width. Also as `full-width-strip.stl` |
| `test-pieces-plate-2.3mf` | Three pieces cut from the real front, the real back and the space for the knob. All four together take about 125 g |
| `clock-parts-plate-1.3mf` | The front of the case |
| `clock-parts-plate-2.3mf` | The back |
| `clock-parts-plate-3.3mf` | The thin printed front, the same part as `front-sheet.stl`. It changes color after the first layer, see [the printed front](#the-printed-front) |
| `clock-parts-plate-4.3mf` | Brackets, legs, washers, the knob's plate and the presence sensor's plate |
| `test-tiles.stl` | Four frames with windows 100 mm wide, to choose how the printed front is made, about 19 g |
| `grid-tile.stl` | A little window with a black wall round every lamp, 32 by 16 lamps, about 3 g |
| `front-sheet.stl` | The printed front, on a plate of its own, about 22 g |

**Print the test pieces first.** They cover the sizes that are still a guess.

- **The long strip** is the lower edge of the front over its full width of 334 mm. It lies at 45 degrees like the real front, so
  it shrinks and bends the same way. Lay both panels in it. They have to drop in without force and meet in the middle. Measure
  the room that is left at the ends: it should be about 1.4 mm in all. If it is less than 0.4 mm, raise `end_room` in `front_tray`.
- **The left end of the front:** try the panel, the board and the plug in it.
- **The left end of the back** is for the light sensor.
- **The space for the knob:** slide the knob's plate in, melt in a brass thread, and put the
real knob board on.

The 3MF plates carry the walls and infill of each part. With the STL files, set them
yourself:

- front and back, flat on their backs: 3 walls, 15%
- brackets, lying on their sides as the files have them: 4 walls, 60%
- legs, on their sides: 4 walls, solid. Without that they are too weak round the brass thread
- knob's plate, lying on its top face: 4 walls, 30%
- presence sensor's plate, lying on the front of its hood: 3 walls, 30%
- washers: solid

Print the front and the presence sensor's plate in black. The back can be any
color, and the knob's plate looks best in the same one.

### The printed front

A thin sheet that the lamps shine through. It goes on the bed in one piece, at 45 degrees like the front of the
case. How it looks is a guess until you hold a piece of it over a lit panel, so start with the tiles.

1. Print `test-tiles.stl` twice, solid, in 0.2 mm layers, the first layer too. Print one all in
   the light color. For the other, start in black and change to the light color at layer 2.
2. Lay each frame on the lit panels, rim down. Every window then hangs exactly 2 mm in front of the lamps, as in the case,
   whatever its thickness. Only the thickness differs. The holes in the tab count its layers, from one to four.
3. Look at the time, the small letters of the forecast, the darkest deep scene and a bright sky through each, from your chair,
   by day and in the dark. Pick the frame where all four are clear and the lamps cannot be seen once the plug is out.
4. Print `front-sheet.stl` the same way. It is drawn with three layers: one black, two light. For
   another number, change `thick` in `source/front_sheet.part.txt`. If the all light tile
   looks better, leave the black out.

Use a clean bed with a fine texture, because the side on the bed is the side you see. Let it cool
before you lift it, and do not fold it.

**A grid instead?** `grid-tile.stl` has a light face with a black wall round every lamp, which should show
clean squares instead of soft dots. Somebody has done this on a [64 × 64 panel](https://hackaday.com/2026/09/04/parchment-paper-paired-with-3d-printed-grid-gives-a-nice-glow/)
of the same family. Lay it on a lit panel next to the others.

- Print it with a 0.4 mm nozzle in 0.2 mm layers. Start in the light color and change to black at layer 3.
- Set the line width to 0.42 mm and the wall generator to Arachne. In the slicer's preview every wall must be one
  unbroken line.
- Slide it until the walls sit between the lamps. Do not press on them.

At this size it is a tight fit. Lamps on panels like this are usually about 2 mm wide with 2.5 mm from one to the
next, so a wall as thin as the nozzle can draw just fills the gap. Waveshare does not give the lamp's size, so measure it.
Black walls also swallow light: by a rough sum only about half of it reaches the face straight. A 0.2 mm nozzle
leaves more room (`line` = 0.22 mm in `source/test_grid.part.txt`).

There is no full-size grid yet. Over 320 mm, plastic that shrinks by 0.3% puts the outermost walls 0.5 mm off, in front of
the lamps. It would need a trial strip first, to measure the shrinkage and scale the print. It can still be one piece.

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
| Presence sensor board | `eye_plate`: `board_w`, `board_h`, `board_t` | 22 × 30 × 1.6 mm. The thickness is a guess |
| Brass threads | `front_tray`: `insert_d`, `insert_l` | 3.9 mm hole for a 4.2 mm thread, 4 mm long |
| Speaker | `back_tub`: `spk_w`, `spk_h`, `spk_d` | 40 × 20 × 6 mm, a guess |

Waveshare links a drawing of its panel from
[this page](https://docs.waveshare.com/RGB-Matrix-Px-64x32/Resources-And-Documents).

## Put it together

1. Run everything on the table first, with no case: follow the
   [table test](../../docs/table-test/table-test.md).
2. Melt in the seventeen brass threads: seven in the front, four under the back, one in each leg and four
   in the knob's plate. Set the iron to about 230 °C, let its weight do the work, and stop when
   the brass is level. Work in fresh air.
3. Slide the light sensor onto its shelf until the tongue clicks. Press the speaker
   into its frame until both hooks snap, and lay its wires in their clips.
4. Pull the white knob off the knob board. Screw the board under its plate, shaft up. Push the metal
   knob on, 1.5 mm clear of the plate, and tighten its set screw on the flat of the shaft.
5. Slide the presence sensor up into its plate until the strip clicks, chips to the front.
6. Slide both plates into the top, the knob to the right as seen from the front. Plug in the two cables and
   press them into the clips.
7. Screw the two brackets onto the back from below.
8. Lay in the two panels, input side to the left as seen from the front. Screw them on
   from behind, with a printed washer under each head. The screws must not reach the
   bottom of the holes in the panels: print a thicker washer if they do.
9. Plug in the board, its ports to the left end, and then the ribbon.
10. Put the panels' power wires under the board's two screws, both red ones on 5V and
    both black ones on GND, and tie the long pair down. Check with a meter. Join the board
    to the light sensor through a plug, and test everything again.
11. Join the two plugs, slide the back on, and close it with seven screws. If it does
    not close by hand, stop and look.
12. Tape the printed front in once everything works, black side out, with equal gaps all round, about
    0.4 mm. The foam tape is 1 mm thick, which leaves 2 mm between the lamps and the sheet. Do not glue it.
13. Stick rubber under the brackets, and screw on the legs.
14. Put the supply's plug in at the left end.

Two air slots near the left end are a little wider at the top. A thin wooden stick
reaches the board's **BOOT** and **RESET** buttons through them. BOOT works like the knob's push:
a short press tells more, and holding it starts a focus dive.

The [3D model](https://claude.ai/artifact/LP262kDBtWyRE1Lg4z46b1) shows every
step (private until shared). `source/build_it.tab.txt` has the full text.

## Change something later

Undo the seven screws, pull the two small plugs apart, and lay the back down. The plate for the knob or the
presence sensor slides out towards the front. To put something new on top, start from `cover_plate` in
`source/`: it is the plain plate, 43.8 mm wide with a V down each side. A new sensor plugs into
the free end of the chain. Check first that its address is not taken: see
[the list](../README.md#wiring).

## On a desk

Swing both legs back until their feet touch the desk, and tighten their screws.
The clock leans back 5 degrees. A forward pull of about 150 g at the top could tip
it over, so keep it out of reach of small children. With no room behind, fold the legs up against the
back; it is then easier to push over from the front.

## On a monitor

**Not yet.** On a top edge thinner than about 22 mm the tape in step 1 has nowhere to stick, and plastic legs slowly lose their
grip. [What is wrong and what is recommended instead](../monitor-mounting.md). The rest of this part describes the
present brackets, so that they can be compared.

![The brackets from behind](monitor-mount.jpg)

The brackets hook over a top edge 10 to 55 mm thick, measured within 45 mm of the
top, but with room for the tape only from **about 22 mm**. Their hooks hang about 7 mm over the front, so check that they miss the
picture. Check too that the stand can carry about 1 kg more.

1. Stick a piece of removable foam tape under each bracket, behind the rubber.
2. Hook both lips over the front edge and press down.
3. Push each leg firmly against the monitor's back while you tighten its screw.
4. **Always tie the safety cord:** through both brackets and round the monitor's
   stand, so short that a falling clock could not reach the desk or your hands.

Do not skip either one. Without the tape, a pull of about 100 g from behind is
enough to tip the clock forward, and the cord is there in case the tape lets go. Tighten the legs' screws again after a
week, and tilt the screen by hand to see that nothing slips.

## What was calculated

Rough estimates by the CAD tool, with printed layers counted as weaker. The second number is the margin aimed for.

| Load | Margin | Aim |
| --- | --- | --- |
| A leg pushed against the monitor with 1 kg for a week | 3.3 | 3 |
| The hooks over the monitor's edge | 6.6 | 3 |
| A hand pressing on the closed case with 5 kg | 3.0 | 2 |
| Pulling the case up by its brackets | 4.6 | 2 |
| 5 kg pressed on the knob, felt by the back | 2.4 | 2 |
| 5 kg pressed on the knob, felt by its plate | 7.6 | 2 |

## The first two hours

Stay with it. The back should get no more than warm. If it is hot to touch, or
smells, pull the plug.
