"""Offline 32 x 8 samples from the versioned resident scripts at 120 ms intervals.

The existing preview runners supply simulated clocks, fonts and media state.
All intermediate Berry draws run at 24 ms. This models pixels, not device FPS.
"""
from pathlib import Path

from PIL import Image

from moon_review import MoonPreview
from now_playing_review import MediaPreview
from ocean_preview import OceanPreview

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "ocean": ("ocean-v3.4.2.ax", "ocean-v3.5.ax"),
    "moon": ("weather/moon-panel-v2.6.ax", "weather/moon-panel-v2.7.ax"),
    "nowplaying": ("now_playing-v2.5.1.ax", "now_playing-v2.6.ax"),
}


def samples(name: str, *, revised: bool = True, count: int = 48) -> list[Image.Image]:
    """Sample the first manta visit, an illustrative waxing Moon or a short track."""
    source = (ROOT / SOURCES[name][int(revised)]).read_text(encoding="utf-8")
    frames = []
    if name == "ocean":
        ocean = OceanPreview(source)
        ocean.show()
        ocean.advance(11_520, frame_ms=24)
        for _ in range(count):
            ocean.advance(120, frame_ms=24)
            frames.append(ocean.image())
    elif name == "moon":
        moon = MoonPreview(source)
        moon.clock.hour = 18
        moon.page.loop()
        moon.phase(78)
        for _ in range(count):
            for _ in range(5):
                moon.step(24)
            frames.append(moon.image())
    else:
        media = MediaPreview(source)
        media.receive("ECHO", 14)
        media.page.on_show()
        for _ in range(count):
            for _ in range(5):
                image = media.draw_at(media.now + 24)
            frames.append(image)
    return frames
