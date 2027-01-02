"""Asking the user for a folder, with the system's folder dialog.

Owns how the dialog is opened from the text of a folder's field; showing it is
``window``'s.

Promises: one dialog at a time: asking while one is open does nothing and
answers at once. The dialog starts at the folder the text names; a text that
names none starts it nowhere, and the folder is looked for only briefly, so a
network folder that is off does not delay the dialog.

May import: ``photo_darkroom_manager.core`` (the front door only).
"""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Callable
from pathlib import Path

from photo_darkroom_manager.core import folder_from_text

__all__ = ["AskForFolder", "FolderChooser"]

AskForFolder = Callable[[Path | None], str | None]
"""Shows a folder dialog starting at a folder; ``None``: it was cancelled."""

_LOOK_FOR_S = 1.0


class FolderChooser:
    """The folder dialog of one window.

    Args:
        ask_with: Shows the dialog.
    """

    def __init__(self, ask_with: AskForFolder) -> None:
        self._ask_with = ask_with
        self._one_dialog = threading.Lock()

    def choose(self, text: str) -> str | None:
        """The folder the user picked, or ``None``: none was.

        Args:
            text: What the folder's field holds; the dialog starts there.
        """
        if not self._one_dialog.acquire(blocking=False):
            return None
        try:
            try:
                start = folder_from_text(text)
            except ValueError:
                start = None
            return self._ask_with(start if _is_there(start) else None)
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
