"""Put the engine and the pictures into the page: v2/sim/index.html + drift.wasm -> one file.

    python v2/sim/page.py drift.wasm out.html
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path

CASE = Path(__file__).parents[1] / "hardware" / "case"


def main() -> int:
    wasm, out = Path(sys.argv[1]), Path(sys.argv[2])
    page = (Path(__file__).parent / "index.html").read_text("utf-8")
    for mark, what in (("ENGINE_GOES_HERE", wasm), ("PICTURE_GOES_HERE", CASE / "front.jpg"),
                       ("MONITOR_GOES_HERE", CASE / "on-a-monitor.jpg"),
                       ("SWAP_GOES_HERE", CASE / "front-swap.jpg")):
        if page.count(mark) != 1:
            raise SystemExit(f"index.html must say {mark} once")
        page = page.replace(mark, base64.b64encode(what.read_bytes()).decode())
    out.write_text(page, "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
