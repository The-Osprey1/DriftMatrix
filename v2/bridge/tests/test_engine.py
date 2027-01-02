"""Every kind of signal this package makes, given to the display's own reader.

The stand-in display shows that the protocol is kept; this shows that the
engine takes the same meaning from it. Needs a C++ compiler.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from drift_bridge import signals

CORE = Path(__file__).resolve().parents[2] / "core"
COMPILER = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
NOW = 1_798_488_000

READER = r"""
#include <cstdio>
#include <cstring>
#include "drift/feeds.h"
using namespace drift;
int main() {
  static Signals s;
  static char line[4096];
  while (fgets(line, sizeof line, stdin)) {
    size_t n = strcspn(line, "\n");
    printf("%s\n", apply_signal(line, n, %NOW%.0, 0, s) ? "taken" : "refused");
  }
  printf("media|%d|%s|%s|%.1f|%.1f|%06X|%06X\n", s.media.playing, s.media.title.s, s.media.artist.s, s.media.position,
         s.media.length, unsigned(s.media.label), unsigned(s.media.label2));
  printf("computer|%d|%d|%d|%d\n", s.computer.cpu, s.computer.gpu, s.computer.gpu_temp, s.computer.memory);
  printf("event|%s|%.0f\n", s.event.title.s, s.event.starts);
  printf("note|%s\n", s.note.text.s);
  printf("message|%s|%s|%06X\n", s.message.from.s, s.message.text.s, unsigned(s.message.colour));
}
"""


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    if not COMPILER:
        pytest.skip("no C++ compiler")
    folder = tmp_path_factory.mktemp("engine")
    (folder / "reader.cpp").write_text(READER.replace("%NOW%", str(NOW)))
    built = subprocess.run(
        [COMPILER, "-std=c++17", "-O1", f"-I{CORE / 'include'}", str(folder / "reader.cpp"),
         *(str(CORE / "src" / f) for f in ("feeds.cpp", "json.cpp", "almanac.cpp", "astro.cpp")), "-o", str(folder / "reader")],
        capture_output=True, text=True)
    assert built.returncode == 0, built.stderr[-2000:]

    def read(*sent):
        lines = "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sent)
        said = subprocess.run([str(folder / "reader")], input=lines, capture_output=True, text=True, encoding="utf-8")
        *answers, media, computer, event, note, message = said.stdout.splitlines()
        assert answers == ["taken"] * len(sent)
        return dict(line.split("|", 1) for line in (media, computer, event, note, message))

    return read


def test_the_engine_takes_every_fact_as_it_was_meant(engine):
    long = "A rather long name for a meeting about the budget of 2027 and beyond"
    found = engine(
        signals.media("Déjà vu", "Łukasz & co", 12.5, 200, ("#FF5A4A", "#FFC94A")),
        {"type": "computer", "cpu": 40, "gpu": 90, "gpu_temp": 71, "memory": 55},
        signals.event(long, NOW + 600),
        signals.note("Budget 2027"),
        signals.message("Dinner at seven?", "Ana", "#7CE0FF"))
    assert found == {
        "media": "1|Déjà vu|Lukasz & co|12.5|200.0|FF5A4A|FFC94A",
        "computer": "40|90|71|55",
        "event": f"{signals.plain(long, 47)}|{NOW + 600}",  # cut by us, not by the engine
        "note": "Budget 2027",
        "message": "Ana|Dinner at seven?|7CE0FF"}


def test_the_longest_texts_fit_the_engine(engine):
    full = "é" * 200
    song, letter = signals.media(full, full), signals.message(full, full)
    found = engine(song, letter, signals.event(full, NOW + 60), signals.note(full))
    assert found["media"].startswith(f"1|{song['title']}|{song['artist']}|")
    assert found["message"].startswith(f"{letter['from']}|{letter['text']}|")


def test_every_fact_can_be_cleared(engine):
    kinds = ("media", "computer", "event", "note", "message")
    found = engine(signals.media("One", "Two", 1, 2), signals.note("Three"), *(signals.clear(kind) for kind in kinds))
    assert found["media"].startswith("0||") and found["note"] == ""
