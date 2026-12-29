# The case

An enclosure for the LED desk clock, with two brackets that hold it on a desk or
on top of a monitor. Everything is 3D printed except the knob, which is cut from
metal bar. There is no wood and no glue.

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
| `print/` | One STL for each printed part, already lying the right way, and the same parts laid out on three plates (3MF) |
| `knob/` | The machined knob: its shape, a printed block that holds it, and the [set-up sheet](knob/README.md) |
| `source/` | The Partdown files that the shapes come from |

## How it comes apart

The front half holds the LED panels and the electronics. The back half carries the
knob, the light sensor and the speaker. Undo eight screws and two small plugs
(the sensors' and the speaker's), and the back lifts off, even with the brackets in place. Each half is two pieces, because
the whole case is too wide for most printers. The joints of the two halves are in
different places, so the longer back piece ties the front together.

## What holds what

![How each part is held](how-parts-are-held.jpg)

| Part | Held by |
| --- | --- |
| LED panels | Eight M3 screws with wide washers, from behind, into the panels' own threads. Four at the ends (10 mm), four through the two joining bars (12 mm) |
| Front and back | Eight 30 mm brass posts. Flat M3 × 12 screws from the front, M3 × 8 screws from the back |
| Board | Nothing but its socket on the first panel's pins |
| Knob board | The nut on its shaft, in the well under the knob |
| Knob | An M3 × 5 set screw in its side |
| Light sensor | Foam tape, on a small shelf inside the back |
| Speaker | Foam tape, over the air slots |
| Bracket anchors | Two flat M3 × 12 screws each, from the front, with nuts behind |
| Brackets | Two M3 × 12 screws each, from below, into nuts in the anchors |
| Power cable | A cable tie round the nearest brass post |

## The wires

![The front half from behind](inside-front.jpg)

![The back half from the inside](inside-back.jpg)

| Wire | Path in the model | Use |
| --- | --- | --- |
| Ribbon, first panel to second | 6 cm straight across, 13 cm as drawn | 15 cm or longer, folded. The panels come with one |
| Power, board to first panel | 6 cm | 10 cm |
| Power, board to second panel | 22 cm | 25 cm |
| Four thin wires, board to light sensor | 5 cm, with a plug and socket in the middle | 10 cm on each side of the plug, so that the back can be laid down |
| Four thin wires, light sensor to knob board | 22 cm | a ready-made 30 cm cable, such as [Adafruit 5384](https://www.adafruit.com/product/5384) |
| Speaker to board | 18 cm | 25 cm. Its own lead may be shorter, then lengthen it |

The panels' own power leads can be cut to these lengths. Some older light sensor
boards have holes in place of the two small sockets: solder the wires on there. The
sockets of the board and the panels are drawn where they are likely to be, so
measure the real ones before you cut anything.

## Print

About 420 g of PETG, 0.2 mm layers, no supports. The largest part is 209 mm long
and needs a bed at least 220 mm wide. The 3MF plates carry the walls and infill of
each part. With the STL files, set them yourself:

- front halves, flat on their backs: 4 walls, 40%
- back pieces, flat on their backs: 4 walls, 25%
- brackets and legs, lying on their sides as the files have them, and the anchors
  and bars: 4 walls, 60%

Print the front in black, because it keeps stray light in. The back can be any
color.

## Measure these on the real parts before you print

- **LED modules:** width, height, thickness, screw holes and how deep they go.
  Compare with the drawing that Waveshare links from
  [its page on this panel](https://docs.waveshare.com/RGB-Matrix-Px-64x32/Resources-And-Documents)
- **Controller:** where its socket sits on the board, and its height
- **Knob board:** its holes, the thread and nut under the shaft, how thick the
  shaft is, and how high it stands
- **Speaker:** its size is a guess

Each of these is a size at the top of its file in `source/`.

## Put it together

1. Run everything on the table first, with no case. Check the Wi-Fi with the
   panels lit, and measure the current.
2. Push the knob board's shaft up through the well in the back, and fix it with its
   nut, using a 10 mm socket. Tape the light sensor onto its shelf
   and the speaker over the slots, and join the light sensor to the knob board.
3. Lay the two front halves end to end. Screw on the two anchors and the eight
   brass posts.
4. Lay in the two panels, both arrows the same way. Screw them and the two
   joining bars on from behind. The screws must not reach the bottom of the holes
   in the panels.
5. Plug in the board and the ribbon. Wire the power to both panels, and check
   plus and minus with a meter. Join the board to the light sensor
   through a plug, and test everything again.
6. Bring the supply's cable in through the hole in the back and tie it to the
   nearest brass post, so that a tug cannot reach the board.
7. Slide the two back pieces on, and close them with eight screws.
8. Put the knob on, 1 mm clear of the case, and tighten its set screw.
9. Screw the two brackets on from below. Stick on their rubber, and bolt on the
   legs with a washer and a wing nut.
10. Later, when everything works, tape in the dark window with its frosted film.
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
