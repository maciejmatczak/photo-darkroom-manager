"""Whether two files hold the same bytes.

Promises: ``same_content`` never changes either file; files of different
sizes are told apart without reading them; files of equal size are
compared by a hash of their whole content, so a ``True`` means the bytes
match, not just the names, sizes or dates. A file that cannot be read is
the OS's ``OSError``, never a guess.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

__all__ = ["same_content"]

_HASH = "sha256"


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
