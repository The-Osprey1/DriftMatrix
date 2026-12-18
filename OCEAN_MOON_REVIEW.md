# Ocean 4.0 and Moon 3.0

These versioned scenes compare against the Ocean 3.5.1 and Moon 2.7.1 uploads from `c600a04`. Both predecessors remain in the package for rollback. No settings, app selections or host policies change.

## Watch the scenes

```powershell
$py = "$env:USERPROFILE/anaconda3/python.exe"  # Adjust for your environment
& $py -X utf8 ocean_moon_review.py --out figures/ocean-moon
```

Open `figures/ocean-moon/index.html` for synchronized playback or use the individual GIFs and `stills.png`. **Freeze highlight** jumps to the key pose for the selected scene. Switch off **Grid** for the original RGB cells. **1-bit** approximates low brightness by thresholding each channel at 174.

Both sides run the minified scripts in Berry Lite with 40 ms draws sampled every 120 ms. Each side uses the same clock. The font model uses captured glyphs where available.

- **First breath** starts after 78.36 seconds of continuous visible time at noon. Ocean reaches the whale naturally, and its split spray is visible at 82.56 seconds in this simulation. Regular rotation can split the encounter across visits. Time spent hidden leaves the whale where it was.
- **Reef current** pairs the first manta crossings. The school widens and separates in response to passing animals. Plankton pulse below the shafts of light.
- **Meteor**, **Satellite** and **Full moon** use illustrative 78%, 16% and 100% phases at selected visit times. Most visits have neither event. These are decorative animations. The full sequence includes the unchanged phase and percentage card. Its final sample is at 10.92 seconds of the 11-second visit.

## Compare memory and draw load

With a local copy of the upstream JS runtime identified by `RUNTIME_SHA256` in `ocean_memory_profile.py`, run the following from the project root.

```powershell
& $py -X utf8 resident_pair_profile.py --runtime ../motion-upstream-berry.js --output figures/ocean-moon/profile.json
& $py -X utf8 -m pytest -q -p no:cacheprovider test_ocean_v40.py test_moon_v30.py test_ocean_moon_review.py test_resident_pair_profile.py
```

Each row runs independently in a fresh upstream Berry VM. The harness keeps a scene visible for 5,000 draws to exercise the artwork beyond the normal rotation interval. Memory is in bytes after garbage collection. Calls count clear, pixel, line and text operations.

| Script | Upload bytes | Fresh | Warm | Mean calls | Peak calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ocean 3.5.1 | 9,169 | 19,830 | 20,470 | 46.066 | 58 |
| Ocean 4.0 | 10,302 | 22,098 | 22,930 | 48.107 | 64 |
| Moon 2.7.1 | 10,754 | 22,409 | 23,145 | 35.262 | 75 |
| Moon 3.0 | 10,538 | 21,661 | 21,853 | 35.415 | 76 |

The two changes together add an estimated 1,520 bytes fresh and 1,168 bytes warm in this model. Warm values can include stack growth. Device acceptance uses the native shared VM measurement described in [the budget guide](RESIDENT_VM_BUDGET.md).

## Hardware checks

For a hardware trial, replace Moon first because it recovers memory in the model. Recheck memory before Ocean. The installer requires a contiguous block of 36,883 bytes for Moon 3.0 and 36,057 bytes for Ocean 4.0. Keep the exact previous uploads and use the normal guarded installer with the observed firmware version.

After each reboot verify the restored scripts, source readback and measured shared VM total. Check the actual display during a lit rotation for smooth turns, spray visibility, the crescent edge and a readable phase card. The preview cannot establish panel frame rate, low-light contrast or a successful wake.
