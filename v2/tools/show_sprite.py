"""Look at sprites the way the display shows them, without building anything.

    python v2/tools/show_sprite.py v2/art/sprites/turtle.sprite out.png
    python v2/tools/show_sprite.py v2/art/sprites/turtle.sprite out.gif --name turtle

A PNG lays every frame of every sprite side by side at nine times its size and
again at twice its size, on the water it will be seen against. A GIF plays one.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_art import ArtError, Sprite, parse_sprite  # noqa: E402

BACKS = {
    "reef": (0x0B, 0x5D, 0x88),
    "deep": (0x04, 0x12, 0x26),
    "day": (0x55, 0x9F, 0xDE),
    "night": (0x0D, 0x16, 0x36),
    "sand": (0x39, 0x55, 0x6A),
    "black": (0, 0, 0),
}


def paint(sprite: Sprite, frame: int, back: tuple[int, int, int]) -> Image.Image:
    rows = sprite.frames[frame]
    ink = {letter: ((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255) for letter, rgb, _ in sprite.palette}
    image = Image.new("RGB", (len(rows[0]) + 2, len(rows) + 2), back)
    for y, row in enumerate(rows):
        for x, dot in enumerate(row):
            if dot != ".":
                image.putpixel((x + 1, y + 1), ink[dot])
    return image


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--name", help="only this sprite")
    parser.add_argument("--back", choices=sorted(BACKS), default="reef")
    parser.add_argument("--ms", type=int, default=140, help="GIF time per frame")
    parser.add_argument("--zoom", type=int, default=9)
    args = parser.parse_args()
    try:
        sprites = [s for s in parse_sprite(args.source) if args.name in (None, s.name)]
    except ArtError as error:
        print(error, file=sys.stderr)
        return 1
    if not sprites:
        print("no such sprite", file=sys.stderr)
        return 1
    back = BACKS[args.back]
    if args.out.suffix == ".gif":
        frames = [paint(sprites[0], i, back) for i in range(len(sprites[0].frames))]
        frames = [f.resize((f.width * args.zoom, f.height * args.zoom), Image.NEAREST) for f in frames]
        frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=args.ms, loop=0)
        return 0
    lines = []
    for sprite in sprites:
        cells = [paint(sprite, i, back) for i in range(len(sprite.frames))]
        z = args.zoom
        width = sum(c.width * z + 6 for c in cells) + sum(c.width * 2 + 6 for c in cells)
        line = Image.new("RGB", (max(width, 200), cells[0].height * z + 16), (24, 26, 32))
        x = 0
        for cell in cells:
            line.paste(cell.resize((cell.width * z, cell.height * z), Image.NEAREST), (x, 14))
            x += cell.width * z + 6
        for cell in cells:
            line.paste(cell.resize((cell.width * 2, cell.height * 2), Image.NEAREST), (x, 14))
            x += cell.width * 2 + 6
        size = f"{sprite.name}  {len(sprite.frames[0][0])} x {len(sprite.frames[0])}, {len(sprite.frames)} frames"
        ImageDraw.Draw(line).text((2, 1), size, fill=(220, 226, 234))
        lines.append(line)
    sheet = Image.new("RGB", (max(l.width for l in lines), sum(l.height + 6 for l in lines)), (24, 26, 32))
    y = 0
    for line in lines:
        sheet.paste(line, (0, y))
        y += line.height + 6
    sheet.save(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
