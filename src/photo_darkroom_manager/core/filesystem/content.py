"""What is in a file: whether two hold the same bytes, and how big and how
old one is.

Promises: ``same_content`` never changes either file; files of different
sizes are told apart without reading them; files of equal size are
compared by a hash of their whole content, so a ``True`` means the bytes
match, not just the names, sizes or dates. A file that cannot be read is
the OS's ``OSError``, never a guess. ``size_and_date`` looks at a file
without reading it, so a file rewritten with the same size whose old date
was put back looks unchanged to it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

__all__ = ["SizeAndDate", "same_content", "size_and_date"]

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

_HASH = "sha256"


@dataclass(frozen=True)
class SizeAndDate:
    """How big a file is, and when its content was last written.

    Args:
        size: In bytes.
        modified: The file's modification time, in UTC, to the microsecond.
    """

    size: int
    modified: datetime


def size_and_date(path: Path) -> SizeAndDate:
    """The size and date of what is at *path*, as it is now.

    Raises:
        OSError: Nothing is there, or it cannot be looked at.
    """
    found = path.stat()
    written = _EPOCH + timedelta(microseconds=found.st_mtime_ns // 1000)
    return SizeAndDate(found.st_size, written)


def same_content(a: Path, b: Path) -> bool:
    """True if the files *a* and *b* hold the same bytes: size, then a hash.

    Raises:
        OSError: Either file is missing, is not a file, or cannot be read.
    """
    if a.stat().st_size != b.stat().st_size:
        return False
    return _digest(a) == _digest(b)


def _digest(path: Path) -> bytes:
    with path.open("rb") as file:
        return hashlib.file_digest(file, _HASH).digest()
