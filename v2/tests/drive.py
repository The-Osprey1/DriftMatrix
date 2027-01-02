"""Ways to build the engine and to drive it from the tests."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TESTS = Path(__file__).resolve().parent
V2 = TESTS.parent
DATA = TESTS / "data"
sys.path.insert(0, str(V2 / "tools"))
import build_art  # noqa: E402

CXX = os.environ.get("CXX", "c++")
# Fused multiply-add would round differently from one machine to the next.
FLAGS = ["-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-ffp-contract=off"]
CAREFUL = ["-fsanitize=address,undefined,float-cast-overflow", "-fno-sanitize-recover=all"]

WIDTH, HEIGHT = 128, 32
SIZE = WIDTH * HEIGHT * 3


def compile_art(gen):
    """The art as it is drawn now, whatever state core/gen is in."""
    head, body = build_art.compile_art()
    (gen / "art.h").write_text(head, "utf-8")
    (gen / "art.cpp").write_text(body, "utf-8")


def compile_programs(gen, out, programs, flags=()):
    """Compiles the core with these flags and links each program with it. A
    warning is a failure."""
    core = [*sorted((V2 / "core" / "src").glob("*.cpp")), gen / "art.cpp"]
    options = [CXX, *FLAGS, *flags, f"-I{V2 / 'core' / 'include'}", f"-I{gen}"]

    def run(*words):
        done = subprocess.run([*options, *words], capture_output=True, text=True)
        assert done.returncode == 0 and not done.stderr, done.stderr

    def part(source):
        return out / f"{source.stem}.o"

    with ThreadPoolExecutor(os.cpu_count()) as pool:
        list(pool.map(lambda source: run("-c", source, "-o", part(source)), core + programs))
        list(pool.map(lambda main: run(*map(part, [*core, main]), "-o", out / main.stem), programs))
    return out


class Probe:
    """One question, one answer (see probe.cpp)."""

    def __init__(self, program):
        self.process = subprocess.Popen([program], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def __call__(self, *words):
        line = " ".join((w.hex() or "-") if isinstance(w, bytes) else str(w) for w in words)
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()
        answer = self.process.stdout.readline()
        assert answer, f"the engine stopped at: {line[:300]}"
        return json.loads(answer)

    def close(self):
        self.process.stdin.close()
        return self.process.wait()


class Info:
    """One `info` line of the preview program."""

    STORIES = ["idle", "welcome", "media", "event", "focus", "message", "quake", "alert", "notice"]
    PLACES = ["moon", "sky", "shore", "reef", "deep"]

    def __init__(self, line):
        words = line.split(" ", 8)
        self.story, self.place = self.STORIES[int(words[1])], self.PLACES[int(words[3])]
        self.camera, self.level = float(words[5]), float(words[7])
        self.small, self.words = words[8].removeprefix("caption [").removesuffix("]").split("] [", 1)

    def __repr__(self):
        return f"{self.story} at {self.place} {self.camera}, level {self.level}, [{self.small}] [{self.words}]"


class Show:
    """What the preview program drew and said."""

    def __init__(self, done):
        self.frames = [done.stdout[i : i + SIZE] for i in range(0, len(done.stdout), SIZE)]
        lines = done.stderr.decode("utf-8", "replace").splitlines()
        self.info = [Info(line) for line in lines if line.startswith("story ")]
        self.refused = [line for line in lines if not line.startswith("story ")]


def play(program, *commands):
    """Plays commands to tools/preview.cpp. A dictionary is sent as a signal."""
    lines = ["json " + json.dumps(c, ensure_ascii=False) if isinstance(c, dict) else c for c in commands]
    done = subprocess.run([program], input="\n".join(lines).encode() + b"\n", capture_output=True, check=True)
    return Show(done)


def pixel(frame, x, y):
    at = (y * WIDTH + x) * 3
    return tuple(frame[at : at + 3])
