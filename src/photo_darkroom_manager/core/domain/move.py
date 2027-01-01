"""A move: one file and where it goes, the file transfer's whole input.

Promises: a move holds full paths on disk; it says what is wanted, not how
or whether it happened. Only publish sets ``replace`` and ``replacing``,
and only tidy ``needs``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.filesystem.content import SizeAndDate

__all__ = ["Move"]


@dataclass(frozen=True)
class Move:
    """Move *source* to *target*.

    Args:
        source: The file to move, a full path.
        target: Where it goes, a full path.
        replace: True when a file already at *target* is to be replaced;
            otherwise a taken target is a failure, never an overwrite.
        replacing: With ``replace``, the size and date of the file the user
            agreed to replace; a target that no longer has them is not
            replaced. ``None``: whatever is there.
        needs: Sources of earlier moves of the same run that this one
            waits for: if one of them fails, this move is not tried, and is
            a failure too.
    """

    source: Path
    target: Path
    replace: bool = False
    replacing: SizeAndDate | None = None
    needs: tuple[Path, ...] = ()
