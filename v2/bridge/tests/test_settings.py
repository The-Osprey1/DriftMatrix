import pytest

from drift_bridge import Trouble
from drift_bridge.settings import Settings, load, parse

KEY = 'key = "6FQ2-9KTM-XW4B"\n'


def test_the_first_start_leaves_a_file_to_fill_in(tmp_path):
    path = tmp_path / "new" / "bridge.toml"
    with pytest.raises(Trouble, match="There is now a settings file"):
        load(path)
    with pytest.raises(Trouble, match="put the display's key"):
        load(path)
    path.write_text(path.read_text("utf-8").replace('key = ""', KEY.strip()), "utf-8")
    assert load(path) == Settings(key="6FQ2-9KTM-XW4B")


def test_nothing_private_is_on_until_it_is_named():
    settings = parse(KEY)
    assert settings.notifications == () and settings.work == () and settings.calendars == ()


def test_a_file_saved_by_notepad(tmp_path):
    path = tmp_path / "bridge.toml"
    path.write_bytes(b"\xef\xbb\xbf" + (KEY + 'work = [ "Word " ]').replace("\n", "\r\n").encode())
    assert load(path).work == ("Word",)


@pytest.mark.parametrize("text, words", [
    ("key = ", "has a mistake"),
    (KEY + 'calendars = ["C:\\Users\\me\\a.ics"]', "single quotes"),
    (KEY + "colour = true", "no setting called 'colour'"),
    (KEY + 'media = "yes"', "true or false"),
    (KEY + "media = 1", "true or false"),
    (KEY + 'notifications = "Teams"', "a list"),
    (KEY + 'notifications = [""]', "a list"),
    ("key = 12", "text in quotes"),
    ('key = "two words"', "strange letter"),
    (KEY + 'address = "driftmatrix.local"', "must look like"),
    (KEY + 'address = "https://driftmatrix.local"', "must look like"),
    (KEY + 'address = "http://driftmatrix.local/signal"', "must look like"),
    (KEY + 'address = "http://driftmatrix.local:port"', "must look like"),
    (KEY + 'address = "http://[192.168.1.50]"', "must look like"),
    (KEY + 'address = "http://192.168.1.50\uff0f"', "must look like"),
])
def test_a_mistake_is_explained(text, words):
    with pytest.raises(Trouble, match=words):
        parse(text)


def test_secrets_do_not_show_when_settings_are_printed():
    settings = parse(KEY + 'calendars = ["https://example.com/private/basic.ics"]')
    assert "6FQ2" not in repr(settings) and "private" not in repr(settings)
