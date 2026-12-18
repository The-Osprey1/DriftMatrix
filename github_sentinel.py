"""GitHub CI/CD & PR Radar Sentinel for AWTRIX.

Monitors GitHub Actions workflow runs and open Pull Requests awaiting review.
Displays 8x8 status emblems (spinning gear for in-progress builds, green branch
for pass, flashing red cross on failure, and Octocat with amber/red notification
pips for pending PR reviews) along with a 23x8 data lane.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from io import BytesIO
import json
import logging
import os
import time
from typing import Any, Callable, Sequence

from PIL import Image

from panel_scene import encode_icon_gif
from visual_system import (
    glance_text_width,
    render_glance_lane,
    AMBER,
    BLACK,
    CORAL,
    EMERALD,
    MINT,
    FONT_3X5,
    cycle_length,
    GOLD,
    ICE,
    PEARL,
    RED_HOT,
    TRACK,
    draw_lane_rail,
)
from http_identity import USER_AGENT

try:
    import requests
except ImportError:
    requests = None


RGB = tuple[int, int, int]
Frame = list[list[RGB]]

WIDTH = 32
HEIGHT = 8
ICON_WIDTH = 8
ICON_HEIGHT = 8
GUTTER_X = 8
LANE_X0 = 9
LANE_WIDTH = 23
LANE_HEIGHT = 8

APP_NAME = "ghsentinel"
FRAME_BEAT_MS = 120
PAGE_DURATION_MS = 7_000
LIFETIME_MS = 60_000
ICON_MAX_BYTES = 1_024
PAYLOAD_MAX_BYTES = 2_048

# Colours come from visual_system.  A locally redeclared TRACK here had
# already drifted one shade from the shared one; a duplicated palette is a
# divergence waiting to happen, so there is no longer a second copy to drift.

# The 3x5 font is shared, not copied.  Four divergent copies of this dict
# existed and had already drifted -- the same "1"/"I" correction had to be
# applied three separate times.  visual_system is the single source; its
# glyph set is a strict superset of what this module used.
#
# One consequence, accepted deliberately: visual_system's "W" is 5px, so
# "W PASS" measures 23px against the 21px budget and _fit_label degrades it
# to bare "PASS".  A W-initial repo therefore shows no prefix rather than a
# 3px W that is one pixel from "H" and reads as the wrong letter.


@dataclass(frozen=True)
class WorkflowRun:
    repo: str
    run_number: int
    status: str  # "completed", "in_progress", "queued"
    conclusion: str | None  # "success", "failure", "cancelled", etc.
    branch: str = "main"
    run_id: int | None = None
    attempt: int = 1


@dataclass(frozen=True)
class PRRadarReport:
    repo: str
    open_prs: int
    review_requested: int
    oldest_waiting_seconds: float = 0.0


def new_frame() -> Frame:
    return [[BLACK for _ in range(WIDTH)] for _ in range(HEIGHT)]


def put_pixel(frame: Frame, x: int, y: int, color: RGB) -> None:
    if 0 <= x < WIDTH and 0 <= y < HEIGHT:
        frame[y][x] = color


def draw_text(frame: Frame, text: str, x0: int, y0: int, color: RGB) -> int:
    x = x0
    for idx, char in enumerate(text):
        glyph = FONT_3X5.get(char.upper(), FONT_3X5[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    put_pixel(frame, x + gx, y0 + gy, color)
        x += len(glyph[0])
        if idx < len(text) - 1:
            x += 1
    return x - x0


def text_width(text: str) -> int:
    glyphs = [FONT_3X5.get(c.upper(), FONT_3X5[" "]) for c in text]
    return sum(len(g[0]) for g in glyphs) + max(0, len(glyphs) - 1)


# ---------------------------------------------------------------- Icons

def draw_ci_pass_icon(frame: Frame, phase: int) -> None:
    """A connected checkmark, with one glint tracing its upper edge."""
    stroke = ((1, 3), (2, 4), (3, 5), (4, 4), (5, 3), (6, 2))
    for i, (x, y) in enumerate(stroke):
        put_pixel(frame, x, y, PEARL if i == phase % 7 - 1 else MINT)
        put_pixel(frame, x, y + 1, EMERALD)


def draw_ci_fail_icon(frame: Frame, phase: int) -> None:
    """A stable red cross. Only the four tips breathe, then tuck in."""
    beat = phase % 6
    for i in range(2, 6):
        for x in (i, 7 - i):
            put_pixel(frame, x, i, CORAL if i < 4 else RED_HOT)
    # Full cross at rest and in static fallback. Contract once per loop.
    tip = (RED_HOT, CORAL, (207, 38, 70), BLACK, (207, 38, 70), CORAL)[beat]
    for x in (1, 6):
        for y in (1, 6):
            put_pixel(frame, x, y, tip)


def draw_ci_gear_icon(frame: Frame, phase: int) -> None:
    """Four adjacent poses per quarter turn with a fixed square spindle."""
    for y, span in enumerate((0, 1, 2, 3, 3, 2, 1, 0)):
        for x in range(4 - span, 4 + span):
            if x in (3, 4) and y in (3, 4):
                continue
            put_pixel(frame, x, y, GOLD if x + y < 7 else AMBER)
    # Each tooth stays edge-connected to the shroud, including the seam.
    x, y = ((3, 0), (4, 0), (5, 1), (6, 2))[phase % 4]
    for _ in range(4):
        put_pixel(frame, x, y, PEARL if x + y <= 6 else GOLD)
        x, y = 7 - y, x


def draw_octocat_pr_icon(frame: Frame, phase: int, oldest_waiting_seconds: float = 0.0) -> None:
    """8x8 Octocat silhouette with dynamic notification badge."""
    # The fixed cat silhouette stays cool against the warm age badge.
    for y, row in enumerate((
        "........", ".P...I..", ".PPPPI..", "PP.P.II.", "PPP.III.",
        ".IIIII..", ".I.I.I..", "........",
    )):
        for x, pixel in enumerate(row):
            if pixel != ".":
                put_pixel(frame, x, y, PEARL if pixel == "P" else ICE)

    # Notification badge at top right (6..7, 0..1)
    # Age survives the one-bit filter by footprint. A glint moves round
    # the overdue badge without suppressing any part of that footprint.
    if oldest_waiting_seconds >= 48 * 3600:
        for i, (x, y) in enumerate(((6, 0), (7, 0), (7, 1), (6, 1))):
            put_pixel(frame, x, y, GOLD if i == phase % 4 else RED_HOT)
    elif oldest_waiting_seconds >= 24 * 3600:
        put_pixel(frame, 6, 0, GOLD)
        put_pixel(frame, 7, 0, AMBER)
        put_pixel(frame, 7, 1, AMBER)
    elif oldest_waiting_seconds > 0:
        put_pixel(frame, 7, 0, ICE)


def build_icon_gif(
    draw_fn: Callable[[Frame, int], None],
    frame_count: int = 4,
    animated: bool = True,
) -> bytes:
    """Create a validated 8x8 GIF on 120ms beat."""
    count = frame_count if animated else 1
    frames = []
    for phase in range(count):
        f = new_frame()
        draw_fn(f, phase)
        frames.append(f)

    count = cycle_length(frames)
    images: list[Image.Image] = []
    for f in frames[:count]:
        img = Image.new("RGB", (ICON_WIDTH, ICON_HEIGHT), BLACK)
        img.putdata([f[y][x] for y in range(ICON_HEIGHT) for x in range(ICON_WIDTH)])
        images.append(img)

    stream = BytesIO()
    if animated and count > 1:
        images[0].save(
            stream,
            format="GIF",
            save_all=True,
            append_images=images[1:],
            duration=[FRAME_BEAT_MS] * count,
            loop=0,
            disposal=1,
            optimize=False,
        )
    else:
        images[0].save(stream, format="GIF", optimize=True)

    data = stream.getvalue()
    validate_icon_gif(data)
    return data


def validate_icon_gif(data: bytes) -> None:
    if len(data) > ICON_MAX_BYTES:
        raise ValueError(f"Icon is {len(data)} bytes; limit is {ICON_MAX_BYTES}")
    if not data.startswith((b"GIF87a", b"GIF89a")):
        raise ValueError("Not a valid GIF")
    with Image.open(BytesIO(data)) as img:
        if img.size != (ICON_WIDTH, ICON_HEIGHT):
            raise ValueError(f"Icon size {img.size} is not (8, 8)")
        if "transparency" in img.info:
            raise ValueError("Icon must be fully opaque")
        for idx in range(img.n_frames):
            img.seek(idx)
            dur = int(img.info.get("duration", 0))
            if dur and dur % FRAME_BEAT_MS != 0:
                raise ValueError(f"Frame {idx} duration {dur}ms is off {FRAME_BEAT_MS}ms beat")


# ---------------------------------------------------------------- Data Lanes

def _fit_label(prefix: str, value: str) -> str:
    """Keep the repo prefix only while it leaves the value uncrowded.

    The lane is 23px and the value is the information, so the prefix degrades
    to its initial and then disappears rather than pushing the value out.
    """
    for candidate in (f"{prefix} {value}", f"{prefix[:1]} {value}", value):
        if text_width(candidate) <= LANE_WIDTH - 2:
            return candidate

    # The bare value can still overrun, and returning it unchecked was a real
    # defect: run_number comes straight from the GitHub API unfiltered, and
    # "#100000" measures 27px.  render_ci_lane_frame centres with
    # (LANE_WIDTH - width) // 2, which goes negative past 21px, so the label
    # started at x=7 -- seven glyph pixels clamped off the panel AND the
    # mandatory black gutter at column 8 lit on rows 2 and 4.
    #
    # Trimming is lossy for a run number, so this is a last resort the three
    # candidates above are meant to avoid; it exists so the geometry invariant
    # can never be broken by an input nobody anticipated.
    trimmed = value
    while trimmed and text_width(trimmed) > LANE_WIDTH - 2:
        trimmed = trimmed[:-1]
    return trimmed


def _ci_status_text(run: WorkflowRun) -> str:
    if run.status == "completed":
        return "PASS" if run.conclusion == "success" else "FAIL"
    # run_number is unbounded (it comes straight from the API), and a
    # truncated number is worse than no number; the gear icon already says
    # "in progress", so fall back to a marker that cannot be misread.
    text = f"#{run.run_number}"
    return text if text_width(text) <= LANE_WIDTH - 6 else "RUN"


def _repo_initial(repo: str) -> str:
    return repo.split("/")[-1][:1].upper() or "?"


def render_ci_lane_frame(run: WorkflowRun) -> Frame:
    """Calm glance: the repo's initial as a grey label, the result in white.

    Several repos share one slot, so the initial stays; the pass/fail colour
    now lives only in the icon (tick, cross or gear).  No scale, so the meter
    row is a plain line.
    """
    return render_glance_lane(_ci_status_text(run), label=_repo_initial(run.repo))


PR_AGE_SCALE_SECONDS = 72 * 3600


def render_pr_lane_frame(report: PRRadarReport) -> Frame:
    """Calm glance: repo initial, then open PR count; the meter is how long
    the oldest one has waited, out of three days."""
    age = report.oldest_waiting_seconds
    level = "good" if age < 24 * 3600 else "fair" if age < 48 * 3600 else "bad"
    value = f"{report.open_prs} PR"
    if glance_text_width(value) > LANE_WIDTH:
        value = str(report.open_prs)  # a huge count keeps its digits, loses "PR"
    return render_glance_lane(value, label=_repo_initial(report.repo),
                              meter=age / PR_AGE_SCALE_SECONDS, level=level)


def lane_bitmap_b64(frame: Frame) -> str:
    raw = bytes(
        channel
        for y in range(HEIGHT)
        for x in range(LANE_X0, LANE_X0 + LANE_WIDTH)
        for channel in frame[y][x]
    )
    return base64.b64encode(raw).decode("ascii")


def build_ci_payload(run: WorkflowRun, animated: bool = True) -> dict:
    if run.status == "completed":
        if run.conclusion == "success":
            # One pass of the highlight, landing on the still checkmark.
            frames = [new_frame() for _ in range(8 if animated else 1)]
            for phase, frame in enumerate(frames):
                draw_ci_pass_icon(frame, phase)
            icon = encode_icon_gif(frames, loop=False)
            validate_icon_gif(icon)
        else:
            icon = build_icon_gif(draw_ci_fail_icon, frame_count=6, animated=animated)
    else:
        icon = build_icon_gif(draw_ci_gear_icon, frame_count=4, animated=animated)

    frame = render_ci_lane_frame(run)
    lane_b64 = lane_bitmap_b64(frame)

    payload = {
        "icon": base64.b64encode(icon).decode("ascii"),
        "iconMode": "fixed",
        "iconOffsetX": 0,
        "draw": [["bitmap", LANE_X0, 0, LANE_WIDTH, LANE_HEIGHT, lane_b64]],
        "backgroundColor": "#000000",
        "durationMs": PAGE_DURATION_MS,
        "lifetimeMs": LIFETIME_MS,
        "lifetimeExpiry": "remove",
    }
    raw_json = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    if len(raw_json) >= PAYLOAD_MAX_BYTES:
        raise ValueError("CI payload exceeded 2KB safety budget")
    return payload


def build_pr_payload(report: PRRadarReport, animated: bool = True) -> dict:
    def draw_fn(f: Frame, phase: int) -> None:
        draw_octocat_pr_icon(f, phase, report.oldest_waiting_seconds)

    frame_count = 4 if report.oldest_waiting_seconds >= 48 * 3600 else 1
    icon = build_icon_gif(draw_fn, frame_count=frame_count, animated=animated)
    frame = render_pr_lane_frame(report)
    lane_b64 = lane_bitmap_b64(frame)

    payload = {
        "icon": base64.b64encode(icon).decode("ascii"),
        "iconMode": "fixed",
        "iconOffsetX": 0,
        "draw": [["bitmap", LANE_X0, 0, LANE_WIDTH, LANE_HEIGHT, lane_b64]],
        "backgroundColor": "#000000",
        "durationMs": PAGE_DURATION_MS,
        "lifetimeMs": LIFETIME_MS,
        "lifetimeExpiry": "remove",
    }
    raw_json = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    if len(raw_json) >= PAYLOAD_MAX_BYTES:
        raise ValueError("PR payload exceeded 2KB safety budget")
    return payload


# ---------------------------------------------------------------- API Client

class GitHubClient:
    """Lightweight GitHub API client fetching workflow runs and PR counts."""

    def __init__(self, token: str | None = None, timeout: float = 5.0) -> None:
        self.token = token or os.environ.get("GITHUB_TOKEN")
        self.timeout = float(timeout)

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def fetch_latest_run(self, repo: str) -> WorkflowRun | None:
        if requests is None:
            return None
        url = f"https://api.github.com/repos/{repo}/actions/runs?per_page=1"
        try:
            resp = requests.get(url, headers=self._headers(), timeout=self.timeout)
            if resp.status_code != 200:
                return None
            data = resp.json()
            runs = data.get("workflow_runs", [])
            if not runs:
                return None
            run = runs[0]
            return WorkflowRun(
                repo=repo,
                run_number=int(run.get("run_number", 0)),
                status=str(run.get("status", "completed")),
                conclusion=run.get("conclusion"),
                branch=str(run.get("head_branch", "main")),
                run_id=run.get("id"),
                attempt=run.get("run_attempt", 1),
            )
        except Exception:
            return None

    def fetch_pr_radar(self, repo: str) -> PRRadarReport | None:
        if requests is None:
            return None
        url = f"https://api.github.com/repos/{repo}/pulls?state=open&per_page=10"
        try:
            resp = requests.get(url, headers=self._headers(), timeout=self.timeout)
            if resp.status_code != 200:
                return None
            prs = resp.json()
            if not isinstance(prs, list):
                return None
            now = time.time()
            oldest_age = 0.0
            for pr in prs:
                created_at_str = pr.get("created_at")
                if created_at_str:
                    try:
                        # Simple ISO timestamp conversion
                        import datetime
                        dt = datetime.datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
                        age = max(0.0, now - dt.timestamp())
                        if age > oldest_age:
                            oldest_age = age
                    except Exception:
                        pass
            return PRRadarReport(
                repo=repo,
                open_prs=len(prs),
                review_requested=0,
                oldest_waiting_seconds=oldest_age,
            )
        except Exception:
            return None


# ---------------------------------------------------------------- Controller

@dataclass(frozen=True)
class GitHubConfig:
    enabled: bool = True
    repos: tuple[str, ...] = ()
    token: str | None = None
    poll_interval_seconds: float = 60.0
    pr_radar_enabled: bool = True


@dataclass(frozen=True)
class GitHubTick:
    pushed: bool = False
    active_repo: str | None = None
    has_failure: bool = False


class GitHubSentinelController:
    """Rotates CI/CD and PR Radar status onto the AWTRIX panel."""

    def __init__(
        self,
        panel: Any,
        config: GitHubConfig,
        *,
        client: GitHubClient | None = None,
        clock: Any | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.panel = panel
        self.config = config
        self.client = client or GitHubClient(token=config.token)
        self.clock = clock or time
        self.logger = logger or logging.getLogger("awtrix.utility_hub.github")
        self.last_poll_at: float | None = None
        self.latest_runs: dict[str, WorkflowRun] = {}
        self.latest_prs: dict[str, PRRadarReport] = {}
        self.repo_index = 0
        self._last_push_at: float | None = None
        self._shown: WorkflowRun | None = None
        self._generation = None
        self._last_failure: dict[str, WorkflowRun] = {}

    def poll(self) -> None:
        if not self.config.repos:
            return
        for repo in self.config.repos:
            run = self.client.fetch_latest_run(repo)
            if run:
                self.latest_runs[repo] = run
            if self.config.pr_radar_enabled:
                radar = self.client.fetch_pr_radar(repo)
                if radar:
                    self.latest_prs[repo] = radar

    def tick(self) -> GitHubTick:
        if not self.config.enabled or not self.config.repos:
            return GitHubTick(pushed=False)

        now = getattr(self.clock, "monotonic", time.monotonic)()

        if self.last_poll_at is None or (now - self.last_poll_at) >= self.config.poll_interval_seconds:
            self.poll()
            self.last_poll_at = now

        repos = [repo for repo in self.config.repos if repo in self.latest_runs]
        if not repos:
            return GitHubTick(pushed=False)

        # Keep status current even when the page needs no refresh.
        has_failure = any(
            run.status == "completed" and run.conclusion == "failure"
            for run in self.latest_runs.values()
        )

        generation = getattr(self.panel, "reboot_generation", 0)
        if self._shown is not None and self._last_push_at is not None and generation == self._generation:
            age = now - self._last_push_at
            # A fast Hub tick must not replace the current repo mid-visit.
            refresh = LIFETIME_MS / 2000 if len(repos) == 1 else PAGE_DURATION_MS / 1000
            if age < refresh and self.latest_runs.get(self._shown.repo) == self._shown:
                return GitHubTick(active_repo=self._shown.repo, has_failure=has_failure)

        repo = repos[self.repo_index % len(repos)]
        self.repo_index += 1
        pushed = False
        run = self.latest_runs[repo]
        payload = build_ci_payload(run, animated=True)
        try:
            self.panel.push_app(APP_NAME, payload)
        except Exception as err:
            self.logger.warning("Failed to push GitHub CI status: %s", err)
        else:
            pushed = True
            self._last_push_at, self._shown, self._generation = now, run, generation
            # One chance per failed attempt, including when busy or quiet.
            if (run.status == "completed" and run.conclusion == "failure"
                    and self._last_failure.get(repo) != run):
                self._last_failure[repo] = run
                try:
                    self.panel.activate_app(APP_NAME)
                except Exception as err:
                    self.logger.warning("Failed to activate GitHub CI status: %s", err)

        return GitHubTick(pushed=pushed, active_repo=repo, has_failure=has_failure)
