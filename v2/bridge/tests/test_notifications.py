from datetime import datetime, timedelta, timezone

import pytest
from fake_windows import Windows, toast

from drift_bridge import Missing, Trouble
from drift_bridge.notifications import Inbox, Notifications, Toast, as_message, is_named


@pytest.mark.parametrize("app, named", [
    ("Microsoft Teams", True), ("Microsoft Teams (work or school)", True), ("teams", True),
    ("Steamteams", False), ("Teamsters", False), ("Outlook", False), ("", False),
])
def test_an_app_is_named_by_whole_words(app, named):
    assert is_named(app, ["Teams"]) is named


def test_nothing_is_named_until_someone_does():
    assert not is_named("Microsoft Teams", [])


def test_the_sender_comes_from_the_first_line():
    assert as_message("Phone Link", ["Ana", "Dinner at seven?", "Bring wine"]) == {
        "type": "message", "from": "Ana", "text": "Dinner at seven? Bring wine"}
    assert as_message("Outlook", ["Your parcel has arrived"]) == {
        "type": "message", "from": "Outlook", "text": "Your parcel has arrived"}
    assert as_message("Teams", ["", " "]) is None
    assert as_message("Teams", ["Ana", "\U0001F44D"]) is None


def look(inbox, now, *toasts):
    found = inbox.look([Toast(i, app, created, lambda w=words: w) for i, app, created, words in toasts], now)
    return found.get("message")


def test_each_notification_is_told_once_and_old_ones_never():
    inbox = Inbox(["Teams"])
    waiting = (1, "Teams", 900, ["Ana", "Before we started"])
    assert look(inbox, 1000, waiting) is None
    new = (2, "Teams", 1004, ["Ana", "Hello"])
    assert look(inbox, 1005, waiting, new)["text"] == "Hello"
    assert look(inbox, 1010, waiting, new) is None
    assert look(inbox, 1015) is None                    # dismissed
    assert look(inbox, 1020, waiting, new) is None      # and back in the list
    assert look(inbox, 9000, (3, "Teams", 5000, ["Ana", "While you slept"])) is None


def test_of_several_at_once_the_newest_is_shown():
    inbox = Inbox(["Teams"])
    look(inbox, 1000)
    assert look(inbox, 1005, (1, "Teams", 1003, ["Ana", "b"]), (2, "Teams", 1004, ["Bo", "c"]),
                (3, "Teams", 1001, ["Ana", "a"]))["from"] == "Bo"


@pytest.fixture
def windows(monkeypatch):
    found = Windows()
    found.install(monkeypatch)
    return found


def test_words_of_other_apps_are_never_even_read(windows):
    source = Notifications(["Teams"])
    source.read()
    now = datetime.now(timezone.utc)
    windows.toasts = [toast(1, "My Bank", now, "Balance", "123", secret=True),
                      toast(2, "Microsoft Teams", now - timedelta(seconds=3), "Ana", "Hello"),
                      toast(3, "Microsoft Teams", now - timedelta(hours=3), "Bo", "Old", secret=True)]
    assert source.read() == {"message": {"type": "message", "from": "Ana", "text": "Hello"}}
    assert source.read() == {}


def test_an_app_that_was_removed_has_no_name(windows):
    source = Notifications(["Teams"])
    source.read()
    lost = toast(1, "Teams", datetime.now(timezone.utc), "Ana", "Hello", secret=True)
    lost.app_info = None
    windows.toasts = [lost]
    assert source.read() == {}


def test_when_windows_says_no_it_says_where_to_allow_it(windows):
    windows.allowed = False
    with pytest.raises(Trouble, match="Privacy & security"):
        Notifications(["Teams"]).read()


def test_without_windows_it_says_what_to_install():
    with pytest.raises(Missing, match="pip install"):
        Notifications(["Teams"])
