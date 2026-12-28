"""Put the engine into the page: v2/sim/index.html + drift.wasm -> one file.

    python v2/sim/page.py drift.wasm out.html
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path


def main() -> int:
    wasm, out = Path(sys.argv[1]), Path(sys.argv[2])
    page = (Path(__file__).parent / "index.html").read_text("utf-8")
    mark = "ENGINE_GOES_HERE"
    if page.count(mark) != 1:
        raise SystemExit("index.html must name the engine's place once")
    out.write_text(page.replace(mark, base64.b64encode(wasm.read_bytes()).decode()), "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
