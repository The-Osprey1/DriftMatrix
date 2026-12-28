"""The simulator answers as docs/protocol.md says, so what is built against it
also works with the device."""

import json
import sys
import threading
import time
import urllib.error
import urllib.request

import drive
import pytest

sys.path.insert(0, str(drive.V2 / "tools"))
import simulator  # noqa: E402


@pytest.fixture(scope="module")
def ask(gen, tmp_path_factory):
    patch = pytest.MonkeyPatch()
    patch.setenv("GEN", str(gen))
    patch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.mktemp("cache")))
    sim = simulator.Simulator(now=1798483200)
    server = simulator.serve(sim)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, path, body=None, key=simulator.KEY, headers={}):
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", data, headers, method=method)
        if key:
            request.add_header("Authorization", f"Bearer {key}")
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    yield ask
    server.shutdown()
    sim.stop()
    patch.undo()


def test_hello_needs_no_key_and_the_rest_does(ask):
    status, body = ask("GET", "/hello", key=None)
    assert status == 200 and json.loads(body)["name"] == "driftmatrix"
    for method, path in [("GET", "/state"), ("GET", "/screen"), ("GET", "/settings"), ("POST", "/signal"), ("POST", "/restart")]:
        assert ask(method, path, b"{}" if method == "POST" else None, key="wrong")[0] == 401


def test_a_signal_and_a_bad_list(ask):
    assert ask("POST", "/signal", {"type": "note", "text": "chapter four"})[0] == 204
    status, body = ask("POST", "/signal", [{"type": "note", "text": "a"}, {"type": "nonsense"}])
    assert status == 400 and json.loads(body)["error"]
    assert ask("POST", "/signal", b"x" * 5000)[0] == 413


def test_the_screen_is_a_whole_picture(ask):
    for _ in range(50):  # the first one takes a moment
        status, picture = ask("GET", "/screen")
        assert status == 200 and len(picture) == drive.SIZE
        if any(picture):
            return
        time.sleep(0.1)
    raise AssertionError("the screen stayed black")


def test_settings_keep_the_rest_and_hide_the_password(ask):
    assert ask("PUT", "/settings", {"metric": True, "wifi": {"ssid": "Home", "password": "a long secret"}})[0] == 200
    settings = json.loads(ask("GET", "/settings")[1])
    assert settings["metric"] is True and settings["lat"] == 36.62
    assert "a long secret" not in json.dumps(settings) and settings["wifi"]["password_set"]
    status, body = ask("PUT", "/settings", {"brightness": 7})
    assert status == 400 and "Brightness" in json.loads(body)["error"]


def test_another_name_in_the_browser_gets_nothing(ask):
    # A page elsewhere can point a name of its own at the display.
    status, body = ask("GET", "/hello", headers={"Host": "example.com"})
    assert status == 403 and "address" in json.loads(body)["error"]
    assert ask("GET", "/hello", headers={"Host": "driftmatrix.local"})[0] == 200


def test_state_says_a_dive_goes_on_behind_a_warning(ask):
    ask("POST", "/signal", [{"type": "focus", "minutes": 25}, {"type": "alert", "level": "warning", "text": "Wind", "minutes": 60}])
    time.sleep(0.3)
    state = json.loads(ask("GET", "/state")[1])
    assert state["story"] == "alert" and state["diving"]
