"""The known darkroom: the tree as last read, kept between requests.

Owns what is known of the darkroom, reading all or one folder again, and
swapping a folder in; it alone knows where the tree comes from. It knows
nothing of jobs or settings: it is given the function that reads a folder,
and one to call before using what is known, which refuses when there is
nothing to read with and calls ``forget`` when what was known no longer
holds. The kept tree is only for showing: every change is planned from the
disk.

Promises:

- ``tree`` answers from what is known and, once something is, never waits for
  a reading under way.
- No stale data wins. A folder that changes while everything is read is read
  again before that reading is taken. A reading begun before ``forget`` is
  never taken. A folder is read and swapped in by one thread at a time, so an
  older reading of it never lands on a newer one.
- Askers of everything at the same time share a reading, and none gets one
  that began before it asked, unless it asked only for what is known.
- ``version`` grows when what is known changes or is forgotten, and when
  ``update`` is told of a change while nothing is known. A reading that finds
  what was known, or that fills an empty memory, does not count.
- ``update`` never raises: when swapping cannot work, all is forgotten.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable

import structlog

from photo_darkroom_manager.core.domain.darkroom import NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.folder_view import Action, FolderView
from photo_darkroom_manager.core.filesystem.names import find_same_name

__all__ = ["KnownDarkroom"]

log = structlog.get_logger(__name__)

ReadFolder = Callable[[DarkroomPath], FolderView]
"""Reads a folder and all below it; ``DARKROOM`` for everything."""

Actions = Callable[[FolderView], frozenset[Action]]
"""What the user can do to a folder."""


class KnownDarkroom:
    """What is known of one darkroom. May be used from any thread.

    Args:
        read_folder: Reads a folder from where the tree comes from.
        check: Called before what is known is used or changed.
        actions: Gives what tells the actions of each folder.
    """

    def __init__(
        self,
        read_folder: ReadFolder,
        check: Callable[[], object],
        actions: Callable[[], Actions],
    ) -> None:
        self._read_folder = read_folder
        self._check = check
        self._actions = actions
        self._state = threading.Condition()
        """Guards what follows; never held while reading."""
        self._tree: FolderView | None = None
        self._version = 0
        self._forgotten = 0
        """How often ``forget`` was called."""
        self._reading = False
        """A reading of everything is under way."""
        self._readings = 0
        """How many readings of everything were begun."""
        self._finished: tuple[int, int, FolderView | Exception] | None = None
        """The last one: its number, ``_forgotten`` then, and what it gave."""
        self._changed_meanwhile: set[DarkroomPath] = set()
        """Folders to read again before the reading under way is taken."""
        self._swapping = threading.Lock()
        """Held from reading a part until it is swapped in."""

    @property
    def version(self) -> int:
        """Grows when what is known changes or is forgotten."""
        return self._version

    def actions(self) -> Actions:
        """What tells the actions of each folder of the tree, as things are
        now; ask once for a whole tree."""
        return self._actions()

    def tree(self, path: DarkroomPath = DARKROOM) -> FolderView:
        """The folder at *path* as it is known, with all below it; everything
        is read first when nothing is known.

        Raises:
            NoSuchFolder: No such folder is known, or the darkroom folder is
                not there.
            NotReady: The settings are not good enough.
        """
        self._check()
        with self._state:
            known = self._tree
        return _at(known or self._everything(anew=False), path)

    def read(self, path: DarkroomPath = DARKROOM) -> FolderView:
        """Read the folder at *path* again, now, keep what is found, and
        return it, spelled as on disk.

        Raises:
            NoSuchFolder: There is no folder at *path*.
            NotReady: The settings are not good enough.
        """
        if path == DARKROOM:
            return self._everything(anew=True)
        self._check()
        with self._swapping:
            while True:
                forgotten = self._forgotten
                try:
                    part = self._read_folder(path)
                except NoSuchFolder:
                    self._check()
                    if forgotten != self._forgotten:
                        continue
                    self._swap_in([path], self._read_folder)
                    raise
                self._check()
                if forgotten == self._forgotten:
                    break
            self._swap_in(
                [part.path],
                lambda at: part if at == part.path else self._read_folder(at),
            )
            return part

    def update(self, changed: Iterable[DarkroomPath]) -> None:
        """Read the *changed* folders again and swap them in."""
        changed = tuple(changed)
        if not changed:
            return
        try:
            self._check()
            with self._swapping:
                if not self._swap_in(changed, self._read_folder):
                    # Whether it differs cannot be told, so it may.
                    with self._state:
                        self._version += 1
        except Exception:  # the check refused
            log.exception("tree_update_failed")
            self.forget()

    def forget(self) -> None:
        """Drop what is known: the next ``tree`` reads everything."""
        with self._state:
            self._tree = None
            self._forgotten += 1
            self._version += 1

    def _swap_in(self, paths: Iterable[DarkroomPath], read: ReadFolder) -> bool:
        """Bring *paths* up to date in what is known, and note them for a
        reading under way; ``False`` when nothing is known. Only under
        ``_swapping``."""
        with self._state:
            if self._reading:
                self._changed_meanwhile.update(paths)
            tree, forgotten = self._tree, self._forgotten
        if tree is None:
            return False
        try:
            for path in paths:
                tree = _swapped_in(tree, read, path)
        except Exception:
            log.exception("tree_update_failed")
            self.forget()
            return True
        with self._state:
            if forgotten == self._forgotten:
                self._keep(tree)
        return True

    def _keep(self, tree: FolderView) -> None:
        """Only under ``_state``."""
        if self._tree is not None and tree != self._tree:
            self._version += 1
        self._tree = tree

    def _everything(self, *, anew: bool) -> FolderView:
        """A reading of everything: one begun from now on when *anew*, else
        also the one under way."""
        with self._state:
            wanted = self._readings + (1 if anew or not self._reading else 0)
            while True:
                if not anew and self._tree is not None:
                    return self._tree  # known meanwhile
                if self._finished is not None:
                    number, forgotten, result = self._finished
                    if number >= wanted and forgotten == self._forgotten:
                        if isinstance(result, Exception):
                            raise result
                        return result
                if not self._reading:
                    break
                self._state.wait()
            self._reading = True
            self._readings += 1
            number = self._readings
        finished = None
        try:
            try:
                result = self._read_and_keep()
            except Exception as error:
                finished = (number, self._forgotten, error)
                raise
            finished = (number, self._forgotten, result)
            return result
        finally:
            with self._state:
                self._reading = False
                # Cut off by something else, the others read for themselves.
                if finished is not None:
                    self._finished = finished
                self._state.notify_all()

    def _read_and_keep(self) -> FolderView:
        while True:
            self._check()
            with self._state:
                forgotten = self._forgotten
                self._changed_meanwhile.clear()
            try:
                tree = self._read_folder(DARKROOM)
            except Exception:
                self._check()
                if forgotten == self._forgotten:
                    raise
                continue  # it failed with what was replaced meanwhile
            self._check()
            with self._swapping:  # nothing more is noted from here on
                with self._state:
                    if forgotten != self._forgotten:
                        continue
                    changed = tuple(self._changed_meanwhile)
                for path in sorted(changed):
                    tree = _swapped_in(tree, self._read_folder, path)
                with self._state:
                    if forgotten != self._forgotten:
                        continue
                    self._keep(tree)
                    return tree


def _at(tree: FolderView, path: DarkroomPath) -> FolderView:
    """The folder of *tree* at *path*, in any letter case."""
    folder = tree
    for name in path.parts:
        found = find_same_name((child.name for child in folder.children), name)
        if found is None:
            raise NoSuchFolder(path)
        folder = next(child for child in folder.children if child.name == found)
    return folder


def _swapped_in(tree: FolderView, read: ReadFolder, path: DarkroomPath) -> FolderView:
    """*tree* with the folder at *path* as it is now.

    A folder that is gone, new or spelled differently is read with the one
    above it: only that lists what is there.
    """
    while path != DARKROOM:
        if _holds(tree, path):
            try:
                part = read(path)
            except NoSuchFolder:
                pass
            else:
                if part.path == path:
                    return tree.replaced(part)
        path = DarkroomPath(path.parent)
    return read(DARKROOM)


def _holds(tree: FolderView, path: DarkroomPath) -> bool:
    return tree.path == path or any(
        _holds(child, path)
        for child in tree.children
        if child.path == path or child.path in path.parents
    )
