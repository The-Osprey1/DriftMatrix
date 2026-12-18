"""Rendering, choreography, and lifecycle checks for the currents and reef releases."""
import base64
import json

from PIL import Image
import pytest

from ocean_atlas import build
from ocean_currents_review import BEAT, GUIDE, export
from ocean_currents_soak import CheckedPanel, SOURCE
from ocean_preview import OceanPreview
import ocean_reef_review as reef
from weather.minify_ax import minify

UPLOAD = minify(SOURCE.read_text(encoding="utf-8"))


@pytest.fixture(params=[SOURCE, reef.SOURCE], ids=["currents", "reef"])
def clock(monkeypatch, request):
    monkeypatch.setattr("ocean_preview.Screen", CheckedPanel)
    r = OceanPreview(minify(request.param.read_text(encoding="utf-8")))
    r.show()
    r.screen.clear()
    return r


def test_atlas_and_upload_size():
    assert SOURCE.read_text(encoding="utf-8") == build(SOURCE)
    assert "# @version 5.1" in UPLOAD and len(UPLOAD.encode()) <= 12288


@pytest.mark.parametrize("k", range(10))
def test_species_stroke_cycle_changes_speed_and_pose(clock, k):
    p = clock.page
    p.zone = k // 5
    for _ in range(100):
        p.enter(False)
        if p.kind == k:
            break
    assert p.kind == k
    p.turn = 0
    p.travel = p.span * p.speed
    p.beam = 11
    rates, poses = set(), set()
    for _ in range(70):
        clock.screen.clear()
        before = p.travel
        p.swim(40, 0)
        rates.add(p.travel - before)
        poses.add(tuple(clock.screen.px))
    assert min(rates) > 0 and max(rates) > min(rates)
    assert len(poses) > 5


@pytest.mark.parametrize("k", [0, 2, 5])
def test_turn_is_continuous_and_visitor_leaves_on_entry_side(clock, k):
    p = clock.page
    p.zone = k // 5
    p.kind, p.span = k, p.idx[k*17]
    p.side, p.speed, p.travel, p.turn = 1, 270, 0, 18
    p.beam = 12
    centers, changes = [], 0
    for _ in range(500):
        s = p.side
        p.swim(40, 0)
        if p.kind == -1:
            break
        changes += s != p.side
        x = p.travel//p.speed - p.span + p.span//2
        centers.append(x if p.side == 1 else 31-x)
    assert p.kind == -1 and changes == 1 and 17 <= max(centers) <= 19
    assert centers[-1] < 0
    assert max(abs(a-b) for a, b in zip(centers, centers[1:])) <= 2


@pytest.mark.parametrize("zone", [0, 1])
def test_school_reacts_and_reforms(clock, zone):
    p = clock.page
    p.zone = zone
    p.size, p.flow, p.pace = 7, 0, 155
    p.side, p.span, p.speed = 1, 12, 200
    p.school = 24 * p.pace

    def formation(mid):
        clock.screen.clear()
        p.travel = (mid + p.span//2) * p.speed
        p.shoal(0, 0)
        head = 0x77FFF1 if zone else 0xFFFACC
        return {(n % 32, n // 32) for n, c in enumerate(clock.screen.px) if c == head}

    before = formation(-8)
    near = formation(10)
    after = formation(40)
    assert len(before) == 7 and before == after
    assert near != before
    assert max(y for x, y in near) - min(y for x, y in near) > (
        max(y for x, y in before) - min(y for x, y in before))


def test_light_reaches_water_and_body_and_glow_surrounds_lure(clock):
    p = clock.page
    p.kind, p.span, p.turn, p.side = 0, p.idx[0], 0, 1
    p.travel = 21*p.speed
    p.light = 100

    def animal(beam, age):
        clock.screen.clear()
        p.beam, p.age = beam, age
        p.animal(0)
        return clock.image()

    assert sum(animal(12, 0).tobytes()) > sum(animal(30, 0).tobytes())
    p.kind, p.span = 7, p.idx[7*17]
    assert sum(animal(10, 1536).getpixel((22, 2))) > sum(animal(10, 0).getpixel((22, 2)))
    for c in (0x000010, 0xFF9123, 0xA124FF, 0xFFFFFF):
        for n in range(129):
            assert p.tint(c, n) == sum((((c >> s) & 255)*n//128) << s for s in (0, 8, 16))


@pytest.mark.parametrize("d", [0, 8])
def test_cloud_or_bloom_and_palette_interpolation(clock, d):
    p = clock.page
    p.mode, p.next = 0, 1
    p.tide = 20000
    p.surge = 6000
    p.water(d, 26000, 0)
    effect = clock.image().tobytes()
    p.surge = 30000
    p.water(d, 26000, 0)
    normal = clock.image().tobytes()
    assert sum(effect) < sum(normal) if d == 0 else sum(effect) > sum(normal)
    p.tide = 8192
    samples = []
    for _ in range(128):
        p.water(d, 26000, 64)
        samples.append(tuple(clock.screen.px))
    assert len(set(samples)) > 96
    assert p.mode == 1 and p.next != 1 and 36000 <= p.tide < 100000


def test_rotation_pauses_school_and_surge_and_depth_change(clock):
    p = clock.page
    clock.advance(3500)
    clock.shared.phase = "night"
    p.loop()
    clock.advance(680)
    assert 0 < p.depth < 8
    def state():
        return (p.age, p.travel, p.school, p.tide, p.surge, p.depth, p.light, p.seed)
    snapshot = state()
    clock.hide()
    clock.advance(600000, frame_ms=600000)
    clock.show()
    assert state() == snapshot
    clock.advance(1200)
    assert p.zone == 1 and p.depth == 8 and p.kind >= 5
    clock.shared.age_ms = 300000
    p.loop()
    clock.advance(1600)
    assert p.zone == p.depth == 0 and 0 <= p.kind < 5


@pytest.mark.parametrize("render,guide", [(export, GUIDE), (reef.export, reef.GUIDE)])
def test_gallery_and_gifs_match_every_panel_sample(tmp_path, render, guide):
    render(tmp_path)
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    clips, _ = json.JSONDecoder().raw_decode(html.split("const clips = ", 1)[1])
    for item, (name, *_) in zip(clips, guide, strict=True):
        sides = [base64.b64decode(d, validate=True) for d in item["data"]]
        assert item["step"] == BEAT and 0 < item["cue"] < item["beats"]
        with Image.open(tmp_path / (name + ".gif")) as gif:
            n = 0
            for i in range(gif.n_frames):
                gif.seek(i)
                count, rem = divmod(gif.info["duration"], BEAT)
                assert count and not rem
                frame = gif.convert("RGB")
                for rgb, x in zip(sides, (22, 462), strict=True):
                    panel = frame.crop((x, 50, x+416, 154))
                    pixels = panel.resize((32, 8), Image.Resampling.NEAREST).tobytes()
                    assert pixels*count == rgb[n*768:(n+count)*768]
                n += count
            assert n == item["beats"]
