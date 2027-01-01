# Table test

Try the electronics on a table before you print the case. It takes about two hours of
work, then three days of leaving the clock on without a break. The knob and the sensors
can come later. Both panels are needed, because one panel says little about the power.

## What you need

- The Waveshare ESP32-S3-RGB-Matrix board
- Both panels, with the flat ribbons and the power leads that came with them
- The USB-C supply that the clock will keep. Its label should say 5 volts and 3 amperes, and name a maker
- A USB-C cable that carries data, not one that only charges
- A meter for volts, and a small USB-C power meter that goes between the supply and the board and shows amperes
- Four M3 ring terminals, and the board's own two screws or M3 screws 6 mm long
- A Windows PC, a phone, and the file `DriftMatrix-table-test.zip`
- A dry table with wood or cardboard under the parts, never metal

**Three rules for every step**

1. Pull the plug before you touch a wire or a screw.
2. Only one USB cable is in the board at a time.
3. If something smells, smokes or gets too hot to touch, pull the plug and stop.

Nobody has run this on a real board yet. Ask someone who knows electronics to look at
your wiring before you leave the clock on by itself.

**Read the label on the power supply first.** The board has no fuse or limiter between the
supply and the panels, and none is added, so the supply is the only protection. Its label
should say 5 volts and 3 amperes, not more, and name a maker. If it says something else, do not connect a panel
to it. Stay near the clock whenever it is on, and pull the plug when you leave, up to the three days in step 9.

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
layer in black and the rest in the light color. This is easier after step 7, with both panels.

Each print gives four frames. Every window is 100 mm wide, so the whole time fits, and hangs 2 mm in front
of the lamps, as in the case. The holes in the tab count its layers, from one to four.

1. Lay the panels face up. Put a frame on them, rim down, without pressing. It has to lie flat.
2. Look at the same four things through every frame: the time, the forecast with its small letters, the
   Deep at its darkest, and a bright day in the Sky.
3. Look from your chair, by day and in the dark.
4. Pull the plug and look again: can you still see the lamps?
5. If you also printed `grid-tile.stl`, slide it until its walls sit between the lamps, and compare.
6. Pick the frame where the time and the small letters are easy to read, dark scenes keep their shapes, and the
   lamps are hidden when it is off. Send me which print and how many holes.

## Step 6: Wi-Fi with the lamps on and off

This is the most important test. LED panels can disturb the radio beside them, and the
first DriftMatrix already had weak Wi-Fi.

1. Put the clock where it will stand.
2. In **Table test.bat**, type `3`. The panel goes bright, dark and fully off by turns
   for about ten minutes. Leave it alone.
3. Read the three lines at the end. All should start with GOOD.

Signal numbers are below zero. -50 is strong, -75 is just good enough and -90 is nearly
gone. The first DriftMatrix sat between -77 and -90.

## Step 7: the second panel

1. Pull the plug. Run the ribbon from **OUT** on panel 1 to **IN** on panel 2.
2. Check panel 2's power lead with the meter, as in step 4. Pull the plug again. Then put its red ring on 5V
   and its black ring on GND, on top of the first pair, and push the lead into panel 2.
3. Plug in, and repeat steps 5 and 6 with both panels. The newest result counts.

## Step 8: measure the power

1. Pull the plug. Put the USB-C power meter between the supply and the socket marked **POWER**.
2. Plug in, type `4` in **Table test.bat**, and do what it says. Both panels turn white for ten minutes.
3. Read the amperes on the USB-C meter: 2.6 or less.
4. Read the volts at the second panel's power plug: from 4.6 to 5.3. The two tips must not touch each other. If it is
   too low, read them at the board's two nuts as well. Low there too means the supply or its cable. Fine there means the
   panel's lead or its rings.
5. Feel the wires, the two screws and the plugs. Warm is fine. If anything is too hot to keep a finger on, pull
   the plug and stop.
6. Pull the plug, wait ten seconds, and plug it in again, ten times. The clock has to start every time.

The software dims a white picture on purpose, to stay under its limit, so this is not the most that the panels
could ask for. Do not copy the reading into the settings of the software.

A loose screw or plug can get hot at a normal current. No fuse and no limiter notices that. Your fingers do, so
do not skip this step.

## Step 9: three days on, without a break

1. Have someone who knows electronics look at the wiring, because the clock now also runs while you sleep.
   Do not start if step 8 was not good.
2. Put the clock where it will stand, with both panels on. Leave the plug in for three whole days: 72 hours.
3. Stay near it for the first two hours, and feel the wires, screws and plugs again.
4. On the second day, turn the Wi-Fi router off for about five minutes, then on again. The clock should come
   back by itself.
5. Once a day, start **Table test.bat** and type `5`. It fetches the notes and shows the report. The PC does not
   have to stay on: the clock keeps a note of itself every minute, for up to a week.

If the clock starts again for any reason, the three days begin again at zero. The report says so. The earlier
run is not lost: it stays in the record and is shown apart. A power cut erases notes that were not fetched yet.

## What the report means

Each line starts with GOOD, NOT GOOD or NOT CHECKED. When all seven are good after three days, the
electronics are ready for the case. The limits are a first estimate, and the first real
board may change them.

| Line | Good when | If it is not |
| --- | --- | --- |
| Speed | At least 38 pictures a second in 99% of the minutes | Send the report back |
| Memory | Free memory shrinks by less than 5% from start to end, and never falls below 30 thousand bytes | Send the report back |
| Wi-Fi | The signal is usually -75 or better, and it is away for less than 1% of the time | Move the clock, or turn the board's black antenna end away from the panel and other metal |
| Connection | It joins the Wi-Fi again at most 3 times a day | The same as for Wi-Fi. If the signal is good, send the report back |
| Time | It knew the time from the network all along, never jumped, and is within a minute of your PC | Check your PC's own clock first, then send the report back |
| Answers | At most 2% of the questions in step 6 got no answer, with the lamps bright, dark and off | Move the clock and do step 6 again |
| Power | Step 8 passed with both panels | Do what the line says, then step 8 again |

A crash or a dip in power ends the run, so a run of three days had none. If the clock ever had one before, the
report says so under **BEFORE THIS RUN**. "Low voltage" points at the supply, a cable or a loose screw. Find the
reason before you trust the clock alone.

The files are in `%LOCALAPPDATA%\DriftMatrix\table-test`. Paste that into the address bar
of the File Explorer. The result to send is the text of `report.txt`. Older reports are in `reports`, and
every crash is noted in `failures.log`.
