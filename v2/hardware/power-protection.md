# Power protection: what was compared, and what was chosen

Written on 31 December 2026, after an outside review asked for the "no fuse" decision to be looked at again.
Nothing here has been measured on a real clock. Have someone who knows electronics check it before you build it.

## The choice: the power supply alone

Chosen by the owner on 31 December 2026 (Los Angeles time). No limiter and no fuse is added, so the hardware design stays as it was. **The supply is now the
only protection**, which makes four things necessary:

1. **Read the supply's label before you connect a panel.** It should say 5 V and 3 A for plain 5 V, name its maker, and carry safety
   marks. Do not use a supply that gives more than 3 A at 5 V. This choice was made for a 3 A one.
2. **Read the thickness printed on the panels' leads.** Replace anything thinner than 22 gauge.
3. **Do step 8 of the [table test](../docs/table-test/table-test.md) completely.** A fault that draws less than about 3 A, or a hot screw, is
   not noticed by anything but the meter and your fingers.
4. **Stay near the clock whenever it is on during the tests.** Pull the plug when you leave. Before the three days, which
   include nights, have someone who knows electronics look at the wiring.

If the clock goes dark and starts again over and over, the supply may be shutting off. Pull the plug and look for a short.

**Look at this choice again** if the supply gives more than 3 A, if the measured current is over 2.6 A, or if anything gets too
hot to touch. The limiter below can still be added in the same wire. The three days then begin again.

## What was recommended

The comparison below is kept as it was written, before the choice.

1. **Keep the one USB-C cable** and a supply of 5 V and 3 A from a maker whose name is on the label.
2. **Add an electronic limiter of about 2.5 A in the panels' plus wire**, between the nut marked 5V and both panels'
   leads. Add it before the three day test, because the test only counts for the wiring that the clock keeps.
3. **Do not rely on a 3 A fuse.** With a 3 A supply it may never open.
4. **Measure, whichever way you choose.** Step 8 of the [table test](../docs/table-test/table-test.md) reads the current and
   the voltage with both panels white, and has you feel for hot spots. No fuse and no limiter can find a loose, hot contact.

## The path of the current

| Part | What is known | Source |
| --- | --- | --- |
| Supply | **Not known yet.** The label has not been read | You |
| USB-C cable | Has to be rated for 3 A | Its label |
| Socket marked POWER | Two 5.1 kΩ resistors ask for plain 5 V. The board never asks for a higher voltage, so a normal supply offers 3 A at most | [Maker's circuit diagram](https://github.com/waveshareteam/ESP32-S3-RGB-Matrix/tree/main/hardware/schematics) |
| Board, from that socket to the nut marked 5V | **One wire, with no fuse, limiter or switch.** Only a small part against voltage spikes | The same diagram |
| Width of the copper, rating of the socket and the nuts | Not given by the maker | |
| Panels' leads, 20 and 35 cm | Thickness not given. It is often printed on the wire | |
| Panels | Up to 2.5 A each, by their maker: 5 A for both | [Waveshare](https://www.waveshare.com/rgb-matrix-p2.5-64x32.htm) |

**In use.** The software holds the panels to 2.0 A. That is worked out from the picture, not measured. The board
itself should need less than 0.4 A, which is my estimate. Together that is about 2.4 of the 3 A.

**When it is plugged in.** The capacitors in the panels fill up at once. Nobody publishes how large they are. If the
supply cannot follow, the clock starts in a loop or not at all. That shows in the table test.

**The wires.** If the leads are 22 gauge copper, the longer one loses about 0.04 V at 1 A. If all of a supply's 3.7 A went
through that one lead, it would make about half a watt of heat along 35 cm, which is warm and not dangerous. A
thinner wire is worse: 26 gauge would make about 1.3 W. So read the gauge, and replace anything thinner than 22.
These are my sums, for bare copper at room temperature.

## What each protection does

| What goes wrong | Supply alone | 3 A fuse | Limiter at 2.5 A |
| --- | --- | --- | --- |
| **Dead short in a panel or its lead** | A good supply shuts off, and tries again and again. The clock goes dark | Opens only if the supply can push much more than 3 A | Cuts the panels off. The board is meant to stay on |
| **Software lets the panels ask for 5 to 8 A** | The same | The same | The same |
| **Something draws an extra ampere** | Nothing happens under 3 A | Nothing happens | Cuts off when the panels pass about 2.5 A |
| **A loose screw or plug gets hot at normal current** | Nothing | Nothing | Nothing |
| **A much stronger supply is plugged in by mistake** | Up to that supply | This is where a fuse helps | Cuts off all the same |

**Why a 3 A fuse is not enough.** A common 3 A blade fuse has to carry 3.3 A for at least 100 hours. At 4.05 A it may
take up to 10 minutes ([Littelfuse](https://www.mouser.com/catalog/specsheets/littelfuse_littelfuse_atof_datasheet.pdf)). A
supply that offers 3 A may hold back already between about 3.1 and 3.7 A, as one
[chip for such supplies](https://www.ti.com/lit/pdf/slva994) does. So the supply gives in first, and the fuse never opens. A 2 A
fuse would sit at its limit in normal use, and a 2.5 A one leaves the same gap in a smaller size.

A fuse is still right for a supply that can push 5 A or more through this path. The design does not use one.

## The limiter that was recommended

The [adjustable short-circuit protector](https://www.tindie.com/products/light655/tps25200-efuse-module/) by Elekchick Studio, $5.99
before shipping when I looked, from Taiwan. It is the only ready-made board I found that fits. It is a small seller, so test it before you trust it.

| | |
| --- | --- |
| Limit | Set with a small dial, 0.1 to 2.9 A. About 2.5 A at 5.9 kΩ |
| What it does | Cuts off after more than 8 ms over the limit, lights a red lamp, and stays off until its button is pressed |
| Voltage lost | About 0.12 V at 2 A, by its 60 mΩ |
| At start-up | It holds the current back while the capacitors fill. At 2.5 A and 8 ms there is room for about 4,000 µF, my sum |
| Connections | Screw terminals in and out |
| Size | Not given. It needs a place in the case, which is not drawn yet |

Looked at and left out: SparkFun's resettable 5 V fuses are no longer made, MikroElektronika's needs a controller and was sold out, Texas
Instruments' own test boards cost over $100, and Pololu's stops at 2 A.

### Three things to check on the table

1. **That it cuts off, and where.** Show the white picture, read the current, and turn the dial down slowly until it cuts off.
   That tests the real part with the real panels. Then set it to 2.5 A.
2. **What is left when it is off.** The board's signal lines run at 5 V and keep going when only the plus wire is cut, and
   there is nothing in them to hold current back (chips `U11` and `U12` in the circuit diagram). A little current can then creep into the
   panels through those lines. Measure the voltage left at a panel's plug. If the panels go dark, pull the plug and do not leave it like that.
3. **That it does not cut off at start-up,** cold and warm, ten times in a row.

## The other two choices

- **Stay with the supply alone. This is the one that was chosen.** The simplest, and how the first DriftMatrix runs. It depends completely on a good supply, and a
  fault in a panel takes the whole clock down over and over. Then the supply's label and step 8 matter even more.
- **A 3 A fuse as well.** Adds a part that will probably never act with a 3 A supply. It only makes sense if a stronger supply is used.

## Still unknown

The supply's label, the gauge of the panels' leads, the start-up current, the real current with both panels white, and the temperature of
the board's two nuts. Steps 7 and 8 of the table test answer the last three.
