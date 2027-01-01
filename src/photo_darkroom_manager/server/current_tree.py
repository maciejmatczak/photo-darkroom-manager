"""The darkroom's tree as last read, with changed folders swapped in.

Reading everything takes about a second on a big darkroom, one batch a few
milliseconds, so after a run only the report's ``changed`` folders are read
again and swapped in with ``FolderView.replaced``, which works the sums out
again. The kept tree is only for showing: the core plans every change from
the disk, so an old tree can show a wrong number and never cause a wrong
move.

Promises: ``update`` leaves the tree as a fresh read would give it for the
changed folders, also when one is new, gone or spelled differently, and never
raises: when swapping cannot work the tree is forgotten, and the next
``kept`` reads everything. Reading and swapping never overlap.

May import: ``photo_darkroom_manager.core`` (the front door only), structlog.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable

import structlog

from photo_darkroom_manager.core import (
    DARKROOM,
    DarkroomPath,
    FolderView,
    NoSuchFolder,
)
from photo_darkroom_manager.server.current_core import CurrentCore

__all__ = ["CurrentTree"]

log = structlog.get_logger(__name__)


class CurrentTree:
    """Keeps the tree the page is shown."""

    def __init__(self, current_core: CurrentCore) -> None:
        self._current_core = current_core
        self._tree: FolderView | None = None
        self._lock = threading.Lock()

    def read(self) -> FolderView:
        """Read everything, and keep it.

        Raises:
            NotReady: The settings are not good enough.
            NoSuchFolder: The darkroom folder is not there.
        """
        with self._lock:
            return self._read_everything()

    def kept(self) -> FolderView:
        """The tree kept; read first if there is none."""
        with self._lock:
            return self._tree or self._read_everything()

    def forget(self) -> None:
        """Read everything at the next ``kept``: what changed is unknown."""
        with self._lock:
            self._tree = None

    def update(self, changed: Iterable[DarkroomPath]) -> None:
        """Read the *changed* folders again and swap them in."""
        with self._lock:
            if self._tree is None:
                return
            try:
                overview = self._current_core.core().overview
                for path in changed:
                    self._tree = self._swapped_in(self._tree, overview, path)
            except Exception:
                log.exception("tree_update_failed")
                self._tree = None

    def _read_everything(self) -> FolderView:
        self._tree = self._current_core.core().overview.darkroom()
        return self._tree

    def _swapped_in(self, tree, overview, path: DarkroomPath) -> FolderView:
        """*tree* with the folder at *path* as it is now.

        A folder that is gone, new or spelled differently is read with the
        one above it: only that lists what is there.
        """
        while path != DARKROOM:
            if _holds(tree, path):
                try:
                    part = overview.folder(path)
                except NoSuchFolder:
                    pass
                else:
                    if part.path == path:
                        return tree.replaced(part)
            path = DarkroomPath(path.parent)
        return overview.darkroom()


def _holds(tree: FolderView, path: DarkroomPath) -> bool:
    return tree.path == path or any(
        _holds(child, path)
        for child in tree.children
        if child.path == path or child.path in path.parents
    )
