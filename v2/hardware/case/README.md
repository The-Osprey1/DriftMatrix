# The case

An enclosure for the LED desk clock: a low walnut bar, 344 × 72 × 132 mm with
its feet and knob, about 1.1 kg. The two printed halves are joined in the
middle and wrapped in one sheet of real walnut.

**Nobody has built this yet.** Have someone qualified check the design and the
wiring before you make it.

| File | What it is |
| --- | --- |
| `front.jpg`, `back.jpg`, `exploded.jpg` | Pictures drawn from the model |
| `whole-clock.step` | Everything, for CAD software |
| `body-left.step`, `body-right.step` | The body halves, for example to mill them |
| `print/` | One STL for each printed part, already lying the right way, and the same parts laid out on two plates (3MF) |
| `source/` | The Partdown files that the shapes come from |

The body halves are 172 mm tall on the printer. PETG, 0.2 mm layers, no
supports, a wide brim. The 3MF plates are for a 256 mm bed and carry the walls
and infill of each part. With the STL files, set them yourself: body 3 walls and
25%, back, bracket and shelf 3 and 40%, feet 4 and 40%, tabs, plates and strap
4 and 60%.

## Measure these on the real parts before you print

- **LED modules:** width, height, thickness, screw holes and how deep they go,
  locating pins, where the sockets sit
- **Controller:** where its socket sits on the board, and its height
- **Knob board:** its four holes, the height from board to collar, the length of
  the shaft
- **Light sensor and presence sensor:** where the sensor sits, which face looks
  out, how high the plugs are
- **Power lead:** the socket end. It must be wider than 13 × 7.2 mm
- **Speaker:** its size is a guess
- **Window:** ask the shop for 327 × 87 mm. There is 1 mm of play for the cut

Each of these is a size at the top of its file in `source/`.

## Put it together

1. Run everything on the table first, with no case. Check the Wi-Fi with the
   panels lit, and measure the current.
2. Print one corner tab and try it on a real panel. Then print the rest.
3. Press four M3 inserts into the seam of the right half with a soldering iron at
   about 230 °C. Join the halves with the two steel pins, thin epoxy, and four
   M3 × 8 mm screws from the left. Leave it flat overnight.
4. Press eight inserts into the posts around the back.
5. Sand the body. Wrap the veneer around it from the front, cover the ends, then
   cut the window and the holes, round every edge a little, and varnish. Use a
   water-based varnish: rags with oil in them can heat up by themselves.
6. Screw on the feet with the long heels to the back, and stick on their pads.
7. Fit the frosted film and the window, then the clear rod for the light sensor.
8. Slide twelve M3 nuts into the rails. Lay in the two panels, both arrows the
   same way, and hold them with the tabs and plates. The M3 × 8 mm screws must
   not reach the bottom of the holes in the panels.
9. Plug in the board and the ribbon. Wire the power with the fuse in the plus
   wire, and check plus and minus with a meter.
10. Fit the knob board on its four pillars and the sensors on their brackets.
    Join their four wires, and tape every joint.
11. Strap the socket end of the power lead into the back. Tie the wires away from
    the air slots, and close the back with eight flat M3 × 10 mm screws.
12. Stay with it for the first two hours. It should get no more than warm. If it
    is hot to touch, or smells, pull the plug.
