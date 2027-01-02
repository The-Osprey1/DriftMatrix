# The monitor mount

A printed plate and two printed arms that carry the clock above a monitor. The plate is screwed once to the four standard holes in the
monitor's back (100 × 100 mm, M4) and stays there. **The clock goes on and off by hand:** set it down, push it back, click. It uses the same
two feet that it stands on when it is on a desk. No screws, no tools and no cord.

![Set it down, push it back until it clicks, press both tabs to take it off](set-down-push-click.png)
![On a monitor](on-a-monitor.jpg)
![From behind](from-behind.jpg)

**Nobody has printed this yet.** Fit, strength and balance are calculated. The sizes of the monitor are a stand-in: one maker's figures
for a 27 inch monitor. Measure yours first, do the [test with a bag of sugar](#test-it-before-you-trust-it), and have someone qualified
check the design before you rely on it.

| File | What it is |
| --- | --- |
| `print/mount-parts.3mf` | The plate and both arms, with their settings, about 500 g of PETG |
| `print/mast.stl`, `right-arm.stl`, `left-arm.stl` | The same three parts, one by one |
| `clock-on-the-monitor-mount.step` | Everything, for CAD software |
| `source/` | The parts that only the mount has. The clock's own are in [`../case/source`](../case/source) |

The [3D model](https://claude.ai/artifact/GrVFD9pFcKStKqf1Rg6vK9) has a scene to bump it and one to take it off, all tests, and the
building steps (private until shared).

**The mount needs the feet of 2 January 2027 or later.** Feet printed from earlier files do not fit these arms.

## From the desk to the monitor, and back

**To the monitor:**

1. Lower the clock straight onto the two arms, about 12 mm too far toward you.
2. Push each side back until it clicks. Put your thumb on the clock's foot and your fingers behind the arm, so that you do not push the monitor.
3. **Pull lightly at the top, every time. The clock must not move.** Then press the cable into the two clips on the plate.

**To the desk:** pull the cable out of the clips, press both thumb tabs down, pull the clock 12 mm toward you, and lift.

**Never leave it only set down.** Until it is pushed back, nothing holds it: a pull of about 8 newtons, 800 g, at the top takes it off. You can see it, because the
clock then stands 12 mm too far forward.

## How it holds

- **Two fixed hooks on each arm** hold the clock down, one over the front of the foot and one over its heel. They are solid plastic and do not bend, so
  nothing springy ever carries the clock.
- **A spring catch** in front of each foot only keeps the clock from sliding out toward you. Its front leans back 10 degrees, so a pull
  draws it tighter.
- **Rubber cord** presses each foot up against the hooks, so that nothing should rattle.
- **The plate never squeezes plastic.** A metal spacer goes through each of its four holes, so the screws clamp metal on metal and
  stay tight. Small printed bumps under the washers take up the last play.
- **Two deep ribs** run down the plate past all four holes. It is open at the bottom, so that it goes round the neck of a stand.

### When something goes wrong

A physics check with a loose clock, where nothing but the hooks, walls, catches, rubber and friction holds it
([`hold_check.py`](source/hold_check.py)). Each row had bumps of 30 newtons at the top from both sides, a pull that rose to 60 newtons at the top and at
one end, a lift of 60 newtons at the front, and 30 newtons on the knob.

| | Result |
| --- | --- |
| Both catches closed | Stays on, moves by half a millimeter |
| **One catch broken or open** | **Stays on.** That side comes forward by up to 4 mm, then the arms' walls stop it |
| Both catches open, clock pushed back | Stays on, and slides up to 9 mm under a hard pull. On a loose print with slippery plastic it **came off** after a hard bump or a pull of 49 newtons |
| Only set down, never pushed back | **Comes off** at about 8 newtons. So always push it back and check |

## Does it fit your monitor?

1. Four screw holes in a square, 100 mm apart. Some hide under rubber plugs. If the monitor's own stand covers them, this does not fit.
   On a monitor arm, the arm's plate goes on top of the mount, with longer screws.
2. The stand or arm has to carry about 1.5 kg more. Look up what yours may hold.
3. The thumb tabs need about 8 mm of air above the monitor's top edge, so that they can move down.
4. Measure, and put the sizes into the files before you print:

| Measure | File | Drawn as |
| --- | --- | --- |
| Middle of the four holes up to the top edge | `mast`: `up` | 183 mm |
| Front of the screen back to the flat part with the holes, less 29 mm | `arm`: `reach` | 22 mm, for 51 mm |
| How deep the holes sit in a dent, if they do | `sleeve`: `long`, 8 mm plus the dent | 8 mm |
| How deep the screw holes are | `vesa_screw`: `length` | 16 mm, of which 7 mm go in |

**The screws must go in 6 mm or more and must never touch the bottom,** or they can press on the screen from behind.
The arms fit 10 mm higher or lower on the plate without a new print.

## What to buy

| Part | Number |
| --- | --- |
| M4 × 16 mm pan head screws | 4 |
| Metal spacers for M4, 8 mm outside, 8 mm long | 4 |
| M4 wide washers, 15 mm outside | 4 |
| M3 × 20 mm pan head screws, arms to plate | 8 |
| Brass threads, M3 × 4 mm, the same as in the clock | 8 |
| Rubber cord, 3 mm round, the same as under the feet | 5 cm |

None of these is priced yet. The plastic is about $12 by weight.

## Print

PETG, not PLA, because the air above a monitor is warm. Dry the filament first, since damp PETG is much weaker between its layers.

- plate: flat, the monitor's side on the bed, 5 walls, 40%
- arms: each on its side wall, as the files have them, 5 walls, 60%

No supports. Press each thumb tab down 5 mm a few times. If it cracks or creaks, print the arm again.

## Put it on the monitor, once

1. Melt four brass threads into each arm, from the back.
2. Cut two pieces of rubber cord, 22 mm long, and press one into the groove at the front of each arm.
3. Screw the arms to the plate with the M3 × 20 mm screws, from the monitor's side. The heads have to sit below the surface.
4. Lay the monitor on its face on a towel. Spacers, plate, washers, screws.
5. Do the first test below, then set the clock on.

## Test it before you trust it

1. **No clock yet.** Put 2 kg of sugar or rice in a bag, hang it over both arms, and leave it for a day. That is twice the clock. The
   monitor must not sink, tilt or sway, and nothing may creak or move. If it does, stop, and keep the clock on the desk.
2. **With the clock, over a thick pillow,** a hand close by: press the knob hard twenty times, turn it, tug the cable, and push the
   monitor as you would every day.
3. **One catch open.** Still over the pillow, hold one thumb tab down and pull that side of the clock. It may come forward a few
   millimeters and must stay on.
4. **Ten times on and off.** Both clicks should sound the same at the end.
5. Look again after a day, a week and a month: every screw, both tabs, and white lines or cracks in the plastic. If a tab no longer
   clicks, print that arm again before you use it.

Take the clock off before you turn the monitor upright or carry it.

## What was calculated

By the CAD tool, for printed PETG at 40 °C with its layers counted as weaker. 10 newtons are about the weight of 1 kg. The margin is how many
times the load the part should take.

| Load | Margin | Aim |
| --- | --- | --- |
| A hand leaning on one arm with 50 newtons for an hour, felt by the plate | 3.3 | 2.5 |
| The same, felt by the arm | 4.0 | 2.5 |
| The clock's weight for ten years, plate | 12.5 | 3 |
| The clock's weight for ten years, arm | 14.7 | 3 |
| The clock shoved with 40 newtons at its top, felt by the plate | 3.2 | 2.5 |
| The clock pulled forward with 30 newtons, one arm alone | 6.2 | 2.5 |
| The clock pushed back with 30 newtons, one arm alone | 2.6 | 2.5 |
| A thumb pressing one tab with 8 newtons, which moves it 5 mm | 2.5 | 2 |
| The clock pulled out with 60 newtons against one closed catch | 2.3 | 2 |
| The foot, in the mount, clock pushed back | 2.8 | 2.5 |
| The foot, in the mount, clock pulled forward | 2.9 | 2.5 |
| The clock pushed back with 40 newtons at its top, felt by the clock's back | 2.2 | 2 |

- **Early versions failed.** The first feet for this mount came out at 0.25 to 0.65, because their front ledge hung on a thin neck. The ledges moved,
  and the clock now stands 3 mm higher to make room for thicker ones. An early catch came out at 1.6.
- **A bad print can still break.** With layers that stick badly, three rows fall to about 0.8 or 0.9. Then a hard shove would break the clock's back, and a catch could snap.
- **Putting it on** should take a firm push, very roughly 30 to 40 newtons on each side, worked out by hand. A tightly printed one needs more.
- **Thousands of clicks were not tested.** The tab bends by about 1%, and PETG should take about 2.5% once. Repeated bending is not known.
- **The whole monitor.** With the stand-in's foot, 211 mm deep, it takes about 12 newtons at the top of the clock to tip everything over. Without the
  clock it takes about the same at the top of the monitor. Your stand may differ.

## What only a real one can show

Whether your monitor's holes, back and stand suit it. Whether the stand sinks. Whether the layers of your print hold. How crisp the click
is, and how much it shakes while you type.
