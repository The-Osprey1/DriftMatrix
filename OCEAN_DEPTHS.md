# Ocean 5.0 · Shallows & twilight

`ocean-v5.0.ax` replaces the daytime scene with a single resident that changes depth. The package retains 4.0 for rollback. Only one Ocean should be installed on the clock.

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
& $py -X utf8 -m pytest -q -p no:cacheprovider test_ocean_v50.py
```

Open `figures/ocean-depths/index.html` for six synchronized clips. Select **Freeze highlight** for a centered view or use **1-bit** for an approximation of minimum brightness. The adjacent GIFs and `atlas.png` are generated locally. The player selects encounters and starting positions for comparison. The resident draws each frame, sampled every 120 ms from 40 ms steps. **Dusk & dawn** changes the simulated hour during playback. To regenerate the older 3.0 comparison, use `ocean_preview.py --legacy`.

Edit the palettes, bodies and motion overlays in `ocean_atlas.py`, then run it before rendering. It rebuilds the marked portion of the resident. Common horizontal strokes are stored once per creature. Each pose adds its changing strokes. The tests compare both directions of all 34 poses against the drawings and compare the GIFs with the player.

## Offline measurements

Each row uses a separate upstream Berry run with the runtime hash and fixture from `resident_pair_profile.py`, 5,000 draws, and fresh shared phase and media pace. The minified 5.0 SHA-256 is `444bdb753bc239e5240df187396a3a8536577c5cac44092f8616904f8d2ade17`.

| Script and local hour | Upload bytes | Warm heap increase in bytes | Mean drawing calls | Peak |
| --- | ---: | ---: | ---: | ---: |
| Ocean 4.0 at noon | 10,302 | 22,930 | 48.107 | 64 |
| Ocean 5.0 at noon | 8,432 | 14,843 | 58.669 | 89 |
| Ocean 5.0 at 20:00 | 8,432 | 14,843 | 48.793 | 66 |

The shallows use more drawing calls than 4.0. These counts cannot predict physical frame rate. Hardware review should check free memory, animation speed, dim colors, phase changes and rotation with the other installed apps. The preview and tests make no device changes.
