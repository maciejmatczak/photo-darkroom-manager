"""A move: one file and where it goes, the file transfer's whole input.

Promises: a move holds full paths on disk; it says what is wanted, not how
or whether it happened. Only publish sets ``replace``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

__all__ = ["Move"]


@dataclass(frozen=True)
class Move:
    """Move *source* to *target*.

    Args:
        source: The file to move, a full path.
        target: Where it goes, a full path.
        replace: True when a file already at *target* is to be replaced;
            otherwise a taken target is a failure, never an overwrite.
    """

    source: Path
    target: Path
    replace: bool = False
