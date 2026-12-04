"""Control the panel-owned focus timer from the LAN using standard Python."""
import argparse
import json
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


def control(panel, action, minutes, *, request, now):
    endpoint = panel.rstrip("/") + "/api/v1/apps/focuslocal/data"
    state = request(endpoint, None).get("session", 0)
    if type(state) is not int or state < -86400:
        raise ValueError("invalid timer state on panel")
    stamp = int(now())
    if action == "start":
        value = stamp + 60 * minutes
    elif action == "cancel":
        value = 0
    elif action == "pause" and 0 < state - stamp <= 86400:
        value = -(state - stamp)
    elif action == "resume" and state < 0:
        value = stamp - state
    else:
        value = state
    if value != state:
        receipt = request(endpoint, {"session": value})
        if receipt.get("ok") is not True or receipt.get("error"):
            raise ValueError("panel did not confirm a healthy timer script")
    if value < 0:
        return f"Paused with {-value} seconds remaining"
    if value > stamp:
        return f"Running with {value - stamp} seconds remaining"
    return "Finished" if value else "Idle"


def panel_request(url, payload):
    body = None if payload is None else json.dumps(payload).encode()
    req = Request(url, data=body, method="GET" if body is None else "PATCH",
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=5) as response:
        result = json.load(response)
    if not isinstance(result, dict):
        raise ValueError("unexpected panel response")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", help="panel URL, e.g. http://pixelclock.local")
    parser.add_argument("action", choices=("start", "status", "pause", "resume", "cancel"))
    parser.add_argument("--minutes", type=int, default=25)
    args = parser.parse_args()
    if not 1 <= args.minutes <= 1440:
        parser.error("choose a duration from 1 to 1440 minutes")
    try:
        print(control(args.panel, args.action, args.minutes, request=panel_request, now=time.time))
    except (OSError, URLError, ValueError) as error:
        parser.exit(1, f"Timer request failed: {error}\n")
