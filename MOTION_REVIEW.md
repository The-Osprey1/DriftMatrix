# DriftMatrix artwork and motion

The local baseline is `0e7eb98`. It combines the December 1 quake branch with the outfit code and tests from the scheduled host release. The comparison uses the same sample readings in both versions. It needs no device, account or personal sensor data.

## Review the artwork

Open `figures/motion/index.html` in a browser. The file is self-contained. Highlights contains twelve examples. All apps contains 82 examples, with separate groups for weather conditions, outfit recommendations, network states and other variations. Compare shows the two versions at the same elapsed time. The playback buttons pause or step through a 120 ms interval. The 1-bit control approximates a minimum-brightness panel by thresholding each channel at 174.

The host views decode the GIFs and RGB bitmaps after firmware 1.2.2 formatting. The 79 host examples measure up to 1,808 bytes using the HTTP client's JSON serialization. The two-card earthquake forecast retains its 1.5 s introduction and 4.5 s reading. Changes to the other cards include the following.

| Pages | Visual change |
| --- | --- |
| Weather Brief, Outlook, Alerts | Fixed weather silhouettes with separate day and night light, staggered rain, new sunset reflections, moving gusts and warning icons |
| AQI, Tomorrow Outfit | Paired lung highlights, clothing silhouettes and a cool blue tomorrow cue that gives way to a full-color verdict |
| Desk Companion, Focus, Next Up, Reminder | Expressive mood props, shaded tomato and mug, calendar binding and an hourglass tied to the time remaining |
| PC, Network, Game Mode | Diagonal CPU reflection, RAM data pulse, swept GPU fan, moving packets and controller button presses |
| Sky Watch, ISS, Quakes | Light following the heading, a shortening rotor, sunlight crossing solar panels and two levels of wave intensity |
| Commute, Notifications, Meetings, GitHub, Miku Sentinel | Moving road markings, notification gestures, microphone and build cues, and headphones with listening, thinking and speaking patterns |

The built-in Time display belongs to firmware. Nightkeeper manages power and brightness without a visible page. Neither changed. Retired apps and archived versions stay available as references. The changes leave live service selection, schedules and panel settings alone.

## Resident candidates

| Scene | Reference | Candidate | Motion |
| --- | --- | --- | --- |
| Ocean | `ocean-v3.4.2.ax` | `ocean-v3.5.ax` | Slanted light shafts, kelp anchored to the reef, moving shoals and a banking manta |
| Moon | `weather/moon-panel-v2.6.ax` | `weather/moon-panel-v2.7.ax` | Two-tone lunar markings on the illuminated side, alternating meteor paths, black backing for the information card |
| Now Playing | `now_playing-v2.5.1.ax` | `now_playing-v2.6.ax` | Opposed groove highlights and a rotating warm label that stays still in reduced motion |

These three previews execute the scripts with simulated input and 24 ms draws, sampled every 120 ms. They replay 5.76-second excerpts. The cut back to the start of each excerpt does not occur in the script. The GIF overview uses a reduced palette. Use the HTML file for source RGB values.

The resident candidates are packaged separately from the installed scripts. The previous versions and identity pins are intact. Real LED diffusion, frame rate and shared VM memory still require a guarded hardware trial. Source size alone cannot establish that a swap fits.

## Reproduce locally

From this checkout, export a trusted baseline to a fresh directory outside the test tree. The comparison runs Python code from the supplied directory in a separate interpreter.

```powershell
$py = "$env:USERPROFILE/anaconda3/python.exe"  # Adjust for your environment
$baseline = Join-Path $env:TEMP ("DriftMatrix-" + [guid]::NewGuid())
git archive --format=zip --output "$baseline.zip" 0e7eb98
Expand-Archive -LiteralPath "$baseline.zip" -DestinationPath $baseline
& $py -X utf8 motion_review.py --before $baseline
& $py -X utf8 -m pytest -q
```

The renderer writes `index.html`, `frames.json`, `overview.png` and `overview.gif` to `figures/motion/`. The historical Focus and AQI fixtures still protect reading bytes, page metadata and playback behavior. The revised icon pixels and delays are frozen in `tests_support/motion_art.json`.
