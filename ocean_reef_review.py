"""Render Ocean 5.2 with and without visitors, alongside the original 5.1 water."""
from argparse import ArgumentParser
from pathlib import Path

from ocean_atlas import NAMES
from ocean_currents_review import simulate
from ocean_currents_soak import SOURCE as PREVIOUS
from ocean_depths_review import BEAT, export as write_gallery
from ocean_preview import OceanPreview
from weather.minify_ax import minify

SOURCE = PREVIOUS.with_name("ocean-v5.2.ax")
GUIDE = [
    ("shallows", "Coral garden", 0, 0, 0, 31,
     "The same water clock runs on both sides. Look for the fan coral, blades of eelgrass and broken reflections along the surface."),
    ("twilight", "Rocky channel", 3, 5, 5, 39,
     "Ocean 5.1 traces a ridge and a light trail. In the new channel, plankton brighten individually above the rocks."),
    ("small", "Between visits", 1, 0, 5, 32,
     "Watch for a waving claw on the sand and a distant jelly rising through the channel. The larger visitors are hidden here."),
    ("bank", "Reef patrol", 0, 0, 5, 20,
     "The clownfish and lanternfish bank back toward the edges of the reef."),
    ("school", "Among the blades", 2, 1, 6, 36,
     "A turtle and a moon jelly pass through schools of small fish. Look for the taller eelgrass on the right of the shallows."),
    ("giants", "Open water", 3, 3, 8, 31,
     "The whale shark and giant squid cross the open space between the reef edges."),
]


def background(script, zone, mode, start, surge):
    """Only the resident's background pass. No changes to its drawing routines."""
    r = OceanPreview(script)
    r.hour = 20 if zone else 12
    r.show()
    p = r.page
    p.mode, p.next, p.tide, p.surge = mode, (mode+1) % 4, 30000, surge
    frames = []
    for _ in range(80):
        for _ in range(BEAT // 40):
            start += 40
            r.screen.clear()
            p.water(zone*8, start, 40)
        frames.append(r.image())
    return frames


def scenes(script):
    old = minify(PREVIOUS.read_text(encoding="utf-8"))
    for key, title, mode, left, right, cue, note in GUIDE:
        roles = ["Shallows", "Twilight zone"]
        if key in ("shallows", "twilight"):
            zone = left // 5
            labels = [roles[zone]] * 2
            roles = ["Ocean 5.1", "Ocean 5.2"]
            sides = [background(src, zone, mode, 3500, 11000 if zone else 30000)
                     for src in (old, script)]
            category = "Compare"
        elif key == "small":
            labels = ["Sand crab", "Distant jelly"]
            sides = [background(script, z, mode, 11300, 30000) for z in (0, 1)]
            category = "Details"
        else:
            labels = [NAMES[left], NAMES[right]]
            sides = [simulate(script, key, mode, k) for k in (left, right)]
            category = "Rare" if key == "giants" else "Swimmers"
        yield key, title, note, roles, labels, sides, cue, category


def export(out):
    write_gallery(out, source=SOURCE, version="5.2", heading="Reef & twilight", render=scenes)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=SOURCE.parent / "figures/ocean-reef")
    export(parser.parse_args().out)
