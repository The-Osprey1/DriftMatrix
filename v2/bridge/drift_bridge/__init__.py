"""Tells a DriftMatrix display what only a computer knows.

Each source (`media`, `computer`, `notifications`, `calendars`, `notes`) reads
one thing and says what is true. `sender` decides when the display needs to
hear it. The rules between them and the display are in docs/protocol.md.
"""


class Trouble(Exception):
    """Something went wrong, said in words a person can act on."""


class Missing(Trouble):
    """A source cannot work on this computer until something is installed."""


def say_error(error: Exception) -> str:
    """Our own words for our own errors. Of any other error only the kind is
    named, because its text could hold a private link or a song title."""
    return str(error) if isinstance(error, Trouble) else f"unexpected {type(error).__name__}"
