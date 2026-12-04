# Focus Local

A panel-owned timer for a 32×8 DriftMatrix. It joins the rotation during a running or paused session, shows DONE in rotation for one minute, and then hides. It never requests power, sound, brightness, or forced activation. An elapsed timer stays quiet after an overnight restart. A paused timer survives a restart. The page waits for clock sync before displaying a running countdown.

## Install

Install focuslocal.ax as a new script named exactly `focuslocal` in the panel's script editor. Check the save result for script errors and enable the page in the rotation. This uses an additional resident script slot and heap. Check the available memory on the target panel before installing. Existing Focus Sprint is a separate timer with its own work/rest cycles.

## Use it from your phone

On the same Wi-Fi, make an Apple Shortcut with **Get Contents of URL**. Enter the clock's address followed by `/api/v1/apps/focuslocal/data`. Choose **PATCH**, **JSON**, and add the text field `session` with value `start25`. Name it **Start desk timer**. Each tap starts a fresh 25 minutes using the clock's own time. Add it to your Home Screen if you use it daily. For **Cancel desk timer**, duplicate it and change the field to the number 0. Firmware that requires authentication also needs its configured credentials.

The panel needs a synced clock to accept a start. To verify delivery, GET the same URL and check that session is a positive Unix timestamp. While the page is visible, tap the panel's select button to pause or resume, if fitted. A short select while DONE dismisses it.

## Use it from the desktop

Run from this repository with Python 3. Substitute your panel's LAN address:

    python focuslocal.py http://pixelclock.local start --minutes 25
    python focuslocal.py http://pixelclock.local status
    python focuslocal.py http://pixelclock.local pause
    python focuslocal.py http://pixelclock.local resume
    python focuslocal.py http://pixelclock.local cancel

The CLI uses the computer's current time to set absolute deadlines. Keep the computer and panel clocks synchronized. Once started, the timer needs only panel power and a valid clock; the desktop command exits immediately. Concurrent commands use the last state written. The CLI targets a trusted LAN panel without HTTP authentication.

## Verify

Run `python -m unittest -v test_focuslocal` from the checkout. For hardware acceptance, start a short session, shut down the computer, and check the countdown, completion, and return to rotation on the panel. Also verify a paused session survives a panel restart.
