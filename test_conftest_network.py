"""The root conftest refuses connections that leave this machine."""

from __future__ import annotations

import socket
import threading

import pytest


def test_a_connection_off_this_machine_is_refused() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        with pytest.raises(RuntimeError, match="network connection"):
            sock.connect(("192.0.2.1", 80))  # TEST-NET-1, never routed


def test_requests_to_the_panel_are_refused() -> None:
    requests = pytest.importorskip("requests")
    with pytest.raises(Exception, match="network connection"):
        requests.get("http://192.0.2.1/api/v1/device", timeout=0.5)


def test_loopback_stays_open() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    accepted = threading.Thread(target=lambda: server.accept()[0].close())
    accepted.start()
    with socket.create_connection(server.getsockname(), timeout=2):
        pass
    accepted.join(2)
    server.close()
