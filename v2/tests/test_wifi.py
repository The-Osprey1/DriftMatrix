"""The firmware's own Wi-Fi code, with a made-up radio."""

import json
import subprocess

import drive
import pytest

MAIN = drive.V2 / "firmware" / "main"
RADIO = drive.TESTS / "radio"
HOURS = 3600


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    folder = tmp_path_factory.mktemp("wifi")
    for name in ("log", "netif", "random", "timer", "wifi"):
        (folder / f"esp_{name}.h").write_text('#include "radio.h"\n')
    (folder / "sdkconfig.h").write_text("")  # no choice made: the usual panels
    program = folder / "wifi_life"
    includes = [f"-I{p}" for p in (folder, RADIO, MAIN, drive.V2 / "core" / "include")]
    # strlcpy is in the device's C library, and in Linux's only since 2023.
    words = [drive.CXX, *drive.FLAGS, "-Wno-missing-field-initializers", "-include", str(RADIO / "strlcpy.h"), *includes]
    done = subprocess.run([*words, MAIN / "wifi.cpp", RADIO / "wifi_life.cpp", "-o", program], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-3000:]

    def live(*words):
        done = subprocess.run([program, *map(str, words)], capture_output=True, text=True, check=True, timeout=60)
        return [json.loads(line) for line in done.stdout.splitlines()]
    return live


@pytest.mark.parametrize("reason", [1, 2, 8, 15, 200, 201])
def test_it_comes_back_whatever_the_router_says(live, reason):
    before, after = live("known", "wait", 60, "say", "drop", reason, "wait", 120, "say")
    assert before["in"] and after["in"] and after["believes"]


def test_a_router_that_is_off_all_night(live):
    during, after = live("known", "wait", 60, "off", "wait", 9 * HOURS, "say", "on", "wait", 120, "say")
    assert not during["believes"] and not during["own"], "it never falls back to setup by itself"
    assert during["connects"] < 700, "about once a minute"
    assert after["in"]


def test_a_drop_while_it_says_goodbye(live):
    first, later = live("new", "wait", 2, "try", "Home", "rightpass", "wait", 10, "say", "drop", 200, "wait", 300, "say")
    assert first["in"] and first["stored"] == "Home"
    assert later["in"] and not later["own"]


def test_the_cable_repeats_what_a_late_listener_needs(live):
    heard = [line["wifi"] for line in live("new", "wait", 60, "cable", "wait", 30, "cable", "try", "Home", "rightpass", "wait", 120, "cable", "wait", 30)]
    assert sum("password " in words for words in heard) == 3
    assert sum("the key is KEY-1" in words for words in heard) == 3 and sum("joined, address " in words for words in heard) == 3
    heard = [line["wifi"] for line in live("known", "wait", 60, "cable", "wait", 30, "cable", "wait", 600, "cable", "wait", HOURS)]
    assert sum("the key is KEY-1" in words for words in heard) == 3, "after a start too, but not for ever"


def test_a_corrected_password(live):
    (end,) = live("new", "wait", 2, "try", "Home", "wrongpass", "wait", 3, "try", "Home", "rightpass", "wait", 30, "say")
    assert end["in"] and end["password"] == "rightpass" and not end["trouble"]


def test_only_a_network_that_worked_is_stored(live):
    (end,) = live("new", "wait", 2, "try", "Home", "rightpass", "wait", 3, "try", "Upstairs", "nonsense1", "wait", 60, "say")
    assert end["stored"] == "" and end["own"] and end["trouble"] == "That password did not work."


def test_a_bad_new_network_returns_to_the_old_one(live):
    (end,) = live("known", "wait", 60, "try", "Upstairs", "nonsense1", "wait", 90, "say")
    assert end["in"] and end["radio"] == end["stored"] == "Home"
    (end,) = live("known", "wait", 60, "try", "Upstairs", "otherpass", "wait", 90, "say")
    assert end["in"] and end["radio"] == end["stored"] == "Upstairs"
