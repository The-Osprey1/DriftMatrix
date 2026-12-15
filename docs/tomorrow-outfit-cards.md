# Tomorrow outfit cards and controls

The weather worker shows a brief `TMRW` label (1.2 seconds), then the most
useful recommendation in large text (4.8 seconds). The entire normal visit is
six seconds. The matching icon stays visible; the page expires at local midnight.
The decision is based on tomorrow's selected outdoor hours and comfort setting.

The full outfit remains available on demand as stationary word cards. It is
shown as a queued, time-limited notification, so it does not replace someone
else's notification. The cards use the selected Relaxed, Normal, or Quick pace.

## Desk Controls

Open **DriftMatrix Controls** from the Start menu and select **Tomorrow outfit**.
Choose the first and last hour you expect to be outdoors, in 24-hour local time;
both hours are included. Overnight windows crossing midnight are not supported:
choose a window within tomorrow. Select whether you generally feel cold, typical,
or warm, and the reading pace. Save; the existing weather worker picks up the
settings at its next forecast refresh, normally within five minutes. A failed
weather fetch can delay the update. The reported temperatures remain the actual
forecast; comfort shifts the clothing thresholds by five degrees Fahrenheit.

Use **Show full outfit on clock** to queue the detailed card sequence. It returns
to the normal rotation after the sequence. If another notification is active,
the full outfit waits its turn. Replay is unavailable if the weather service
has not published a recent forecast, or the cached forecast is over 15 minutes old. Opening
Desk Controls and editing the fields alone do not change the clock; saving and
replay are explicit actions. Demo mode never contacts the clock.

Settings are kept separately in `outfit_settings.json` in the AWtrix data
folder. Invalid settings safely fall back to 07:00–20:00, typical comfort, and
normal pace. The weather worker requires complete hourly forecast readings for
all selected hours; it does not infer missing data. Advice also considers rain,
snow, wind and UV as in the existing weather logic.

## Memory and recovery

Both the short verdict and the detailed cards use compact full-width GIFs. Before each card push the worker reads the
panel's largest free block and requires ten times the encoded payload size plus
4 KiB of headroom. An unavailable or insufficient reading, or an oversized
card payload, uses a single static verdict for the normal visit or the existing small-icon ticker
for a full-outfit replay. The detailed fallback honours reading pace and preserves
the complete advice. Neither path installs a Berry
script. All writes use the shared panel gate and the firmware compatibility layer.

For offline checks, run the outfit-card, settings, controls, and worker tests
with pytest. `outfit_cards.build_frames()` exposes actual 32-by-8 frames;
`make_gif()` verifies the frame duration, and tests decode every frame for pixel
identity. The offline preview approximates physical LEDs; hardware scrolling,
brightness and long-term stability need separate verification.
