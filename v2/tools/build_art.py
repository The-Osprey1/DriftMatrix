"""Compile the hand-drawn art (fonts and sprites) into C++ tables.

Everything on the display is drawn at its real size in plain text files, so a
picture can be reviewed in a diff and nothing is ever scaled down.

    python v2/tools/build_art.py            write v2/core/gen/art.{h,cpp}
    python v2/tools/build_art.py --check    fail if the tables are out of date
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "art" / "fonts"
SPRITES = ROOT / "art" / "sprites"
GEN = ROOT / "core" / "gen"
NAME = re.compile(r"^[a-z][a-z0-9_]*$")


class ArtError(ValueError):
    """A drawing that cannot be compiled, with the file and line to fix."""


def parse_font(path: Path) -> tuple[int, list[tuple[int, int, list[int]]]]:
    height = 0
    glyphs = []
    seen = set()
    for number, raw in enumerate(path.read_text("utf-8").splitlines(), 1):
        line = raw.rstrip()
        if not line or (line.startswith("# ") and not re.match(r"^# [.#]+(/|$)", line)):
            continue
        if line.startswith("height "):
            height = int(line.split()[1])
            continue
        key, _, body = line.partition(" ")
        char = " " if key == "sp" else key
        if len(char) != 1 or not body:
            raise ArtError(f"{path.name}:{number}: expected one character and its rows")
        if char in seen:
            raise ArtError(f"{path.name}:{number}: {char!r} is drawn twice")
        seen.add(char)
        rows = body.split("/")
        width = max(len(row) for row in rows)
        if len(rows) > height or width > 8:
            raise ArtError(f"{path.name}:{number}: {char!r} is larger than 8 x {height}")
        if any(set(row) - {".", "#"} for row in rows):
            raise ArtError(f"{path.name}:{number}: {char!r} uses something other than . and #")
        bits = [
            sum(1 << x for x, dot in enumerate(row) if dot == "#") for row in rows
        ] + [0] * (height - len(rows))
        glyphs.append((ord(char), width, bits))
    return height, sorted(glyphs)


class Sprite:
    def __init__(self, name: str) -> None:
        self.name = name
        self.anchor = (0, 0)
        self.palette: list[tuple[str, int, int]] = []  # letter, rgb, glow
        self.frames: list[list[str]] = []


def parse_sprite(path: Path) -> list[Sprite]:
    """A file holds one or more sprites, each `sprite name`, `anchor x y`,
    `ink letter RRGGBB [glow]` lines and `frame` blocks of rows."""
    sprites: list[Sprite] = []
    rows: list[str] | None = None
    for number, raw in enumerate(path.read_text("utf-8").splitlines(), 1):
        line = raw.rstrip()
        if rows is not None and line and not line.startswith(("frame", "sprite ", "ink ", "//")):
            rows.append(line.strip())
            continue
        if not line or line.startswith("//"):
            continue
        word, *rest = line.split()
        if word == "sprite":
            if not NAME.match(rest[0]):
                raise ArtError(f"{path.name}:{number}: bad sprite name")
            sprites.append(Sprite(rest[0]))
            rows = None
        elif not sprites:
            raise ArtError(f"{path.name}:{number}: start with `sprite name`")
        elif word == "anchor":
            sprites[-1].anchor = (int(rest[0]), int(rest[1]))
        elif word == "ink":
            glow = 1 if len(rest) > 2 and rest[2] == "glow" else 0
            if any(rest[0] == letter for letter, _, _ in sprites[-1].palette):
                raise ArtError(f"{path.name}:{number}: ink {rest[0]} is mixed twice")
            sprites[-1].palette.append((rest[0], int(rest[1], 16), glow))
        elif word == "frame":
            rows = []
            sprites[-1].frames.append(rows)
        else:
            raise ArtError(f"{path.name}:{number}: unknown line {word!r}")
    for sprite in sprites:
        check_sprite(path, sprite)
    return sprites


def check_sprite(path: Path, sprite: Sprite) -> None:
    inks = {letter for letter, _, _ in sprite.palette}
    if not sprite.frames or not sprite.frames[0]:
        raise ArtError(f"{path.name}: {sprite.name} has no frame")
    width = len(sprite.frames[0][0])
    height = len(sprite.frames[0])
    for index, frame in enumerate(sprite.frames):
        if len(frame) != height or any(len(row) != width for row in frame):
            sizes = sorted({len(row) for row in frame})
            raise ArtError(
                f"{path.name}: {sprite.name} frame {index} is {sizes} x {len(frame)}, "
                f"frame 0 is {width} x {height}"
            )
        stray = {dot for row in frame for dot in row} - inks - {"."}
        if stray:
            raise ArtError(f"{path.name}: {sprite.name} uses undefined inks {sorted(stray)}")
    if width > 128 or height > 64 or len(sprite.palette) > 63:
        raise ArtError(f"{path.name}: {sprite.name} is too large")


def compile_art() -> tuple[str, str]:
    head = [
        "// Generated by v2/tools/build_art.py from v2/art. Do not edit.",
        "#pragma once",
        '#include "drift/art_types.h"',
        "namespace drift::art {",
    ]
    body = [
        "// Generated by v2/tools/build_art.py from v2/art. Do not edit.",
        '#include "art.h"',
        "namespace drift::art {",
    ]
    for path in sorted(FONTS.glob("*.font")):
        height, glyphs = parse_font(path)
        name = path.stem
        table = ",".join(
            "{%d,%d,{%s}}" % (code, width, ",".join(map(str, bits)))
            for code, width, bits in glyphs
        )
        body.append(f"static const Glyph {name}_glyphs[] = {{{table}}};")
        body.append(f"const Font {name} = {{{height}, {len(glyphs)}, {name}_glyphs}};")
        head.append(f"extern const Font {name};")
    names = set()
    for path in sorted(SPRITES.glob("*.sprite")):
        for sprite in parse_sprite(path):
            if sprite.name in names:
                raise ArtError(f"{path.name}: sprite {sprite.name} exists twice")
            names.add(sprite.name)
            index = {letter: i + 1 for i, (letter, _, _) in enumerate(sprite.palette)}
            width, height = len(sprite.frames[0][0]), len(sprite.frames[0])
            dots = ",".join(
                str(index.get(dot, 0) | (64 if dot in index and sprite.palette[index[dot] - 1][2] else 0))
                for frame in sprite.frames
                for row in frame
                for dot in row
            )
            inks = ",".join("0x%06X" % rgb for _, rgb, _ in sprite.palette)
            name = sprite.name
            body.append(f"static const uint8_t {name}_dots[] = {{{dots}}};")
            body.append(f"static const uint32_t {name}_inks[] = {{{inks}}};")
            body.append(
                f"const Sprite {name} = {{{width}, {height}, {len(sprite.frames)}, "
                f"{sprite.anchor[0]}, {sprite.anchor[1]}, {len(sprite.palette)}, {name}_dots, {name}_inks}};"
            )
            head.append(f"extern const Sprite {name};")
    head.append("}  // namespace drift::art")
    body.append("}  // namespace drift::art")
    return "\n".join(head) + "\n", "\n".join(body) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    try:
        head, body = compile_art()
    except ArtError as error:
        print(error, file=sys.stderr)
        return 1
    for name, text in (("art.h", head), ("art.cpp", body)):
        path = GEN / name
        if args.check:
            if not path.exists() or path.read_text("utf-8") != text:
                print(f"{path} is out of date: run v2/tools/build_art.py", file=sys.stderr)
                return 1
        else:
            GEN.mkdir(parents=True, exist_ok=True)
            path.write_text(text, "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
