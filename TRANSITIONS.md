# Arrivals and exits

The review compares the seven changed host and policy sources with `e347919`. They matched the active host release before this pass. Ocean 4.0 and Moon 3.0 use their existing scripts. This change requires no resident replacement.

## View the comparison

Open `figures/transitions/index.html` after generation. Each pair has a common timeline. The first three examples model the full-screen effects at 40 ms intervals. They use short visits and return to the first page to show both edges of the transition. The renderer approximates Dim with a dip to black and Slide with a linear translation. The firmware controls the actual timing, direction and frame rate.

The other five clips decode the firmware-formatted payloads on the 120 ms animation beat. Sample readings are illustrative.

| State | Behavior |
| --- | --- |
| Next Up | Holds time and title for 2.16 seconds each and rolls their five text rows for 240 ms at each boundary. The complete loop stays at 4.8 seconds. NOW stays still between direct cuts. The static fallback keeps its reading. |
| Focus complete and Reminder due | A 1.2-second cue ends on the original static symbol. Only the first fresh deadline gets the moving bell. |
| Network restored | The four parts of the signal fill in sequence and stay lit. |
| Build passed | Light moves along the check once, then the check stays steady. A running build still spins. |

The finite cues omit the GIF loop extension. Verify how the clock handles the last frame in a lit trial. These changes add no panel requests per animation. The calendar uses at most 14 GIF frames in its existing full-width format, with a fallback to the original ten poses if the GIF exceeds 1,024 bytes.

To reproduce the comparison from this checkout, use a trusted baseline. The comparison runs its Python modules in a separate interpreter.

```powershell
$py = "$env:USERPROFILE/anaconda3/python.exe"  # Adjust for your environment
$before = Join-Path $env:TEMP ("DriftMatrix-" + [guid]::NewGuid())
git archive --format=zip --output "$before.zip" e347919
Expand-Archive -LiteralPath "$before.zip" -DestinationPath $before
& $py -X utf8 transition_review.py --before $before
& $py -X utf8 -m pytest -q -p no:cacheprovider
```

## Hardware trial

The deployed host supplies the new card GIFs. The separate global transition is a settings change. To inspect it without writing anything, use the configured panel URL.

```powershell
$root = Join-Path $env:LOCALAPPDATA 'AWTRIX'
$panel = (Get-Content -Raw -LiteralPath "$root\driftmatrix.json" | ConvertFrom-Json).panel.url
& $py -X utf8 rotation_policy.py --awtrix $panel --transitions-only
```

The proposed setting is Slide over 480 ms. A scoped apply with `--transitions-only --apply` checks the firmware's list of transitions, saves the current settings and loop, then patches only `transitionEffect` and `transitionDurationMs`. It reads both surfaces back and checks for reboots. The configured direction, automatic rotation, app duration, disabled list and order stay in place. Use `--backup-dir` for the trial's backup directory. To revert, use `--restore-transitions <settings-backup.json> --apply` with the same panel URL. Only the same two fields are restored.

Check a natural rotation for legibility, movement direction, icon playback and free memory. Compare the calendar GIF and its still fallback on the lit panel. Use the matching release of the soak and canary tools, since each release checks its own expected rotation settings.
