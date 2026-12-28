"""Rough treatment, with programs that stop at the first bad memory access."""

import subprocess

import drive
import pytest


def run(program, *words):
    done = subprocess.run([program, *map(str, words)], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, (done.stderr or done.stdout)[-3000:]
    return done.stdout


def test_broken_texts_change_nothing(careful):
    answers = [drive.DATA / f"{name}.json" for name in ("forecast", "air", "alerts", "quakes", "tides")]
    assert "believed" in run(careful / "fuzz", 40000, *answers)


@pytest.mark.parametrize("seed", range(6))
def test_days_of_random_life(careful, seed):
    assert "hours" in run(careful / "soak", 24, seed)
