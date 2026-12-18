"""Run uninterrupted hours of the minified Ocean scene on a checked panel."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from ocean_preview import OceanPreview, Screen
from weather.minify_ax import minify

SOURCE = Path(__file__).with_name("ocean-v5.1.ax")


class CheckedPanel(Screen):
    def clear(self):
        super().clear()
        self.calls = 0

    def pixel(self, x, y, color):
        assert 0 <= x < 32 and 0 <= y < 8 and 0 <= color <= 0xffffff
        self.calls += 1
        super().pixel(x, y, color)

    def line(self, x, y, x1, y1, color):
        assert 0 <= x <= x1 < 32 and 0 <= y == y1 < 8 and 0 <= color <= 0xffffff
        self.calls += 1
        for col in range(x, x1 + 1):
            super().pixel(col, y, color)


def soak(hour, seconds, source=SOURCE):
    from unittest.mock import patch
    script = minify(source.read_text(encoding="utf-8"))
    with patch("ocean_preview.Screen", CheckedPanel):
        r = OceanPreview(script)
    r.hour = hour
    r.show()
    p = r.page
    first = p.zone * 5
    visitors = Counter()
    seen = set()
    transitions = Counter()
    sizes = Counter()
    surge = turns = peak = 0
    light = [128, 0]
    prev = -1
    for tick in range(seconds * 5):
        old_mode, old_surge, old_school, old_turn = p.mode, p.surge, p.school, p.turn
        r.advance(200, frame_ms=200)
        assert 0 <= p.light <= 128 and p.zone * 5 == first and p.goal == p.depth
        assert p.kind == -1 or first <= p.kind < first + 5
        assert any(r.screen.px)
        if p.kind != prev and p.kind >= 0:
            visitors[p.kind] += 1
        prev = p.kind
        if old_mode != p.mode:
            transitions[f"{old_mode}>{p.mode}"] += 1
        if old_surge > 12000 >= p.surge:
            surge += 1
        if old_school <= 0 < p.school:
            sizes[p.size] += 1
        if old_turn > 0 > p.turn:
            turns += 1
        peak = max(peak, r.screen.calls)
        light = [min(light[0], p.light), max(light[1], p.light)]
        if tick % 5 == 0:
            seen.add(tuple(r.screen.px))
    assert p.ms == seconds * 1000 % 86400000
    if seconds >= 7200:
        assert len(transitions) == 12 and len(visitors) == 5 and len(sizes) == 3
        assert surge and turns and len(seen) > seconds * .99
    return dict(hour=hour, visible_seconds=seconds, simulated_frames=seconds*5,
                distinct_one_second_samples=len(seen), visitors=visitors, turns=turns,
                transitions=transitions, schools_by_size=sizes, surges=surge,
                light_range=light, peak_calls=peak, sha256=sha256(script.encode()).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--hour", type=int, choices=range(24), required=True)
    parser.add_argument("--seconds", type=int, default=14400)
    parser.add_argument("--source", type=Path, default=SOURCE.with_name("ocean-v5.2.ax"))
    args = parser.parse_args()
    print(json.dumps(soak(args.hour, args.seconds, args.source), indent=2))
