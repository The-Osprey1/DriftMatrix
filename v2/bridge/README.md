# The companion

Tells the display what only your computer knows: the song that is playing, your
calendar, chosen notifications, and how busy the machine is. The display works
without it. When the computer sleeps, those facts simply fade away. Only a note
stays, until you are back or take it down.

## Install it on Windows

You need Python 3.11 or later.

```
cd v2\bridge
python -m pip install ".[all]"
drift-bridge check
```

The first `check` writes a settings file and says where. Put the display's
address and key in it, then run `check` again. It says what works, what is
missing, and how to fix it.

To start it with Windows, press Windows+R, open `shell:startup`, and make a
shortcut there to `drift-bridge-background`.

## Keys and macros

Each of these can go on a macro pad key.

```
drift-bridge focus 25          start a 25 minute dive
drift-bridge focus stop        end it
drift-bridge note chapter four pin a note, or take it down without words
drift-bridge message "Tea?" --from Ana
drift-bridge turn up           towards the sky
drift-bridge press             tell me more
drift-bridge hold              start or stop a dive
```

## What it shares

Notifications and the names of your documents stay off until you name the apps
in the settings file, because anyone in the room can read the display. Facts go
only to the display at the address you set. Calendar links are read from the
place that hosts them.

## Test it

```
python -m pip install ".[test]"
python -m pytest
```

The tests use a made-up display and a made-up Windows, so they run anywhere.
**It has not run on a real Windows PC yet.**
