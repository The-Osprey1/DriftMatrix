"""One durable desk countdown, with an opt-in hub service and a brief due cue.

The desktop writes a local schedule; only ReminderController contacts the panel.
Deadlines use wall time, continue through PC sleep, and expire ten minutes after
they are due. Nothing wakes the display or changes its brightness.
"""
from __future__ import annotations

import base64
from dataclasses import asdict, dataclass
import json
import logging
import math
import os
from pathlib import Path
import tempfile
import time
import uuid

from deferred_cue import DeferredCue
from focus_control import default_data_dir
from panel_client import MutationPriority
from panel_scene import encode_icon_gif, lane_payload
import visual_system as visual

APP_NAME = "deskreminder"
STATE_NAME = "desk_reminder.json"
REFRESH_SECONDS = 5
PAGE_DURATION_MS = 8_000
LIFETIME_MS = 30_000
DUE_WINDOW_SECONDS = 600


@dataclass(frozen=True)
class Reminder:
    id: str
    label: str
    created_at: float
    due_at: float

    def phase(self, now: float) -> str:
        if now < self.created_at:
            return "clock_changed"
        if now >= self.due_at + DUE_WINDOW_SECONDS:
            return "expired"
        return "due" if now >= self.due_at else "countdown"


def validate_label(label: str) -> str:
    if not isinstance(label, str):
        raise ValueError("Use a short label containing letters, numbers or spaces.")
    label = label.strip().upper()
    if not label or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -" for c in label):
        raise ValueError("Use a short label containing letters, numbers, spaces or a dash.")
    if visual.measure_text(label) > visual.LANE_WIDTH:
        raise ValueError("Label is too wide for the panel. Try TEA, WATER or BREAK.")
    return label


def atomic_json(path: Path, value: object) -> None:
    body = json.dumps(value, allow_nan=False, separators=(",", ":"))
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".reminder-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        # Windows refuses the swap while anything has the old file open.
        for attempt in range(6):
            try:
                os.replace(name, path)
                break
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.01 * (attempt + 1))
    finally:
        Path(name).unlink(missing_ok=True)


def schedule(path: Path, label: str, minutes: int, *, now: float | None = None) -> Reminder:
    label = validate_label(label)
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("Choose a whole number of minutes from 1 to 1440.")
    moment = time.time() if now is None else now
    if not math.isfinite(moment) or moment < 0:
        raise ValueError("The system clock is unavailable.")
    reminder = Reminder(str(uuid.uuid4()), label, moment, moment + minutes * 60)
    atomic_json(path, {"schema_version": 1, **asdict(reminder)})
    return reminder


def read_reminder(path: Path) -> Reminder | None:
    try:
        with path.open("rb") as handle:
            body = handle.read(4097)
    except FileNotFoundError:
        return None
    if len(body) > 4096:
        raise ValueError("Reminder file is too large.")
    try:
        value = json.loads(body)
        if not isinstance(value, dict) or type(value.get("schema_version")) is not int or value["schema_version"] != 1:
            raise ValueError()
        identifier = value["id"]
        if str(uuid.UUID(identifier)) != identifier:
            raise ValueError()
        label = validate_label(value["label"])
        created, due = value["created_at"], value["due_at"]
        if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in (created, due)):
            raise ValueError()
        if not 60 <= due - created <= 86400:
            raise ValueError()
        return Reminder(identifier, label, created, due)
    except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as error:
        raise ValueError("Saved reminder is invalid. Replace it or dismiss it.") from error


def render(reminder: Reminder, now: float, *, show_label: bool = False):
    frame = visual.new_frame()
    phase = reminder.phase(now)
    if phase not in {"countdown", "due"}:
        return frame
    remaining = max(0, math.ceil(reminder.due_at - now))
    # A narrower glass leaves breathing room around the icon. Four sand
    # positions move from the upper bulb into the lower bulb as time passes.
    # This is actual elapsed progress, not a decorative animation.
    icon = (
        "...G...", "..PHG..", ".PHHAS.", ".HGGAS.", ".GGGAS.", "PHGGAAS", "...A...",
    ) if phase == "due" else (
        ".PHHHA.", ".I...B.", "..I.B..", "...G...", "..I.B..", ".I...B.", ".HGGGA.",
    )
    colors = {
        "P": visual.PEARL, "I": visual.ICE, "B": (77, 166, 237),
        "H": (255, 231, 153), "G": visual.GOLD, "A": visual.AMBER, "S": (215, 82, 43),
    }
    for y, row in enumerate(icon):
        for x, bit in enumerate(row):
            if bit in colors:
                visual.put_pixel(frame, x, y, colors[bit])
    if phase == "countdown":
        ratio = min(1.0, remaining / (reminder.due_at - reminder.created_at))
        upper = math.ceil(4 * ratio)
        for x, y in ((3, 2), (3, 1), (2, 1), (4, 1))[:upper]:
            visual.put_pixel(frame, x, y, visual.GOLD)
        for x, y in ((3, 5), (2, 5), (4, 5), (3, 4))[:4 - upper]:
            visual.put_pixel(frame, x, y, visual.GOLD)
    timer = visual.format_remaining_time(remaining, show_seconds=False)
    # Calm glance: the time left in white with the reminder's name as a grey
    # label when both fit (TEA 5M); otherwise the page alternates between
    # them every ten seconds.  Once due, the name alone.  The meter drains
    # with the time left.
    if phase == "due":
        lane = visual.render_glance_lane(reminder.label)
    else:
        total = reminder.due_at - reminder.created_at
        fits = visual.glance_text_width(timer, reminder.label) <= visual.TEXT_BUDGET
        value, label = (timer, reminder.label) if fits else (
            (reminder.label, None) if show_label else (timer, None))
        lane = visual.render_glance_lane(value, label=label, meter=remaining / total, level="info")
    for y in range(8):
        frame[y][8] = visual.BLACK
        frame[y][9:] = lane[y][9:]
    return frame


def _due_bell_gif(frame: visual.Frame) -> bytes:
    """Swing the clapper and sweep a reflection across the lip in five poses."""
    # Same quiet endpoints as the Focus check, even on a decoder that repeats.
    frames = []
    for step, clapper in enumerate((3, 2, 3, 4, 3)):
        bell = [row[:8] for row in frame]
        if 0 < step < 4:
            bell[6][3] = visual.BLACK
            bell[6][clapper] = visual.AMBER
            bell[5][step * 2 - 1] = visual.PEARL
            if step == 2:
                bell[0][0] = bell[0][6] = visual.GOLD
                bell[1][0] = bell[1][6] = visual.AMBER
            else:
                bell[0][1 if step == 1 else 5] = visual.AMBER
        frames.append(bell)
    return encode_icon_gif(frames, 2 * visual.FRAME_BEAT_MS, loop=False)


def build_payload(reminder: Reminder, now: float, *, animated: bool = False) -> dict:
    frame = render(reminder, now, show_label=int((now - reminder.created_at) // 10) % 2 == 1)
    if animated and reminder.phase(now) == "due":
        return lane_payload(frame, _due_bell_gif(frame), duration_ms=PAGE_DURATION_MS, lifetime_ms=LIFETIME_MS)
    bitmap = bytes(channel for row in frame for pixel in row for channel in pixel)
    return {
        "draw": [["bitmap", 0, 0, 32, 8, base64.b64encode(bitmap).decode("ascii")]],
        "backgroundColor": "#000000", "durationMs": PAGE_DURATION_MS,
        "lifetimeMs": LIFETIME_MS, "lifetimeExpiry": "remove",
    }


class ReminderController:
    def __init__(self, panel, *, path: Path | None = None, clock=None, monotonic=None):
        self.panel = panel
        self.path = path if path is not None else default_data_dir() / STATE_NAME
        self.clock = clock or time.time
        self.monotonic = monotonic or time.monotonic
        self.present = False
        self.last_push = float("-inf")
        self.last_key = None
        self.announced = None
        self._due_id: str | None = None
        self._cue = DeferredCue(self.monotonic)
        self.failures = 0
        self.retry_at = 0.0
        self.delivery_status = None

    def tick(self):
        if self.monotonic() < self.retry_at:
            return "retry_wait"
        try:
            result = self._sync()
        except (OSError, RuntimeError) as error:
            self.failures += 1
            self.retry_at = self.monotonic() + min(60, 5 * 2 ** min(self.failures - 1, 4))
            if self.failures in (1, 3, 5) or self.failures % 12 == 0:
                logging.getLogger("awtrix.utility_hub.reminder").warning(
                    "Reminder panel request failed (%s); retrying with backoff", type(error).__name__)
            return "panel_unavailable"
        self.failures = 0
        self.retry_at = 0.0
        return result

    def _current_reminder(self) -> Reminder | None:
        try:
            return read_reminder(self.path)
        except (ValueError, OSError):
            return None  # Bad state must not leave stale content alive.

    def _sync(self):
        now = self.clock()
        reminder = self._current_reminder()
        phase = reminder.phase(now) if reminder else "absent"
        if phase != "due":
            self._cue.cancel()
        if phase not in {"countdown", "due"}:
            if self.present:
                self.panel.delete_pushed_app(APP_NAME)
                self.present = False
            self.last_key = None
            self.delivery_status = None
            return phase
        key = (reminder.id, phase)
        first_due = phase == "due" and self._due_id != reminder.id
        if first_due:
            # One chance per due reminder. Refreshes and repeated cooldowns
            # must not extend the original opportunity to take the foreground.
            self._due_id = reminder.id
            self._cue.start(reminder.due_at + DUE_WINDOW_SECONDS - now)
        if key != self.last_key or not 0 <= now - self.last_push < REFRESH_SECONDS:
            # Only animate a fresh deadline. Late wakeups, retries and ordinary
            # refreshes use the original still, with no added panel writes.
            static = build_payload(reminder, now)
            payload = static
            if first_due and now - reminder.due_at < REFRESH_SECONDS:
                payload = build_payload(reminder, now, animated=True)
            self.panel.push_app(APP_NAME, payload, static_payload=static)
            self.present, self.last_push, self.last_key = True, now, key
            self.delivery_status = {"id": reminder.id, "phase": phase, "sent_at": self.clock()}
        if self._cue.ready:
            # The desktop may have replaced or dismissed this during a push.
            if reminder != self._current_reminder() or reminder.phase(self.clock()) != "due":
                self._cue.cancel()
            elif self._cue.activate(self.panel, APP_NAME, priority=MutationPriority.FOCUS):
                self.announced = reminder.id
        return phase
