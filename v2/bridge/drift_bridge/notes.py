"""The note on the display: what you were working on when you got up.

When nobody has touched the computer for a while, the name of the last
document in one of the listed apps is pinned. It is taken down soon after you
are back. A note you pin yourself, with `drift-bridge note`, always stays.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from drift_bridge import Missing, signals
from drift_bridge.notifications import is_named

GONE = 300  # seconds without a key or the mouse
BACK = 120  # long enough to look up at the display and find your place


@dataclass(frozen=True)
class Glance:
    program: str  # "winword"
    title: str    # "Budget 2027.docx - Word"
    idle: float   # seconds since the last key or mouse movement


def document(title: str) -> tuple[str, str]:
    """"Budget 2027.docx - Word" is the document "Budget 2027" in "Word"."""
    title = title.replace("\u200b", "").lstrip("●•* ")  # marks for unsaved changes
    name, _, app = re.sub(r"\s+[-\u2013\u2014]\s+", "\0", title).rpartition("\0")
    name = name.replace("\0", " - ")
    return re.sub(r"\.(docx?|xlsx?|pptx?|pdf|txt)$", "", name, flags=re.IGNORECASE).strip(), app.strip()


class Desk:
    """Follows what is being worked on and whether anyone is there."""

    def __init__(self, apps: Iterable[str]) -> None:
        self._apps = tuple(apps)
        self._last = ""
        self._note: dict | None = None
        self._back_since: float | None = None

    def see(self, glance: Glance, now: float) -> dict | None:
        if glance.idle >= GONE:
            self._back_since = None
            if self._last:
                self._note = signals.note(self._last)
            return self._note
        name, app = document(glance.title)
        if name and (is_named(app, self._apps) or is_named(glance.program, self._apps)):
            self._last = name
        self._back_since = now if self._back_since is None else self._back_since
        if now - self._back_since >= BACK:
            self._note = None
        return self._note


def pinned_path(settings_path: Path) -> Path:
    return settings_path.with_name("note.txt")


class Notes:
    every = 2.0
    tells = ("note",)

    def __init__(self, pin: Path, apps: Iterable[str], look: Callable[[], Glance] | None) -> None:
        self._pin, self._look = pin, look
        self._desk = Desk(apps)
        self._was_pinned = False

    def read(self) -> dict[str, dict | None]:
        try:
            text = self._pin.read_text("utf-8")
        except FileNotFoundError:
            text = ""
        note = self._desk.see(self._look(), time.monotonic()) if self._look else None
        if text:
            note = signals.note(text)
        elif not self._look and not self._was_pinned:
            return {}  # someone else may have put a note there; it is not ours to take
        self._was_pinned = bool(text)
        return {"note": note}


def window() -> Callable[[], Glance]:
    """Looks at the window in front. Windows only; nothing to install."""
    if os.name != "nt":
        raise Missing("Remembering what you were working on needs Windows.")
    import ctypes
    from ctypes import wintypes

    class LastInput(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("tick", wintypes.DWORD)]

    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    kernel.GetTickCount.restype = wintypes.DWORD
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    may_ask_name = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION

    def program(front: int) -> str:
        number = wintypes.DWORD()
        user.GetWindowThreadProcessId(front, ctypes.byref(number))
        process = kernel.OpenProcess(may_ask_name, False, number.value)
        if not process:
            return ""
        try:
            text, room = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            kernel.QueryFullProcessImageNameW(process, 0, text, ctypes.byref(room))
            return Path(text.value).stem
        finally:
            kernel.CloseHandle(process)

    def look() -> Glance:
        last = LastInput(ctypes.sizeof(LastInput), 0)
        user.GetLastInputInfo(ctypes.byref(last))
        idle = ((kernel.GetTickCount() - last.tick) & 0xFFFFFFFF) / 1000  # the count starts over every 49 days
        front = user.GetForegroundWindow()  # none while the screen is locked
        if not front:
            return Glance("", "", idle)
        title = ctypes.create_unicode_buffer(512)
        user.GetWindowTextW(front, title, 512)
        return Glance(program(front), title.value, idle)

    return look
