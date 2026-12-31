# Table test

Try the electronics on a table before you print the case. It takes about an hour of
work, then three days of leaving the clock on. You need the board, one panel and a
meter. The knob, the sensors and the second panel can come later.

## What you need

- The Waveshare ESP32-S3-RGB-Matrix board
- One panel, with the flat ribbon and the power lead that came with it
- A 5 volt, 3 ampere USB-C supply
- A USB-C cable that carries data, not one that only charges
- A meter, two M3 ring terminals, and the board's own two screws or M3 screws 6 mm long
- A Windows PC, a phone, and the file `DriftMatrix-table-test.zip`
- A dry table with wood or cardboard under the parts, never metal

**Three rules for every step**

1. Pull the plug before you touch a wire or a screw.
2. Only one USB cable is in the board at a time.
3. If something smells, smokes or gets too hot to touch, pull the plug and stop.

Nobody has run this on a real board yet. Ask someone who knows electronics to look at
your wiring before you leave the clock on by itself.

## Step 1: load the software

The board is alone on the table: no panel, nothing on its two screws. A panel would
draw its power through your PC.

1. Unpack the whole zip file into a folder, for example on the Desktop.
2. Double-click **Table test.bat**. If Windows says it protected your PC, click
   **More info**, then **Run anyway**.
3. Type `1` and press Enter. The first time, it downloads the loading program, which
   takes a minute or two.
4. When it asks, plug the cable into the PC and into the socket marked **USB** on the
   board. The other socket, marked **POWER**, cannot talk to a PC.
5. Wait for "The software is on the board", about a minute.

If the PC does not find the board, hold the button marked **BOOT**, press and let go of
**RESET**, then let go of **BOOT**. If that does not help, try another cable.

## Step 2: put it on your Wi-Fi

Leave the cable in. The window on the PC now shows a password.

1. On your phone, join the Wi-Fi called **DriftMatrix** with that password.
2. A page opens by itself. If it does not, open `http://192.168.4.1` in the phone's
   browser.
3. Choose your home Wi-Fi, type its password, and choose the big city nearest to you.
4. The PC window shows the clock's address and its key. Write the key down. The program
   remembers it too.
5. Unplug the board from the PC.

If the window stays silent, press **RESET** on the board once. If you missed the key,
type `1` again: loading keeps your settings, and the window shows the key once more.

## Step 3: find plus with the meter

The board has two bare metal nuts for the panels' power. In the maker's photo, plus is
marked **5V** and sits next to the USB sockets. Minus is marked **GND**. Check it once,
because a panel wired the wrong way round can be ruined.

![The board alone, with the supply in POWER, the meter's red tip on 5V and its black tip on GND. The meter shows 5.0](meter.png)

1. Put the board alone on the wood, with nothing touching the two nuts.
2. Set the meter to DC volts, 20 V range. The black lead goes into **COM**, the red one
   into **V**.
3. Plug your supply into the socket marked **POWER**.
4. Hold the red tip on the nut marked 5V and the black tip on the nut marked GND. Do not
   let one tip touch both.
5. The meter should show about 5.0. Anything from 4.8 to 5.3 is fine.
6. Pull the plug.

If it shows the same number with a minus sign, the red tip is on minus: mark the other
nut as plus. If it shows nothing or another number, stop and ask.

## Step 4: connect one panel

The plug stays out until the end of this step.

![Panel 1 from behind: the board sits on the IN socket, the red ring is on 5V, the black ring on GND, and the supply goes into POWER last. Panel 2 is added in step 7](wiring.png)

1. Lay the panel face down on something soft.
2. Find the two flat sockets on its back. The one marked **IN**, or the one the arrows
   start from, is for the board.
3. Put a ring terminal on the red wire and one on the black wire of the panel's power
   lead.
4. Screw the red ring onto 5V and the black ring onto GND. If a screw does not turn in
   easily, stop: the maker's papers name two sizes, M3 and M2.5. The rings must not touch
   each other or anything else.
5. **Check before you join them.** With the other end of the lead still loose, plug in
   the supply. Touch the meter's red tip to the red wire's contact and the black tip to
   the black wire's contact. It should show about 5.0, with no minus sign. Pull the plug
   again.
6. Push the board onto the IN socket. It fits one way only, so do not force it.
7. Push the power lead into the panel's own power socket.
8. Look once more: red to 5V, black to GND, nothing loose, no screw end touching the
   panel.

## Step 5: first light

1. Stand the panel up, or lay it face up with room for the board below it. Then plug the
   supply into **POWER**.
2. After a few seconds the clock appears. With one panel you see half of the picture.
3. In **Table test.bat**, type `2` for the test picture.
4. Compare: the arrow points up, every word can be read, and RED, GREEN and BLUE each
   have their own color. A white line walks across without a gap.

If something is off, open the clock's address in a browser on the PC, type the key, and
go to **Set up the panels** near the end of the page:

| You see | Change |
| --- | --- |
| The words are upside down | Turned round |
| GREEN is blue and BLUE is green | Swap green and blue |
| Missing columns, or a panel that stays dark | Chip on the panels: try the others one by one |
| Nothing at all | Pull the plug. Check that the board is on IN and that the power lead is pushed in all the way |

### Choose the printed front

Only if you have printed `test-tiles.stl` twice: once all in the light color, and once with the first
layer in black and the rest in the light color.

1. Go back to the clock picture. Lay the panel face up and put a tile on it, rims down, without pressing.
2. Look from your chair, by day and in the dark. The holes above a window count its layers.
3. Pull the plug and look again: can you still see the lamps?
4. If you also printed `grid-tile.stl`, slide it until its walls sit between the lamps, and compare.
5. Pick the window where the time is easy to read, the colors are clear and the lamps are hidden
   when it is off. Send me which tile and how many holes.

## Step 6: Wi-Fi with the lamps on and off

This is the most important test. LED panels can disturb the radio beside them, and the
first DriftMatrix already had weak Wi-Fi.

1. Put the clock where it will stand.
2. In **Table test.bat**, type `3`. The panel goes bright, dark and fully off by turns
   for about ten minutes. Leave it alone.
3. Read the two lines at the end. Both should start with GOOD.

Signal numbers are below zero. -50 is strong, -75 is just good enough and -90 is nearly
gone. The first DriftMatrix sat between -77 and -90.

## Step 7: the second panel, then three days on

1. Pull the plug. Run the ribbon from **OUT** on panel 1 to **IN** on panel 2. Put panel
   2's red ring on 5V and its black ring on GND, on top of the first pair.
2. Plug in, and repeat steps 5 and 6. Only have one panel? Skip this and go on.
3. Leave the clock on for three days. The PC does not have to stay on: the clock keeps a
   note of itself every minute, for up to a week.
4. Once a day, start **Table test.bat** and type `4`. It fetches the notes and shows the
   report. A power cut erases notes that were not fetched yet.

## What the report means

Each line starts with GOOD or NOT GOOD. When all four are good after three days, the
electronics are ready for the case. The limits are a first estimate, and the first real
board may change them.

| Line | Good when | If it is not |
| --- | --- | --- |
| Speed | At least 38 pictures a second in 99% of the minutes | Send the report back |
| Memory | Free memory shrinks by less than 5% from start to end, and never falls below 30 thousand bytes | Send the report back |
| Wi-Fi | The signal is usually -75 or better, and it is away for less than 1% of the time | Move the clock, or turn the board's black antenna end away from the panel and other metal |
| Steadiness | No crash and no dip in power | "Low voltage" points at the supply, a cable or a loose screw. For anything else, send the report back |

The files are in `%LOCALAPPDATA%\DriftMatrix\table-test`. Paste that into the address bar
of the File Explorer. The result to send is the text of `report.txt`.
