# What the clock showed on December 17, 2026

**The first change to try is moving the second Time slot.** In a quiet rotation the clock gave the same reading twice, dimmed between the two visits, then went about 41 seconds without showing the time. Splitting the visits reduces the longest scheduled gap to 30 seconds while keeping every page and its duration.

![Three panel samples at 17:21:19 show the same 5:21 clock reading bright, almost black, then bright again](clock.png)

[Download the offline replay](replay.html?raw=1) and open the saved HTML in a browser. Select **Clock flicker**, **Moon**, **Ocean** or **One lap**. Replay uses the spacing between samples. Drag the slider to compare adjacent frames. The GPU and air quality examples below the player use synthetic inputs.

## What was running

| Component | Status during the review |
| --- | --- |
| Clock | AWTRIX NG 1.2.2, 32 × 8, brightness 45, 360 ms Dim, default visit 8 s |
| Installed scripts | Ocean 5.2.1, Moon 3.0, Now Playing 2.7, Nightkeeper 3.0 |
| Host | Adaptive playback build from `c600a04`. Weather was disabled and media idle during the quiet stretch. |
| Branch only | The [transition candidate](../../TRANSITIONS.md) at `722d796` adds a slide option, Next Up rolls and finite completion cues. The observed clock still used Dim. |
| Packaged Ocean | [5.2](../../ocean-v5.2.ax) has the same reef art and ordinary encounters. Only the trial included the timed tour. |

The live review sampled the clock's RGB output from 17:16:51 to 17:26:14 Pacific. Intervals varied from about 0.63 to 2.4 seconds, with a faster burst around the fade. This captures layout, order and brightness values. Individual LED diffusion, viewing distance, every intermediate frame and button feel still need human observation. A page name and its pixels can straddle a transition.

## Rotation and interruptions

| Observed on the clock | Design consequence |
| --- | --- |
| In three quiet laps, Time occupied about 16.8 seconds continuously. Inactive pages between its two slots dropped out. At 17:21:19 a digit's red channel went from 255 to 24 to 255 while the same time stayed on screen. | Separate the two visits. Skip the effect if filtering still leaves identical neighbors. A global change from Dim to Slide could still animate the same page twice. |
| Ocean ran for about 30 seconds and Moon for 11. With AQI and PC Stats active, Ocean began at 17:25:16, Moon at 17:25:46, AQI at 17:25:58 and PC Stats at 17:26:03. Time returned around 17:26:11. | The longer gap was roughly 55 seconds. A 7.85-second sampling gap limits precision. Test the full rotation as well as the quiet case. |
| RAM 85 interrupted Ocean at 17:23:45. RAM 88 also appeared in rotation after Moon at 17:24:54. The elevated range starts at 85% and clears below 75%. | Queue routine readings at the next boundary. Reserve immediate interruption for urgent events. Deduplicate a just-shown warning across notifications and regular pages. |
| Four Moon visits repeated GIBB 59%. The large disc slid away and briefly returned before Dim. | Keep the disc visible beside a percentage and a waxing or waning cue. Save a full departure for a verified event or the end of a visit. |
| A lanternfish blended into its school. A jelly in open water was much easier to follow. | Keep the reef and rock channel. Lower contrast in the distant school during a crossing, open a path earlier and vary the swimmer's depth or pause. |

### First trial to run

| Quiet schedule | Nominal seconds | Longest gap without Time |
| --- | ---: | ---: |
| Observed order · Time 8 → Time 8 → Ocean 30 → Moon 11 | 57 | 41 s |
| Move one slot · Time 8 → Ocean 30 → Time 8 → Moon 11 | 57 | 30 s |
| Shorter visit · Time 8 → Ocean 20 → Time 8 → Moon 11 | 47 | 20 s |

These are schedule calculations before transitions. Start with the middle row to isolate the effect of order. Then compare the shorter visit with the same swimmer resuming on return. Put optional AQI and PC pages after Moon and measure the maximum gap again. Preserve the clock's sleep schedule and urgent alert path.

## Ocean on the clock

![Simulated Ocean 5.1 and 5.2 backgrounds, crab and jelly details, and six foreground encounters](reef.png)

The top two rows compare simulated backgrounds. The new shallows have fan coral, broken sand, eelgrass and a crab. Twilight has a rocky channel, marine snow and a distant jelly. [Ocean's design and offline results](../../OCEAN_DEPTHS.md) cover the four lighting conditions, changing schools and rare encounters.

- **17:13:04–17:15:08 Pacific** · The 5.2.1 tour scheduled clownfish, sea turtle, blue tang, whale shark and dolphin, then a descent to lanternfish, moon jelly, anglerfish, giant squid and oarfish. The sequence was rehearsed offline. The clock was sampled during the tour.
- **17:15:09 onward** · Moon followed automatically, then Time. Ocean returned in normal nighttime mode at 17:15:37. The tour checked for December 17, 2026, 17:00–17:29 local time and less than 122 seconds of script time. Its date gate has expired.
- **Installation** · The first swap returned code 8. The script matched, but reinstalling it dropped its rotation slot. The previous order was restored through the guarded write path, then the verification-only check returned 0 and `checked-ok`. The other scripts, app order, system and display settings matched the original snapshots. Brightness stayed at 45. Ocean 4.0 was retained for rollback.

| Measurement | Result |
| --- | --- |
| Panel samples, 17:13:12–17:15:08 | 99 distinct RGB frames in 99 samples |
| Tour frame rate, minimum / median / maximum | 26 / 33 / 40 fps |
| Natural rotation, approximate median | Ocean 32 fps, Moon 40 fps, Time 41–42 fps |
| Shared script memory | 69,113 of 98,304 bytes, 70.3% |
| Smallest reported largest free block | 34,804 bytes |

**Ocean remains below the project's 40–42 fps target.** The memory result fits the 75% threshold. Before adding another resident, profile the cost of the moving water, schools and foreground separately. The two four-hour simulations covered 144,000 draws combined. A separate 1,024-frame Berry comparison checked parity. These are offline checks. The physical observation was short.

<details>
<summary>Identify the exact trial build offline</summary>

The [historical tour diff](tour.diff) contains only the changes from 5.2. To reconstruct the trial in a disposable copy of this revision, apply the diff to `ocean-v5.2.ax`, then pass its UTF-8 source to [minify](../../weather/minify_ax.py). The diff is excluded from the installable scripts. Compare the UTF-8 bytes of the returned string before any platform newline conversion.

| Ocean | Bytes | SHA-256 of minified upload |
| --- | ---: | --- |
| 4.0 rollback | 10,302 | `fb9dc0e11cc8025eb82499ee3d28316aa5db6d1f3dd6877f494b005556969a43` |
| 5.2 packaged | 12,255 | `0e80a976bf17820c5de16daa53705928ec8e23da0c02df7e10b4ea9cd9995c8c` |
| 5.2.1 trial | 13,034 | `b403c53cdfc6e51e02e71b85742c42ca4212d6ff6b8ac3148a68df7ccd5db5dd` |

</details>

## Other apps and ideas worth testing

The review also exercised 79 examples from the installed software with synthetic inputs. The findings below combine those examples and code inspection. The only live AQI claim here is that **49** appeared after the 17:25 refresh. The samples cannot establish whether the forecast or an existing visibility rule kept it on screen.

| Area | Evidence and next test |
| --- | --- |
| PC Stats and Game Mode | GPU 91 for utilization and GPU 91° for temperature rely on a tiny degree mark. Keep the icons, prioritize **91%** and **91°C**, and check at desk distance. For a longer game session, try optional elapsed time before adding more telemetry. |
| AQI | At a current US AQI of 38, a forecast of 36, 37, 39, 41, 40 stayed hidden. A forecast of 42, 48, 54, 62, 75 made the page eligible. Both produced byte-identical static and animated payloads. When a forecast alone brings the page up, show the expected peak and its time after the current value. Keep the mint lungs and give the severity rail a distinct endpoint. |
| Now Playing 2.7 | Normal scrolling steps every three draws. A synthetic 36-character title took 17.52 seconds at 25 fps and 11.32 at 40 fps. Calm mode took 14.4 seconds at either rate. Try elapsed-time steps with a limit on catch-up after a stall. Preserve calm and reduced-motion behavior. |
| Next Up, Focus and Reminder | Lead with the countdown, then a short event alias. Make pause and completion visually distinct. Verify that a one-shot completion or due animation settles on a readable final frame on real firmware. |
| Network, builds and alerts | Let recovery cues finish once. Test that low-priority readings wait for the next boundary while urgent alerts can interrupt and then return to the right scene. Existing coordination covers only some paths. |
| Weather and daypart | Reuse verified local sun times for a brief sunset in Ocean. Preserve the current 07:00–17:00 fallback when the phase is stale. Share the evening palette sparingly across ambient pages and keep alert colors distinct. |

### Which features should return?

1. **Try a manual glance at Time.** Verify a physical button can show the time briefly and resume a crossing without losing its place. Check button ownership before combining this with [Where Was I? in issue #30](https://github.com/The-Osprey1/DriftMatrix/issues/30). That separate trial needs one-press recall with the PC asleep.
2. **Use Desk Companion for occasional reactions.** Test a brief greeting, stretch, Focus completion or bedtime response. Avoid adding a permanent slot. A rare meteor or satellite pass could break up Moon repeats.
3. **Leave standalone Date, Battery, Meridian and constant telemetry out of the regular loop for now.** Put useful details into existing pages or show them when relevant. Revisit a separate sunset or weather page only if it adds information and fits the measured memory and frame-rate budgets.

## How to verify the next iteration

- Capture three quiet laps and three active laps. Count duplicate fades and measure the longest time without a readable clock. Compare 30- and 20-second Ocean visits while checking scene continuity.
- Replay an elevated RAM reading, a recovery and an urgent synthetic event in isolation. Check interruption order, duplicate suppression, return behavior and sleep rules.
- Compare Moon, GPU units and AQI at viewing distance. Test still, reduced-motion and animated versions. Confirm actual final frames on firmware.
- Profile both habitats in ordinary rotation and during rare crossings. Record frame rates, memory and free block size with all four residents. Verify script identity, rotation, settings and rollback after any install.

## Review the work by change

| Revision | What to inspect |
| --- | --- |
| `d1fb488` | [App artwork and motion](../../MOTION_REVIEW.md) for weather, AQI, outfit, desk, productivity, PC, game, network, sky and alerts |
| `eadbd73`, `e47edca`, `c600a04` | [Gaming context](../../gaming_context.py), [deferred cues](../../deferred_cue.py), [display priority](../../display_policy.py), [adaptive playback](../../media_policy.py) and resident memory work |
| `e347919` | [Ocean 4.0 and Moon 3.0](../../OCEAN_MOON_REVIEW.md) |
| `722d796` | [Arrivals, exits, calendar roll and one-shot cues](../../TRANSITIONS.md) |
| `09f2c1f`, `b080193`, `06901ef` | [Ocean 5.0–5.2](../../OCEAN_DEPTHS.md) habitats, moving light, schools, species behavior and reef art |

Historical preview documents describe candidates at their respective revisions. The installation table above applies only to this review. The repository contains selected display samples and offline fixtures. Device backups and raw operational logs stay local.
