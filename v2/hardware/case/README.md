# The case

An enclosure for the LED desk clock, with two brackets that hold it on a desk or
on top of a monitor. The walnut is real: four flat boards from one hobby plank,
with straight cuts only. Everything else is a printed frame that you never see.

![On a desk](front.jpg)
![On top of a monitor](on-a-monitor.jpg)

The wooden box is 341 mm wide, 102 mm high and 64 mm deep. On a desk it stands
about 130 mm high with its brackets and knob. It weighs about 1.2 kg.

**Nobody has built this yet.** Its fit, strength and balance are calculated, not
tried. Have someone qualified check the design and the wiring before you make it.

| File | What it is |
| --- | --- |
| `*.jpg` | Pictures drawn from the model |
| `whole-clock.step`, `clock-on-a-monitor.step` | Everything, for CAD software |
| `print/` | One STL for each printed part, already lying the right way, and the same parts laid out on two plates (3MF) |
| `source/` | The Partdown files that the shapes come from |

## The wood

One walnut board, 1/4 × 2-1/2 inch × 3 ft, planed on all sides. Hardware stores
sell it as a hobby board, for example
[this one](https://www.homedepot.com/p/Swaner-Hardwood-1-4-in-x-2-5-in-x-3-ft-Select-Walnut-S4S-Hobby-Board-25x3x3WA/303183998).
All four pieces come out of it, with about 2 inches to spare.

| Piece | Length | Holes |
| --- | --- | --- |
| Top | 13-7/16 in (341.3 mm) | 5/8 in for the knob on the right, 1/8 in for the light sensor on the left. Both 40.5 mm from the front and 46 mm from their end |
| Bottom | 13-7/16 in (341.3 mm) | four of 5/32 in, 70.7 mm from each end, 33 and 47 mm from the front |
| Two ends | 3-1/2 in (88.9 mm) | none |

The top and bottom lie over the ends. The corners are plain glued joints. The
wood carries no load, because the brackets screw into the frame inside.

Cutting them in the order top, end, bottom, end lets the grain run on round the
corners.

## Print

About 270 g of PETG in black or dark brown, 0.2 mm layers, no supports. The
largest part needs a bed at least 210 mm wide. The 3MF plates carry the walls and
infill of each part. With the STL files, set them yourself:

- brackets and legs, lying on their sides as the files have them, anchors, bars and
  shelf: 4 walls, 60%
- frame halves: 4 walls, 40%
- back panels and wedge: 3 walls, 40%

## Measure these on the real parts before you print

- **LED modules:** width, height, thickness, screw holes and how deep they go.
  Compare with the drawing that Waveshare links from
  [its page on this panel](https://docs.waveshare.com/RGB-Matrix-Px-64x32/Resources-And-Documents)
- **Controller:** where its socket sits on the board, and its height
- **Knob board:** its holes, the thread and nut under the shaft, and how high the
  shaft stands
- **Speaker:** its size is a guess
- **Window:** ask the shop for 327 × 87 mm

Each of these is a size at the top of its file in `source/`.

## Put it together

1. Run everything on the table first, with no case. Check the Wi-Fi with the
   panels lit, and measure the current.
2. Saw the four boards. Drill the top and bottom with scrap wood underneath. Sand,
   and give the outsides two thin coats of water-based varnish. Avoid oils: oily
   rags can heat up by themselves.
3. Fix the knob board to its shelf. Screw the shelf and the two anchors to the
   frame, with nuts behind.
4. Lay the two frame halves end to end and screw on the eight brass posts.
5. Lay in the two panels, both arrows the same way. Screw them and the two
   joining bars on from behind. The screws must not reach the bottom of the holes
   in the panels.
6. Plug in the board and the ribbon. Wire the power with the fuse in the plus
   wire, and check plus and minus with a meter. Join the four wires of the knob
   and the sensors, tape every joint, and test everything again.
7. Tape the light sensor under its hole. Foam-tape the top board to the frame,
   then glue on the ends, then the bottom. Strap it and leave it overnight.
8. Tape the window in, and push the knob on, 1 mm clear of the wood.
9. Bring the supply's cable in through the notch and tie it to the brass post, so
   that a tug cannot reach the board.
10. Tape the speaker inside the back, and close the back with eight screws.
11. Screw the two brackets on from below. Stick on their rubber, and bolt on the
    legs with a washer and a wing nut.

The [3D model](https://claude.ai/artifact/LP262kDBtWyRE1Lg4z46b1) shows every
step (private until shared). `source/build_it.tab.txt` has the full text.

## On a desk

Swing both legs back until their feet touch the desk, and tighten the wing nuts.
The clock leans back 5 degrees. A forward pull of about 350 g at the top could tip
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

Do not skip either one. Without the tape, a pull of about 200 g from behind is
enough to tip the clock forward, and the cord is there in case the tape lets go. Tighten the wing nuts again after a
week, and tilt the screen by hand to see that nothing slips.

## The first two hours

Stay with it. The back should get no more than warm. If it is hot to touch, or
smells, pull the plug.
