"""Pack paired 32×8 frame buffers into the offline review player."""
from html import escape
import json
from pathlib import Path


def write_player(out: Path, records: list[dict], *, title: str, subtitle: str, note: str, columns: int):
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    for token, value in {
        "TITLE": escape(title),
        "HEADING": escape(title).replace("&amp;", "<em>&amp;</em>"),
        "SUBTITLE": escape(subtitle),
        "NOTE": escape(note),
        "COLUMNS": str(columns),
    }.items():
        template = template.replace(f"__{token}__", value)
    payload = json.dumps(records, separators=(",", ":")).replace("<", r"\u003c")
    (out / "index.html").write_text(template.replace("__CLIPS__", payload), encoding="utf-8")
