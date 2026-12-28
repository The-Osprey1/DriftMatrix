"""Speaks to the display, and to nothing else.

Every request goes straight to one address on the home network: no proxy, no
following of redirects, so the key and the facts cannot end up anywhere else.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import socket
from urllib.parse import urlsplit

from drift_bridge import Trouble

TIMEOUT = 5


class Away(Trouble):
    """The display did not answer; it may later."""


class WrongKey(Trouble):
    """The display is there and does not accept the key."""


class Refused(Trouble):
    """The display understood the request and turned it down."""


class Display:
    def __init__(self, address: str, key: str) -> None:
        where = urlsplit(address)
        self.address = address.rstrip("/")
        self._host, self._port, self._key = where.hostname or "", where.port or 80, key
        self._number = ""

    def tell(self, signals: list[dict]) -> None:
        self._ask("POST", "/signal", signals if len(signals) > 1 else signals[0])

    def gesture(self, do: str, steps: int = 0) -> None:
        self._ask("POST", "/gesture", {"do": do, "steps": steps} if steps else {"do": do})

    def hello(self) -> dict:
        return self._ask("GET", "/hello", keyed=False)

    def state(self) -> dict:
        return self._ask("GET", "/state")

    def _home(self) -> str:
        """The display's number. A name that leads out of the house is refused:
        some internet providers answer every unknown name with their own."""
        if not self._number:
            places = socket.getaddrinfo(self._host, self._port, type=socket.SOCK_STREAM)
            for *_, found in sorted(places, key=lambda place: place[0] != socket.AF_INET):  # it lives at an IPv4 one
                if not ipaddress.ip_address(found[0].partition("%")[0]).is_global:
                    self._number = found[0]
                    break
            else:
                raise Away(f"{self._host} is not on the home network.")
        return self._number

    def _ask(self, method: str, path: str, body: object = None, keyed: bool = True) -> dict:
        headers = {"Host": self._host if self._port == 80 else f"{self._host}:{self._port}"}
        if keyed:
            headers["Authorization"] = f"Bearer {self._key}"
        if body is not None:
            body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
            headers["Content-Type"] = "application/json"
        try:
            connection = http.client.HTTPConnection(self._home(), self._port, timeout=TIMEOUT)
            try:
                connection.request(method, path, body, headers)
                answer = connection.getresponse()
                status, text = answer.status, answer.read(65536)
            finally:
                connection.close()
        except (OSError, http.client.HTTPException, UnicodeError):
            self._number = ""  # it may have moved
            raise Away(f"The display at {self.address} does not answer.") from None
        try:
            found = json.loads(text) if text else {}
        except ValueError:
            found = {}
        found = found if isinstance(found, dict) else {}
        if status >= 300:
            self._number = ""  # perhaps something else lives there now
        if status == 401:
            raise WrongKey("The display does not accept the key. Copy it again from the display's settings page.")
        if status >= 500:
            raise Away(f"The display at {self.address} is busy (it answered {status}).")
        if status >= 300:
            raise Refused(str(found.get("error") or f"it answered {status}"))
        return found
