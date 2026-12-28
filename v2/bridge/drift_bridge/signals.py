"""The facts this package tells the display, as docs/protocol.md spells them.

Texts are put into letters the display can draw and cut to the length it
keeps, between words, so nothing on it looks accidentally broken off.
"""

from __future__ import annotations

import unicodedata

# What Unicode's own decomposition leaves out and people do write.
_SPELL_OUT = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2010": "-", "\u2011": "-",
    "\u2013": "-", "\u2014": "-", "\u2022": "-", "\u0142": "l", "\u0141": "L", "\u0111": "d",
    "\u0110": "D", "\u0131": "i", "\u0153": "oe", "\u0152": "OE", "\u20ac": "EUR ", "\u00a3": "GBP ",
})


def _drawable(c: str) -> bool:
    return " " <= c <= "~" or "\u00c0" <= c <= "\u00ff" or c in "°·"


def plain(text: str, most: int) -> str:
    """`text` with what the display cannot draw taken out, at most `most` bytes."""
    letters = []
    for c in unicodedata.normalize("NFC", str(text)).translate(_SPELL_OUT):
        if _drawable(c):
            letters.append(c)
        elif c.isspace():
            letters.append(" ")
        else:  # an accent the display lacks falls back to the bare letter
            letters += [b for b in unicodedata.normalize("NFKD", c) if _drawable(b)]
    clean = " ".join("".join(letters).split())
    raw = clean.encode()
    if len(raw) <= most:
        return clean
    at_word = raw[: most - 2].decode(errors="ignore").rpartition(" ")[0]
    head = at_word if len(at_word) > most / 2 else raw[: most - 3].decode(errors="ignore")
    return head.rstrip(" .,;:-") + "..."


def media(title: str, artist: str = "", position: float | None = None, length: float = 0,
          colours: tuple[str, str] | None = None) -> dict:
    name, by = plain(title, 95), plain(artist, 39)
    signal: dict = {"type": "media", "playing": True, "title": name or by or "music"}
    if name and by:
        signal["artist"] = by
    if length > 0 and position is not None:
        signal |= {"position": round(min(max(position, 0), length), 1), "length": round(length, 1)}
    if colours:
        signal["colours"] = list(colours)
    return signal


def message(text: str, sender: str = "", colour: str = "") -> dict:
    signal = {"type": "message", "text": plain(text, 79)}
    if plain(sender, 23):
        signal["from"] = plain(sender, 23)
    if colour:
        signal["colour"] = colour
    return signal


def event(title: str, starts: float) -> dict:
    return {"type": "event", "title": plain(title, 47) or "event", "starts": int(starts)}


def note(text: str) -> dict:
    return {"type": "note", "text": plain(text, 47)}


def clear(what: str) -> dict:
    return {"type": "clear", "what": what}
