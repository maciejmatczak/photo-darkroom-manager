"""Asking the user for a folder, through whoever can show a dialog.

The server knows nothing about windows: the window hands it the way to ask
(``ask_with``), as it does for closing. Without one there is nothing to
press, which the page is told (``can_ask``).

Promises: one dialog at a time: asking while one is open does nothing and
answers at once. The folder the dialog starts at is looked for only
briefly, so a network folder that is off does not delay the dialog.

May import: ``photo_darkroom_manager.core`` (the front door only).
"""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Callable
from pathlib import Path

__all__ = ["AskForFolder", "FolderChooser"]

AskForFolder = Callable[[Path | None], str | None]
"""Shows a folder dialog starting at a folder; ``None``: it was cancelled."""

_LOOK_FOR_S = 1.0


class FolderChooser:
    """The folder dialog of one server's window."""

    def __init__(self) -> None:
        self.ask_with: AskForFolder | None = None
        self._one_dialog = threading.Lock()

    @property
    def can_ask(self) -> bool:
        return self.ask_with is not None

    def choose(self, start: Path | None) -> str | None:
        """The folder the user picked, or ``None``: none, or no dialog.

        Args:
            start: Where the dialog opens, when that folder is there.
        """
        if self.ask_with is None or not self._one_dialog.acquire(blocking=False):
            return None
        try:
            return self.ask_with(start if _is_there(start) else None)
        finally:
            self._one_dialog.release()


def _is_there(folder: Path | None) -> bool:
    """Whether *folder* is a folder, if that can be told soon."""
    if folder is None:
        return False
    found: list[bool] = []

    def look() -> None:
        with contextlib.suppress(OSError):
            found.append(folder.is_dir())

    looking = threading.Thread(target=look, name="darkroom-looking", daemon=True)
    looking.start()
    looking.join(_LOOK_FOR_S)
    return bool(found and found[0])
