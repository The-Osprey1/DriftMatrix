"""A field guide rendered by the minified Ocean 5.0 resident, without panel I/O."""
import argparse
import base64
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageDraw

from ocean_atlas import NAMES, SOURCE, build
from ocean_moon_review import font
from ocean_preview import OceanPreview
from panel_comparison import write_player
from weather.minify_ax import minify

BEAT = 120
COUNT = 72
CUE = 35
GUIDE = [
    ("stripes", "Stripes & lights", "A clownfish beats its orange tail in sunlight. At depth, light travels along the lanternfish’s belly."),
    ("drift", "Paddle & pulse", "The turtle paddles above the sand. A translucent jelly pulses in open water."),
    ("lure", "Reef & lure", "Follow the tang’s yellow tail and watch the lure just above the anglerfish’s jaws."),
    ("giants", "Passing giants", "Look for the whale shark’s pale spots and the moving tips of the giant squid’s arms."),
    ("ribbons", "Arc & ribbon", "The dolphin crests the bright surface. A wave travels down the oarfish’s red fin."),
    ("change", "Dusk & dawn", "The sand moves overhead as the view descends. At dawn the camera rises through the same water."),
]


def simulate(script, kind, *, change=False):
    """Choose only the subject and start time. Berry draws every pose."""
    zone = kind // 5
    runner = OceanPreview(script)
    runner.hour = 20 if zone else 12
    runner.show()
    page = runner.page
    if not change:
        # Fast-forward casting for the field guide only. Use the actual
        # selector to initialize the species' own speed, size and pose.
        for _ in range(60):
            if page.kind == kind:
                break
            page.enter(False)
        assert page.kind == kind
        page.side = -1 if zone else 1
        page.travel = (16 + page.span // 2) * page.speed - (CUE + 1) * BEAT
        page.ms = kind * 1340
    else:
        page.side = 1
    frames = []
    for n in range(COUNT):
        if change and n == 17:
            runner.hour = 7 if zone else 17
            page.loop()
        runner.advance(BEAT, frame_ms=40)
        frames.append(runner.image())
    return frames


def plate(roles, labels, title, rare, version):
    base = Image.new("RGB", (900, 206), "#080f1b")
    draw = ImageDraw.Draw(base)
    for i, (role, label) in enumerate(zip(roles, labels)):
        x = 22 + i * 440
        draw.text((x, 12), label, font=font("segoeuisb", 20), fill="#eff6ff")
        draw.text((x+416, 18), role.upper(), font=font("consola", 15), anchor="ra",
                  fill="#7cf6db" if not i else "#c4b2ff")
    draw.text((22, 171), f"OCEAN  {version}    /    " + title.upper(), font=font("consola", 15), fill="#a3bacd")
    draw.text((878, 171), "RARE ENCOUNTERS" if rare else "32 × 8    /    SIMULATION",
              font=font("consola", 15), anchor="ra", fill="#ffcd7b" if rare else "#a3bacd")
    return base


def scenes(script):
    for idx, (key, title, note) in enumerate(GUIDE):
        change = idx == 5
        rare = idx in (3, 4)
        roles = ["Descent", "Ascent"] if change else ["Shallows", "Twilight zone"]
        labels = ["Dusk", "Dawn"] if change else [NAMES[idx], NAMES[idx+5]]
        sides = [simulate(script, (0 if change else idx)+5*z, change=change) for z in (0, 1)]
        cue = 22 if change else CUE
        yield key, title, note, roles, labels, sides, cue, "Light" if change else "Rare" if rare else "Resident"


def export(out, *, source=SOURCE, version="5.0", heading="Shallows & twilight", render=scenes):
    raw = source.read_text(encoding="utf-8")
    if raw != build(source):
        raise ValueError("The packed artwork differs from ocean_atlas.py")
    script = minify(raw)
    out.mkdir(exist_ok=True, parents=True)
    guide = []
    clips = list(render(script))
    sheet = Image.new("RGB", (900, 206*len(clips)))
    for idx, (key, title, note, roles, labels, sides, cue, category) in enumerate(clips):
        base = plate(roles, labels, title, category == "Rare", version)
        boards = []
        for pair in zip(*sides, strict=True):
            board = base.copy()
            for x, image in zip((22, 462), pair):
                board.paste(image.resize((416, 104), Image.Resampling.NEAREST), (x, 50))
            boards.append(board)
        boards[0].save(out / (key + ".gif"), save_all=True, append_images=boards[1:],
                       duration=BEAT, loop=0, disposal=1, optimize=False)
        sheet.paste(boards[cue], (0, idx*206))
        guide.append(dict(title=title, app=category,
                          labels=labels, roles=roles, note=note, cue=cue, beats=len(boards), step=BEAT,
                          data=[base64.b64encode(b"".join(im.tobytes() for im in side)).decode()
                                for side in sides]))
    sheet.save(out / "atlas.png")
    write_player(out, guide, title=heading, subtitle=f"Ocean {version}   /   Field guide",
                 note="Selected encounters from the resident script. On the clock, species and timing vary.",
                 columns=3)
    print("Minified bytes", len(script.encode()), "SHA-256", sha256(script.encode()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=SOURCE.parent / "figures/ocean-depths")
    export(parser.parse_args().out)
