"""The JSON reader against Python's, on good, bad, cut and scrambled texts."""

import json
import math
import random
import subprocess

import pytest

from drive import DATA

GOOD = [
    "{}", "[]", '""', "0", "-0", "true", "false", "null", " \t\r\n[ ] ", "[1,2,3]", '{"a":1}', '{"":0}', '{"a":{"b":[{"c":null}]}}',
    "[1.5e3,-2E-2,0.125,1e+2,10]", r'"\"\\\/\b\f\n\r\t"', r'"\u0041\u00e9\u20ac"', r'"\ud83d\ude00"', '"é € 😀"',
    '{"a":1,"a":2}', '{"x" : [ 1 , "}" , "]" ] , "y" : "{" }', '"\x7f"', "[[[[[[[[[[[[[[[[[[[[[[[[]]]]]]]]]]]]]]]]]]]]]]]]",
]  # fmt: skip
BAD = [
    "", " ", "{", "}", "[", "]", "[1,]", "[,1]", "[1 2]", '{"a"}', '{"a":}', '{"a":1,}', "{a:1}", '{"a":1 "b":2}', "{1:2}", '{"a",1}',
    "'a'", '"', '"\\"', '"\\x"', '"\\u12"', '"\\u12g4"', '"a\nb"', '"\t"', "01", "-", "+1", ".5", "1.", "1e", "1e+", "0x10", "--1",
    "tru", "True", "nul", "NaN", "Infinity", "-Infinity", "1 1", "{} {}", "[1}", '{"a":1]', "[1]]", "// a\n1", '{"a"::1}', "[\x00]", "\ufeff{}",
    "[[[[[[[[[[[[[[[[[[[[[[[[[1]]]]]]]]]]]]]]]]]]]]]]]]]",
]  # fmt: skip


def plain(value):
    """Python's reading of a text, as the probe shows it."""
    if isinstance(value, Pairs):
        return [plain(v) for _, v in value.pairs]
    if isinstance(value, list):
        return [plain(v) for v in value]
    if isinstance(value, str):
        # Control characters become spaces, half a surrogate pair a "?".
        return "".join(" " if c < " " else "?" if 0xD800 <= ord(c) < 0xE000 else c for c in value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if abs(value) < 1e308 else "huge"
    return value


class Pairs:
    """An object that keeps repeated names, as the engine does."""

    def __init__(self, pairs):
        self.pairs = pairs


def refuse(word):
    raise ValueError(word)


def reading(text):
    """What a strict reader makes of these bytes, and whether it could."""
    try:
        return plain(json.loads(text.decode(), object_pairs_hook=Pairs, parse_constant=refuse)), True
    except ValueError:
        return None, False


def close(a, b):
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(map(close, a, b))
    if isinstance(a, float):
        return isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=1e-13, abs_tol=1e-300)
    return a == b


@pytest.mark.parametrize("text", GOOD)
def test_good(probe, text):
    answer = probe("json", text.encode())
    assert answer["ok"]
    assert close(reading(text.encode())[0], answer["value"])


@pytest.mark.parametrize("text", BAD)
def test_bad(probe, text):
    assert not probe("json", text.encode())["ok"]


def test_nesting_has_a_limit(probe):
    """24 levels are read, far more than any service sends; more is refused, and
    a million cannot use up the stack."""
    assert probe("json", b"[" * 24 + b"]" * 24)["ok"]
    assert not probe("json", b"[" * 25 + b"]" * 25)["ok"]
    assert not probe("json", b"[" * 60000)["ok"]
    assert not probe("json", b'{"a":' * 20000 + b"1" + b"}" * 20000)["ok"]


@pytest.mark.parametrize("name", ["forecast.json", "air.json", "tides.json", "alerts.json", "quakes.json"])
def test_cut_at_every_byte(probe, name):
    text = (DATA / name).read_bytes().strip()
    text = text if len(text) < 2500 else json.dumps(json.loads(text), separators=(",", ":")).encode()[:2500]
    whole = reading(text)[1]
    for end in range(len(text)):
        assert not probe("json", text[:end])["ok"], end
    assert probe("json", text)["ok"] == whole


def test_the_same_verdict_as_python(probe):
    """4,000 texts with a few bytes changed, dropped, doubled or swapped."""
    dice = random.Random(11)
    seeds = [t.encode() for t in GOOD + BAD] + [b'{"type":"message","from":"Ana","text":"Dinner at \\u0037?","n":[1,-2.5e1,{"x":null}]}'] * 40
    good = 0
    for _ in range(4000):
        text = bytearray(dice.choice(seeds))
        for _ in range(dice.randrange(1, 4)):
            at = dice.randrange(len(text) + 1)
            kind = dice.randrange(4)
            if kind == 0:
                text[at:at] = dice.choice([b'"', b"\\", b"{", b"}", b"[", b"]", b",", b":", b"0", b"-", b"e", b".", b"\\u", b" ", b"t", b"\n"])
            elif kind == 1:
                del text[at : at + dice.randrange(1, 4)]
            elif kind == 2:
                text[at:at] = text[at : at + dice.randrange(1, 9)]
            elif text:
                text[at % len(text)] = dice.choice(b'"\\{}[],:0123456789.eE+-truefalsn /')
        text = bytes(text)
        if text.count(b"[") + text.count(b"{") > 24 or text.decode("utf-8", "replace").encode() != text:
            continue  # too deep, or half a letter, which test_fuzz looks after
        want, ok = reading(text)
        answer = probe("json", text)
        assert bool(answer["ok"]) == ok, text
        if ok:
            good += 1
            assert close(want, answer["value"]), (text, want, answer["value"])
    assert good > 300


def test_numbers(probe):
    for text in ("0", "-0", "12", "-12.5", "0.1", "3.14159265358979", "1e-7", "123456789012", "1798484400", "2.5E+3", "1e300", "5e-324", "0.000001"):
        assert probe("number", text.encode(), 9) == pytest.approx(float(text), rel=1e-13), text
    assert probe("number", b"1e400", 9) == probe("number", b"9" * 400, 9) == "huge"
    assert probe("number", b"1e99999999999", 9) == "huge"
    assert probe("number", b"1e-99999999999", 9) == 0
    assert probe("number", b"0e99999999999", 9) == 0
    # Some services put numbers in quotes; a sentence that starts with one is not a number.
    assert probe("number", b'"4.5"', 9) == 4.5
    for other in (b'"4.5 ft"', b'"2026-12-28"', b'""', b'"-"', b'"four"', b"true", b"null", b"[1]", b"{}"):
        assert probe("number", other, 9) == 9, other


def test_text_is_cut_between_letters(probe):
    for text in ("plain words", "éééééé", "€€€€", "😀😀😀", "aé€😀b", r"😀", r"\u00e9\u00e9"):
        whole = json.loads(f'"{text}"').encode()
        for size in range(1, len(whole) + 3):
            length, hexed, end = probe("cut", f'"{text}"'.encode(), size)
            got = bytes.fromhex(hexed)
            assert length < size and end == 0
            assert whole.startswith(got)
            got.decode()  # whole characters only
            left = whole[len(got) :].decode()
            assert not left or len(got) + len(left[0].encode()) >= size  # and as many as fit


def test_fuzz(careful):
    """Every reader of outside text, with 400,000 broken ones (see fuzz.cpp)."""
    files = sorted(p for p in DATA.glob("*.json") if p.stat().st_size < 40000)
    done = subprocess.run([careful / "fuzz", "400000", *files], capture_output=True, text=True)
    print(done.stdout)
    assert done.returncode == 0, done.stderr[-3000:]
