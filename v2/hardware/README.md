# The object

A 3D printed case, 334 mm wide, 94 mm high and 56 mm deep, with one power cable. It stands on a desk or sits on top of a monitor.

![The finished clock, drawn from the model](case/front.jpg)

The case, with files to print it, is in [`case/`](case/).

**Nobody has built this yet.** The parts were chosen from makers' pages,
drawings and circuit diagrams read on 28 December 2026. What still has to be
measured is marked with ⚠. Have someone qualified check the case and the wiring
before you make them.

## Parts

The limit for everything is **$100**. This list comes to about **$99.50**, before sales
tax on the screws, if the light sensor, a supply, wire and tools are already there.
Prices were read on 30 December 2026.

| Part | What for | Price |
| --- | --- | --- |
| 2 × [Waveshare RGB-Matrix-P2.5-64x32](https://www.waveshare.com/rgb-matrix-p2.5-64x32.htm), Standard | The lamps: 160 × 80 mm each, side by side. Each comes with its ribbon cable and power lead | $35.98 |
| [Waveshare ESP32-S3-RGB-Matrix](https://www.waveshare.com/esp32-s3-rgb-matrix.htm) | The controller. It also has a clock chip with a battery, a temperature and humidity sensor, and comes with a speaker | $24.99 |
| Waveshare's shipping, Registered Post Air Mail | | $28.00 |
| [20 pan head screws, M3 × 12 mm](https://homedepot.com/p/Hillman-M3-0-5-x-12-mm-Phillips-Pan-Head-Machine-Screws-20-Pack-45292/204795015) | The case takes 19, all the same | $4.53 |
| 260 g of PETG | The case. Counted by weight, from [$22.99 a kilogram](https://shop3duniverse.com/products/bambu-lab-petg-basic-1-75mm-1kg). A whole new spool brings the total to about $117 | $5.98 |

Already there: [Adafruit 4162](https://www.adafruit.com/product/4162), the light sensor
(VEML7700), and a 5 V, 3 A USB-C supply. Out of a drawer: thin wire, four M3 ring terminals if
the panels' leads have none, four cable ties or bits of string, and strips of rubber for
under the brackets. On a monitor also removable foam tape and 2 m of strong cord.

**Cheaper still.** Nineteen M3 × 12 mm screws that are already there save $4.53. The same board
and panels at [RobotShop](https://www.robotshop.com/products/waveshare-rgb-full-color-led-matrix-panel-25mm-pitch-64x32-px)
came to $75.08 before shipping, which wins when its shipping is under $13.89. It shows that
only at checkout, and it had two panels left.

### Left out, and can come later

| Part | Price | What it takes |
| --- | --- | --- |
| Turning knob: [Adafruit 5880](https://www.adafruit.com/product/5880) and a knob for a 6 mm shaft | from $8 | A new back with a place for it. The [machined knob](case/knob/) is ready |
| Dark front: [black LED acrylic](https://tapplastics.com/black_led_sheet), 3 mm, cut to 327 × 87 mm | from $15 | Nothing. The front already has the recess for it |
| Presence sensor: [DFRobot SEN0610](https://www.dfrobot.com/product-2795.html), a small radar with no camera | $13 | A place in the case |

The firmware looks for each part when it starts and carries on without the ones that
are missing. Without the knob, a macro pad key turns, presses and holds through the
[PC companion](../bridge/README.md#keys-and-macros), the settings page has the same buttons, and the
board's own **BOOT** button presses and holds.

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

The light sensor takes four wires. A knob and a presence sensor would share them:

| Wire | On the Waveshare board | On the Matrix Portal S3 |
| --- | --- | --- |
| Data | the 3.3 V side of the bus on GPIO 47 | the four-pin plug (GPIO 16) |
| Clock | the 3.3 V side of the bus on GPIO 48 | the four-pin plug (GPIO 17) |
| 3.3 V | `3V3` | the plug |
| Ground | `GND` | the plug |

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

- **No fuse with a good supply of about 3 A.** If yours can
  deliver much more, put a 3 A fuse in the plus wire between the board and the panels.
- **Use one supply at a time.** The USB-C port marked **POWER** and the two power
  screws are the same wire, with nothing in between. In the closed case only that
  port can be reached. The other one, marked **USB**, is for loading the first software.
- **The firmware keeps the panels under 2 A.** At full white they could ask for
  5 to 8 A, far more than such a supply has. The limit is worked out from the
  picture, not measured. Check it with a meter before you trust it.
- **Do not add the large capacitors that panel guides suggest** straight onto
  the USB-C supply. They can make it shut off when plugged in. If bright
  pictures flicker, add them behind a soft-start switch.
- Check plus and minus at the panel's power plug with a meter before the first
  start.

## Where things may sit

- **Presence sensor:** optional, and the case has no place for it yet. Metal blocks it,
  so it cannot sit behind the panels. The clock works without it.
- **Light sensor:** under a small hole in the top, not behind a dark front.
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
3. Add the light sensor.
4. Measure the panels, set the sizes in the case, and only then print.
