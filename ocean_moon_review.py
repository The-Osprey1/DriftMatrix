"""Render the actual minified residents side by side with their predecessors.

    python ocean_moon_review.py --out figures/ocean-moon

No device access. Both sides get matching clocks. Ocean runs from frame one
without forcing a visitor. Moon uses illustrative phases and show times.
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from moon_review import MoonPreview
from ocean_preview import OceanPreview
from weather.minify_ax import minify

ROOT = Path(__file__).resolve().parent
STEP, BEAT = 40, 120
VERSIONS = {"Ocean": ("3.5.1", "4.0"), "Moon": ("2.7.1", "3.0")}


@dataclass(frozen=True)
class Clip:
    title: str
    note: str
    start: int
    beats: int
    cue: int
    phase: int | None = None
    hour: int = 12

    @property
    def app(self):
        return "Moon" if self.phase is not None else "Ocean"


CLIPS = (
    Clip("First breath", "Watch the whale rise and exhale. Both reefs have been on screen for the same amount of time.",
         78_360, 70, 34),
    Clip("Reef current", "Follow the gold school as the manta passes. Sunlight narrows with depth and tiny plankton light up below.",
         11_520, 62, 29),
    Clip("Meteor", "At 78% illumination, a trail of fading embers traces the path of a shooting star.",
         0, 31, 12, 78, 18),
    Clip("Satellite", "A satellite glints on either side of the crescent. The disc hides the crossing in between.",
         39_000, 31, 8, 16, 19),
    Clip("Full moon", "Follow the full visit from the textured disc to the phase reading and back.",
         13_000, 91, 4, 100, 20),
)


def source(app, version):
    stem = "ocean" if app == "Ocean" else "weather/moon-panel"
    return minify((ROOT / f"{stem}-v{version}.ax").read_text(encoding="utf-8"))


def capture(clip, script):
    """Yield one RGB capture per beat, including every intervening draw."""
    if clip.app == "Ocean":
        sim = OceanPreview(script)
        sim.hour = clip.hour
        sim.show()
        sim.advance(clip.start, frame_ms=STEP)
        for _ in range(clip.beats):
            sim.advance(BEAT, frame_ms=STEP)
            yield sim.image()
    else:
        sim = MoonPreview(script)
        sim.clock.hour = clip.hour
        sim.clock.now_ms = clip.start
        sim.next_loop = clip.start + 1000
        sim.page.on_show()
        sim.page.loop()
        sim.phase(clip.phase)
        for _ in range(clip.beats):
            for _ in range(BEAT // STEP):
                sim.step(STEP)
            yield sim.image()


def font(family, size):
    path = Path("C:/Windows/Fonts") / f"{family}.ttf"
    if path.is_file():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


def frame_board(clip, pair):
    """Flat colour blocks keep the GIF legible at chat width."""
    board = Image.new("RGB", (900, 212), "#0d1117")
    draw = ImageDraw.Draw(board)
    title, version = font("segoeuisb", 21), font("consola", 15)
    for i, (image, number) in enumerate(zip(pair, VERSIONS[clip.app])):
        x = 20 + 444 * i
        draw.text((x, 14), f"{clip.app} {number}", font=title, fill="#f1f4f7")
        draw.text((x + 416, 22), "BASELINE" if i == 0 else "PREVIEW",
                  font=version, anchor="ra", fill="#a2afc0" if i == 0 else "#8df5d4")
        board.paste(image.resize((416, 104), Image.Resampling.NEAREST), (x, 55))
    draw.text((20, 176), clip.title.upper(), font=version, fill="#d3dce8")
    draw.text((880, 176), "32 × 8   /   SIMULATION", font=version, anchor="ra", fill="#98a8ba")
    return board


def export(out, clips=CLIPS):
    out.mkdir(parents=True, exist_ok=True)
    records = []
    stills = []
    for clip in clips:
        scripts = [source(clip.app, version) for version in VERSIONS[clip.app]]
        sides = [list(capture(clip, script)) for script in scripts]
        frames = [frame_board(clip, pair) for pair in zip(*sides)]
        stills.append(frames[clip.cue])
        filename = clip.title.lower().replace(" ", "-") + ".gif"
        frames[0].save(out / filename, save_all=True, append_images=frames[1:],
                       loop=0, duration=BEAT, disposal=1, optimize=False)
        data = [base64.b64encode(b"".join(im.tobytes() for im in side)).decode("ascii")
                for side in sides]
        records.append(dict(app=clip.app, title=clip.title, note=clip.note, versions=VERSIONS[clip.app],
                            beats=clip.beats, cue=clip.cue, step=BEAT, start=clip.start,
                            hashes=[hashlib.sha256(s.encode()).hexdigest() for s in scripts], data=data))
    sheet = Image.new("RGB", (900, len(stills) * 212))
    for i, still in enumerate(stills):
        sheet.paste(still, (0, 212 * i))
    sheet.save(out / "stills.png")
    template = (ROOT / "ocean_moon_review.html").read_text(encoding="utf-8")
    payload = json.dumps(records, separators=(",", ":")).replace("<", r"\u003c")
    (out / "index.html").write_text(template.replace("__CLIPS__", payload), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    export(parser.parse_args().out)
