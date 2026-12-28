import pytest

from drift_bridge import Missing, signals
from drift_bridge.notes import BACK, GONE, Desk, Glance, Notes, document, window


@pytest.mark.parametrize("title, expected", [
    ("Budget 2027.docx - Word", ("Budget 2027", "Word")),
    ("● main.py - drift - Visual Studio Code", ("main.py - drift", "Visual Studio Code")),
    ("*shopping.txt - Notepad", ("shopping", "Notepad")),
    ("Trip \u2013 Mozilla Firefox", ("Trip", "Mozilla Firefox")),
    ("Trip - Personal - Microsoft\u200b Edge", ("Trip - Personal", "Microsoft Edge")),
    ("Calculator", ("", "Calculator")),
    ("", ("", "")),
])
def test_the_document_in_a_window_title(title, expected):
    assert document(title) == expected


WORD, MAIL = Glance("WINWORD", "Budget 2027.docx - Word", 0), Glance("olk", "Salary - Outlook", 0)


def away(glance, idle=GONE):
    return Glance(glance.program, glance.title, idle)


def test_the_note_goes_up_when_you_leave_and_comes_down_when_you_are_back():
    desk = Desk(["Word"])
    assert desk.see(WORD, 0) is None
    assert desk.see(away(WORD, GONE - 1), 299) is None
    assert desk.see(away(WORD), 300) == signals.note("Budget 2027")
    assert desk.see(away(WORD, 9999), 9999) == signals.note("Budget 2027")
    assert desk.see(WORD, 10000) == signals.note("Budget 2027")
    assert desk.see(WORD, 10000 + BACK) is None


def test_a_short_visit_does_not_take_the_note_down():
    desk = Desk(["Word"])
    desk.see(WORD, 0)
    desk.see(away(WORD), 300)
    desk.see(WORD, 400)
    desk.see(away(WORD), 700)
    assert desk.see(WORD, 700 + BACK - 1) is not None


def test_apps_that_are_not_named_stay_private():
    desk = Desk(["Word"])
    assert desk.see(MAIL, 0) is None and desk.see(away(MAIL), 300) is None
    desk.see(WORD, 400)
    desk.see(MAIL, 500)
    assert desk.see(away(MAIL), 800)["text"] == "Budget 2027"


def test_a_program_can_be_named_too():
    desk = Desk(["nvim-qt"])
    desk.see(Glance("nvim-qt", "notes.md - NVIM", 0), 0)
    assert desk.see(Glance("LockApp", "", GONE), 300)["text"] == "notes.md"


def test_a_note_pinned_by_hand_stays_whatever_happens(tmp_path):
    pin, glance = tmp_path / "note.txt", [WORD]
    source = Notes(pin, ["Word"], lambda: glance[0])
    assert source.read() == {"note": None}
    pin.write_text("Call the plumber", "utf-8")
    assert source.read()["note"]["text"] == "Call the plumber"
    glance[0] = away(WORD)
    assert source.read()["note"]["text"] == "Call the plumber"
    pin.unlink()
    assert source.read()["note"]["text"] == "Budget 2027"


def test_without_work_apps_only_its_own_note_is_taken_down(tmp_path):
    pin = tmp_path / "note.txt"
    source = Notes(pin, (), None)
    assert source.read() == {}
    pin.write_text("Call the plumber", "utf-8")
    assert source.read()["note"]["text"] == "Call the plumber"
    pin.unlink()
    assert source.read() == {"note": None}
    assert source.read() == {}


def test_other_systems_are_told_plainly():
    with pytest.raises(Missing, match="Windows"):
        window()
