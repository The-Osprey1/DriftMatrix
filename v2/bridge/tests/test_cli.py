import json

import pytest
from fake_display import KEY

from drift_bridge.cli import main


@pytest.fixture
def ask(fake, tmp_path):
    path = tmp_path / "bridge.toml"
    path.write_text(f'address = "{fake.address}"\nkey = "{KEY}"\nmedia = false\ncomputer = false\n', "utf-8")
    return lambda *words: main(["--settings", str(path), *words])


@pytest.mark.parametrize("words, signal", [
    (["focus", "25"], {"type": "focus", "minutes": 25}),
    (["focus", "5", "--rest"], {"type": "focus", "minutes": 5, "rest": True}),
    (["focus", "stop"], {"type": "focus", "stop": True}),
    (["note", "Call", "the", "plumber"], {"type": "note", "text": "Call the plumber"}),
    (["note"], {"type": "clear", "what": "note"}),
    (["message", "Dinner at seven?", "--from", "Ana", "--colour", "#7CE0FF"],
     {"type": "message", "text": "Dinner at seven?", "from": "Ana", "colour": "#7CE0FF"}),
    (["send", "quake", "magnitude=4.2", "away=12", "place=Big Sur"],
     {"type": "quake", "magnitude": 4.2, "away": 12, "place": "Big Sur"}),
    (["send", '{"type":"focus","minutes":25}'], {"type": "focus", "minutes": 25}),
    (["send", "event", "title=1984", "minutes=30"], {"type": "event", "title": "1984", "minutes": 30}),
    (["note", " "], {"type": "clear", "what": "note"}),
])
def test_one_command_is_one_signal(ask, fake, words, signal):
    assert ask(*words) == 0
    assert fake.signals() == [signal]


@pytest.mark.parametrize("words, gesture", [
    (["turn", "down"], {"do": "turn", "steps": 1}),
    (["turn", "up"], {"do": "turn", "steps": -1}),
    (["turn", "up", "3"], {"do": "turn", "steps": -3}),
    (["press"], {"do": "press"}),
    (["hold"], {"do": "hold"}),
])
def test_the_knob(ask, fake, words, gesture):
    assert ask(*words) == 0
    assert fake.requests[-1][2:] == ("/gesture", gesture)


@pytest.mark.parametrize("words, expected", [
    (["focus", "soon"], "how many minutes"),
    (["focus", "900"], "The minutes of this focus is not right"),
    (["send", "quake", "4.2"], "name=value"),
    (["send", '{"type":'], "not complete JSON"),
])
def test_a_mistake_is_said_and_noticed_by_the_shortcut(ask, capsys, words, expected):
    assert ask(*words) == 1
    said = capsys.readouterr()
    assert expected in said.err and KEY not in said.err + said.out


def test_a_pinned_note_is_kept_for_run(ask, tmp_path):
    ask("note", "Call the plumber")
    assert (tmp_path / "note.txt").read_text("utf-8") == "Call the plumber"
    ask("note")
    assert not (tmp_path / "note.txt").exists()


def test_check_tells_the_display_nothing(ask, fake, capsys):
    assert ask("check") == 0
    said = capsys.readouterr().out
    assert "driftmatrix answers" in said and "accepted" in said and KEY not in said
    assert [method for _, method, *_ in fake.requests] == ["GET", "GET"]


def test_check_names_what_is_missing(fake, tmp_path, capsys):
    path = tmp_path / "bridge.toml"
    path.write_text(f'address = "{fake.address}"\nkey = "WRONG"\ncalendars = ["/nowhere.ics"]\nnotifications = ["Teams"]\n')
    assert main(["--settings", str(path), "check"]) == 1
    said = capsys.readouterr().out
    assert "does not accept the key" in said
    assert "winrt-Windows.Media.Control" in said and "winrt-Windows.UI.Notifications.Management" in said
    assert "not where the settings say" in said


def test_a_display_that_is_off(ask, fake, capsys):
    fake.stop()
    assert ask("press") == 1
    assert "does not answer" in capsys.readouterr().err


def test_json_goes_out_as_it_came_in(ask, fake):
    both = [{"type": "note", "text": "a"}, {"type": "clear", "what": "note"}]
    assert ask("send", json.dumps(both)) == 0
    assert fake.signals() == both


def test_a_note_that_cannot_be_drawn_leaves_the_old_one(ask, fake, tmp_path, capsys):
    ask("note", "chapter four")
    assert ask("note", "買い物") == 1 and "none of those letters" in capsys.readouterr().err
    assert len(fake.signals()) == 1 and (tmp_path / "note.txt").read_text("utf-8") == "chapter four"
