import subprocess
import threading
from types import SimpleNamespace

import pytest

from drift_bridge.computer import Computer, read_graphics, steady


@pytest.mark.parametrize("text, expected", [
    ("43, 61\n", {"gpu": 43, "gpu_temp": 61}),
    ("0, 38\n97, 71\n", {"gpu": 97, "gpu_temp": 71}),
    ("12, [N/A]\n", {"gpu": 12}),
    ("[Not Supported], 50\n", {}),
    ("", {}),
    ("NVIDIA-SMI has failed because it could not communicate with the driver.", {}),
])
def test_graphics(text, expected):
    assert read_graphics(text) == expected


def test_a_wobble_is_not_news_but_a_slow_climb_is():
    first = {"type": "computer", "cpu": 20, "memory": 50}
    assert steady(None, first) is first
    assert steady(first, first | {"cpu": 22}) is first
    assert steady(first, first | {"cpu": 23}) is first
    assert steady(first, first | {"cpu": 24})["cpu"] == 24
    assert steady(first, first | {"gpu": 5}) == first | {"gpu": 5}


def test_this_very_computer_and_its_first_reading_counts():
    pytest.importorskip("psutil")
    done = threading.Event()
    busy = threading.Thread(target=lambda: [None for _ in iter(done.is_set, True)])
    busy.start()
    try:
        fact = Computer().read()["computer"]
    finally:
        done.set()
        busy.join()
    assert 0 < fact["cpu"] <= 100 and 0 < fact["memory"] <= 100


def test_a_graphics_driver_that_hangs_is_left_out(monkeypatch):
    pytest.importorskip("psutil")
    source = Computer()
    source._graphics = "nvidia-smi"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="50, 60"))
    assert source.read()["computer"]["gpu"] == 50

    def hang(*args, **kwargs):
        raise subprocess.TimeoutExpired("nvidia-smi", 5)

    monkeypatch.setattr(subprocess, "run", hang)
    assert "gpu" not in source.read()["computer"]
