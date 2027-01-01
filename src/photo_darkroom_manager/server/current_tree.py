"""The darkroom's tree as last read, with changed folders swapped in.

Reading everything takes about a second on a big darkroom, one batch a few
milliseconds, so after a run only the report's ``changed`` folders are read
again and swapped in with ``FolderView.replaced``, which works the sums out
again. The kept tree is only for showing: the core plans every change from
the disk, so an old tree can show a wrong number and never cause a wrong
move.

A tree belongs to the core that read it: after settings are saved there is
another core, and with it a new tree. A request that began before writes
only into the old one, which nobody is shown.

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
    Core,
    DarkroomPath,
    FolderView,
    NoSuchFolder,
)
from photo_darkroom_manager.server.current_core import CurrentCore

__all__ = ["CurrentTree"]

log = structlog.get_logger(__name__)


class _TreeOfOneCore:
    """The tree as one core reads it."""

    def __init__(self, core: Core) -> None:
        self.core = core
        self.tree: FolderView | None = None
        self.lock = threading.Lock()


class CurrentTree:
    """Keeps the tree the page is shown."""

    def __init__(self, current_core: CurrentCore) -> None:
        self._current_core = current_core
        self._holding = threading.Lock()
        self._current: _TreeOfOneCore | None = None

    def read(self) -> FolderView:
        """Read everything, and keep it.

        Raises:
            NotReady: The settings are not good enough.
            NoSuchFolder: The darkroom folder is not there.
        """
        of = self._of_todays_core()
        with of.lock:
            return _read_everything(of)

    def kept(self) -> FolderView:
        """The tree kept; read first if there is none."""
        of = self._of_todays_core()
        with of.lock:
            return of.tree or _read_everything(of)

    def forget(self) -> None:
        """Read everything at the next ``kept``: what changed is unknown."""
        if of := self._current:
            with of.lock:
                of.tree = None

    def update(self, changed: Iterable[DarkroomPath]) -> None:
        """Read the *changed* folders again and swap them in."""
        of = self._current
        if of is None:
            return
        with of.lock:
            if of.tree is None:
                return
            try:
                for path in changed:
                    of.tree = _swapped_in(of.tree, of.core.overview, path)
            except Exception:
                log.exception("tree_update_failed")
                of.tree = None

    def _of_todays_core(self) -> _TreeOfOneCore:
        core = self._current_core.core()
        with self._holding:
            if self._current is None or self._current.core is not core:
                self._current = _TreeOfOneCore(core)
            return self._current


def _read_everything(of: _TreeOfOneCore) -> FolderView:
    of.tree = of.core.overview.darkroom()
    return of.tree


def _swapped_in(tree: FolderView, overview, path: DarkroomPath) -> FolderView:
    """*tree* with the folder at *path* as it is now.

    A folder that is gone, new or spelled differently is read with the one
    above it: only that lists what is there.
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
