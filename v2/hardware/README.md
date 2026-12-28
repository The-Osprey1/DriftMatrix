# The object

A walnut bar with a dark front, 344 mm wide and 132 mm high. It has one USB-C
socket and one knob.

![The finished clock, drawn from the model](case/front.jpg)

The case, with files to print it, is in [`case/`](case/).

**Nobody has built this yet.** The parts were chosen from makers' pages,
drawings and circuit diagrams read on 28 December 2026. What still has to be
measured is marked with ⚠. Have someone qualified check the case and the wiring
before you make them.

## Parts

| Part | What for | Price |
| --- | --- | --- |
| 2 × [Waveshare RGB-Matrix-P2.5-64x32](https://www.waveshare.com/rgb-matrix-p2.5-64x32.htm) | The lamps: 160 × 80 mm each, side by side | $18 to $22 each |
| [Waveshare ESP32-S3-RGB-Matrix](https://www.waveshare.com/esp32-s3-rgb-matrix.htm) | The controller. It also has a clock chip with a battery, a temperature and humidity sensor, and comes with a speaker | $25 |
| [Adafruit 5880](https://www.adafruit.com/product/5880) | The knob, with a push switch | $8 |
| [Adafruit 4162](https://www.adafruit.com/product/4162) | Light sensor (VEML7700) | $5 |
| [DFRobot SEN0610](https://www.dfrobot.com/product-2795.html) | Presence sensor (C4001): a small radar, no camera | $13 |
| [Adafruit 4298](https://www.adafruit.com/products/4298) | 5.1 V, 3 A USB-C supply | $9 |
| [Black LED acrylic](https://tapplastics.com/black_led_sheet), 3 mm, one piece cut to size | The front. Lets about 29% of the light through and looks black when the lamps are off | from $15 |
| Wire, a 3 A fuse with holder, screws, inserts | | about $10 |

That is about $130 before the case and shipping. Ready-cut black LED sheets are
at most 305 mm long, too short for this front, so it has to be cut to order: ask
for 327 × 87 mm.

For the case:

- about 370 g of PETG, on a printer that can print 172 mm high
- peel-and-stick walnut veneer, 0.6 mm, at least 520 × 250 mm with the grain
  along the long side
- a sheet of frosted film for the back of the front, which softens the lamps
- a short USB-C extension lead rated for 3 A. Its socket end is the socket of the
  clock. A bare socket board would work too, but only with the right resistors on
  it, or the supply stays off
- two steel pins and epoxy, which hold the two halves together

**Panels.** Waveshare shows this panel running from this board in
[its own guide](https://docs.waveshare.com/ESP32-S3-RGB-Matrix/WLED), which is
the best evidence that the pair works. Before you order, ask the seller to
confirm that the driver chip is **not** an "S-PWM" type: the drawing library
does not support those. [Adafruit 5036](https://www.adafruit.com/product/5036)
($45 each) has the same outline and also works, with green and blue swapped
(`DRIFT_PANEL_SWAP_GREEN_BLUE`).

**Another controller.** The firmware also builds for the
[Adafruit Matrix Portal S3](https://www.adafruit.com/product/5778) ($20). It has
a plug for the sensors, but the author of the drawing library
[does not recommend it when you need Wi-Fi](https://github.com/mrcodetastic/ESP32-HUB75-MatrixPanel-DMA#important-hardware-notes).

## Wiring

The controller's socket plugs straight onto the **input** header of the first
panel, seen from behind. A ribbon cable joins that panel's output to the second
panel's input. An ordinary ribbon does not fit the controller: to move the
controller away from the panel you need a 2 × 8 male to male adapter.

The knob, the light sensor and the presence sensor share four wires:

| Wire | On the Waveshare board | On the Matrix Portal S3 |
| --- | --- | --- |
| Data | the 3.3 V side of the bus on GPIO 47 | the four-pin plug (GPIO 16) |
| Clock | the 3.3 V side of the bus on GPIO 48 | the four-pin plug (GPIO 17) |
| 3.3 V | `3V3` | the plug |
| Ground | `GND` | the plug |

⚠ On the Waveshare board this bus has no plug. Solder to the 3.3 V side, nets
`I2C_SDA` and `I2C_SCL` in
[the maker's circuit diagram](https://github.com/waveshareteam/ESP32-S3-RGB-Matrix/tree/main/hardware/schematics).
The pads of GPIO 47 and 48 themselves run at 1.8 V and must not be touched.

⚠ The board's own four-pin plug looks like Adafruit's but has its wires in the
opposite order. Never join the two with a ready-made cable.

Addresses, none of which clash: light 0x10, sound 0x18, presence 0x2A, knob
0x36, microphones 0x40, clock 0x51, motion 0x6B, climate 0x70.

## Power

One USB-C cable feeds the board, and the board's screw terminals feed both
panels, each through its own power lead with the fuse in the common wire.

- **Use one supply at a time.** The board's power-only USB-C port and its screw
  terminals are the same wire, with nothing in between. Only one port is
  reachable from outside the case.
- **The firmware keeps the panels under 2 A.** At full white they could ask for
  5 to 8 A, far more than this supply has. The limit is worked out from the
  picture, not measured. Check it with a meter before you trust it.
- **Do not add the large capacitors that panel guides suggest** straight onto
  the USB-C supply. They can make it shut off when plugged in. If bright
  pictures flicker, add them behind a soft-start switch.
- Check plus and minus at the panel's power plug with a meter before the first
  start.

## Where things may sit

- **Presence sensor:** metal blocks it, so it cannot sit behind the panels. It
  needs its own place behind about 1 mm of plastic or veneer.
- **Light sensor:** behind a small hole or light pipe, not behind the dark front.
- **Controller:** keep its antenna out from behind the panels where possible.
  Its module is rated for air up to 65 °C, so the case needs openings below and
  above.
- **Panels:** allow 17.5 mm of depth where the two locating pins stick out. That
  is from Adafruit's model of its own panel.
  ⚠ Waveshare does not publish its hole positions. Measure a real panel before
  you make the back.

## Build it in this order

1. **Test Wi-Fi first.** Flash the board, plug it onto one lit panel, lay both
   flat where the display will stand, and compare the signal in the settings
   page with the panels on and off. The clock you have now sits between -77 and
   -90 dBm, which is weak. If V2 is worse than about -75 dBm, move the board to
   the end of the case with the adapter before anything else.
2. Add the second panel. Look for wrong colours, missing rows and sparkle.
3. Measure the current with a bright daytime picture, a white picture and at
   night. Put the real number into `DRIFT_PANEL_WHITE_MA`.
4. Hold the front in place at a few distances and pick the one you like. Look at
   it at night too.
5. Add the knob and the sensors, one at a time.
6. Measure the panels, set the sizes in the case, and only then print or mill.
