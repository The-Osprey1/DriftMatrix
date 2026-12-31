"""The table-top test tool against the simulator: what a person would do with
the real board, as far as a computer can stand in for it."""

import json
import socket
import subprocess
import sys
import threading
import time
import zipfile

import drive
import pytest

sys.path[:0] = [str(drive.V2 / "tools"), str(drive.V2 / "tools" / "table_test")]
import pack_table_test  # noqa: E402
import simulator  # noqa: E402
import table_test  # noqa: E402


@pytest.fixture
def clock(gen, tmp_path, tmp_path_factory, monkeypatch):
    """A simulated clock on which a minute takes a twentieth of a second."""
    monkeypatch.setenv("GEN", str(gen))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.getbasetemp() / "cache"))
    monkeypatch.setenv("DRIFT_TABLE_TEST", str(tmp_path / "out"))
    sim = simulator.Simulator(now=1798483200, speed=1200)
    server = simulator.serve(sim)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    table_test.remember({"address": f"127.0.0.1:{server.server_port}", "key": sim.key})
    yield sim
    server.shutdown()
    sim.stop()


def test_the_picture_shows(clock):
    table_test.picture()
    assert clock.test == "panels"


def test_a_wrong_key_is_explained(clock):
    table_test.remember(table_test.remembered() | {"key": "WRONG"})
    with pytest.raises(table_test.Trouble, match="does not accept this key"):
        table_test.report()


def test_the_lamps_are_compared_and_the_world_comes_back(clock, tmp_path):
    words = table_test.compare(rounds=2, seconds=0.5, settle=0.1, every=0.1)
    assert words.count("GOOD:") == 3 and "NOT" not in words
    assert table_test.checks()["answers"]["good"]
    assert clock.test == "none"
    rows = next((tmp_path / "out").glob("compare-*.csv")).read_text().splitlines()
    assert {row.split(",")[0] for row in rows[1:]} == {"white", "dark", "off"}


def test_the_record_grows_without_doubles_and_survives_a_restart(clock):
    def minutes(n):
        end = time.time() + 20
        while len(clock.rows) < n and time.time() < end:
            time.sleep(0.05)

    minutes(70)  # more than two answers hold
    display = table_test.find_display()
    first = table_test.collect(display)
    minutes(90)
    second = table_test.collect(display)
    ups = [r["up"] for r in second]
    assert len(first) >= 70 and len(second) >= 90 and ups == sorted(set(ups))
    with clock.lock:
        clock.start("crash")
    minutes(40)
    third = table_test.collect(display)
    assert {r["start"] for r in third} == {1, 2} and len({(r["start"], r["up"]) for r in third}) == len(third)
    words = table_test.report()
    assert "Earlier runs, kept apart" in words and "start 1, " in words
    assert len(list((table_test.folder() / "reports").iterdir())) == 1


STATE = {"uptime": 4 * 86400, "starts": {"all": 2, "bad": 0, "last_bad": ""}, "time": 1_800_000_000 + 4 * 86400, "clock": "network"}
CHECKED = {"answers": {"good": True, "words": "all answered", "when": "2027-01-05 10:00"}, "power": {"good": True, "words": "2.1 A and 4.9 V", "when": "2027-01-05 10:00"}}


def rows(n=4 * 1440, start=2, **changes):
    usual = {"start": start, "free": 143000, "least": 121000, "largest": 65000, "outside": 14_000_000,
             "rate": 40.0, "slowest_ms": 20.0, "signal": -62, "joins": 1, "light": 60}
    return [usual | {"up": 60 * (i + 1), "time": 1_800_000_000 + 60 * (i + 1)} | {k: v(i / n) if callable(v) else v for k, v in changes.items()} for i in range(n)]


def judge(rows, checked=CHECKED, **state):
    return table_test.judge_record(rows, STATE | state, checked, STATE["time"] + 1)


def test_a_good_record_passes():
    words = judge(rows())
    assert "Everything passed" in words and "NOT GOOD" not in words


@pytest.mark.parametrize(("name", "changes", "state"), [
    ("Speed", {"rate": lambda t: 30.0 if t > 0.9 else 40.0}, {}),
    ("Memory", {"free": lambda t: int(143000 - 40000 * t)}, {}),
    ("Memory", {"least": 9000}, {}),
    ("Wi-Fi", {"signal": -84}, {}),
    ("Wi-Fi", {"signal": lambda t: 0 if t > 0.9 else -60}, {}),
    ("Wi-Fi", {"signal": 0}, {}),
    ("Connection", {"joins": lambda t: 1 + int(5760 * t)}, {}),
    ("Time", {"time": 0}, {}),
    ("Time", {"time": lambda t: 0 if t > 0.5 else 1_800_000_000 + 60 * (round(t * 5760) + 1)}, {}),
    ("Time", {"time": lambda t: 1_800_000_000 + 60 * (round(t * 5760) + 1) + 3600 * (t > 0.5)}, {}),
    ("Time", {}, {"time": 1_800_000_000}),
    ("Time", {}, {"time": None, "clock": "none"}),
    ("Time", {}, {"clock": "chip"}),
])
def test_a_bad_record_names_what_is_wrong(name, changes, state):
    words = judge(rows(**changes), **state)
    bad = [line for line in words.splitlines() if line.startswith("NOT GOOD")]
    assert len(bad) == 1 and name in bad[0] and "did not pass" in words


# ---- the cases of the review of 31 December 2026 --------------------------------

def test_two_runs_do_not_add_up_to_three_days():
    words = judge(rows(2160, start=1) + rows(2160))
    assert "Everything passed" not in words and "36.0 hours to go" in words


def test_a_restart_begins_the_three_days_again():
    assert "too short to judge" in judge(rows(4319, start=1) + rows(1))
    assert "too short to judge" in judge(rows(4320, start=1))  # started again a moment ago, nothing recorded yet


def test_minutes_that_were_never_fetched_break_a_run():
    whole = rows(4400)
    assert "Everything passed" in judge(whole)
    assert "Everything passed" not in judge(whole[:200] + whole[210:])


def test_an_old_failure_is_told_but_not_counted():
    words = judge(rows(300, start=1, signal=-84) + rows(4320), starts={"all": 2, "bad": 1, "last_bad": "low voltage"})
    assert "Everything passed" in words and "BEFORE THIS RUN: 1 crash or" in words and "low voltage" in words
    past = table_test.earlier_runs(rows(300, start=1, signal=-84) + rows(4320))
    assert len(past) == 1 and "start 1" in past[0] and "signal -84" in past[0]


def test_failures_are_written_down_once(tmp_path, monkeypatch):
    monkeypatch.setenv("DRIFT_TABLE_TEST", str(tmp_path))
    for all_, bad in ((1, 0), (3, 1), (3, 1), (6, 3)):
        table_test.note_failures({"starts": {"all": all_, "bad": bad, "last_bad": "crash"}})
    assert [json.loads(line)["new"] for line in (tmp_path / "failures.log").read_text().splitlines()] == [1, 2]


def test_nothing_passes_before_the_power_and_the_answers_are_checked():
    for name in CHECKED:
        left = {k: v for k, v in CHECKED.items() if k != name}
        assert "still open" in judge(rows(), left) and "NOT CHECKED" in judge(rows(), left)
        assert "did not pass" in judge(rows(), left | {name: CHECKED[name] | {"good": False}})


@pytest.mark.parametrize(("panels", "amps", "volts", "cool", "good"), [
    (2, 2.2, 4.85, True, True), (1, 1.2, 4.9, True, False), (2, 3.4, 4.8, True, False), (2, 2.2, 4.3, True, False),
    (2, 2.2, 5.6, True, False), (2, 0, 4.9, True, False), (2, 2.2, 4.85, False, False)])  # fmt: skip
def test_the_power_is_judged(panels, amps, volts, cool, good):
    assert table_test.judge_power(panels, amps, volts, cool)[0] is good


def test_the_power_step_asks_and_remembers(clock, monkeypatch, capsys):
    answers = iter(["two", "2", "2,1", "4.9", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    table_test.power()
    kept = table_test.checks()["power"]
    assert kept["good"] and (kept["panels"], kept["amps"], kept["volts"]) == (2, 2.1, 4.9) and clock.test == "none"
    assert "GOOD: 2.1 A and 4.9 V with 2 panels white" in capsys.readouterr().out


def test_a_short_record_is_not_judged():
    assert "too short" in judge(rows(12))
    assert "So far" in judge(rows(1440))


def test_lamps_that_disturb_the_radio_are_noticed():
    def seen(signal, lost):
        return [{"signal": signal, "ms": 50.0, "rate": 40}] * (100 - lost) + [{"signal": None, "ms": None, "rate": None}] * lost
    assert "NOT GOOD: with the lamps on, the signal is 8 lower" in table_test.judge_comparison({"white": seen(-70, 0), "dark": seen(-64, 0), "off": seen(-62, 0)})
    assert "10% more answers are lost" in table_test.judge_comparison({"white": seen(-62, 10), "dark": seen(-62, 0), "off": seen(-62, 0)})
    assert "Try the clock in another place" in table_test.judge_comparison({k: seen(-82, 0) for k in table_test.KINDS})
    everywhere = table_test.judge_comparison({k: seen(-62, 50) for k in table_test.KINDS})  # equally bad is still bad
    assert "NOT GOOD: 50% of the questions had no answer" in everywhere
    assert "nothing to compare" in table_test.judge_comparison({k: seen(-62, 100) for k in table_test.KINDS})


def test_it_hears_the_password_and_keeps_the_key(tmp_path, monkeypatch, capsys):
    pytest.importorskip("serial")
    monkeypatch.setenv("DRIFT_TABLE_TEST", str(tmp_path))
    board = socket.create_server(("127.0.0.1", 0))

    def talk():
        line = board.accept()[0]
        time.sleep(1)  # what comes while it is still connecting is lost, as with a real cable
        for words in ("\x1b[0;32mI (512) wifi: opening the setup network\x1b[0m", "I (520) wifi: setup network DriftMatrix, password 40718236",
                      "I (90000) wifi: joined, address 192.168.1.77", "I (110000) wifi: setup is done, the key is 7XCA-8Y3W-GJ9K"):
            line.sendall(words.encode() + b"\r\n")
        time.sleep(2)

    threading.Thread(target=talk, daemon=True).start()
    table_test.listen(f"socket://127.0.0.1:{board.getsockname()[1]}")
    said = capsys.readouterr().out
    assert "40718236" in said and "192.168.4.1" in said
    assert table_test.remembered() == {"address": "192.168.1.77", "key": "7XCA-8Y3W-GJ9K"}


def test_the_zip_holds_everything_and_damage_is_noticed(tmp_path, monkeypatch):
    build = tmp_path / "waveshare"
    build.mkdir()
    (build / "driftmatrix.bin").write_bytes(b"\xe9" + bytes(5000))
    (build / "flasher_args.json").write_text(json.dumps({"write_flash_args": ["--flash_mode", "dout"], "flash_files": {"0x20000": "driftmatrix.bin"},
                                                         "extra_esptool_args": {"chip": "esp32s3"}}))
    pack_table_test.pack(build, tmp_path / "test.zip")
    with zipfile.ZipFile(tmp_path / "test.zip") as z:
        z.extractall(tmp_path)
    top = tmp_path / "DriftMatrix table test"
    assert (top / "START HERE.txt").exists() and (top / "table-test.md").exists()
    menu = subprocess.run([sys.executable, "-I", str(top / "table_test.py")], input="\n", capture_output=True, text=True)
    assert menu.returncode == 0 and "Load the software" in menu.stdout
    monkeypatch.setattr(table_test, "SOFTWARE", top / "software")
    assert table_test.check_software()["files"][0]["at"] == "0x20000"
    (top / "software" / "driftmatrix.bin").write_bytes(b"\xe9")
    with pytest.raises(table_test.Trouble, match="damaged"):
        table_test.check_software()
