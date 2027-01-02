# Firmware

What runs on the display itself: panels, Wi-Fi, public services, sensors, the
settings page and updates. The pictures come from `../core`, unchanged.

**It compiles, and it runs in Espressif's emulator. It has not run on a real
board yet.**

## Build

You need [ESP-IDF 5.5](https://docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32s3/get-started/),
activated in your shell, and Python 3.11.

```
v2/firmware/build.sh waveshare        # the board in the parts list
v2/firmware/build.sh matrixportal     # Adafruit Matrix Portal S3
```

The first build downloads the panel library, version 3.1.3.

## Put it on the board

The easy way on Windows, without the build tools, is the
[table test](../docs/table-test/table-test.md): it loads the finished files, shows a
test picture and records how the board is doing. With the build tools:

Connect the socket marked **USB** to the PC. **Take the panels' power wires off the
board first,** or they draw their power through the PC. The board must have one power
source at a time.

```
cd v2/firmware
idf.py -B build/waveshare -p COM5 flash monitor
```

Use the port your PC shows for the board. Later versions go on over Wi-Fi, from
"Update it" on the settings page. The old version stays on the board, and comes
back by itself if the new one does not start or cannot reach the network.

## The first start

1. The display shows the name of its own Wi-Fi, `DriftMatrix`, and a password.
2. Join that network with a phone. The setup page opens, or go to
   `http://192.168.4.1`.
3. Choose your Wi-Fi and the nearest big city.
4. The display shows its key for one minute. Write it down. The settings page
   and the PC companion ask for it once.

After that, the settings are at `http://driftmatrix.local`.

If the panels show the picture upside down, with green and blue swapped, or not at
all, open "Set up the panels" on that page. It shows a test picture and has a switch
for each of these.

To choose another Wi-Fi without the settings page, hold the knob while the
display starts and keep holding until it shows its own network again. With no knob, use
the board's BOOT button, but press it only **after** the display has lit up, within ten seconds.
Held while the power comes on, that button makes the board wait for new software instead.

## What is where

| File | What it does |
| --- | --- |
| `main/stage.cpp` | Draws 40 pictures a second and hands them to the panels |
| `main/panel.cpp` | Drives the panels, turns the picture to suit them, and keeps the current under a limit |
| `main/history.cpp` | A row every minute, for a week: speed, free memory, signal and lamps |
| `main/mail.h` | The only way into the engine from another task |
| `main/feeds.cpp` | Weather, air, warnings, earthquakes and tides |
| `main/web.cpp`, `main/web/index.html` | The requests in `../docs/protocol.md`, and the settings page |
| `main/wifi.cpp`, `main/names.cpp` | Joining, setup, and the name on the network |
| `main/senses.cpp` | Knob, light, temperature and the clock chip. It also knows a presence sensor, which the design no longer has |
| `main/wall_clock.cpp` | The time, from the network or the clock chip |
| `main/config.cpp` | Settings that survive a power cut |
| `main/device.cpp` | Restarts and their count, updates, and a plain clock after repeated crashes |

## Check it in the emulator

This needs Espressif's build of QEMU for the ESP32-S3
(`python $IDF_PATH/tools/idf_tools.py install qemu-xtensa`).

```
v2/firmware/build.sh qemu
python3 v2/firmware/qemu/check.py
```

It starts the real firmware, uses it over the network and answers for the
public services with the recorded files in `../tests/data`. The emulator has no
panels, Wi-Fi or sensors, and its speed says nothing about the chip.
