# The object

A 3D printed case, 334 mm wide, 94 mm high and 56 mm deep, with one power cable. It stands on a desk. A way to put it on a monitor is
[still being worked out](monitor-mounting.md).

![The finished clock, drawn from the model](case/front.jpg)

The case, with files to print it, is in [`case/`](case/).

**Nobody has built this yet.** The parts were chosen from makers' pages,
drawings and circuit diagrams read on 28 December 2026. What still has to be
measured is marked with ⚠. Have someone qualified check the case and the wiring
before you make them.

## Parts

Prices were read on 30 December 2026, in US dollars and without sales tax. Everything
that opens or plugs in can be changed later: see [Made to be changed](#made-to-be-changed).

| Part | What for | Price |
| --- | --- | --- |
| 2 × [Waveshare RGB-Matrix-P2.5-64x32](https://www.waveshare.com/rgb-matrix-p2.5-64x32.htm), Standard | The lamps: 160 × 80 mm each, side by side. Each comes with its ribbon cable and power lead | with the next line |
| [Waveshare ESP32-S3-RGB-Matrix](https://www.waveshare.com/esp32-s3-rgb-matrix.htm) | The controller. It also has a clock chip, a temperature and humidity sensor, and comes with a speaker. **No battery is included**: its maker lists only a plug for one. The clock gets the time over Wi-Fi, so it does not need one | $92.13 for all three at Amazon |
| [Arduino Modulino Knob](https://store-usa.arduino.cc/products/modulino-knob), ABX00107 | Turn, press, hold. It has a 15 mm metal shaft for the [machined knob](case/knob/), four screw holes and two small sockets, so nothing has to be soldered to it | $8.00 at Amazon |
| [DFRobot SEN0610](https://www.dfrobot.com/product-2795.html) | Presence sensor: a small radar with no camera | $12.90 at DFRobot, $16.28 at [RobotShop](https://www.robotshop.com/products/dfrobot-gravity-c4001-24ghz-mmwave-human-presence-detection-sensor-12m-i2c-uart) |
| 50 brass threads, M3 × 4 mm, 4.2 mm outside: Adafruit 4255 at [DigiKey](https://www.digikey.com/en/products/detail/adafruit-industries-llc/4255/10244656), sold out at Adafruit itself | 17 are melted into the plastic, so that screws can come out and go back. Others of the same size fit too | $5.95 |
| Cable with the small four-pin plug at both ends (sold as STEMMA QT or Qwiic), [30 cm](https://www.adafruit.com/product/5384) | Light sensor to knob | $1.25 |
| 2 × [20 pan head screws, M3 × 12 mm](https://homedepot.com/p/Hillman-M3-0-5-x-12-mm-Phillips-Pan-Head-Machine-Screws-20-Pack-45292/204795015) | The case takes 23, all the same | $9.06 |
| 350 g of PETG, black and one light color | The case and its front. Counted by weight, from [$22.99 a kilogram](https://shop3duniverse.com/products/bambu-lab-petg-basic-1-75mm-1kg) | $8.10 |
| One M3 × 5 mm set screw and an M3 tap | The machined knob | not priced |

That is about **$141**, before shipping from the small shops and before whole spools of plastic.

Already there: [Adafruit 4162](https://www.adafruit.com/product/4162), the light sensor
(VEML7700), a 5 V, 3 A USB-C supply, and the metal for the knob. Out of a drawer: thin wire,
four M3 ring terminals if the panels' leads have none, four cable ties or bits of string, thin
foam tape for the dark front, and strips of rubber for under the brackets. On a monitor also
removable foam tape and 2 m of strong cord. For the table test also a small USB-C power meter that shows amperes.

The sum leaves out sales tax, shipping, whole spools, the set screw and tap, the power meter, and whatever comes out of
the monitor mounting. Keep $30 to $50 aside for those.

**The dark front is printed.** It is a sheet 0.6 mm thick: one layer of black, so that it looks dark
when the lamps are off, then two layers of a light color that carry it and soften the dots. Only one
layer is black because black plastic stops nearly all light: Prusa lists its black PETG at
[0.3 on the scale for this](https://help.prusa3d.com/article/hueforge-filament-transparency-values-and-hexcodes_762314),
and its white at 3.4. Nobody has tried this front yet, so print the
[test tiles](case/#the-printed-front) and choose by eye on a lit panel.

**Or buy it.** [Black LED acrylic](https://www.tapplastics.com/product/plastics/cut_to_size_plastic/black_led_sheet/668),
1/8 inch (3 mm) thick, cut to **12 7/8 × 3 7/16 inches** (327.0 × 87.3 mm), fits the same place. It is
flatter and lets about 29% of the light through, but costs from $15 plus about $16 shipping. A cut
piece cannot be returned.

**Without a part.** The firmware looks for each part when it starts and carries on without
the ones that are missing. Everything runs without the knob, the dark front and the presence sensor.

## Made to be changed

- **Two spaces in the top**, each 44 mm wide between its grooves, take a plate that slides in from the
  front edge. One holds the knob and the other holds the presence sensor. A plate that you draw yourself
  can hold something else, and `blank-cover-plate.stl` closes a space that is not used. The
  front locks both plates in.
- **Brass threads** take every screw that opens the case, so it can be opened many times.
- **One small plug system.** The knob board has two sockets, one in and one out. A later sensor
  joins the end of the chain, if its address is free. All of them share 3.3 V.
- **The dark front** sits in a recess on thin foam tape and comes out again. The recess is
  328.8 × 88.8 mm and takes the printed front or the bought sheet. The shop cuts to within 1/32 inch
  (0.8 mm): the largest piece still has 0.35 mm of air on each side, and the smallest still covers the panels.
- **The controller** lifts off the panel. One with the same socket needs a new opening in the front.
- **The software** updates over Wi-Fi, and keeps the old version until the new one has started well.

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

Light sensor, knob and presence sensor share four wires, one after the other:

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

From the light sensor on, ready-made cables with the small plug go to the knob. The presence
sensor has a larger plug with its wires in another order: plus, minus, C, D. Join its own cable to half of the
short cable that comes with the Arduino knob: plus to plus, minus to minus, **C to clock and D to data**.
Go by the names, not the colors, and check with a meter before you plug it in.

⚠ The board's own four-pin plug looks like Adafruit's but has its wires in the
opposite order. Never join the two with a ready-made cable.

Addresses, none of which clash: light 0x10, sound 0x18, presence 0x2A, the Arduino knob
0x3A or 0x3B, microphones 0x40, clock 0x51, motion 0x6B, climate 0x70.

## Power

One USB-C cable feeds the board, and two screws on the board feed both panels, each
panel through its own power lead with ring terminals. The screws go into two threaded
nuts near the board's edge, `Screen_Power` in the maker's circuit diagram. In the
maker's photo of the board, plus is marked **5V** and sits next to the USB sockets,
and minus is marked **GND**. Check it with a meter, as the
[table test](../docs/table-test/table-test.md) shows. The nuts are bare metal, and live
whenever the clock is plugged in, so keep loose wires and tools away from them.

- **There is no fuse or limiter between the supply and the panels,** on the board or in the wires. That is the
  owner's choice: [what was compared, and what it asks for](power-protection.md). The supply is the only protection, so read its
  label first. It should say 5 V and 3 A, not more, with the name of its maker and safety marks. Stay near the clock while you test it.
- **Use one supply at a time.** The USB-C port marked **POWER** and the two power
  screws are the same wire, with nothing in between. In the closed case only that
  port can be reached. The other one, marked **USB**, is for loading the first software.
- **The firmware keeps the panels under 2 A.** At full white they could ask for
  5 to 8 A, far more than such a supply has. The limit is worked out from the
  picture, not measured. Check it in step 8 of the table test before you trust it.
- **Do not add the large capacitors that panel guides suggest** straight onto
  the USB-C supply. They can make it shut off when plugged in. If bright
  pictures flicker, add them behind a soft-start switch.
- Check plus and minus at the panel's power plug with a meter before the first
  start.

## Where things may sit

- **Presence sensor:** in the black hood on top, looking forward over the panels. Metal blocks
  it, so it cannot sit behind them. ⚠ How well it sees through 1.2 mm of plastic is not tried.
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
   records speed, free memory, signal, connection and time for three days without a break. The clock you have now sits
   between -77 and -90 dBm, which is weak. If V2 is worse than about -75 dBm, move the
   board to the end of the case with the adapter before anything else.
2. Measure the current with the white test picture (step 8 of the table test). **Do not put that reading
   into `DRIFT_PANEL_WHITE_MA`.** The software has already dimmed the picture, to about a quarter of full
   white, so the reading is not what full white draws. The panels should read 2.0 A or less. If they
   draw more, raise `DRIFT_PANEL_WHITE_MA` by the same ratio: at 2.5 A, from 8,000 to 10,000. If they draw
   less, leave it alone. The build refuses anything under 5,000, the two panels' own rating.
3. Add the light sensor, the knob and the presence sensor, one at a time.
4. Measure the panels and the knob board, set the sizes in the case, and only then print.
5. **Desk first.** The monitor comes after the clock has proved itself on the desk.
