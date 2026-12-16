"""Cross-check the comparison player against actual simulated scene output."""

import base64
import hashlib
import json

from PIL import Image

from ocean_moon_review import BEAT, CLIPS, VERSIONS, capture, export, source


def test_comparison_begins_with_the_installed_scripts():
    assert hashlib.sha256(source("Ocean", "3.5.1").encode()).hexdigest() == (
        "28d5c9bbf146053296e5811c98bea237d3e6101772195dfd0973fed15141f6c7")
    assert hashlib.sha256(source("Moon", "2.7.1").encode()).hexdigest() == (
        "69d6a00af8eebda2478c600c717fa17d1b6d1c6148261c6128a70285536a32c3")
    for clip in CLIPS:
        assert 0 <= clip.cue < clip.beats
        for version in VERSIONS[clip.app]:
            assert f"# @version {version}\n" in source(clip.app, version)


def test_first_breath_highlight_has_visible_spray_without_a_forced_visitor():
    clip = CLIPS[0]
    timeline = list(capture(clip, source("Ocean", "4.0")))
    droplets = [sum(im.getpixel((x, 0)) == (255, 255, 255) for x in range(32))
                for im in timeline]
    assert droplets[0] == droplets[-1] == 0
    assert droplets[clip.cue] == 2


def test_player_embeds_lossless_synchronized_frames_and_gif_matches_timing(tmp_path):
    clip = next(clip for clip in CLIPS if clip.title == "Satellite")
    export(tmp_path, (clip,))
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "__CLIPS__" not in html
    record, = json.JSONDecoder().raw_decode(html.split("const clips = ", 1)[1])[0]
    assert record["beats"] == clip.beats and record["step"] == BEAT
    assert record["versions"] == list(VERSIONS[clip.app])
    assert record["data"][0] != record["data"][1]
    for version, data, digest in zip(record["versions"], record["data"], record["hashes"], strict=True):
        script = source(clip.app, version)
        assert digest == hashlib.sha256(script.encode()).hexdigest()
        rgb = base64.b64decode(data, validate=True)
        assert len(rgb) == 32 * 8 * 3 * clip.beats
        assert rgb == b"".join(frame.tobytes() for frame in capture(clip, script))
    with Image.open(tmp_path / "satellite.gif") as gif:
        total = 0
        for i in range(gif.n_frames):
            gif.seek(i)
            total += gif.info["duration"]
        assert total == BEAT * clip.beats
