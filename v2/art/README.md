# Drawing for DriftMatrix

The display is 128 dots wide and 32 dots high, 320 x 80 mm, and is read from a
desk. Everything is drawn by hand at its real size in plain text. Nothing is
ever scaled, rotated or smoothed.

## The bar

- **A thing, not a symbol of a thing.** Someone who has never seen the display
  must name the animal in one second from the shape alone. Exaggerate the one
  feature that makes it that animal: the manta's wings, the seahorse's curl.
- **Three or more tones per material**, lit from above and slightly left: a
  light edge on top, the true colour, a shadow below. Shadows shift hue toward
  blue, lights toward yellow. No grey shadows, no black outlines around the
  whole body.
- **Clusters, not speckle.** Patches of two or more dots. A single dot is only
  for an eye, a glint or a spark of light.
- **Clean edges.** Curves step evenly (1, 1, 2, 3, not 1, 3, 1). No bumps.
- **Bright enough to see.** On these lamps a channel under about 28 out of 255
  is dark. The main body colour should have a channel of 110 or more.
- **Animation moves the body, not the outline.** Two frames in a row differ by a
  few dots at most, volumes do not grow or shrink, and the last frame flows
  into the first. Four good frames beat eight loose ones. Nothing flickers.
- **An eye brings it to life.** One dark dot with a light dot beside it, or a
  light surround, where the size allows.
- Original designs only.

## The format

```
sprite turtle          a name in lower case
anchor 12 6            the dot that sits on its position: middle of the body
                       for swimmers, bottom middle for things that stand
ink a F2D67E           a letter or digit and its colour
ink l 9BFFE8 glow      `glow` ink makes its own light and shows in the dark
frame                  every frame has the same size
..aa..                 `.` is empty
```

Animals face **right**; the engine mirrors them. A file may hold several
sprites. Trim empty columns and rows, but keep all frames of one sprite the
same size. `turtle.sprite` is the reference for shading and motion.

Look at your work, every time, with:

```
python v2/tools/show_sprite.py v2/art/sprites/turtle.sprite /tmp/turtle.png
python v2/tools/show_sprite.py v2/art/sprites/turtle.sprite /tmp/turtle.gif --name turtle --back reef
```

`--back` takes reef, deep, day, night, sand or black.
