import socket

import pytest
from fake_display import KEY

from drift_bridge.display import Away, Display, Refused, WrongKey


def test_one_signal_goes_alone_and_several_as_a_list(fake):
    display = Display(fake.address, KEY)
    display.tell([{"type": "focus", "minutes": 25}])
    display.tell([{"type": "focus", "stop": True}, {"type": "clear", "what": "note"}])
    assert [body for *_, body in fake.requests] == [
        {"type": "focus", "minutes": 25}, [{"type": "focus", "stop": True}, {"type": "clear", "what": "note"}]]
    assert fake.headers[0]["Authorization"] == f"Bearer {KEY}"
    assert fake.headers[0]["Host"] == f"127.0.0.1:{fake.port}"


def test_the_key_stays_home_when_it_is_not_needed(fake):
    assert Display(fake.address, KEY).hello()["name"] == "driftmatrix"
    assert "Authorization" not in fake.headers[0]


def test_answers_become_words(fake):
    with pytest.raises(WrongKey, match="settings page"):
        Display(fake.address, "AAAA").tell([{"type": "focus", "stop": True}])
    with pytest.raises(Refused, match="A focus has no speed"):
        Display(fake.address, KEY).tell([{"type": "focus", "speed": 3}])
    fake.answer_with = 503
    with pytest.raises(Away, match="busy"):
        Display(fake.address, KEY).state()


def test_it_is_never_led_elsewhere(fake, monkeypatch):
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")  # nothing listens there
    fake.answer_with = 302
    with pytest.raises(Refused):
        Display(fake.address, KEY).state()
    assert len(fake.requests) == 1


def test_a_name_that_leads_out_of_the_house_gets_nothing(monkeypatch):
    def outside(host, port, **_):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", outside)
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("it spoke to a stranger"))
    with pytest.raises(Away, match="not on the home network"):
        Display("http://driftmatrix.local", KEY).state()


def test_no_answer_is_said_without_the_key(fake):
    fake.stop()
    with pytest.raises(Away) as caught:
        Display(fake.address, KEY).state()
    assert KEY not in str(caught.value) and "does not answer" in str(caught.value)



@pytest.mark.parametrize("status", [401, 404])
def test_the_address_is_looked_up_again_when_a_stranger_answers(fake, monkeypatch, status):
    looked = []

    def find(host, port, *_, **__):
        if host == "driftmatrix.local":
            looked.append(host)
        return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))][host != "driftmatrix.local":]

    monkeypatch.setattr(socket, "getaddrinfo", find)
    display = Display(f"http://driftmatrix.local:{fake.port}", KEY)
    display.state(), display.state()
    assert len(looked) == 1
    fake.answer_with = status
    for _ in range(2):
        with pytest.raises((WrongKey, Refused)):
            display.state()
    assert len(looked) == 2
