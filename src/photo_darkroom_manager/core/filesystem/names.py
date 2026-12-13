"""Folder and file names: which are safe, and when two count as the same.

Promises: a name ``is_safe_name`` accepts can be created as one folder or
file on Windows, Linux and macOS alike, and never names a path, a parent,
or a Windows device. Two names are the same when they differ only in
letter case or in Unicode normal form, because at least one supported
system (Windows, macOS) treats them as one entry; so a name the rule calls
free is free on every system. Nothing here reads or changes the disk.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable

__all__ = ["find_same_name", "is_safe_name", "name_key", "same_name"]

_WINDOWS_DEVICES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        "CONIN$",
        "CONOUT$",
        *(f"COM{i}" for i in "123456789¹²³"),
        *(f"LPT{i}" for i in "123456789¹²³"),
    }
)
"""Names Windows keeps for devices, with or without an extension."""

_FORBIDDEN_CHARACTERS = frozenset('<>:"/\\|?*')
"""Characters Windows refuses in a name; ``/`` and ``\\`` also split paths."""

_MAX_NAME_BYTES = 255
"""The common limit: 255 bytes on Linux filesystems, 255 units on NTFS."""


def is_safe_name(name: str) -> bool:
    """True if *name* is one folder or file name valid on every system.

    Refused: an empty name, ``.`` and ``..``, a name ending in a dot or a
    space (Windows drops them, so the entry would get another name),
    control and path characters, Windows device names such as ``CON`` or
    ``com1.txt``, and names longer than 255 bytes in UTF-8. The name is
    checked as given; surrounding spaces are the caller's to strip.
    """
    if not name or name in {".", ".."}:
        return False
    if name.endswith((".", " ")):
        return False
    if any(ord(c) < 32 or c in _FORBIDDEN_CHARACTERS for c in name):
        return False
    if name.split(".", 1)[0].rstrip().upper() in _WINDOWS_DEVICES:
        return False
    return len(name.encode("utf-8")) <= _MAX_NAME_BYTES


def name_key(name: str) -> str:
    """A key equal for two names exactly when they are the same name.

    For grouping many names at once, as a dictionary key; ``same_name``
    compares two.
    """
    decomposed = unicodedata.normalize("NFD", name)
    return unicodedata.normalize("NFD", decomposed.casefold())


def same_name(a: str, b: str) -> bool:
    """True if *a* and *b* name the same entry on some supported system."""
    return name_key(a) == name_key(b)


def find_same_name(names: Iterable[str], name: str) -> str | None:
    """The entry in *names* that is the same name as *name*, as spelled there.

    An exact match wins; otherwise the one entry that is the same name.
    ``None`` when no entry matches, or when several do (possible on a
    case-sensitive system), since none of them is the one meant.
    """
    key = name_key(name)
    matches: list[str] = []
    for candidate in names:
        if candidate == name:
            return candidate
        if name_key(candidate) == key:
            matches.append(candidate)
    return matches[0] if len(matches) == 1 else None
