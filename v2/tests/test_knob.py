"""The Arduino knob: its count becomes clicks, whether a click counts one or two."""

import subprocess

import drive
import pytest


@pytest.fixture(scope="module")
def turn(tmp_path_factory):
    program = tmp_path_factory.mktemp("knob") / "clicks"
    words = [drive.CXX, *drive.FLAGS, *drive.CAREFUL, f"-I{drive.V2 / 'firmware' / 'main'}", drive.TESTS / "clicks.cpp", "-o", program]
    done = subprocess.run(words, capture_output=True, text=True)
    assert done.returncode == 0 and not done.stderr, done.stderr

    def turn(moves, per_click, start=0):
        """`moves` are clicks with a rest after each; the board is read every 15 ms."""
        t, count, lines, ends = 0.0, start, [f"0 {start}"], []
        for move in moves:
            for _ in range(abs(move) * per_click):
                t += 0.015
                count += 1 if move > 0 else -1
                lines.append(f"{t} {(count + 32768) % 65536 - 32768}")
            for _ in range(20):
                t += 0.015
                lines.append(f"{t} {(count + 32768) % 65536 - 32768}")
            ends.append(len(lines) - 1)
        out = subprocess.run([program], input="\n".join(lines), capture_output=True, text=True, check=True).stdout.split()
        steps = [int(n) for n in out]
        return [sum(steps[a:b]) for a, b in zip([0, *ends], ends)]
    return turn


def test_one_count_for_a_click(turn):
    moves = [1, 1, 3, -1, -2, 1, 5, -4, 1]
    assert turn(moves, 1) == moves


def test_two_counts_for_a_click(turn):
    assert turn([1, 1, 1, 1, -1, 3, -2], 2) == [2, 2, 2, 1, -1, 3, -2], "it needs three clicks to learn"


def test_a_wrong_guess_is_put_right(turn):
    heard = turn([2, 2, 2, 1, 1, -1, 2], 1)
    assert heard[-3:] == [1, -1, 2] and sum(heard) == 9


def test_the_count_wraps_around(turn):
    assert turn([1, 3, -5], 1, start=32766) == [1, 3, -5]


def test_old_turns_do_not_count(turn):
    assert turn([1], 1, start=-1234) == [1]
