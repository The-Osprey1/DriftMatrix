# The monitor mount

A printed plate and two printed arms that carry the clock above a monitor. They screw to the four standard holes in the monitor's
back (100 × 100 mm, M4). The clock hooks in on the same two feet that it stands on when it is on a desk.

![On a monitor](on-a-monitor.jpg)
![From behind](from-behind.jpg)

**Nobody has printed this yet.** Fit, strength and balance are calculated. The sizes of the monitor are a stand-in: one maker's figures
for a 27 inch monitor. Measure yours first, do the [test with a bag of sugar](#test-it-before-you-trust-it), and have someone qualified
check the design before you rely on it.

| File | What it is |
| --- | --- |
| `print/mount-parts.3mf` | The plate and both arms, with their settings, about 520 g of PETG |
| `print/mast.stl`, `right-arm.stl`, `left-arm.stl` | The same three parts, one by one |
| `clock-on-the-monitor-mount.step` | Everything, for CAD software |
| `source/` | The parts that only the mount has. The clock's own are in [`../case/source`](../case/source) |

The [3D model](https://claude.ai/artifact/GrVFD9pFcKStKqf1Rg6vK9) has a scene to bump it in, all tests, and the building steps
(private until shared).

## From the monitor to the desk, and back

**To the desk:** undo the screw at the end of the metal post and take the cord off. Undo the two locking screws. Lift the clock's back
and slide it out to the front. It stands on the same feet, and the metal post can stay in its back.

**To the monitor:** hold the clock with its back a little up, slide both noses under the hooks in front, and lower the back until the
heels sit in front of the tabs. Put in both locking screws, then the cord.

Three M3 × 12 mm screws in all, and one Phillips screwdriver.

## Does it fit your monitor?

1. Four screw holes in a square, 100 mm apart. Some hide under rubber plugs. If the monitor's own stand covers them, this does not fit.
   On a monitor arm, the arm's plate goes on top of the mount, with longer screws.
2. The stand or arm has to carry about 1.5 kg more. Look up what yours may hold.
3. Measure, and put the sizes into the files before you print:

| Measure | File | Drawn as |
| --- | --- | --- |
| Middle of the four holes up to the top edge | `mast`: `up` | 183 mm |
| Front of the screen back to the flat part with the holes, less 20 mm | `arm`: `reach` | 31 mm, for 51 mm |
| How deep the holes sit in a dent, if they do | `sleeve`: `long`, 8 mm plus the dent | 8 mm |
| How deep the screw holes are | `vesa_screw`: `length` | 16 mm, of which 7 mm go in |

**The screws must go in 6 mm or more and must never touch the bottom,** or they can press on the screen from behind.
The arms fit 10 mm higher or lower on the plate without a new print.

## What to buy

| Part | Number |
| --- | --- |
| M4 × 16 mm pan head screws | 3 |
| M4 × 25 mm pan head screw, for the cord's corner | 1 |
| Metal spacers for M4, 8 mm outside, 8 mm long | 5 |
| M4 wide washers, 15 mm outside | 5 |
| M3 × 20 mm pan head screws, arms to plate | 8 |
| Brass threads, M3 × 4 mm, the same as in the clock | 8 |
| M3 × 12 mm pan head screws, the same as in the clock | 2 |
| M3 × 20 mm set screw | 1 |
| Hex spacer, M3 inside at both ends, 40 mm long, 5.5 mm across | 1 |
| M3 wide washer, 12 mm outside | 1 |
| Braided nylon cord, 3 mm | 60 cm |

None of these is priced yet. The plastic is about $12 by weight.

## How it holds

- **The plate never squeezes plastic.** A metal spacer goes through each of its four holes, so the screws clamp metal on metal and
  stay tight. Small printed bumps under the washers take up the last play.
- **Two deep ribs** run down the plate past all four holes. It is open at the bottom, so that it goes round the neck of a stand.
- **Each arm** holds a foot with a floor, a hook over its nose, a side wall and a tab behind its heel.
- **The two locking screws are needed.** Without them about 3 newtons, 300 g, at the top of the clock is enough to tip it out.
- **The safety cord depends on none of the printed parts.** It runs from a monitor screw to a metal post that is screwed into one of the
  LED panels. Leave about 20 mm of slack, no more: a longer fall pulls much harder.

## Print

PETG, not PLA, because the air above a monitor is warm. Dry the filament first, since damp PETG is much weaker between its layers.

- plate: flat, the monitor's side on the bed, 5 walls, 40%
- arms: each on its side wall, as the files have them, 5 walls, 60%

No supports. Bend each arm by hand. If it cracks or creaks, print it again.

## Put it on

1. Melt four brass threads into each arm, from the back.
2. Screw the arms to the plate with the M3 × 20 mm screws, from the monitor's side. The heads have to sit below the surface.
3. Lay the monitor on its face on a towel. Spacers, plate, washers, screws. One upper corner gets the long screw, with a second spacer
   and washer for the cord.
4. Do the first test below.
5. Take out the one screw that you see through the round hole in the clock's back. Turn the set screw 8 mm into the hex spacer, and screw
   this post into the same place until it is snug.
6. Hook the clock in and lock it with two screws.
7. Put one loop of the cord round the post, then the washer and the screw that you took out. The other loop goes round the second spacer.
   Use loops that tighten when they are pulled.
8. Tie the power cable to the slots in the plate, with a loose loop above, so that a tug ends there.

## Test it before you trust it

1. **No clock yet.** Put 2 kg of sugar or rice in a bag, hang it over both arms, and leave it for a day. That is twice the clock. The
   monitor must not sink, tilt or sway, and nothing may creak or move. If it does, stop, and keep the clock on the desk.
2. **With the clock, over a thick pillow,** a hand close by: press the knob hard twenty times, turn it, tug the cable, and push the
   monitor as you would every day.
3. **The cord alone.** Still over the pillow, take both locking screws out and tip the clock off by hand. Nothing should bend or come
   loose. Put the screws back.
4. Look again after a day, a week and a month: every screw, the cord, and white lines or cracks in the plastic.

Take the clock off before you turn the monitor upright or carry it.

## What was calculated

By the CAD tool, for printed PETG at 40 °C with its layers counted as weaker. 10 newtons are about the weight of 1 kg. The margin is how many times the load the
part should take. The aims were set before the first run.

| Load | First version | Now | Aim |
| --- | --- | --- | --- |
| A hand leaning on one arm with 50 newtons for an hour, felt by the plate | 0.4, fail | 3.3 | 2.5 |
| The same, felt by the arm | 1.9, fail | 3.1 | 2.5 |
| The clock's weight for ten years, plate | 0.6, fail | 4.3 | 3 |
| The clock's weight for ten years, arm | passed | 6.0 | 3 |
| The clock pulled forward with 30 newtons, one arm alone | 1.6, fail | 3.8 | 2.5 |
| The clock pushed back with 30 newtons, one arm alone | 0.9, fail | 3.3 | 2.5 |
| The clock pushed back with 40 newtons at its top, felt by the clock's back | 1.0, fail | 2.2 | 2 |

Under a leaning hand the arm should give by less than 2 mm.

- **A bad print can still break.** With layers that stick badly, the last row falls to 0.8, which means that a shove that hard would
  break the clock's back.
- **Bumps.** In the physics simulation, 8 newtons at the top from the front or from behind, and 20 on the knob, leave it standing.
- **The whole monitor.** With the stand-in's foot, 211 mm deep, it takes about 12 newtons at the top of the clock to tip everything over. Without the
  clock it takes about the same at the top of the monitor. Your stand may differ.
- **The cord** was not simulated. By hand, a drop of 20 mm pulls with very roughly 150 newtons for a moment. Whether the thread
  in the panel takes that is not known, and test 3 above is there to find out gently.

## What only a real one can show

Whether your monitor's holes, back and stand suit it. Whether the stand sinks. Whether the layers of your print hold. How much it
shakes while you type.
