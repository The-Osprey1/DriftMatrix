"""The table-top test of DriftMatrix, for before anything is printed.

It loads the software onto the bare board over USB, shows a test picture,
compares Wi-Fi with the lamps on and off, and collects what the clock has
recorded about itself. Start it by double-clicking "Table test.bat", or:

    python table_test.py              the menu
    python table_test.py load         one step of it: load, picture, compare,
                                      power, report, address

Everything it writes goes to %LOCALAPPDATA%\\DriftMatrix\\table-test. Only
loading needs anything installed, and it installs that in the same folder.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import json
import os
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOFTWARE = HERE / "software"
TOOLS = ["esptool==4.14.0", "pyserial==3.5"]
ESPRESSIF = 0x303A  # the maker of the board's chip, as USB devices name it

COLUMNS = ["start", "up", "time", "free", "least", "largest", "outside", "rate", "slowest_ms", "signal", "joins", "light"]

# What counts as good. The first real board may teach us better numbers.
ENOUGH_RATE = 38         # pictures a second, of 40
GOOD_SIGNAL = -75        # dBm. The first DriftMatrix sat between -77 and -90
ENOUGH_LEAST = 30_000    # bytes of fast memory left at the worst moment
MOST_SHRINKING = 0.05    # of the free memory, from the first hours to the last
MOST_WORSE = 3           # dB of signal that the lamps may cost
MOST_LOST = 0.02         # of the answers, with the lamps on or off
ENOUGH_MINUTES = 3 * 1440  # without a single restart
MOST_JOINS = 3           # times a day that it may have to join the Wi-Fi again
MOST_WRONG = 60          # seconds between the clock and this PC
ENOUGH_VOLTS = 4.6       # at the second panel's plug while the picture is white
MOST_VOLTS = 5.3
MOST_AMPS = 2.6          # through the supply's plug: 2.0 for the panels and the rest for the board


class Trouble(Exception):
    """Something the person at the table can do something about."""


def folder() -> Path:
    base = os.environ.get("DRIFT_TABLE_TEST") or Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "DriftMatrix" / "table-test"
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


def say(*words: object) -> None:
    print(*words, flush=True)


# ------------------------------------------------------------ loading over USB

def prepare_tools() -> Path:
    """A Python of our own with Espressif's loader in it."""
    home = folder() / "loader"
    python = home / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    mark = home / "ready.txt"
    if python.exists() and mark.exists() and mark.read_text() == "\n".join(TOOLS):
        return python
    say("Getting the loading program ready. This happens once and takes a minute or two.")
    done = subprocess.run([sys.executable, "-m", "venv", "--clear", str(home)])
    if done.returncode == 0:
        done = subprocess.run([str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", *TOOLS])
    if done.returncode:
        raise Trouble("The loading program could not be downloaded. Check that this PC is online, and choose this step again.")
    mark.write_text("\n".join(TOOLS))
    return python


def check_software() -> dict:
    """The files to load, after making sure that none of them is damaged."""
    try:
        plan = json.loads((SOFTWARE / "files.json").read_text("utf-8"))
        whole = all(hashlib.sha256((SOFTWARE / f["name"]).read_bytes()).hexdigest() == f["sha256"] for f in plan["files"])
    except OSError:
        raise Trouble("The folder \"software\" is missing. Unpack the whole zip file first, then start this from the unpacked folder.") from None
    if not whole:
        raise Trouble("One of the files in the folder \"software\" is damaged. Unpack the zip file again.")
    return plan


def find_board() -> str:
    from serial.tools import list_ports  # only there inside the loader's own Python

    def boards() -> list[str]:
        return [p.device for p in list_ports.comports() if p.vid == ESPRESSIF]

    if not boards():
        say("\nPlug the board into this PC now, with a USB cable that can carry data. Waiting for it.")
        since, told = time.monotonic(), 0
        while not boards():
            time.sleep(0.5)
            waited = time.monotonic() - since
            if told == 0 and waited > 15:
                told = 1
                say("Nothing yet. The board has two USB sockets, and only one of them can talk to a PC. Try the other one.")
            if told == 1 and waited > 45:
                told = 2
                say("Still nothing. Hold the button marked BOOT, press and let go of the one marked RESET, then let go of BOOT.\n"
                    "If that does not help, try another cable: many only charge.")
        time.sleep(1.5)  # Windows says it is there a moment before it can be used
    found = boards()
    if len(found) == 1:
        return found[0]
    say("\nMore than one board is plugged in: " + ", ".join(found))
    answer = input("Type the name of the right one: ").strip().upper()
    if answer not in found:
        raise Trouble("There is no board with that name.")
    return answer


def load(port: str = "", watch: bool = True) -> None:
    plan = check_software()
    if "DRIFT_LOADER" not in os.environ:
        # Go on in the Python that has the loader.
        words = [str(prepare_tools()), str(Path(__file__).resolve()), "load", *(["--port", port] if port else []), *([] if watch else ["--no-watch"])]
        sys.exit(subprocess.run(words, env=os.environ | {"DRIFT_LOADER": "yes"}).returncode)

    say("\nBEFORE YOU GO ON: only the USB cable may be connected to the board.\n"
        "Nothing on its two screws, and no LED panel. A panel would draw its power through this PC.")
    if not port:
        input("Press Enter when that is so. ")
        port = find_board()
    say(f"\nFound the board at {port}. Loading DriftMatrix {plan['version']}. This takes about a minute.")
    # An emulator on a network port has no buttons to press, and does not run the fast loader.
    before, after, plain = ("no_reset", "no_reset", ["--no-stub"]) if "://" in port else ("default_reset", "hard_reset", [])
    words = [sys.executable, "-m", "esptool", "--chip", plan["chip"], "--port", port, "--baud", "460800",
             "--before", before, "--after", after, *plain, "write_flash", *plan["options"]]
    for f in plan["files"]:
        words += [f["at"], str(SOFTWARE / f["name"])]
    if subprocess.run(words).returncode:
        raise Trouble("The software did not go on. Nothing is broken: the board can always be loaded again.\n"
                      "Hold the button marked BOOT, press and let go of the one marked RESET, let go of BOOT, and choose this step again.")
    say("\nThe software is on the board.")
    if watch:
        listen(port)


def listen(port: str) -> None:
    """Reads what the board says over USB until it is on the Wi-Fi."""
    import serial

    say("Now it needs your Wi-Fi. Leave the cable in, and wait for the password to appear here.")
    known, since, told = remembered(), time.monotonic(), False
    link, shown, joined = None, "", ""
    while True:
        try:
            if link is None:
                link = serial.serial_for_url(port, do_not_open=True, baudrate=115200, timeout=1)
                link.dtr = link.rts = False  # anything else would press its buttons
                link.open()
            line = re.sub(r"\x1b\[[0-9;]*m", "", link.readline().decode("utf-8", "replace")).strip()
        except (OSError, serial.SerialException):
            link = None  # it goes away for a moment whenever the board starts
            time.sleep(1)
            line = ""
        if found := re.search(r"setup network (\S+), password (\d+)", line):
            if found[2] != shown:
                shown = found[2]
                say(f"\n  1. On your phone, join the Wi-Fi called   {found[1]}\n"
                    f"     Its password is                        {shown}\n"
                    "  2. A page opens by itself. If not, open     http://192.168.4.1\n"
                    "  3. Choose your home Wi-Fi and the big city nearest to you.\n"
                    "\nThis window goes on by itself when that is done.")
        if found := re.search(r"joined, address ([\d.]+)", line):
            if found[1] != joined:
                joined = found[1]
                say(f"\nThe board is on your Wi-Fi, at {joined}. One more moment for its key.")
            known["address"] = joined
            remember(known)
        if found := re.search(r"setup is done, the key is (\S+)", line):
            known["key"] = found[1]
            remember(known)
            say(f"\nIts key is   {found[1]}\nWrite it down. This program has already remembered it.")
            break
        if not told and not shown and not joined and time.monotonic() - since > 30:
            told = True
            say("Nothing heard yet. Press the button marked RESET on the board once.")
    if link:
        link.close()
    say("\nThis step is done. Now unplug the board from the PC, and go on with the next page of the guide.")


# ----------------------------------------------------------------- the display

def remembered() -> dict:
    try:
        return json.loads((folder() / "display.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def remember(known: dict) -> None:
    (folder() / "display.json").write_text(json.dumps(known, indent=1), "utf-8")


class Display:
    """The clock on the home network."""

    def __init__(self, address: str, key: str) -> None:
        self.address, self.key = address, key

    def ask(self, method: str, path: str, body: object = None, patience: float = 8) -> bytes:
        host, _, port = self.address.partition(":")
        link = http.client.HTTPConnection(host, int(port or 80), timeout=patience)
        try:
            link.request(method, path, None if body is None else json.dumps(body), {"Authorization": f"Bearer {self.key}"})
            answer = link.getresponse()
            data = answer.read()
        finally:
            link.close()
        if answer.status == 401:
            raise Trouble("The clock does not accept this key. Choose \"Type the address and key\" in the menu.")
        if answer.status >= 400:
            try:
                raise Trouble(json.loads(data)["error"])
            except (ValueError, KeyError, TypeError):
                raise Trouble(f"The clock answered with number {answer.status}.") from None
        return data

    def get(self, path: str) -> dict:
        return json.loads(self.ask("GET", path))

    def show(self, what: str, minutes: float = 5) -> None:
        self.ask("POST", "/test", {"show": what, "minutes": minutes})


def find_display() -> Display:
    """By the address it had last, and then by its name."""
    known = remembered()
    if not known.get("key"):
        type_address()
        known = remembered()
    for address in dict.fromkeys(filter(None, [known.get("address"), "driftmatrix.local"])):
        for _ in range(3):
            try:
                link = Display(address, known["key"])
                name = json.loads(link.ask("GET", "/hello", patience=4))
                if isinstance(name, dict) and "api" in name:
                    return link
            except (OSError, http.client.HTTPException, ValueError):
                time.sleep(1)
    raise Trouble("The clock does not answer. Check that it has power, and that this PC is on the same Wi-Fi.\n"
                  "Press the BOOT button on the board once: the clock then shows its address. If that is a new one,\n"
                  "choose \"Type the address and key\" in the menu.")


def type_address() -> None:
    known = remembered()
    say("The clock shows its address, such as 192.168.1.50, when you press the BOOT button on the board just after it starts.")
    address = input(f"Address [{known.get('address') or 'driftmatrix.local'}]: ").strip().removeprefix("http://").rstrip("/")
    key = input(f"Key [{known.get('key') or 'such as 6FQ2-9KTM-XW4B'}]: ").strip().upper()
    known["address"] = address or known.get("address") or "driftmatrix.local"
    known["key"] = key or known.get("key") or ""
    if not known["key"]:
        raise Trouble("Without the key the clock does not answer. It was shown at the end of setup.")
    remember(known)


# --------------------------------------------------------------- the test picture

def picture() -> None:
    display = find_display()
    display.show("panels", 10)
    say(f"""
The test picture is on for ten minutes. Look at each panel:

  - The arrow points up and the words can be read.
  - RED is red, GREEN is green and BLUE is blue, all the way across.
  - A white line walks across without a gap.

If the words are upside down, the colours are swapped or a panel stays dark, open
http://{display.address} and go to "Set up the panels" near the end of the page.""")


# ---------------------------------------------------------------- lamps on and off

KINDS = {"white": "Lamps bright", "dark": "Lamps dark", "off": "Panels off"}


def look(display: Display, seconds: float, every: float) -> list[dict]:
    """How well the clock answers, again and again. `ms` is None when it did not."""
    seen, end = [], time.monotonic() + seconds
    while time.monotonic() < end:
        began = time.monotonic()
        try:
            state = json.loads(display.ask("GET", "/state", patience=4))
            display.ask("GET", "/screen", patience=4)  # 12 kilobytes, so that lost pieces show
            seen.append({"signal": state.get("wifi", {}).get("signal"), "ms": (time.monotonic() - began) * 1000, "rate": state["frames"]["rate"]})
        except (OSError, http.client.HTTPException, ValueError):
            seen.append({"signal": None, "ms": None, "rate": None})
        time.sleep(max(0.0, every - (time.monotonic() - began)))
    return seen


def compare(rounds: int = 3, seconds: float = 60, settle: float = 4, every: float = 1) -> str:
    display = find_display()
    kinds, seen = list(KINDS), {kind: [] for kind in KINDS}
    say(f"This takes about {round(rounds * len(kinds) * (seconds + settle) / 60)} minutes. Put the clock where it will stand, and leave it alone.\n"
        "The panels go bright, dark and off by turns.\n")
    stamp = datetime.now()
    try:
        for r in range(rounds):
            for i in range(len(kinds)):
                kind = kinds[(r + i) % len(kinds)]  # another order each time, so a slow change cannot favour one
                for tries in range(5):
                    try:
                        display.show(kind, (seconds + settle) / 60 + 0.5)
                        break
                    except (OSError, http.client.HTTPException):
                        time.sleep(1)
                else:
                    raise Trouble("The clock stopped answering in the middle of the test. Choose this step again.")
                time.sleep(settle)
                part = look(display, seconds, every)
                seen[kind] += part
                good = [s["signal"] for s in part if s["signal"]]
                say(f"  round {r + 1} of {rounds}, {KINDS[kind].lower():<13} signal {statistics.mean(good):.0f}" if good else f"  round {r + 1} of {rounds}, {KINDS[kind].lower():<13} no answer")
    finally:
        try:
            display.show("none")
        except (OSError, http.client.HTTPException, Trouble):
            pass  # it ends by itself
    file = folder() / f"compare-{stamp:%Y-%m-%d-%H%M}.csv"
    with file.open("w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["lamps", "signal_dbm", "answer_ms", "pictures_a_second"])
        out.writerows([kind, s["signal"], s["ms"] and round(s["ms"]), s["rate"]] for kind in KINDS for s in seen[kind])
    words = judge_comparison(seen)
    keep_check("answers", stamp, good="NOT GOOD" not in words and words.count("GOOD:") == 3,
               words=", ".join(f"{lost_part(seen[kind]):.1%} {name}" for kind, name in (("white", "with bright lamps"), ("dark", "dark"), ("off", "off"))) + " of the questions had no answer")
    (folder() / f"compare-{stamp:%Y-%m-%d-%H%M}.txt").write_text(words, "utf-8")
    say("\n" + words + f"\n\nAll measurements are in {file}")
    return words


def lost_part(seen: list[dict]) -> float:
    return sum(s["ms"] is None for s in seen) / len(seen) if seen else 1.0


def judge_comparison(seen: dict[str, list[dict]]) -> str:
    lines, mean, lost = [f"{'':<14}{'signal':>8}{'worst':>8}{'answer time':>14}{'no answer':>12}"], {}, {}
    for kind, name in KINDS.items():
        signals = [s["signal"] for s in seen[kind] if s["signal"]]
        times = [s["ms"] for s in seen[kind] if s["ms"] is not None]
        lost[kind] = lost_part(seen[kind])
        if not signals:
            return "The clock did not answer, so there is nothing to compare. Is it on Wi-Fi?"
        mean[kind] = statistics.mean(signals)
        lines.append(f"{name:<14}{mean[kind]:>8.1f}{min(signals):>8}{statistics.median(times):>11.0f} ms{lost[kind]:>11.0%} ")
    cost, gone = mean["off"] - mean["white"], lost["white"] - lost["off"]
    lines += ["", "The signal is below zero: -50 is strong, -75 is just good enough, -90 is nearly gone.", ""]
    if cost <= MOST_WORSE and gone <= MOST_LOST:
        lines.append("GOOD: the lamps do not disturb the Wi-Fi in a way that matters.")
    else:
        lines.append(f"NOT GOOD: with the lamps on, the signal is {max(cost, 0):.0f} lower and {max(gone, 0):.0%} more answers are lost.")
    worst = max(lost, key=lost.get)
    if lost[worst] <= MOST_LOST:
        lines.append("GOOD: the clock answers reliably.")
    else:
        lines.append(f"NOT GOOD: {lost[worst]:.0%} of the questions had no answer ({KINDS[worst].lower()}). It should be {MOST_LOST:.0%} or less, with the lamps on or off.")
    if mean["white"] >= GOOD_SIGNAL:
        lines.append("GOOD: the signal is strong enough here.")
    else:
        lines.append(f"NOT GOOD: with the lamps on, the signal is {mean['white']:.0f}. It should be {GOOD_SIGNAL} or closer to zero. Try the clock in another place.")
    return "\n".join(lines)


# ----------------------------------------------------------- checks by the person

def checks() -> dict:
    try:
        return json.loads((folder() / "checks.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def keep_check(name: str, when: datetime, good: bool, words: str, **more: object) -> None:
    """The newest result counts. Every result stays in checks.log."""
    entry = {"when": f"{when:%Y-%m-%d %H:%M}", "good": good, "words": words, **more}
    (folder() / "checks.json").write_text(json.dumps(checks() | {name: entry}, indent=1), "utf-8")
    with (folder() / "checks.log").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"check": name, **entry}) + "\n")


def ask_number(question: str, low: float, high: float) -> float:
    while True:
        try:
            value = float(input(question).strip().replace(",", "."))
            if low <= value <= high:
                return value
        except ValueError:
            pass
        say(f"  Please type a number from {low:g} to {high:g}.")


def power() -> None:
    display = find_display()
    say("""
For this step both panels are connected, and the USB-C power meter sits between
the supply and the socket marked POWER. The panels now turn white for ten minutes.
The software dims a white picture on purpose, to stay under its limit.

  1. Read the amperes on the USB-C meter.
  2. Take the reading of the other meter at the SECOND panel, where its power lead
     goes in: red tip on plus, black tip on minus. The tips must not touch each other.
  3. Feel the wires, the two screws and the plugs. Warm is fine. If anything is too
     hot to keep a finger on, or smells, pull the plug and stop.
""")
    display.show("white", 10)
    try:
        panels = int(ask_number("How many panels are connected and lit? ", 1, 2))
        amps = ask_number("Amperes on the USB-C meter: ", 0, 20)
        volts = ask_number("Volts at the last panel's plug: ", 0, 30)
        cool = input("After ten minutes, is everything cool enough to keep a finger on? (y/n) ").strip().lower().startswith("y")
        guess = display.get("/state").get("amps")
    finally:
        try:
            display.show("none")
        except (OSError, http.client.HTTPException, Trouble):
            pass  # it ends by itself
    good, words = judge_power(panels, amps, volts, cool)
    keep_check("power", datetime.now(), good, words, panels=panels, amps=amps, volts=volts, cool=cool, software_says=guess)
    say(f"\n{'GOOD' if good else 'NOT GOOD'}: {words}")
    if amps > MOST_AMPS:
        say("The panels draw more than the software thinks. Pull the plug, and send this back before you go on.")


def judge_power(panels: int, amps: float, volts: float, cool: bool) -> tuple[bool, str]:
    wrong = []
    if panels != 2:
        wrong.append("both panels have to be connected")
    if amps > MOST_AMPS:
        wrong.append(f"more than {MOST_AMPS} amperes")
    if amps < 0.3:
        wrong.append("too few amperes for a white picture, so read the meter again")
    if not ENOUGH_VOLTS <= volts <= MOST_VOLTS:
        wrong.append(f"the voltage should be from {ENOUGH_VOLTS} to {MOST_VOLTS}")
    if not cool:
        wrong.append("something got too hot")
    return not wrong, f"{amps:g} A and {volts:g} V with {panels} panel{'s' * (panels != 1)} white" + (": " + "; ".join(wrong) if wrong else ", nothing hot")


# ------------------------------------------------------------------- the record

def collect(display: Display) -> list[dict]:
    """Fetches the minutes that are not on this PC yet, and returns them all."""
    file = folder() / "record.csv"
    rows = read_record(file)
    fresh, last = [], None
    after = 0
    while True:
        answer = display.get(f"/history?after={after}")
        start = answer["start"]
        if last is None:
            after = max((r["up"] for r in rows if r["start"] == start), default=0)
            last = start
            if after:
                continue
        fresh += [dict(zip(COLUMNS, [start, *row])) for row in answer["rows"] if row[0] > after]
        if not answer["more"] or start != last:
            break
        after = answer["rows"][-1][0]
    new = not file.exists()
    with file.open("a", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, COLUMNS)
        if new:
            out.writeheader()
        out.writerows(fresh)
    return rows + fresh


def read_record(file: Path) -> list[dict]:
    if not file.exists():
        return []
    with file.open(newline="", encoding="utf-8") as f:
        return [{k: float(v) if k in ("rate", "slowest_ms") else int(v) for k, v in row.items()} for row in csv.DictReader(f)]


def report() -> str:
    display = find_display()
    state = display.get("/state")
    rows = collect(display)
    note_failures(state)
    words = judge_record(rows, state, checks(), time.time())
    past = earlier_runs(rows)
    if past:
        words += "\n\nEarlier runs, kept apart. They do not count for the lines above.\n" + "\n".join(past)
    (folder() / "report.txt").write_text(words, "utf-8")
    old = folder() / "reports"
    old.mkdir(exist_ok=True)
    (old / f"report-{datetime.now():%Y-%m-%d-%H%M%S}.txt").write_text(words, "utf-8")
    say("\n" + words + f"\n\nEvery minute is in {folder() / 'record.csv'}")
    return words


def note_failures(state: dict) -> None:
    """One line in failures.log for every time that the display's own count went up."""
    file, starts = folder() / "failures.log", state["starts"]
    known = 0
    if file.exists():
        lines = [json.loads(line) for line in file.read_text("utf-8").splitlines() if line.strip()]
        known = lines[-1]["bad"] if lines and lines[-1]["all"] <= starts["all"] else 0
    if starts["bad"] > known:
        with file.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"seen": f"{datetime.now():%Y-%m-%d %H:%M}", "new": starts["bad"] - known, **starts}) + "\n")


def span(minutes: float) -> str:
    return f"{minutes / 1440:.1f} days" if minutes >= 2880 else f"{minutes / 60:.1f} hours" if minutes >= 120 else f"{minutes:.0f} minute{'s' * (round(minutes) != 1)}"


def runs(rows: list[dict]) -> list[list[dict]]:
    """The record in unbroken pieces: a restart begins a new one, and so does a gap."""
    pieces: list[list[dict]] = []
    for row in rows:
        last = pieces[-1][-1] if pieces else None
        if last is None or row["start"] != last["start"] or not 0 < row["up"] - last["up"] <= 150:
            pieces.append([])
        pieces[-1].append(row)
    return pieces


def earlier_runs(rows: list[dict]) -> list[str]:
    lines = []
    for run in runs(rows)[:-1]:
        began = next((r["time"] - r["up"] + run[0]["up"] for r in run if r["time"]), 0)
        rates, signals = [r["rate"] for r in run], [r["signal"] for r in run if r["signal"]]
        lines.append(f"  start {run[0]['start']}, {datetime.fromtimestamp(began):%Y-%m-%d %H:%M}, {span(len(run))}: " if began else f"  start {run[0]['start']}, time unknown, {span(len(run))}: ")
        lines[-1] += (f"{statistics.median(rates):.0f} pictures a second, at least {min(r['least'] for r in run) / 1000:.0f} thousand bytes free, "
                      + (f"signal {statistics.median(signals):.0f}" if signals else "never on the network"))
    return lines


def judge_record(rows: list[dict], state: dict, checked: dict, pc_time: float) -> str:
    """Only the last unbroken run is judged. What came before it is told, not counted."""
    starts, up = state["starts"], state["uptime"]
    run = runs(rows)[-1] if rows else []
    if run and run[-1]["start"] != starts["all"]:
        run = []  # it has started again and has not been on for a minute yet
    lines = [f"On for {span(up / 60)} since the last start. {span(len(run))} recorded without a break, {span(len(rows))} in all.", ""]
    if len(run) < 30:
        return "\n".join(lines + ["That is too short to judge. Leave the clock on, and look again after half an hour or more."])
    good, open_checks = True, []

    def rule(ok: bool, name: str, words: str) -> None:
        nonlocal good
        good = good and ok
        lines.append(f"{'GOOD' if ok else 'NOT GOOD':<11} {name:<12} {words}")

    days = len(run) / 1440
    rates = [r["rate"] for r in run]
    slow = sum(rate < ENOUGH_RATE for rate in rates) / len(rates)
    rule(slow <= 0.01, "Speed", f"usually {statistics.median(rates):.0f} pictures a second; {slow:.1%} of the minutes were below {ENOUGH_RATE}")

    settled = run[10:]  # the first minutes fetch everything at once
    part = max(1, min(360, len(settled) // 3))
    before, after = (statistics.median(r["free"] for r in some) for some in (settled[:part], settled[-part:]))
    least = min(r["least"] for r in run)
    shrinking = 1 - after / before
    rule(least >= ENOUGH_LEAST and shrinking <= MOST_SHRINKING, "Memory",
         f"{after / 1000:.0f} thousand bytes free, {before / 1000:.0f} at first; never fewer than {least / 1000:.0f}")

    signals = [r["signal"] for r in run if r["signal"]]
    away = sum(not r["signal"] for r in run)
    if signals:
        usual = statistics.median(signals)
        lit, dark = ([r["signal"] for r in run if r["signal"] and bool(r["light"]) == on] for on in (True, False))
        by = f"; {statistics.mean(lit):.0f} lit and {statistics.mean(dark):.0f} dark" if len(lit) > 60 and len(dark) > 60 else ""
        rule(usual >= GOOD_SIGNAL and away / len(run) <= 0.01, "Wi-Fi", f"signal usually {usual:.0f}{by}; away for {away} minutes")
    else:
        rule(False, "Wi-Fi", "it was never on the network while recording")
    joins = max(0, max(r["joins"] for r in run) - max(1, run[0]["joins"]))
    rule(joins <= MOST_JOINS * max(1, days), "Connection", f"had to join the Wi-Fi again {joins} times; up to {MOST_JOINS} a day are fine")

    unknown = sum(not r["time"] for r in settled)
    jumps = sum(abs((b["time"] - a["time"]) - (b["up"] - a["up"])) > 5 for a, b in zip(settled, settled[1:]) if a["time"] and b["time"])
    wrong = abs(state["time"] - pc_time) if state.get("time") else None
    from_network = state.get("clock") == "network"
    trouble = [words for words, bad in (
        (f"did not know the time for {unknown} minutes", unknown), (f"jumped {jumps} times", jumps), ("does not know the time now", wrong is None),
        ("never got the time from the network", wrong is not None and not from_network),
        (f"is {wrong or 0:.0f} seconds away from this PC, so check which one is wrong", (wrong or 0) > MOST_WRONG)) if bad]
    rule(not trouble, "Time", "the clock " + "; it ".join(trouble) if trouble else "known all the time, and the same as on this PC")

    for name, title, how in (("answers", "Answers", "choose 3 in the menu"), ("power", "Power", "choose 4 in the menu, with both panels")):
        if name in checked:
            rule(checked[name]["good"], title, f"{checked[name]['words']} (measured {checked[name]['when']})")
        else:
            open_checks.append(title)
            lines.append(f"{'NOT CHECKED':<11} {title:<12} {how}")

    if starts["bad"]:
        lines += ["", f"BEFORE THIS RUN: {starts['bad']} crash{'es' * (starts['bad'] != 1)} or power dips in this board's life, the last by {starts['last_bad']}.",
                  "This run is judged without them. Find out why they happened before you trust the clock alone."]
    lines.append("")
    if not good:
        lines.append("Something did not pass. Send this report back before you print the case.")
    elif len(run) < ENOUGH_MINUTES:
        lines.append(f"So far. It has to run for three days without a break: {span(ENOUGH_MINUTES - len(run))} to go. A restart begins again at zero.")
    elif open_checks:
        lines.append("The three days are done, but this is still open: " + ", ".join(open_checks) + ".")
    else:
        lines.append("Everything passed. The electronics are ready for the case.")
    return "\n".join(lines)


# ------------------------------------------------------------------------ menu

STEPS = {
    "1": ("Load the software onto the board", load),
    "2": ("Show the test picture", picture),
    "3": ("Compare Wi-Fi with the lamps on and off (10 minutes)", compare),
    "4": ("Measure the power, with both panels and two meters", power),
    "5": ("Report: how it has been doing", report),
    "6": ("Type the address and key", type_address),
}


def menu() -> int:
    while True:
        say("\nDriftMatrix table test\n")
        for number, (name, _) in STEPS.items():
            say(f"  {number}  {name}")
        try:
            choice = input("\nType a number and press Enter, or only Enter to stop: ").strip()
            if not choice:
                return 0
            if choice in STEPS:
                STEPS[choice][1]()
        except EOFError:
            return 0
        except KeyboardInterrupt:
            say("\nStopped.")
        except SystemExit:
            pass  # loading ends in a program of its own
        except Trouble as trouble:
            say(f"\n{trouble}")
        except (OSError, http.client.HTTPException) as e:
            say(f"\nThe clock stopped answering. Check its power and try again. ({e})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", nargs="?", choices=["load", "picture", "compare", "power", "report", "address"])
    parser.add_argument("--port", default="", help="the board's port, when it is not found by itself")
    parser.add_argument("--no-watch", action="store_true", help="do not wait for the Wi-Fi setup after loading")
    args = parser.parse_args()
    if not args.step:
        return menu()
    try:
        if args.step == "load":
            load(args.port, not args.no_watch)
        else:
            {"picture": picture, "compare": compare, "power": power, "report": report, "address": type_address}[args.step]()
    except Trouble as trouble:
        say(f"\n{trouble}")
        return 1
    except KeyboardInterrupt:
        say("\nStopped.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
