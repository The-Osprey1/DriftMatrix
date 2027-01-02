"""Starts the real firmware in Espressif's emulator and uses it over the network.

    v2/firmware/build.sh qemu
    python3 v2/firmware/qemu/check.py

The emulator has no panels, no Wi-Fi and no sensors, and its speed says nothing
about the chip. This checks what the tests on a computer cannot: that the
firmware starts, keeps its settings through a restart, answers the web page's
requests, and understands the public services. Their answers come from
tests/data, so nothing outside this computer is asked.
"""

import http.client
import json
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRMWARE, DATA = HERE.parent, HERE.parents[1] / "tests" / "data"
BUILD = FIRMWARE / "build" / "qemu"
PORT = 8088
SERVICES = {
    "/api.open-meteo.com/": "forecast.json",
    "/air-quality-api.open-meteo.com/": "air.json",
    "/api.weather.gov/": "alerts.json",
    "/earthquake.usgs.gov/": "quakes.json",
    "/api.tidesandcurrents.noaa.gov/": "tides.json",
}


class Services(BaseHTTPRequestHandler):
    asked: list[str] = []

    def do_GET(self):
        name = next((f for start, f in SERVICES.items() if self.path.startswith(start)), None)
        self.asked.append(self.path)
        body = (DATA / name).read_bytes() if name else b"{}"
        self.send_response(200 if name else 404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class Machine:
    """The emulated display. Its flash is a file, so it outlives a restart."""

    def __init__(self, log: Path):
        self.log = log
        self.flash = BUILD / "check_flash.bin"
        files = json.loads((BUILD / "flasher_args.json").read_text())["flash_files"]
        image = bytearray(b"\xff" * (16 << 20))
        for at, name in files.items():
            data = (BUILD / name).read_bytes()
            image[int(at, 16) : int(at, 16) + len(data)] = data
        self.flash.write_bytes(image)

    def __enter__(self):
        self.process = subprocess.Popen(
            ["qemu-system-xtensa", "-M", "esp32s3", "-m", "8M", "-nographic", "-no-reboot",
             "-drive", f"file={self.flash},if=mtd,format=raw",
             "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true",
             "-global", "driver=ssi_psram,property=is_octal,value=true",
             "-nic", f"user,model=open_eth,hostfwd=tcp:127.0.0.1:{PORT}-:80"],
            stdin=subprocess.DEVNULL, stdout=self.log.open("ab"), stderr=subprocess.STDOUT)
        return self

    def __exit__(self, *_):
        self.process.kill()
        self.process.wait()

    def said(self) -> str:
        return re.sub(r"\x1b\[[0-9;]*m", "", self.log.read_text(errors="replace"))

    def wait_for(self, pattern: str, seconds: float, start: int = 0) -> re.Match:
        end = time.time() + seconds
        while time.time() < end:
            if found := re.compile(pattern).search(self.said(), start):
                return found
            if self.process.poll() is not None:
                break
            time.sleep(0.2)
        raise SystemExit(f"FAILED: never saw {pattern!r}. The last lines were:\n" + "\n".join(self.said().splitlines()[-25:]))


def ask(method, path, body=None, key=None, host="driftmatrix.local"):
    link = http.client.HTTPConnection("127.0.0.1", PORT, timeout=20)
    headers = {"Host": host} | ({"Authorization": f"Bearer {key}"} if key else {})
    link.request(method, path, body if isinstance(body, (bytes, type(None))) else json.dumps(body), headers)
    reply = link.getresponse()
    data = reply.read()
    link.close()
    return reply.status, data


passed = 0


def check(what: str, good: bool, shown=""):
    global passed
    print(("ok      " if good else "FAILED  ") + what + (f"  ({shown})" if shown != "" else ""), flush=True)
    if not good:
        raise SystemExit(1)
    passed += 1


def until(what, get, seconds=60, hint=None):
    end = time.time() + seconds
    while not (value := get()) and time.time() < end:
        time.sleep(1)
    check(what, bool(value), "" if value or not hint else hint())
    return value


def main():
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 8000), Services).serve_forever, daemon=True).start()
    log = BUILD / "check.log"
    log.write_bytes(b"")
    with Machine(log) as machine:
        key = machine.wait_for(r"the key is (\S+)", 60)[1]
        machine.wait_for(r"joined by cable", 60)
        check("starts, makes a key and joins the network", bool(re.fullmatch(r"(\w{4}-){2}\w{4}", key)))

        status, data = ask("GET", "/hello")
        check("says hello", status == 200 and json.loads(data)["api"] == 1, data.decode())
        status, data = ask("GET", "/")
        check("sends the settings page", status == 200 and data[:2] == b"\x1f\x8b", f"{len(data):,} bytes")
        check("refuses without the key", ask("GET", "/state")[0] == 401 and ask("GET", "/state", key="WRONG")[0] == 401)
        check("refuses a page on another site", ask("GET", "/state", key=key, host="example.com")[0] == 403)
        check("refuses what is not there", ask("GET", "/nothing", key=key)[0] == 404 and ask("GET", "/signal", key=key)[0] == 405)
        check("refuses too much at once", ask("POST", "/signal", b"x" * 5000, key)[0] == 413)

        place = {"lat": 36.62, "lon": -121.90, "zone": "PST8PDT,M3.2.0,M11.1.0", "tide_station": "9413450", "name": "harbour", "quiet": {"on": False}}
        status, data = ask("PUT", "/settings", place, key)
        check("takes settings", status == 200, data.decode()[:300])
        settings = json.loads(data)
        check("never sends a password back", "password" not in settings["wifi"] and "key" not in settings, settings["wifi"])
        status, data = ask("PUT", "/settings", {"lat": 200}, key, "harbour.local")
        check("explains a setting that cannot be right", status == 400 and "error" in json.loads(data), data.decode())

        state = lambda: json.loads(ask("GET", "/state", key=key, host="harbour.local")[1])
        until("understands all five public services",
              lambda: (f := state()["feeds"]) and len(f) == 5 and all("age" in v and not v["error"] for v in f.values()))
        check("asks them only for a rough position", all("36.62" in p for p in Services.asked if "latitude" in p or "point" in p), f"{len(Services.asked)} requests")

        post = lambda what: ask("POST", "/signal", what, key, "harbour.local")
        check("takes a signal", post({"type": "message", "from": "Ana", "text": "Dinner at seven? ☕"})[0] == 204)
        until("shows it", lambda: state()["story"] in ("message", "quake", "alert"), 25, state)
        bad = [{"type": "note", "text": "one"}, {"type": "nonsense"}]
        status, data = post(bad)
        check("refuses a list with a bad entry", status == 400, data.decode())
        many = [{"type": "note", "text": f"note {i}, with \"quotes\" and [brackets]"} for i in range(16)]
        check("takes sixteen at once and refuses seventeen", post(many)[0] == 204 and post(many + many[:1])[0] == 400)
        gesture = lambda what: ask("POST", "/gesture", what, key, "harbour.local")[0]
        # How many facts are waiting to be shown depends on how fast the emulator is.
        until("lets go of what it shows when pressed", lambda: state()["story"] == "idle" or gesture({"do": "press"}) != 204, 30, state)
        check("turns the knob", gesture({"do": "turn", "steps": 2}) == 204)
        until("and sinks to the Deep", lambda: state()["place"] == "deep", 10, state)
        check("refuses a gesture it does not know", gesture({"do": "dance"}) == 400)
        status, picture = ask("GET", "/screen", key=key, host="harbour.local")
        check("sends its picture", status == 200 and len(picture) == 128 * 32 * 3 and max(picture) > 100)
        (BUILD / "screen.rgb").write_bytes(picture)

        test = lambda what: ask("POST", "/test", what, key, "harbour.local")
        check("shows the test picture", test({"show": "panels", "minutes": 0.2})[0] == 204)
        until("with red, green and blue in their places", lambda: (p := ask("GET", "/screen", key=key, host="harbour.local")[1]) and
              [p[(y * 128 + 60) * 3:(y * 128 + 60) * 3 + 3] for y in (12, 20, 28)] == [b"\xff\0\0", b"\0\xff\0", b"\0\0\xff"], 10)
        check("and says that it does", state()["test"] == "panels")
        until("goes back to the world by itself", lambda: "test" not in state(), 40)
        check("goes dark and stops the signals", test({"show": "off"})[0] == 204 and state()["test"] == "off" and state()["brightness"] == 0)
        check("and comes back", test({"show": "none"})[0] == 204 and "test" not in state())
        check("refuses a test it does not know", test({"show": "smoke"})[0] == 400 and test({"show": "white", "minutes": 600})[0] == 400)
        panels = {"turned": False, "swapped": True}
        status, data = ask("PUT", "/settings", {"panels": panels}, key, "harbour.local")
        check("turns the panels and swaps their colours", status == 200 and json.loads(data)["panels"] == panels | {"chip": "plain"})
        check("refuses a panel chip it does not know", ask("PUT", "/settings", {"panels": {"chip": "potato"}}, key, "harbour.local")[0] == 400)

        before = state()["memory"]
        for _ in range(60):
            state()
            post({"type": "computer", "cpu": 50, "gpu": 20, "memory": 40})
        after = state()["memory"]
        check("uses no more memory after 120 requests", after["free"] > before["free"] - 4096, f"{before['free']:,} then {after['free']:,} bytes free")
        history = lambda after=0: json.loads(ask("GET", f"/history?after={after}", key=key, host="harbour.local")[1])
        rows = until("keeps a row of history every minute", lambda: len(r := history()["rows"]) > 1 and r, 150)
        check("with uptime, time, memory and speed", len(rows[0]) == 11 and rows[1][0] - rows[0][0] in range(59, 75) and all(r[2] >= r[3] > 0 and r[6] > 0 for r in rows), rows[1])
        check("and gives only what is new", [r[0] for r in history(rows[0][0])["rows"]][0] == rows[1][0] and history(10**9)["rows"] == [])
        starts = state()["starts"]
        check("refuses a firmware that is not one", ask("POST", "/update", b"\x00" * 5000, key, "harbour.local")[0] == 400)
        status, data = ask("GET", "/state", key=key, host="harbour.local")
        print(json.dumps(json.loads(data), indent=1))

    # Pulled out and plugged in again.
    mark = len(machine.said())
    with machine:
        again = machine.wait_for(r"the key is (\S+)", 60, mark)[1]
        machine.wait_for(r"joined by cable", 60, mark)
        now = json.loads(ask("GET", "/settings", key=key, host="harbour.local")[1])
        check("keeps its key and settings through a restart", again == key and now["name"] == "harbour" and now["tide_station"] == "9413450")
        check("keeps the way the panels hang", now["panels"] == panels | {"chip": "plain"})
        check("counts its starts", state()["starts"] == starts | {"all": starts["all"] + 1}, state()["starts"])
        check("takes another panel chip", json.loads(ask("PUT", "/settings", {"panels": {"chip": "fm6126a"}}, key, "harbour.local")[1])["panels"]["chip"] == "fm6126a")
        until("and starts again to use it", lambda: machine.process.poll() is not None, 20)
        check("never stopped by itself", not re.search(r"Guru Meditation|abort\(\)|assert failed|Backtrace", machine.said()))
    print(f"All {passed} checks passed.")


if __name__ == "__main__":
    sys.exit(main())
