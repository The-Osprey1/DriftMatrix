"""Compare decoded cards and model the firmware's app transitions offline.

Use --before with a trusted checkout of the previous release. Only the global
transition is illustrative. Individual apps use actual encoded GIF timings or
the installed versions of the Berry residents in the local renderer.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
STEP = 40
START_MS = 960
VISIT_MS = 2880


def capture():
    # Imports after the checkout is selected keep the two builds isolated.
    import desk_reminder
    import firmware_compat
    import focus_sprint_preview as focus
    import github_sentinel as github
    from information_preview import decode
    import network_sentinel_preview as network
    import next_up_preview
    from rotation_policy import TARGET_SETTINGS
    from weather import aqi_brief_push as aqi

    when = datetime(2026, 12, 16, 16, tzinfo=timezone.utc)
    air = aqi.AQISnapshot(when, "UTC", 72, 12.0,
                          tuple(when + timedelta(hours=i) for i in range(1, 6)), (72,) * 5)
    reminder = desk_reminder.Reminder("sample", "TEA", 0, 60)
    due = {"animated": True} if hasattr(desk_reminder, "_due_bell_gif") else {}
    cases = {
        "air": aqi.build_payload(air),
        "next": next_up_preview.build_payload(title="Design review", minutes_until=45),
        "work": focus.build_payload("focus_running", remaining=1200, total=1500, cycle=1),
        "done": focus.build_payload("focus_done_cue", remaining=0, total=1500, cycle=1),
        "bell": desk_reminder.build_payload(reminder, 60, **due),
        "back": network.build_payload("recovery"),
        "pass": github.build_ci_payload(github.WorkflowRun("sample/repo", 1, "completed", "success")),
    }
    url = "offline://transitions"
    firmware_compat.observe_device(url, {"version": "1.2.2"})
    wire = {key: decode(firmware_compat.prepare_payload(url, payload)) for key, payload in cases.items()}
    return {"settings": TARGET_SETTINGS, "cards": wire}


def composite(outgoing: bytes, incoming: bytes, elapsed: int, settings: dict) -> bytes:
    """Model a full-frame move or a dip to black. No intermediate panel writes."""
    duration = settings["transitionDurationMs"]
    if elapsed < 0:
        return outgoing
    if elapsed >= duration:
        return incoming
    fraction = elapsed / duration
    if settings["transitionEffect"] == "Slide":
        cut = round(32 * fraction) * 3
        return b"".join(outgoing[i+cut:i+96] + incoming[i:i+cut] for i in range(0, 768, 96))
    if settings["transitionEffect"] == "Dim":
        gain = abs(1 - 2 * fraction)
        return bytes(round(c * gain) for c in (outgoing if fraction < 0.5 else incoming))
    raise ValueError("The preview needs a model for this transition")


def resident_frames(count):
    from moon_review import MoonPreview
    from ocean_moon_review import source
    from ocean_preview import OceanPreview

    sea = OceanPreview(source("Ocean", "4.0"))
    sea.show()
    sea.advance(11_280, frame_ms=STEP)
    moon = MoonPreview(source("Moon", "3.0"))
    moon.clock.hour = 18
    moon.page.loop()
    moon.phase(78)
    frames = {"sea": [], "moon": []}
    for _ in range(count):
        sea.advance(STEP, frame_ms=STEP)
        moon.step(STEP)
        frames["sea"].append(sea.image().tobytes())
        frames["moon"].append(moon.image().tobytes())
    return frames


def pixels(build, key, ms, residents):
    from information_preview import frame_at

    if key in residents:
        return residents[key][ms // STEP]
    return bytes.fromhex("".join(frame_at(build["cards"][key], ms)))


def clips(builds):
    transition_ms = max(b["settings"]["transitionDurationMs"] for b in builds)
    scenes = resident_frames((VISIT_MS + transition_ms) // STEP + 1)
    # Use the same origin for outgoing and incoming app clocks on both sides.
    for left, right, title, note in (
        ("sea", "moon", "Ocean to Moon", "The reef slides out as the Moon arrives. The incoming scene occupies every column the outgoing scene leaves."),
        ("moon", "air", "Moon to AQI", "The whole air quality card arrives together, including its number and meter."),
        ("next", "work", "Next Up to Focus", "The calendar hands off to the timer. Each app keeps its own visit length."),
    ):
        pairs = []
        for build in builds:
            frames = []
            # Rotate back with the same effect. The first scene straddles
            # the loop boundary, so its own clock must keep advancing there.
            for old, new in ((left, right), (right, left)):
                for ms in range(0, VISIT_MS, STEP):
                    age = ms - START_MS
                    if age >= transition_ms:
                        frames.append(pixels(build, new, age, scenes))
                    else:
                        frames.append(composite(pixels(build, old, VISIT_MS + age, scenes),
                                                pixels(build, new, max(0, age), scenes),
                                                age, build["settings"]))
            pairs.append(frames)
        labels = [f"{b['settings']['transitionEffect']} · {b['settings']['transitionDurationMs']} ms" for b in builds]
        yield left + "-" + right, "Rotation", title, note, labels, STEP, 30, pairs

    for key, name, title, cue, note in (
        ("next", "Next Up", "Calendar roll", 18, "Only the text rows move. Both cards hold for 2.16 seconds and the rail stays fixed."),
        ("done", "Focus", "Finish", 4, "A highlight travels along the checkmark and comes to rest. The reading stays still."),
        ("bell", "Reminder", "Due bell", 4, "A fresh deadline gets one short bell movement. Routine refreshes keep the still icon."),
        ("back", "Network", "Recovery", 8, "The arcs fill once and stay up, so the restored connection stays clear."),
        ("pass", "Build", "Success", 10, "The highlight traces the check once. A running build keeps its spinning gear."),
    ):
        pairs = [[pixels(build, key, ms, scenes)
                  for ms in range(0, 4800 if key == "next" else 2400, 120)] for build in builds]
        labels = [f"{name} · {build['cards'][key]['bytes']:,} B" for build in builds]
        yield key, name, title, note, labels, 120, cue, pairs


def export(before, out):
    from ocean_moon_review import font
    from panel_comparison import write_player

    out.mkdir(parents=True, exist_ok=True)
    baseline = json.loads(subprocess.check_output([
        sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--capture-from", str(before.resolve())]))
    records = []
    for key, app, title, note, labels, step, cue, pairs in clips((baseline, capture())):
        count = len(pairs[0])
        records.append(dict(app=app, title=title, note=note, labels=labels, beats=count,
                            cue=cue, step=step, data=[base64.b64encode(b"".join(side)).decode()
                                                       for side in pairs]))
        board = Image.new("RGB", (900, 210), "#0d1117")
        draw = ImageDraw.Draw(board)
        for x, caption, label in zip((22, 462), ("BASELINE", "PREVIEW"), labels):
            draw.text((x, 14), caption, font=font("consolab", 15),
                      fill="#a7b4c4" if x == 22 else "#8df5d4")
            draw.text((x+416, 12), label, anchor="ra", font=font("segoeuisb", 17), fill="#f1f4f7")
        draw.text((22, 170), title, font=font("segoeuisb", 17), fill="#eef3fa")
        draw.text((878, 175), "MODELED TRANSITION" if app == "Rotation" else "DECODED PAYLOAD",
                  anchor="ra", font=font("consola", 14), fill="#a7b4c4")
        frames = []
        for pair in zip(*pairs, strict=True):
            panel = board.copy()
            for x, rgb in zip((22, 462), pair):
                im = Image.frombytes("RGB", (32, 8), rgb)
                panel.paste(im.resize((416, 104), Image.Resampling.NEAREST), (x, 50))
            frames.append(panel)
        frames[cue].save(out / f"{key}.png")
        frames[0].save(out / f"{key}.gif", save_all=True, append_images=frames[1:],
                       duration=step, loop=0, disposal=1, optimize=False)
    write_player(out, records, title="Arrivals & exits", subtitle="DriftMatrix   /   Motion studies",
                 note="Rotation clips model short visits in both directions. Cards replay decoded GIFs with sample readings.",
                 columns=4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-from", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "figures/transitions")
    args = parser.parse_args()
    if args.capture_from:
        sys.path.insert(0, str(args.capture_from))
        print(json.dumps(capture()))
    elif args.before:
        export(args.before, args.out)
    else:
        parser.error("--before requires a trusted previous checkout")
