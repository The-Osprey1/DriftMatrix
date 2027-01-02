"""How busy this computer is."""

from __future__ import annotations

import shutil
import subprocess
import time

from drift_bridge import Missing

MOVED = 4  # points; the reading of a steady load wobbles by one or two


def read_graphics(text: str) -> dict[str, int]:
    """The busiest card in nvidia-smi's "43, 61" lines. A card that keeps a
    number to itself writes a word in its place."""
    best: dict[str, int] = {}
    for line in text.splitlines():
        load, _, heat = (part.strip() for part in line.partition(","))
        if load.isdigit() and int(load) >= best.get("gpu", 0):
            best = {"gpu": min(100, int(load))} | ({"gpu_temp": int(heat)} if heat.isdigit() else {})
    return best


def steady(before: dict | None, now: dict) -> dict:
    """The fact as it was, until a number has really moved. Measured from what
    was last said, so a slow climb cannot go unnoticed."""
    if before and before.keys() == now.keys() and all(
            abs(now[k] - before[k]) < MOVED for k in now if k != "type"):
        return before
    return now


class Computer:
    every = 5.0
    tells = ("computer",)

    def __init__(self) -> None:
        try:
            import psutil
        except ImportError:
            raise Missing("How busy the computer is needs one package: pip install psutil") from None
        self._psutil = psutil
        self._psutil.cpu_percent()  # counts from here, and needs a moment to count
        time.sleep(0.5)
        self._graphics = shutil.which("nvidia-smi")  # comes with NVIDIA's driver
        self._said: dict | None = None

    def read(self) -> dict[str, dict | None]:
        now = {"type": "computer", "cpu": min(100, round(self._psutil.cpu_percent())),
               "memory": round(self._psutil.virtual_memory().percent)} | self._ask_graphics()
        self._said = steady(self._said, now)
        return {"computer": self._said}

    def _ask_graphics(self) -> dict[str, int]:
        if not self._graphics:
            return {}
        try:
            answer = subprocess.run(
                [self._graphics, "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # no black window every five seconds
        except (OSError, subprocess.SubprocessError):
            return {}
        return read_graphics(answer.stdout)
