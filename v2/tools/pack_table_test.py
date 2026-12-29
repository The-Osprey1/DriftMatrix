"""Packs the table-top test into one zip file: the firmware, the program that
loads it, and the guide.

    v2/firmware/build.sh waveshare
    python v2/tools/pack_table_test.py DriftMatrix-table-test.zip
"""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "table_test"
GUIDE = ROOT / "docs" / "table-test"


def plan_of(build: Path) -> tuple[dict, list]:
    args = json.loads((build / "flasher_args.json").read_text("utf-8"))
    parts = sorted(args["flash_files"].items(), key=lambda part: int(part[0], 16))
    images = [(at, Path(name).name, (build / name).read_bytes()) for at, name in parts]
    plan = {
        "version": (ROOT / "firmware" / "version.txt").read_text("utf-8").strip(),
        "board": build.name,
        "chip": args["extra_esptool_args"]["chip"],
        "options": args["write_flash_args"],
        "files": [{"at": at, "name": name, "sha256": hashlib.sha256(data).hexdigest()} for at, name, data in images],
    }
    return plan, images


def pack(build: Path | None, to: Path) -> dict:
    """Without a build, everything but the firmware goes in."""
    plan, images = plan_of(build) if build else ({}, [])
    top = "DriftMatrix table test"
    with zipfile.ZipFile(to, "w", zipfile.ZIP_DEFLATED) as z:
        for file in ("START HERE.txt", "Table test.bat", "table_test.py"):
            z.write(TOOL / file, f"{top}/{file}")
        for file in sorted(GUIDE.glob("*")):
            z.write(file, f"{top}/{file.name}")
        if plan:
            z.writestr(f"{top}/software/files.json", json.dumps(plan, indent=1))
        for _, name, data in images:
            z.writestr(f"{top}/software/{name}", data)
    return plan


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("to", type=Path)
    parser.add_argument("--build", type=Path, default=ROOT / "firmware" / "build" / "waveshare")
    parser.add_argument("--without-firmware", action="store_true", help="only the program and the guide, to try them out")
    args = parser.parse_args()
    plan = pack(None if args.without_firmware else args.build, args.to)
    holds = f"DriftMatrix {plan['version']} for {plan['board']}" if plan else "without firmware"
    print(f"{args.to}: {holds}, {args.to.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
