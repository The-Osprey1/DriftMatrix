# The case

An enclosure for the LED desk clock, with two brackets that hold it on a desk or
on top of a monitor. Everything is 3D printed except the knob, which is cut from
metal bar. There is no wood. The front and the back are one piece each, and every part
inside has a printed place, so nothing in there hangs on tape.

![On a desk](front.jpg)
![On top of a monitor](on-a-monitor.jpg)

The case is 334 mm wide, 94 mm high and 58 mm deep. On a desk it stands about
125 mm high with its brackets and knob. It weighs about 1.1 kg.

**Nobody has built this yet.** Its fit, strength and balance are calculated, not
tried. Have someone qualified check the design and the wiring before you make it.

| File | What it is |
| --- | --- |
| `*.jpg` | Pictures drawn from the model |
| `whole-clock.step`, `clock-on-a-monitor.step` | Everything, for CAD software |
| `print/` | One STL for each printed part, already lying the right way, and the same parts laid out on three plates (3MF). `test-pieces.3mf` holds four small pieces to try first |
| `knob/` | The machined knob: its shape, a printed block that holds it, and the [set-up sheet](knob/README.md) |
| `source/` | The Partdown files that the shapes come from |

## How it comes apart

![The parts, pulled apart](exploded.jpg)

The front holds the LED panels and the electronics. The back carries the knob, the
light sensor and the speaker. Pull out the supply's plug, undo eight screws, and the
back lifts off, even with the brackets in place. Two small plugs inside, the sensors'
and the speaker's, then set it free.

## What holds what

![How each part is held](how-parts-are-held.jpg)

| Part | Lined up by | Held by |
| --- | --- | --- |
| LED panels | Thin ribs round the front's opening | Eight M3 × 10 screws with wide washers, from behind, into the panels' own threads |
| Main board | An opening in the front with the board's shape | Its socket on the panel's pins, and two hollow posts on the back that stand over the heads of its two power screws |
| Knob board | Two cheeks round its body | The nut on its shaft, in the well under the knob |
| Light sensor | A shelf with rails, two lips and a springy tongue that clicks up in front of it | The same |
| Speaker | A frame | Two hooks that snap over its ends |
| Knob's cable, speaker's wires | Clips along the back: four at the top, three low down | The same |
| Long pair of power wires | Slots in the front | Four small cable ties |
| Front and back | Tongues and pockets | Eight 30 mm brass posts. Flat M3 × 12 screws from the front, M3 × 8 screws from the back |
| Knob | The flat on its shaft | An M3 × 5 set screw in its side |
| Bracket anchors | Their screws | Two flat M3 × 12 screws each, from the front, with nuts behind |
| Brackets | Their hooks and screws | Two M3 × 12 screws each, from below, into nuts in the anchors |
| Supply's plug | An opening in the left end | The board's own USB-C port. A hard tug pulls it out and leaves the clock where it is |

Tape is left in two places, both outside this list: under the brackets on a monitor,
and round the dark window, which has to come out again if a panel ever fails.

One corner of the left panel has no screw, because the main board sits there. That
panel is screwed down at a thread nearer its middle instead. The thread is on
Adafruit's drawing of its own panel, so look for it on yours.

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
| Four thin wires, light sensor to knob board | a ready-made 30 cm cable, such as [Adafruit 5384](https://www.adafruit.com/product/5384) |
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

About 420 g of PETG, 0.2 mm layers, no supports. The front and the back are 334 mm
long, so they lie at 45 degrees, where each takes 298 × 298 mm. They are laid out for a
Bambu Lab H3C (330 × 320 mm); a smaller bed will not take them. Keep them at 45
degrees in the slicer, and add a 5 mm brim, since such long parts can lift at the corners.

| Plate | Holds |
| --- | --- |
| `test-pieces.3mf` | Four small pieces cut from the real front and back |
| `clock-parts-plate-1.3mf` | The front |
| `clock-parts-plate-2.3mf` | The back |
| `clock-parts-plate-3.3mf` | Brackets, legs and anchors |

**Print the test pieces first.** Try the panel, the board, the plug, the light sensor,
the knob board and the speaker in them. They cover every size that is still a guess,
and cost far less than a front that does not fit.

The 3MF plates carry the walls and infill of each part. With the STL files, set them
yourself:

- front, flat on its back: 4 walls, 40%
- back, flat on its back: 4 walls, 25%
- brackets and legs, lying on their sides as the files have them, and the
  anchors: 4 walls, 60%

Print the front in black, because it keeps stray light in. The back can be any
color.

## Measure these on the real parts before you print

Each is a size at the top of the file named here, in `source/`.

| Measure | File | Drawn as |
| --- | --- | --- |
| Panel: width, height, thickness, screw holes and how deep they go | `front_tray` | 160 × 80 × 14.5 mm |
| Panel: middle of the input socket, from the panel's end and from its middle line | `front_tray`: `header_in`, `header_up` | 28 mm and 0, a guess |
| Board: how far off the panel it ends up when plugged in | `front_tray`: `lift` | 2.5 mm, a guess |
| Board: which of its two USB-C ports is marked POWER | `front_tray`: `port` | the one nearer the middle, from the maker's photo |
| Knob board: its body, holes, thread, nut and shaft | `back_tub`: `enc_w` | 12.4 mm body |
| Light sensor board | `back_tub`: `light_w`, `light_d`, `light_t` | from Adafruit's page |
| Speaker | `back_tub`: `spk_w`, `spk_h`, `spk_d` | 40 × 20 × 6 mm, a guess |

Waveshare links a drawing of its panel from
[this page](https://docs.waveshare.com/RGB-Matrix-Px-64x32/Resources-And-Documents).

## Put it together

1. Run everything on the table first, with no case: follow the
   [table test](../../docs/table-test/table-test.md).
2. Push the knob board's shaft up through the well in the back, its body between the
   two cheeks, and fix it with its nut, using a 10 mm socket.
3. Slide the light sensor onto its shelf until the tongue clicks. Press the speaker
   into its frame until both hooks snap. Join the light sensor to the knob board,
   and lay the cable and the speaker's wires in their clips.
4. Screw the two anchors and the eight brass posts onto the front.
5. Lay in the two panels, input side to the left as seen from the front. Screw them on
   from behind. The screws must not reach the bottom of the holes in the panels.
6. Plug in the board, its ports to the left end, and then the ribbon.
7. Put the panels' power wires under the board's two screws, both red ones on 5V and
   both black ones on GND, and tie the long pair down. Check with a meter. Join the board
   to the light sensor through a plug, and test everything again.
8. Join the two plugs, slide the back on, and close it with eight screws. If it does
   not close by hand, stop and look.
9. Put the supply's plug in at the left end.
10. Put the knob on, 1 mm clear of the case, and tighten its set screw.
11. Screw the two brackets on from below. Stick on their rubber, and bolt on the
    legs with a washer and a wing nut.
12. Later, when everything works, tape in the dark window with its frosted film.
    Ask the shop for 327 × 87 mm.

The [3D model](https://claude.ai/artifact/LP262kDBtWyRE1Lg4z46b1) shows every
step (private until shared). `source/build_it.tab.txt` has the full text.

## On a desk

Swing both legs back until their feet touch the desk, and tighten the wing nuts.
The clock leans back 5 degrees. A forward pull of about 280 g at the top could tip
it over, so keep it out of reach of small children. With no room behind, fold the legs up against the
back; it is then easier to push over from the front.

## On a monitor

![The brackets from behind](monitor-mount.jpg)

The brackets take a top edge **10 to 55 mm thick**, measured within 45 mm of the
top. Their hooks hang about 7 mm over the front, so check that they miss the
picture. Check too that the stand can carry about 1.2 kg more.

1. Stick a piece of removable foam tape under each bracket, behind the rubber.
2. Hook both lips over the front edge and press down.
3. Push each leg firmly against the monitor's back while you tighten its wing nut.
4. **Always tie the safety cord:** through both brackets and round the monitor's
   stand, so short that a falling clock could not reach the desk or your hands.

Do not skip either one. Without the tape, a pull of about 150 g from behind is
enough to tip the clock forward, and the cord is there in case the tape lets go. Tighten the wing nuts again after a
week, and tilt the screen by hand to see that nothing slips.

## The first two hours

Stay with it. The back should get no more than warm. If it is hot to touch, or
smells, pull the plug.
