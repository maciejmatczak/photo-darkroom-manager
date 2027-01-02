"""What is in a file: whether two hold the same bytes, and how big and how
old one is.

Promises: ``same_content`` never changes either file; files of different
sizes are told apart without reading them; files of equal size are
compared by a hash of their whole content, so a ``True`` means the bytes
match, not just the names, sizes or dates. A file that cannot be read is
the OS's ``OSError``, never a guess. Comparing can take long on a network
drive, so the caller can ask for it to stop: it is asked before anything is
read and between chunks, and then ``ComparisonStopped`` ends it.
``size_and_date`` looks at a file without reading it, so a file rewritten with
the same size whose old date was put back looks unchanged to it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

__all__ = ["ComparisonStopped", "SizeAndDate", "same_content", "size_and_date"]

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

_HASH = "sha256"
_CHUNK = 1 << 20


class ComparisonStopped(Exception):
    """The caller asked to stop while files were compared; nothing changed."""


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


def same_content(
    a: Path, b: Path, cancelled: Callable[[], bool] = lambda: False
) -> bool:
    """True if the files *a* and *b* hold the same bytes: size, then a hash.

    Args:
        a: One file.
        b: The other.
        cancelled: True once the comparison is to stop.

    Raises:
        OSError: Either file is missing, is not a file, or cannot be read.
        ComparisonStopped: *cancelled* said so.
    """
    if a.stat().st_size != b.stat().st_size:
        return False
    return _digest(a, cancelled) == _digest(b, cancelled)


def _digest(path: Path, cancelled: Callable[[], bool]) -> bytes:
    def stop_if_asked() -> None:
        if cancelled():
            raise ComparisonStopped

    digest = hashlib.new(_HASH)
    stop_if_asked()
    with path.open("rb") as file:
        while chunk := file.read(_CHUNK):
            digest.update(chunk)
            stop_if_asked()
    return digest.digest()
