"""The darkroom path: how a folder in the darkroom is named across the core.

Promises: a ``DarkroomPath`` is relative to the darkroom, uses forward
slashes on every system, and means the same in a second process; the
darkroom itself is the empty path. ``darkroom_path`` refuses text that
could leave the darkroom. Nothing here reads the disk.
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import NewType

__all__ = ["DARKROOM", "DarkroomPath", "darkroom_path"]

DarkroomPath = NewType("DarkroomPath", PurePosixPath)
"""A folder or file inside the darkroom, relative to it: the id clients use."""

DARKROOM = DarkroomPath(PurePosixPath())
"""The darkroom itself."""


def darkroom_path(text: str) -> DarkroomPath:
    """The darkroom path *text* names, ``""`` being the darkroom itself.

    Raises:
        ValueError: *text* is absolute, holds a drive or a backslash, or has
            an empty, ``.`` or ``..`` part, or a null character.
    """
    if not text:
        return DARKROOM
    parts = text.split("/")
    if any(p in ("", ".", "..") or "\\" in p or ":" in p or "\0" in p for p in parts):
        raise ValueError(f"not a path inside the darkroom: {text!r}")
    return DarkroomPath(PurePosixPath(*parts))
