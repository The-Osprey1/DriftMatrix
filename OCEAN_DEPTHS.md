# Ocean 5.2 · Reef & twilight

`ocean-v5.2.ax` is the current design. It retains the swimmers from 5.1. The package includes 4.0, 5.0 and 5.1 for rollback. Only one Ocean should be installed on the clock.

See the [December 17 hardware trial and comparison](docs/clock-review-2026-12-17/README.md#ocean-on-the-clock) for the timed 5.2.1 tour, measured performance and return to normal rotation.

## Changing light and motion

Light moves through the water by subtly changing the brightness of each row. The shallow reef has fan coral, broken sand, swaying eelgrass and a small crab. A distant jelly drifts through open water between two rock walls at night. Passing clouds dim the shallows. Deep animals cast light around their bells, lures or bellies. Brightness varies within Ocean’s RGB pixels and leaves the clock’s global brightness and power controls alone.

| Water conditions | Shallows | Twilight zone |
| --- | --- | --- |
| Clear | Turquoise lagoon | Cobalt water and marine snow |
| Warm | Amber surface | Violet plankton bloom |
| Green | Tall eelgrass | Rising vent plumes |
| Overcast | Blue-gray surf | Glowing rock edges |

Each state lasts 36–100 seconds of visible time. During the last 8.2 seconds, the water and light blend toward one of the other three states. A separate 12-second event sends a cloud over the reef or a pulse of light through individual plankton. It first begins about 18 seconds in, then repeats at intervals of 90–241 visible seconds.

Schools of five to seven fish follow a leader with staggered turns, opening around visitors and closing behind them. Reef fish and lanternfish sometimes bank and return to their entry edge. Turtles and whale sharks glide, jellyfish pulse and squid swim in jets. Body motion and fin animation have separate clocks.

## Habitats

| Habitat | Regular visitors | Rare visitors |
| --- | --- | --- |
| Sunlit shallows | Clownfish, sea turtle, blue tang | Whale shark, dolphin |
| Twilight zone | Lanternfish, moon jelly, anglerfish | Giant squid, oarfish |

The shallows have moving light, a distant shoal, coral and a broken sand shelf. At dusk the shelf slides overhead and open indigo water rises into view. Marine snow drifts past bioluminescent animals. Dawn reverses the movement. The eight-row change takes about 1.4 seconds of visible time at the preview cadence.

- A fresh `sunset.phase` takes priority for five minutes. Day selects the shallows. Sunset and night select the twilight zone. Without that signal, the shallows run from 07:00 up to 17:00 local time. Before time sync Ocean holds its last zone, starting in the shallows if necessary.
- Nightkeeper retains control of sleep. Ocean never wakes the display. If a change happens while hidden, it starts on the next visit. Rotation pauses the current crossing or dive and preserves the encounter counters.
- Each habitat draws its first rare visitor after 3–6 ordinary crossings, then after 5–10 ordinary crossings. The next rare visitor favors a different species. Speed, direction and starting pose vary. An encounter can span several visits.

## Preview and edit

Run from the checkout in PowerShell.

```powershell
$py = "$env:USERPROFILE/anaconda3/python.exe"  # Adjust for your environment
& $py -X utf8 ocean_preview.py
& $py -X utf8 -m pytest -q -p no:cacheprovider test_ocean_v51.py test_ocean_v52.py
& $py -X utf8 ocean_currents_soak.py --hour 12
& $py -X utf8 ocean_currents_soak.py --hour 20
```

Open `figures/ocean-reef/index.html` for six synchronized clips. The first two compare 5.1 and 5.2 backgrounds with foreground swimmers hidden. The third isolates the new small visitors. The final three include the swimmers. **Freeze highlight** selects a key pose. **1-bit** approximates minimum brightness. The adjacent GIFs and `atlas.png` are generated locally. The player stages encounters, lighting conditions and starting positions. The resident draws each frame, sampled every 120 ms from 40 ms steps. For 5.1 use `ocean_currents_review.py`. For the earlier 5.0 field guide use `ocean_depths_review.py`. Use `ocean_preview.py --legacy` for the 3.0 comparison.

Edit the palettes, bodies and motion overlays in `ocean_atlas.py`, then run it before rendering. It rebuilds the marked portion of 5.2. The two `REEFS` drawings use palette indices with dots for open water. Common horizontal strokes are stored once per creature. Each pose adds its changing strokes.

## Offline measurements

Two four-hour simulations used fixed local hours and 200 ms drawing steps. Each habitat reached every species, school size and all twelve possible changes between water conditions. All 14,400 once-per-second samples within each run were distinct. This measures variation in the pixels, not how much variation an observer will notice.

| Time | Visitors | Schools | Turns | Water changes | Clouds or light waves |
| --- | ---: | ---: | ---: | ---: | ---: |
| Noon | 1,036 | 661 | 184 | 216 | 87 |
| 20:00 | 929 | 644 | 92 | 217 | 86 |

The performance comparison below uses separate upstream Berry runs with the runtime hash and fixture from `resident_pair_profile.py`, 5,000 draws, and fresh shared phase and media pace. The minified 5.2 SHA-256 is `0e80a976bf17820c5de16daa53705928ec8e23da0c02df7e10b4ea9cd9995c8c`.

| Script and local hour | Upload bytes | Warm heap increase in bytes | Mean drawing calls | Peak |
| --- | ---: | ---: | ---: | ---: |
| Ocean 4.0 at noon | 10,302 | 22,930 | 48.107 | 64 |
| Ocean 5.0 at noon | 8,432 | 14,843 | 58.669 | 89 |
| Ocean 5.0 at 20:00 | 8,432 | 14,843 | 48.793 | 66 |
| Ocean 5.1 at noon | 12,037 | 22,495 | 65.910 | 102 |
| Ocean 5.1 at 20:00 | 12,037 | 22,495 | 55.381 | 97 |
| Ocean 5.2 at noon | 12,255 | 22,708 | 90.492 | 127 |
| Ocean 5.2 at 20:00 | 12,255 | 22,708 | 77.695 | 118 |

Both habitats use more drawing calls than 5.1. These counts cannot predict physical frame rate. Hardware review should check free memory, animation speed, dim colors, phase changes and rotation with the other installed apps. The preview and tests make no device changes.

## Ocean 5.3 · calmer water, livelier visitors, fewer calls

On December 18 the user found the quick, slight colour changes in the water distracting and some motion awkward, and asked for something more interesting. Ocean 5.3 answers that and draws with fewer calls.

**Calmer.** 5.2's water light had a 61 ms shimmer. It made about 20 pixels a frame flick brighter, then darker. The light now breathes over 12 and 15 seconds, and twilight motes twinkle half as fast. Pixels that reverse brightness from one frame to the next drop from 20.8 to 2.0 a frame at noon and from 13.0 to 1.5 at 20:00 (`test_water_light_changes_slowly_instead_of_shimmering`).

**Smoother.** A fish that turns back now mirrors cleanly instead of squashing its art into a few garbled frames. Strokes ease in and out instead of jumping between two speeds. Jellies and squid push, then coast down to a drift.

**More interesting.**
- In twilight, plankton wakes and glows cyan where a visitor swims through it.
- The sun shafts lean with depth, and a pool of light on the seabed follows them.
- In twilight, fish fade as a visitor comes near, so a lanternfish stands out (December 17 finding).

**Fewer calls.** The reef merges neighbouring shades into one stroke. Its outline and palettes stay the same (`REEFS_53` in `ocean_atlas.py`). The 16 reef colours are retinted only when the light changes. Reef and visitor strokes each use one native call. There are 3 glints instead of 5 and 8 twilight motes instead of 11. A fish's tail flicks between rows instead of adding a pixel.

| Build | Upload bytes | Mean calls at noon | Mean calls at 20:00 |
| --- | ---: | ---: | ---: |
| Ocean 5.2 | 12,255 | 88.0 | 79.9 |
| Ocean 5.3 | 12,263 | 81.6 | 66.2 |

These were measured offline with `berry_lite` over two minutes at 25 ms frames. Shorter windows vary by a few calls. The minified 5.3 SHA-256 is `dcc8bc03de51c0dafee9f15a6f56739b493123554a1de7f473077f39b741b5b7`. It is 25 bytes under the 12,288 test cap.

Older builds near 50 calls a frame run at 40–42 frames per second: Ocean 3.4.2 uses about 47, and Moon 2.6 about 49. On that guide, 5.3 should land around 35–37, still short of 40. Most of the remaining calls go to the visitors' shaded art (about 22) and the water (13). Measure on the clock before cutting further:

1. Install `docs/profiling/ocean-v5.3-timing.ax` (12,628 bytes, version `5.3t`) with `script_swap.py`. It enforces the 75% ceiling.
2. Read `GET /api/v1/logs`. Every 200 frames the build logs `T 200 frame water reef floor school visitor`, each a sum in milliseconds. Divide `frame` by 200 to get the frame time. `docs/profiling/ocean-v5.2-timing.ax` gives the same split for 5.2. `ocean_timing_build.py` makes both.
3. Put the plain build back.

## Ocean 5.4 · tail beats and a rare Bobbin

- **Tail beats follow speed.** Fish, turtles, sharks and lanternfish flick their tails with the distance they swim rather than the clock, so a fast stroke beats faster and a glide slows. Dolphins and jellies keep their own rhythm.
- **Bobbin**, an original rare visitor: a round lilac drifter with two eye stalks and flapping teal fins. It hops through the water in short arcs and blinks now and then. At night its eyes and fins glow. It takes one in four rare arrivals in either habitat, about one visitor in thirty.
- The upload is 14,073 bytes, above 5.3's 12,288 test cap and below the 13,034-byte 5.2.1 trial that ran at 70.3% of script memory. The test cap for 5.4 is that trial size.

## Ocean 5.5 · shipwreck and thermal vents

One visit in three shows the other biome of the current depth:

- **Shipwreck (day).** It takes the place of the eelgrass. Modelled on NOAA wreck surveys: after decades only the lower hull of a wooden wreck survives. Grey-brown frames stand out of the sand over buried planking, with a taller stern post, sponge and weed growth, and air trickling up from a pocket.
- **Thermal vents (night).** They take the place of the distant jelly. Modelled on WHOI and NOAA black-smoker imagery, as seen in a submersible floodlight: a tall sulfide tower and a small one, lit on one side and stained ochre, with white mineral tips, red-plumed tube worms and pale mats. Grey-black smoke billows up and drifts. Nothing glows.

The upload is 14,073 bytes, above 5.3's 12,288 test cap and below the 13,034-byte 5.2.1 trial that ran at 70.3% of script memory. The test cap for 5.4 is that trial size.

## Ocean 5.5 · shipwreck and thermal vents

One visit in three shows the other biome of the current depth:

- **Shipwreck (day).** It takes the place of the eelgrass. A wooden hull lies half buried bow-first in the sand. It is drawn as shaded strokes lit like the reef: a lit deck edge, rust and encrustation, a patch of weed and sprung planks. A thin thread of air wobbles up from a hole.
- **Thermal vents (night).** They take the place of the distant jelly. Two sulfide chimneys have crusted flanks, pale bacterial mats and red-tipped tube worms. Hot water shimmers dimly at the mouth, and dark smoke billows up, spreads and fades.

The upload is 14,073 bytes, above the 13,034-byte 5.2.1 trial. The guarded swap's 75% check decides whether it fits on the clock. Mean calls are 84.1 at noon and 75.9 at 20:00, measured offline over all visits. Vent visits cost about ten more calls, so expect roughly 34–36 frames per second on those.
