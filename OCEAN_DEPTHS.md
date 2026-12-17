# Ocean 5.1 · Living currents

`ocean-v5.1.ax` is the current design. It builds on the two habitats from 5.0. The package retains 4.0 and 5.0 for rollback. Only one Ocean should be installed on the clock.

## Changing light and motion

Moving shafts illuminate the water, swimmers and seabed. Passing clouds dim the shallows. Deep animals cast light around their bells, lures or bellies. Brightness varies within Ocean’s RGB pixels and leaves the clock’s global brightness and power controls alone.

| Water conditions | Shallows | Twilight zone |
| --- | --- | --- |
| Clear | Turquoise lagoon | Cobalt water and marine snow |
| Warm | Amber surface | Violet plankton bloom |
| Green | Tall waving kelp | Rising vent plumes |
| Overcast | Blue-gray surf | Phosphorescent ridge |

Each state lasts 36–100 seconds of visible time. During the last 8.2 seconds, the water and light blend toward one of the other three states. A separate 12-second event sends a cloud over the reef or a wave of luminous plankton through the deep. It first begins about 18 seconds in, then repeats at intervals of 90–241 visible seconds.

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
$py = 'C:/Users/devyn/anaconda3/python.exe'
& $py -X utf8 ocean_preview.py
& $py -X utf8 -m pytest -q -p no:cacheprovider test_ocean_v51.py
& $py -X utf8 ocean_currents_soak.py --hour 12
& $py -X utf8 ocean_currents_soak.py --hour 20
```

Open `figures/ocean-currents/index.html` for six synchronized clips. **Freeze highlight** selects a key pose. **1-bit** approximates minimum brightness. The adjacent GIFs and `atlas.png` are generated locally. The player stages encounters, lighting conditions and starting positions. The resident draws each frame, sampled every 120 ms from 40 ms steps. For the earlier 5.0 field guide use `ocean_depths_review.py`. Use `ocean_preview.py --legacy` for the 3.0 comparison.

Edit the palettes, bodies and motion overlays in `ocean_atlas.py`, then run it before rendering. It rebuilds the marked portion of 5.1. Common horizontal strokes are stored once per creature. Each pose adds its changing strokes.

## Offline measurements

Two four-hour simulations used fixed local hours and 200 ms drawing steps. Each habitat reached every species, school size and all twelve possible changes between water conditions. All 14,400 once-per-second samples within each run were distinct. This measures variation in the pixels, not how much variation an observer will notice.

| Time | Visitors | Schools | Turns | Water changes | Clouds or light waves |
| --- | ---: | ---: | ---: | ---: | ---: |
| Noon | 1,036 | 661 | 184 | 216 | 87 |
| 20:00 | 929 | 644 | 92 | 217 | 86 |

The performance comparison below uses separate upstream Berry runs with the runtime hash and fixture from `resident_pair_profile.py`, 5,000 draws, and fresh shared phase and media pace. The minified 5.1 SHA-256 is `d23e1576359a4b1e6bff77d635143cfb74fc55f4cf9779481dc0fe3ff0efcfd9`.

| Script and local hour | Upload bytes | Warm heap increase in bytes | Mean drawing calls | Peak |
| --- | ---: | ---: | ---: | ---: |
| Ocean 4.0 at noon | 10,302 | 22,930 | 48.107 | 64 |
| Ocean 5.0 at noon | 8,432 | 14,843 | 58.669 | 89 |
| Ocean 5.0 at 20:00 | 8,432 | 14,843 | 48.793 | 66 |
| Ocean 5.1 at noon | 12,037 | 22,495 | 65.910 | 102 |
| Ocean 5.1 at 20:00 | 12,037 | 22,495 | 55.381 | 97 |

The shallows use more drawing calls than 4.0. These counts cannot predict physical frame rate. Hardware review should check free memory, animation speed, dim colors, phase changes and rotation with the other installed apps. The preview and tests make no device changes.
