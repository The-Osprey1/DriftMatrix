"""Show selected moments in Ocean 5.1. The resident draws every frame."""
import argparse
from pathlib import Path

from ocean_atlas import NAMES
from ocean_currents_soak import SOURCE
from ocean_depths_review import BEAT, export as write_gallery
from ocean_preview import OceanPreview

# Cue times are in sampled frames. Each pair shares a water mass.
GUIDE = [
    ("shafts", "Rays & lures", "Light", 0, 2, 7, 33,
     "Follow the sunlight across the tang and down to the sand. The angler’s lure lights the water around it."),
    ("school", "Split & regroup", "School", 2, 1, 6, 38,
     "Seven fish follow a leader. Watch the two wings fan out beside the turtle and jelly, then fold back together."),
    ("bank", "Bank & dart", "Motion", 1, 0, 5, 20,
     "The clownfish and lanternfish turn edge-on, change direction and swim back into the current."),
    ("tide", "Shifting water", "Light", 0, 1, 6, 48,
     "The lagoon warms to amber while the deep water turns violet. Each color change takes about eight seconds."),
    ("giants", "Glide & jet", "Rare", 3, 3, 8, 32,
     "A whale shark glides under a cloudy sky. The squid accelerates in short jets over a luminous ridge."),
    ("surge", "Cloud & bloom", "Rare", 0, 4, 9, 30,
     "A cloud briefly shades the reef. A wave of blue-green light travels across the deep water behind the oarfish."),
]


def simulate(script, key, mode, kind):
    r = OceanPreview(script)
    z = kind // 5
    r.hour = 20 if z else 12
    r.show()
    p = r.page
    for _ in range(100):
        if p.kind == kind:
            break
        p.enter(False)
    assert p.kind == kind
    p.side = -1 if z else 1
    p.mode = mode
    p.next = (mode + 1) % 4
    p.travel = (p.span - 5) * p.speed
    p.ms = 3400
    p.turn = 0
    p.school = -14000
    if key == "school":
        p.school, p.size, p.flow, p.pace = 100, 7, 1-z, 184
        p.travel = (p.span - 4) * p.speed
    elif key == "bank":
        p.turn = 21
        p.travel = (p.span + 1) * p.speed
    elif key == "tide":
        p.tide = 9200
    elif key == "surge":
        p.surge = 12000
        p.ms = 26000
        p.travel = (p.span - 13) * p.speed
    elif key == "giants":
        p.travel = (p.span - 10) * p.speed
    frames = []
    for _ in range(100 if key in ("tide", "surge") else 78):
        r.advance(BEAT, frame_ms=40)
        frames.append(r.image())
    return frames


def scenes(script):
    for key, title, category, mode, left, right, cue, note in GUIDE:
        sides = [simulate(script, key, mode, k) for k in (left, right)]
        labels = [NAMES[left], NAMES[right]]
        yield key, title, note, ["Shallows", "Twilight zone"], labels, sides, cue, category


def export(out):
    write_gallery(out, source=SOURCE, version="5.1", heading="Living currents", render=scenes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=SOURCE.parent / "figures/ocean-currents")
    export(parser.parse_args().out)
