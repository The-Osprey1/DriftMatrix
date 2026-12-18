"""Offline side-by-side gallery of real 32x8 payloads and resident simulations.

Run with --before SOURCE_DIR to compare a trusted previous source tree.
No configuration, sensors, user data, hardware or external assets are needed.
"""
from __future__ import annotations

import argparse
import base64
from io import BytesIO
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent


def host_cases():
    """Exercise the same illustrative states on either side of the comparison."""
    import led_redesign_preview as leds
    import information_preview as info
    import commute_radar as commute
    import focus_sprint_preview as focus
    import github_sentinel as github
    import iss_watch
    import meeting_sentinel as meeting
    import network_sentinel_preview as net
    import notify_mirror as notify
    import quake_watch as quake
    import sky_watch as sky
    from weather import outfit_advice, outfit_cards, wx_pages as wx

    for key, title, group, payload in leds.examples():
        if key.startswith("aqi-") and key not in ("aqi-72", "aqi-175"):
            continue
        yield key, title, group, payload
    for key, title, group, payload, _ in info.samples():
        if key in ("cpu", "ram", "gpu", "combined", "focus-long", "calendar-alias",
                   "calendar-standup", "reminder-long", "reminder-rounded", "gaming-missing"):
            continue
        yield key, title, group, payload
    yield "done", "Focus · complete", "Focus", focus.build_payload(
        "focus_done_cue", remaining=0, total=1500, cycle=1)
    yield "forecast", "Aftershock forecast", "Earthquakes", quake.build_forecast_payload(5.0, 0.18)
    yield "iss", "ISS · visible pass", "Aircraft", iss_watch.build_payload(iss_watch.LookAngle(315, 42))
    for key, title, model, category, heading in (
        ("light", "Light plane", "C172", "A1", 90), ("jet", "Jet", "GLF6", "A2", 225)
    ):
        aircraft = sky.Aircraft("sample", "SAMPLE", model, category, 3500, heading, 1.5, 90)
        yield key, title, "Aircraft", sky.build_payload(aircraft)

    noon = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    end = noon + timedelta(hours=12)
    for key, title, scene in (
        ("sunset", "Sunset", wx.sunset_scene(noon, noon - timedelta(hours=6), noon + timedelta(hours=6))),
        ("wind", "Wind gusts", wx.wind_scene(37, True)),
        ("outlook", "Tomorrow", wx.forecast_scene("part", 74, 55, 20)),
    ):
        yield key, title, "Outlook", wx.build_payload(scene)
    for kind, label in (("heat", "HEAT"), ("fire", "FIRE"), ("flood", "FLOOD"), ("alert", "WARN")):
        scene = wx.PageScene("wxalert", "alert", kind, True, label, "bad", 0.5, 60_000)
        yield kind, label.title() + " alert", "Outlook", wx.build_payload(scene)
    for item in ("TEE", "LIGHT LAYER", "LIGHT JACKET", "COAT", "UMBRELLA", "GRIP BOOTS", "RAIN SHELL"):
        advice = outfit_advice.OutfitAdvice(end.date(), end, 40, 70, (item,), ())
        yield "wear-" + item.lower().replace(" ", "-"), item.title(), "Outfit", outfit_cards.build_verdict(advice, noon)

    for state in net.NetworkState:
        yield "net-" + state.value, state.value.upper(), "Network", net.build_payload(state, loss_percent=30)
    for traffic in commute.TrafficCondition:
        ride = commute.CommuteEstimate("WORK", {"clear": 25, "moderate": 32, "heavy": 49}[traffic.value], 25, traffic)
        yield "ride-" + traffic.value, "Commute · " + traffic.value, "Commute", commute.build_commute_payload(ride)
    for kind in ("mail", "chat", "bell"):
        rule = notify.AppRule("sample", kind.upper(), kind)
        yield kind, kind.title(), "Notifications", notify.build_payload(rule, 3)
    session = meeting.ActiveMicSession("Zoom", "z.exe", 100, 125)
    yield "meeting", "Microphone active", "Meetings", meeting.build_meeting_payload(session)
    for status, result in (("in_progress", None), ("completed", "success"), ("completed", "failure")):
        run = github.WorkflowRun("sample/repo", 120, status, result)
        yield "ci-" + (result or "running"), "Build · " + (result or "running"), "GitHub", github.build_ci_payload(run)
    report = github.PRRadarReport("sample/repo", 3, 1, 50 * 3600)
    yield "pr", "Pull requests", "GitHub", github.build_pr_payload(report)


def capture_host():
    import firmware_compat
    from information_preview import decode

    endpoint = "offline://motion-review"
    firmware_compat.observe_device(endpoint, {"version": "1.2.2"})
    result = {}
    for key, title, group, payload in host_cases():
        wire = firmware_compat.prepare_payload(endpoint, payload)
        # The forecast's second card uses all 32 columns. Every other example
        # keeps a dedicated black separator between the icon and the reading.
        if key == "forecast":
            with Image.open(BytesIO(base64.b64decode(wire["icon"].split(",")[-1]))) as gif:
                frames, durations = [], []
                for i in range(gif.n_frames):
                    gif.seek(i)
                    frames.append(gif.convert("RGB").tobytes().hex())
                    durations.append(gif.info["duration"])
                data = dict(frames=frames, durations=durations, loop=gif.info.get("loop") == 0,
                            bytes=len(json.dumps(wire).encode()))
        else:
            data = decode(wire)
        if data["bytes"] >= 2048:
            raise ValueError(f"{key} exceeds the host budget")
        result[key] = dict(title=title, group=group, frames=["".join(f) for f in data["frames"]],
                           durations=data["durations"], loop=data["loop"], size=data["bytes"])
    return result


def compare(before: Path):
    # Load the old builders in their own interpreter so imports cannot leak
    # into the current render. Both use the same fixtures and decoder.
    raw = subprocess.check_output([sys.executable, "-X", "utf8", str(Path(__file__).resolve()),
                                  "--capture-from", str(before.resolve())])
    old = json.loads(raw)
    new = capture_host()
    from resident_motion_preview import samples
    for key, title in (("ocean", "Ocean"), ("moon", "Moon"), ("nowplaying", "Now Playing")):
        for entries, revised in ((old, False), (new, True)):
            images = samples(key, revised=revised)
            entries[key] = dict(title=title, group="On the clock", frames=[im.tobytes().hex() for im in images],
                                durations=[120] * len(images), loop=True, size=None)
    return {key: {"before": old[key], "after": value} for key, value in new.items()}


def pixels_at(scene, ms):
    total = sum(scene["durations"])
    t = ms % total if scene["loop"] else min(ms, total - 1)
    for pixels, duration in zip(scene["frames"], scene["durations"]):
        if t < duration:
            return bytes.fromhex(pixels)
        t -= duration
    raise ValueError("Invalid timeline")


def export(pairs, out):
    """A compact contact sheet of enlarged LED pixels, sampled on the panel beat."""
    cards = [
        ("ocean", "Ocean"), ("moon", "Moon"), ("nowplaying", "Now Playing"),
        ("rain", "Weather Brief"), ("companion-idle", "Desk Companion"), ("gpu", "GPU activity"),
        ("focus-normal", "Focus"), ("helicopter", "Sky Watch"), ("gaming", "Game Mode"),
        ("sunset", "Sunset"), ("mail", "Mail"), ("iss", "ISS Watch"),
    ]
    def font(filename, size):
        path = Path("C:/Windows/Fonts") / filename
        return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default(size=size)

    plate = Image.new("RGB", (1112, 632), "#101217")
    pen = ImageDraw.Draw(plate)
    pen.text((28, 16), "DRIFTMATRIX", fill="#8df4cb", font=font("consolab.ttf", 21))
    pen.text((1082, 18), "32 × 8     /     MOTION STUDIES", anchor="ra", fill="#aeb7c5",
             font=font("consola.ttf", 16))
    pen.line((28, 53, 1083, 53), fill="#30363d")
    for i, (_, title) in enumerate(cards):
        x, y = 28 + i % 3 * 360, 69 + i // 3 * 138
        pen.text((x, y), title, font=font("seguisb.ttf", 18), fill="#edefef")
        pen.rounded_rectangle((x, y + 31, x + 335, y + 126), 8, fill="#040507")

    def board(ms):
        frame = plate.copy()
        draw = ImageDraw.Draw(frame)
        for i, (key, _) in enumerate(cards):
            pixels = pixels_at(pairs[key]["after"], ms)
            for led in range(256):
                x = 36 + i % 3 * 360 + led % 32 * 10
                y = 108 + i // 3 * 138 + led // 32 * 10
                rgb = tuple(pixels[led * 3:led * 3 + 3])
                draw.rounded_rectangle((x, y, x + 8, y + 8), 1,
                                       fill=rgb if any(rgb) else (15, 18, 23))
        return frame

    board(960).save(out / "overview.png")
    frames = [board(ms).convert("P", palette=Image.Palette.ADAPTIVE, colors=256)
              for ms in range(0, 5760, 120)]
    frames[0].save(out / "overview.gif", save_all=True, append_images=frames[1:],
                   duration=120, loop=0, disposal=1, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "figures" / "motion")
    parser.add_argument("--capture-from", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.capture_from:
        sys.path.insert(0, str(args.capture_from))
        print(json.dumps(capture_host()))
        return
    if not args.before:
        parser.error("--before requires the trusted baseline checkout")
    pairs = compare(args.before)
    args.out.mkdir(parents=True, exist_ok=True)
    data = json.dumps(pairs, separators=(",", ":")).replace("</", "<\\/")
    (args.out / "frames.json").write_text(data, encoding="utf-8")
    template = (ROOT / "motion_gallery.html").read_text(encoding="utf-8")
    (args.out / "index.html").write_text(template.replace("__PAIRS__", data), encoding="utf-8")
    export(pairs, args.out)
    print(len(pairs), "examples,", max(v["after"]["size"] or 0 for v in pairs.values()), "bytes max")
    print("Identical pixels", [k for k, p in pairs.items() if p["after"]["frames"] == p["before"]["frames"]])


if __name__ == "__main__":
    main()
