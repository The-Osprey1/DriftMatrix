"""Builds the engine once for all the tests."""

import functools

import drive
import pytest


@pytest.fixture(scope="session")
def gen(tmp_path_factory):
    folder = tmp_path_factory.mktemp("gen")
    drive.compile_art(folder)
    return folder


@pytest.fixture(scope="session")
def careful(gen, tmp_path_factory):
    """Programs that stop at the first bad memory access or number."""
    names = ("probe", "fuzz", "soak")
    return drive.compile_programs(gen, tmp_path_factory.mktemp("careful"), [drive.TESTS / f"{n}.cpp" for n in names], drive.CAREFUL)


@pytest.fixture(scope="session")
def plain(gen, tmp_path_factory):
    return drive.compile_programs(gen, tmp_path_factory.mktemp("plain"), [drive.V2 / "tools" / "preview.cpp"])


@pytest.fixture(scope="session")
def one_probe(careful):
    probe = drive.Probe(careful / "probe")
    yield probe
    assert probe.close() == 0


@pytest.fixture
def probe(one_probe):
    """Asks the engine questions. Starts with no signals."""
    one_probe("forget")
    return one_probe


@pytest.fixture(scope="session")
def play(plain):
    return functools.partial(drive.play, plain / "preview")
