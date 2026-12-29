# The object

A 3D printed case, 334 mm wide, 94 mm high and 58 mm deep, with one machined metal
knob and one power cable. It stands on a desk or sits on top of a monitor.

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
| Wire, screws, brass posts | | about $10 |

That is about $130 before the case and shipping. Ready-cut black LED sheets are
at most 305 mm long, too short for this front, so it has to be cut to order: ask
for 327 × 87 mm.

For the case:

- about 420 g of PETG, on a printer with a bed of about 330 × 320 mm, such as a
  Bambu Lab H3C. The front and the back are one piece each and lie diagonally
- one round aluminum bar, 30 mm × 100 mm, for the knob. Until it is cut, any
  push-on knob for a 6 mm shaft works. The set-up sheet is in
  [`case/knob/`](case/knob/)
- a sheet of frosted film for the back of the front, which softens the lamps
- four M3 ring terminals and four small cable ties for the panels' power wires
- a four-pin plug and socket for the knob and sensors, and removable foam tape for the
  brackets on a monitor
- two M4 bolts with wing nuts for the legs, and 2 m of 2 mm cord to secure the
  clock on a monitor

The supply's own plug goes straight into the board through an opening in the left
end, so there is no separate socket.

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

In the case both panels sit upside down, so that their inputs are at the left end,
next to the supply's plug. The firmware turns the picture round
(`DRIFT_PANEL_INPUT_ON_LEFT`, on by default). Turn it off if you stand the panels the
other way.

The knob, the light sensor and the presence sensor share four wires:

| Wire | On the Waveshare board | On the Matrix Portal S3 |
| --- | --- | --- |
| Data | the 3.3 V side of the bus on GPIO 47 | the four-pin plug (GPIO 16) |
| Clock | the 3.3 V side of the bus on GPIO 48 | the four-pin plug (GPIO 17) |
| 3.3 V | `3V3` | the plug |
| Ground | `GND` | the plug |

They run from the board to the light sensor, and on from there to the knob board.
The [case notes](case/README.md#the-wires) have the lengths and pictures.

⚠ On the Waveshare board this bus has no plug. Solder to the 3.3 V side, nets
`I2C_SDA` and `I2C_SCL` in
[the maker's circuit diagram](https://github.com/waveshareteam/ESP32-S3-RGB-Matrix/tree/main/hardware/schematics).
The pads of GPIO 47 and 48 themselves run at 1.8 V and must not be touched.

⚠ The board's own four-pin plug looks like Adafruit's but has its wires in the
opposite order. Never join the two with a ready-made cable.

Addresses, none of which clash: light 0x10, sound 0x18, presence 0x2A, knob
0x36, microphones 0x40, clock 0x51, motion 0x6B, climate 0x70.

## Power

One USB-C cable feeds the board, and two screws on the board feed both panels, each
panel through its own power lead with ring terminals. The screws go into two threaded
nuts near the board's edge, `Screen_Power` in the maker's circuit diagram. In the
maker's photo of the board, plus is marked **5V** and sits next to the USB sockets,
and minus is marked **GND**. Check it with a meter, as the
[table test](../docs/table-test/table-test.md) shows. The nuts are bare metal, and live
whenever the clock is plugged in, so keep loose wires and tools away from them.

- **No fuse with a good supply of about 3 A,** like the one in the list. If yours can
  deliver much more, put a 3 A fuse in the plus wire between the board and the panels.
- **Use one supply at a time.** The USB-C port marked **POWER** and the two power
  screws are the same wire, with nothing in between. In the closed case only that
  port can be reached. The other one, marked **USB**, is for loading the first software.
- **The firmware keeps the panels under 2 A.** At full white they could ask for
  5 to 8 A, far more than this supply has. The limit is worked out from the
  picture, not measured. Check it with a meter before you trust it.
- **Do not add the large capacitors that panel guides suggest** straight onto
  the USB-C supply. They can make it shut off when plugged in. If bright
  pictures flicker, add them behind a soft-start switch.
- Check plus and minus at the panel's power plug with a meter before the first
  start.

## Where things may sit

- **Presence sensor:** optional, and the case has no place for it yet. Metal blocks it,
  so it cannot sit behind the panels. The clock works without it.
- **Light sensor:** under a small hole in the top, not behind the dark front.
- **Controller:** keep its antenna out from behind the panels where possible.
  Its module is rated for air up to 65 °C, so the case needs openings below and
  above.
- **Panels:** allow 17.5 mm of depth where the two locating pins stick out. That
  is from Adafruit's model of its own panel.
  ⚠ Waveshare links a drawing of its panel from
  [this page](https://docs.waveshare.com/RGB-Matrix-Px-64x32/Resources-And-Documents).
  Compare the holes with it and with a real panel before you print.

## Build it in this order

1. **Do the [table test](../docs/table-test/table-test.md) first.** It loads the
   software, compares the Wi-Fi with the panels lit and off, adds the second panel, and
   records speed, free memory and signal for three days. The clock you have now sits
   between -77 and -90 dBm, which is weak. If V2 is worse than about -75 dBm, move the
   board to the end of the case with the adapter before anything else.
2. Measure the current with a bright daytime picture, a white picture and at
   night. Put the real number into `DRIFT_PANEL_WHITE_MA`.
3. The dark front can wait: the clock runs without it. When you have it, hold it in
   place at a few distances and look at it at night too.
4. Add the knob and the sensors, one at a time.
5. Measure the panels, set the sizes in the case, and only then print.
