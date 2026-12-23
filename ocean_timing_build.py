"""Make a temporary Ocean timing build that logs where each frame's time goes.

The build draws exactly what its source draws. Every 200 frames it logs one line:

    T 200 <frame> <water> <reef> <floor> <school> <visitor>

Each number is the sum, in milliseconds, over those 200 frames. ``frame`` is the
time between frames, ``water`` the eight water rows and their light pools,
``reef`` the scenery strokes, ``floor`` the shallows details or the twilight
motes, ``school`` the passing school and ``visitor`` the swimmer. Read them in
``GET /api/v1/logs``. Install a timing build only for a measuring session and
put the plain build back afterwards; it must still fit the 75% memory ceiling.

    python ocean_timing_build.py ocean-v5.3.ax --out docs/profiling/ocean-v5.3-timing.ax
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent

_EDITS = (
    # Accumulators, set up once.
    ("    self.school=0 self.light=128 self.surge=30000",
     "    self.tm=[0,0,0,0,0,0] self.tn=0 self.ta=0 self.tb=0\n"
     "    self.school=0 self.light=128 self.surge=30000"),
    ("  var age,turn,surge", "  var tm,tn,ta,tb\n  var age,turn,surge"),
    # Stamps inside water(): after the rows, after the reef.
    ("    var r=s.reef,i=", "    s.ta=now_ms()\n    var r=s.reef,i="),
    ("    if d<8 s.flats(-d,t,l) end", "    s.tb=now_ms()\n    if d<8 s.flats(-d,t,l) end"),
    # Stamps around each stage of draw().
    ("    self.water(d,t,dt)\n", "    var p0=now_ms()\n    self.water(d,t,dt)\n    var p1=now_ms()\n"),
    ("    self.shoal(dt,y)\n", "    self.shoal(dt,y)\n    var p2=now_ms()\n"),
    ("      self.swim(dt,y)\n    end\n  end\nend",
     "      self.swim(dt,y)\n    end\n"
     "    var m=self.tm,q=[dt,self.ta-p0,self.tb-self.ta,p1-self.tb,p2-p1,now_ms()-p2],k=0\n"
     "    while k<6 m[k]+=q[k] k+=1 end\n"
     "    self.tn+=1\n"
     "    if self.tn>=200\n"
     "      var s=\"T 200\" k=0\n"
     "      while k<6 s+=\" \"+str(m[k]) m[k]=0 k+=1 end\n"
     "      log(s) self.tn=0\n"
     "    end\n"
     "  end\nend"),
)


def timing_build(source: str) -> str:
    """Return ``source`` with timing stamps added and its version marked ``t``."""
    version = re.search(r"^# @version (\S+)$", source, re.M)
    if version is None:
        raise ValueError("Ocean source has no @version line")
    out = source.replace(version.group(0), f"# @version {version.group(1)}t", 1)
    out = out.replace(
        "# @desc ", "# TEMPORARY TIMING BUILD. Logs T 200 frame water reef floor school visitor.\n# @desc ", 1)
    for anchor, replacement in _EDITS:
        if out.count(anchor) != 1:
            raise ValueError(f"timing anchor not found exactly once: {anchor!r}")
        out = out.replace(anchor, replacement)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    text = timing_build(args.source.read_text(encoding="utf-8"))
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
