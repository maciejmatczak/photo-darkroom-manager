"""What cannot be read: the words for why, and refusing a plan that needs it.

Unknown is never taken for empty: a plan that cannot read a folder or file it
needs is refused, and the folder view says of such a folder that it is not
known.

Promises: nothing is read or changed here. ``refusing_unreadable`` turns the
system's ``OSError`` into the ``Unreadable`` refusal, so it belongs only
around what changes nothing.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from photo_darkroom_manager.core.domain.refusal import Refusal

__all__ = ["Unreadable", "refusing_unreadable", "why_unreadable"]


def why_unreadable(error: OSError) -> str:
    """Why the system did not give a folder or file, in plain words."""
    if isinstance(error, PermissionError):
        return "no permission"
    if isinstance(error, FileNotFoundError):
        return "it is not there"
    if isinstance(error, NotADirectoryError):
        return "it is not a folder"
    return error.strerror or str(error) or type(error).__name__


class Unreadable(Refusal):
    """A folder or file that is needed cannot be read; nothing changed.

    Args:
        what: The folder or file, as the user is to read it.
        error: What the system said.
    """

    def __init__(self, what: str | Path, error: OSError) -> None:
        self.reason = why_unreadable(error)
        super().__init__(f"{what} cannot be read: {self.reason}")


@contextmanager
def refusing_unreadable() -> Iterator[None]:
    """Refuse with ``Unreadable`` what the block, which changes nothing, could
    not read."""
    try:
        yield
    except OSError as error:
        raise Unreadable(error.filename or "a folder or file", error) from error
