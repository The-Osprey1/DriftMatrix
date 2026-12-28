import colorsys
import random
from io import BytesIO

import pytest

from drift_bridge import colours

pytest.importorskip("PIL")
from PIL import Image, ImageDraw  # noqa: E402

RED, GOLD, NAVY, TEAL = (200, 30, 40), (240, 180, 40), (12, 20, 70), (20, 140, 140)


def cover(back, *shapes, kind="PNG"):
    image = Image.new("RGB", (300, 300), back)
    draw = ImageDraw.Draw(image)
    for box, colour in shapes:
        draw.rectangle(box, fill=colour)
    out = BytesIO()
    image.save(out, kind, **({"quality": 60} if kind == "JPEG" else {}))
    return out.getvalue()


def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


def hue(text):
    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb(text)))[0] * 360


def apart(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def assert_good_light(pair):
    for one in pair:
        r, g, b = rgb(one)
        assert max(r, g, b) == 255, f"{one} is dim"
        assert max(r, g, b) - min(r, g, b) >= 130, f"{one} is nearly grey"
        assert 0.2126 * (r / 255) ** 2.2 + 0.7152 * (g / 255) ** 2.2 + 0.0722 * (b / 255) ** 2.2 > 0.19
    assert apart(hue(pair[0]), hue(pair[1])) >= 35, f"{pair} look alike"


COVERS = {
    "two bold colours": cover(RED, ((0, 0, 120, 300), GOLD)),
    "dark, with a small red mark": cover((8, 8, 10), ((130, 130, 165, 165), RED)),
    "one colour only": cover(TEAL),
    "nearly black blue": cover(NAVY, ((0, 0, 40, 40), (90, 90, 95))),
    "pure blue": cover((0, 0, 255)),
    "brown": cover((92, 64, 40), ((50, 50, 200, 200), (120, 90, 60))),
    "grey photograph with a gold name": cover((120, 120, 122), ((40, 250, 260, 280), GOLD), kind="JPEG"),
    "pale pink": cover((250, 205, 215), ((0, 0, 300, 60), (255, 255, 255))),
    "every shade of green": cover((20, 90, 30), ((0, 0, 150, 150), (60, 200, 80)), ((150, 0, 300, 80), (120, 220, 60))),
}


@pytest.mark.parametrize("name", COVERS)
def test_both_colours_are_light_on_dark_water(name):
    assert_good_light(colours.of_cover(COVERS[name]))


def test_the_colours_are_the_ones_on_the_cover():
    first, second = colours.of_cover(COVERS["two bold colours"])
    assert apart(hue(first), 356) < 12 and apart(hue(second), 42) < 12
    first, _ = colours.of_cover(COVERS["dark, with a small red mark"])
    assert apart(hue(first), 356) < 12


@pytest.mark.parametrize("name, picture", [
    ("black", cover((0, 0, 0))),
    ("white", cover((255, 255, 255))),
    ("a grey photograph", cover((90, 90, 90), ((0, 0, 150, 300), (190, 188, 186)), kind="JPEG")),
    ("not a picture", b"<html>no</html>"),
    ("nothing", b""),
])
def test_a_cover_without_colour_leaves_the_choice_to_the_display(name, picture):
    assert colours.of_cover(picture) is None


def test_see_through_parts_do_not_count():
    image = Image.new("RGBA", (100, 100), (0, 255, 0, 0))
    ImageDraw.Draw(image).rectangle((30, 30, 60, 60), fill=(200, 30, 40, 255))
    out = BytesIO()
    image.save(out, "PNG")
    first, _ = colours.of_cover(out.getvalue())
    assert apart(hue(first), 356) < 12


def test_any_picture_at_all_gives_good_light():
    dice = random.Random(7)
    found = 0
    for _ in range(300):
        centres = [tuple(dice.randrange(256) for _ in range(3)) for _ in range(dice.randint(1, 5))]
        dots = [tuple(min(255, max(0, c + dice.randint(-25, 25))) for c in dice.choice(centres)) for _ in range(400)]
        if pair := colours.pick(dots):
            found += 1
            assert_good_light(pair)
    assert found > 250
