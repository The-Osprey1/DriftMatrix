"""Every sender that calls a public service names the project the same way."""

from __future__ import annotations

import re
from pathlib import Path

import http_identity

ROOT = Path(__file__).resolve().parent


def test_the_weather_service_copy_matches() -> None:
    import weather.nws as nws

    assert nws.USER_AGENT == http_identity.USER_AGENT


def test_the_header_carries_a_way_to_reach_the_project() -> None:
    assert re.fullmatch(r"DriftMatrix/\S+ \(\+https://\S+\)", http_identity.USER_AGENT)


def test_no_sender_keeps_its_own_user_agent_string() -> None:
    """The old per-sender names (AWTRIX-WeatherBrief/1.0 and so on) stay gone."""
    offenders = []
    for path in [*ROOT.glob("*.py"), *ROOT.glob("weather/*.py")]:
        if path.name.startswith("test_") or path.name in {"http_identity.py", "nws.py"}:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"""["']User-Agent["']\s*:\s*["']""", line):
                offenders.append(f"{path.relative_to(ROOT)}:{number}")
    assert offenders == []
