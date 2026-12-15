"""How every DriftMatrix sender names itself to public web services.

api.weather.gov asks each client for a User-Agent that says who it is and how
to reach them, so a misbehaving client can be contacted rather than blocked.
A project link does that without putting personal details in every request.
``weather/nws.py`` keeps an identical copy because the weather senders run
with only ``weather/`` on ``sys.path``; ``test_http_identity.py`` keeps the two
in step.
"""

from __future__ import annotations

PROJECT_URL = "https://github.com/The-Osprey1/DriftMatrix"
USER_AGENT = f"DriftMatrix/1.0 (+{PROJECT_URL})"
