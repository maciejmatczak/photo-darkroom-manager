"""The known darkroom: the tree as known, reading it again, what of it has an
album or an archive folder, and handing it out for one device.

Owns what is known of the darkroom; reading all or one folder again, at once or
on a thread of its own, and swapping a folder in; what stays known of a folder
that cannot be read any more; and asking about the albums and archive folders,
and keeping the answers. It alone knows where the tree comes from. It knows
nothing of jobs or settings: it is given the function that reads a folder, the
two that look in the showroom and the archive, what tells the user's devices,
and one to call before using what is known, which refuses when there is nothing
to read with and calls ``forget`` when what was known no longer holds. The kept
tree is only for showing: every change is planned from the disk.

Promises:

- ``known``, ``refresh`` and ``close`` never wait for a reading or a look.
- A folder known once stays known when it cannot be read, marked with the
  reason (``FolderView.remembering``). A reading that fails altogether, as of
  a darkroom that is away, changes nothing known.
- No stale data wins. A folder that changes while it is read is read again
  before that reading is taken. A reading begun before ``forget`` is never
  taken, and an older reading of a folder never lands on a newer one.
- ``update`` and ``reread``, which follow a change, wait for no reading asked
  with ``refresh``.
- ``refresh`` of what waits already adds nothing; of what is being read, it
  reads once more after: whoever asks gets a reading begun after that.
- Askers of ``read`` for everything at the same time share a reading, and none
  gets one that began before it asked.
- The showroom and the archive are asked apart, each on a thread of its own,
  after a reading asked with ``refresh`` and after a change. Folders asked
  about while one waits are asked about together. An answer stays until a
  newer one is there; one found under what has since been forgotten, or for a
  folder no longer known, is dropped.
- Every thread starts when first needed and never keeps the program alive.
- ``version`` grows when what is known changes or is forgotten, when an answer
  differs, when ``update`` is told of a change while nothing is known, and when
  a reading asked with ``refresh`` ends, also one that found nothing new.
  A reading that finds what was known, or that fills an empty memory, does not
  count otherwise.
- ``update`` and ``reread`` never raise: when they cannot work, all is
  forgotten.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace

import structlog

from photo_darkroom_manager.core.domain.darkroom import NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.device_view import (
    devices_to_choose,
    for_device,
)
from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    AreaFolder,
    FolderKind,
    FolderView,
)
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.settings import NotReady
from photo_darkroom_manager.core.filesystem.names import find_same_name

__all__ = ["KnownDarkroom", "KnownTree"]

log = structlog.get_logger(__name__)

ReadFolder = Callable[[DarkroomPath], FolderView]
"""Reads a folder and all below it; ``DARKROOM`` for everything."""

Actions = Callable[[FolderView], frozenset[Action]]
"""What the user can do to a folder."""

Look = Callable[[Sequence[DarkroomPath]], Mapping[DarkroomPath, AreaFolder]]
"""Says of each folder whether one area has it; this can take very long."""

_NOT_LOOKED_AT = AreaFolder()


@dataclass(frozen=True)
class KnownTree:
    """What is known of the darkroom at one moment.

    Args:
        tree: The folder asked for and what is below it, with its albums and
            archive folders, as the device asked for sees it; ``None`` while
            nothing is known.
        reading: A reading is under way or waiting.
        problem: Why the last reading failed; ``None``: it did not. What was
            known before it stays.
        version: The known darkroom's version then.
        devices: The devices to choose from (``devices_to_choose``), whatever
            the one asked for.
        found: With a device, how many batches of ``tree`` have it.
        hidden: With a device, how many are left out as they do not.
    """

    tree: FolderView | None
    reading: bool
    problem: str | None
    version: int
    devices: tuple[str, ...] = ()
    found: int = 0
    hidden: int = 0


class _Worker:
    """A thread, started when first asked, that does what waits, all at once.

    *state* guards everything here; ``ask`` and ``stop`` are called under it,
    and so is *done*, right when the worker stops being busy.
    """

    def __init__(
        self,
        name: str,
        state: threading.Condition,
        do: Callable[[set[DarkroomPath]], None],
        done: Callable[[], None] = lambda: None,
    ) -> None:
        self._name = name
        self._state = state
        self._do = do
        self._done = done
        self._waiting: set[DarkroomPath] = set()
        self._under_way = False
        self._thread: threading.Thread | None = None
        self._stopped = False

    @property
    def busy(self) -> bool:
        return self._under_way or bool(self._waiting)

    def ask(self, paths: Iterable[DarkroomPath]) -> None:
        """Add *paths* to what waits; a folder covers all below it."""
        if self._stopped:
            return
        wanted = self._waiting.union(paths)
        self._waiting = {p for p in wanted if not any(a in wanted for a in p.parents)}
        if self._waiting and self._thread is None:
            self._thread = threading.Thread(
                target=self._run, name=self._name, daemon=True
            )
            self._thread.start()
        self._state.notify_all()

    def stop(self) -> None:
        """Take up nothing more; what is under way is left to itself."""
        self._stopped = True
        self._waiting = set()
        self._state.notify_all()

    def _run(self) -> None:
        while True:
            with self._state:
                self._state.wait_for(lambda: self._waiting or self._stopped)
                if self._stopped:
                    return
                taken, self._waiting = self._waiting, set()
                self._under_way = True
            try:
                self._do(taken)
            except Exception:
                log.exception("worker_failed", worker=self._name)
            finally:
                with self._state:
                    self._under_way = False
                    self._done()
                    self._state.notify_all()


class _Area:
    """The answers of one area, and the thread that asks for them."""

    def __init__(
        self,
        name: str,
        look: Look,
        devices_too: bool,
        state: threading.Condition,
        ask_about: Callable[[_Area, set[DarkroomPath]], None],
    ) -> None:
        self.look = look
        self.found: Mapping[DarkroomPath, AreaFolder] = {}
        """Replaced, never altered, under the known darkroom's state."""
        self.asked: set[DarkroomPath] = set()
        """The folders ever asked about, answered or not."""
        self._devices_too = devices_too
        self.worker = _Worker(
            f"darkroom-{name}", state, lambda batches: ask_about(self, batches)
        )

    def folders(
        self, tree: FolderView | None, batches: set[DarkroomPath] | None = None
    ) -> Iterator[DarkroomPath]:
        """The folders of *tree* this area is asked about; of *batches* only,
        when given."""
        for batch in _batches(tree):
            if batches is None or batch.path in batches:
                yield from self.folders_of(batch)

    def folders_of(self, batch: FolderView) -> Iterator[DarkroomPath]:
        """The folders of one batch this area is asked about."""
        yield batch.path
        if self._devices_too:
            yield from (c.path for c in batch.children if c.kind is FolderKind.DEVICE)


class KnownDarkroom:
    """What is known of one darkroom. May be used from any thread.

    Args:
        read_folder: Reads a folder from where the tree comes from.
        check: Called before what is known is used or changed.
        actions: Gives what tells the actions of each folder.
        albums: Says which batches have their album; none: never asked.
        archive_folders: Says which batches and device folders the archive
            has; none: never asked.
        devices: Gives the user's devices as set now; none: they named none.
    """

    def __init__(
        self,
        read_folder: ReadFolder,
        check: Callable[[], object],
        actions: Callable[[], Actions],
        *,
        albums: Look | None = None,
        archive_folders: Look | None = None,
        devices: Callable[[], Sequence[str]] = tuple,
    ) -> None:
        self._read_folder = read_folder
        self._check = check
        self._actions = actions
        self._devices = devices
        self._state = threading.Condition()
        """Guards what follows; never held while reading or looking."""
        self._tree: FolderView | None = None
        self._version = 0
        self._forgotten = 0
        """How often ``forget`` was called."""
        self._problem: str | None = None
        self._reading = False
        """A reading of everything is under way."""
        self._readings = 0
        """How many readings of everything were begun."""
        self._finished: tuple[int, int, FolderView | Exception] | None = None
        """The last one: its number, ``_forgotten`` then, and what it gave."""
        self._changed_meanwhile: set[DarkroomPath] = set()
        """Folders to read again before the reading under way is taken."""
        self._noted: set[DarkroomPath] | None = None
        """Changed since the part now read for ``refresh`` was begun."""
        self._swapping = threading.Lock()
        """Held from reading what changed until it is swapped in."""
        self._asked = _Worker(
            "darkroom-reading", self._state, self._read_asked, self._reading_ended
        )
        self._album = self._area("showroom", albums, devices_too=False)
        self._archived = self._area("archive", archive_folders, devices_too=True)
        self._areas = tuple(a for a in (self._album, self._archived) if a is not None)

    @property
    def version(self) -> int:
        """Grows when what is known changes; see the module's promises."""
        return self._version

    @property
    def has_tree(self) -> bool:
        return self._tree is not None

    def actions(self) -> Actions:
        """What tells the actions of each folder of the tree, as things are
        now; ask once for a whole tree."""
        return self._actions()

    def known(
        self,
        path: DarkroomPath = DARKROOM,
        device: str | None = None,
        depth: int | None = None,
    ) -> KnownTree:
        """What is known of the folder at *path*, without waiting. A reading of
        everything is asked for when nothing is known, none is under way and
        none has failed.

        Args:
            path: The folder wanted.
            device: Show what this device sees of it (``device_view``); none:
                all of it. A device nobody has gives an empty tree with every
                batch hidden, not a refusal.
            depth: How many levels below it; none: all.

        Raises:
            NoSuchFolder: A tree is known, and no such folder is in it, or
                nothing of it is the device's.
            NotReady: The settings are not good enough.
        """
        self._check()
        named = self._devices()
        with self._state:
            if self._tree is None and not self._is_reading() and not self._problem:
                self._asked.ask((DARKROOM,))
            return self._snapshot(path, device, depth, named)

    def wait_for(
        self, met: Callable[[KnownTree], bool], timeout: float | None = None
    ) -> KnownTree:
        """What is known once *met* says so, or after *timeout* seconds; it
        asks for no reading."""
        with self._state:
            self._state.wait_for(lambda: met(self._snapshot()), timeout)
            return self._snapshot()

    def refresh(self, path: DarkroomPath = DARKROOM) -> None:
        """Ask for the folder at *path* and all below it to be read again, and
        return at once; everything is read while nothing is known."""
        with self._state:
            self._asked.ask((path if self._tree is not None else DARKROOM,))

    def read(self, path: DarkroomPath = DARKROOM) -> FolderView:
        """Read the folder at *path* again, now, keep what is found, and
        return it, spelled as on disk. Albums and archive folders are not told.

        Raises:
            NoSuchFolder: There is no folder at *path*.
            NotReady: The settings are not good enough.
        """
        if path == DARKROOM:
            return self._everything()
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
                    self._swap_in((path,), self._read_folder)
                    raise
                self._check()
                if forgotten == self._forgotten:
                    break
            self._swap_in(
                (part.path,),
                lambda at: part if at == part.path else self._read_folder(at),
            )
            return part

    def update(self, changed: Iterable[DarkroomPath]) -> None:
        """Read the *changed* folders again, now, and swap them in."""
        changed = tuple(changed)
        if not changed:
            return
        try:
            self._check()
            with self._swapping:
                known = self._swap_in(changed, self._read_folder)
                if not known:
                    # Whether it differs cannot be told, so it may.
                    with self._state:
                        self._version += 1
                        self._state.notify_all()
            with self._state:
                self._look_at(changed)
        except Exception:  # the check refused
            log.exception("tree_update_failed")
            self.forget()

    def reread(self) -> None:
        """Read everything now and keep it, after a change that may have made
        anything differ."""
        try:
            self._check()
            with self._swapping:
                with self._state:
                    self._note((DARKROOM,))
                while True:
                    forgotten = self._forgotten
                    tree = self._read_folder(DARKROOM)
                    self._check()
                    with self._state:
                        if forgotten == self._forgotten:
                            self._keep(tree)
                            self._look_at((DARKROOM,))
                            return
        except Exception:
            log.exception("tree_update_failed")
            self.forget()

    def forget(self) -> None:
        """Drop what is known: the next ``known`` asks for a reading."""
        with self._state:
            self._tree = None
            self._problem = None
            for area in self._areas:
                area.found = {}
                area.asked = set()
            self._forgotten += 1
            self._version += 1
            self._state.notify_all()

    def close(self) -> None:
        """Start no reading or look in the background any more. It waits for
        none that is under way."""
        with self._state:
            self._asked.stop()
            for area in self._areas:
                area.worker.stop()

    # What is handed out.

    def _is_reading(self) -> bool:
        """Only under ``_state``."""
        return self._reading or self._asked.busy

    def _snapshot(
        self,
        path: DarkroomPath = DARKROOM,
        device: str | None = None,
        depth: int | None = None,
        named: Sequence[str] = (),
    ) -> KnownTree:
        """Only under ``_state``."""
        tree = self._tree
        devices: tuple[str, ...] = ()
        found = hidden = 0
        if tree is not None:
            devices = devices_to_choose(tree, named)
            tree = self._with_areas(_at(tree, path))
            if device is not None:
                view = for_device(tree, device)
                if view.folder is None:
                    raise NoSuchFolder(path)
                tree, found, hidden = view.folder, view.found, view.hidden
            if depth is not None:
                tree = tree.cut(depth)
        return KnownTree(
            tree,
            self._is_reading(),
            self._problem,
            self._version,
            devices,
            found,
            hidden,
        )

    def _with_areas(self, folder: FolderView) -> FolderView:
        """*folder* with what was found about its batches and devices."""
        if folder.kind in (FolderKind.DARKROOM, FolderKind.YEAR, FolderKind.BATCH):
            children = tuple(self._with_areas(c) for c in folder.children)
            folder = replace(folder, children=children)
        if folder.kind is FolderKind.BATCH:
            folder = replace(folder, album=_answer(self._album, folder.path))
        if folder.kind in (FolderKind.BATCH, FolderKind.DEVICE):
            archived = _answer(self._archived, folder.path)
            folder = replace(folder, archive_folder=archived)
        return folder

    # Looking in the showroom and the archive.

    def _area(self, name: str, look: Look | None, *, devices_too: bool) -> _Area | None:
        if look is None:
            return None
        return _Area(name, look, devices_too, self._state, self._ask_about)

    def _look_at(self, paths: Iterable[DarkroomPath]) -> None:
        """Ask about the batches that are, hold or are in one of *paths*, and
        those with a folder never asked about, as one that appeared while a
        folder above was read. Only under ``_state``."""
        paths = tuple(paths)
        for area in self._areas:
            batches = [
                batch
                for batch in _batches(self._tree)
                if any(_overlap(batch.path, path) for path in paths)
                or not area.asked.issuperset(area.folders_of(batch))
            ]
            for batch in batches:
                area.asked.update(area.folders_of(batch))
            area.worker.ask(batch.path for batch in batches)

    def _ask_about(self, area: _Area, batches: set[DarkroomPath]) -> None:
        """On the area's thread."""
        with self._state:
            forgotten = self._forgotten
            folders = tuple(area.folders(self._tree, batches))
        if not folders:
            return
        try:
            found = area.look(folders)
            self._check()  # notices settings changed while looking
        except Refusal as refusal:
            # Nothing to look with; the next reading asks again.
            log.warning("look_refused", error=str(refusal))
            return
        except Exception as error:
            log.exception("look_failed")
            unknown = AreaFolder(None, f"it could not be looked for: {error}")
            found = dict.fromkeys(folders, unknown)
        with self._state:
            if forgotten != self._forgotten:
                return
            present = set(area.folders(self._tree))
            new = {path: a for path, a in found.items() if path in present}
            differs = any(
                area.found.get(path, _NOT_LOOKED_AT) != a for path, a in new.items()
            )
            area.found = {**area.found, **new}
            if differs:
                self._version += 1
                self._state.notify_all()

    # Reading.

    def _read_asked(self, paths: set[DarkroomPath]) -> None:
        """On the reading thread."""
        problem = None
        for path in sorted(paths):
            try:
                done = self._read_part(path)
            except Exception as error:
                if isinstance(error, NotReady):  # as before a first set up
                    log.info("nothing_to_read_with", error=str(error))
                elif isinstance(error, Refusal):
                    log.warning("reading_failed", error=str(error))
                else:
                    log.exception("reading_failed")
                problem = _words(error)
            else:
                with self._state:
                    self._look_at((done,))
        with self._state:
            self._problem = problem

    def _reading_ended(self) -> None:
        """Only under ``_state``."""
        self._version += 1

    def _read_part(self, path: DarkroomPath) -> DarkroomPath:
        """Read the folder at *path* for ``refresh``, and return the one read:
        a folder above when that is gone, ``DARKROOM`` for everything. Nothing
        is held while a part is read, so no change waits; it is read again
        when one, or a newer reading, got there first."""
        while path != DARKROOM:
            self._check()
            with self._state:
                forgotten = self._forgotten
                self._noted = set()
            try:
                part = self._read_folder(path)
            except NoSuchFolder:
                path = DarkroomPath(path.parent)  # only that lists what is there
                continue
            self._check()
            with self._swapping, self._state:
                noted, self._noted = self._noted or set(), None
                if forgotten != self._forgotten or any(
                    _overlap(path, other) for other in noted
                ):
                    continue
                if self._tree is None:
                    return part.path
                if _holds(self._tree, part.path):
                    self._keep(self._tree.replaced(part))
                    return part.path
            path = DarkroomPath(path.parent)
        self._everything()
        return DARKROOM

    def _note(self, paths: Iterable[DarkroomPath]) -> None:
        """Tell the readings under way what changed. Only under ``_state``."""
        paths = tuple(paths)
        if self._reading:
            self._changed_meanwhile.update(paths)
        if self._noted is not None:
            self._noted.update(paths)

    def _swap_in(self, paths: Iterable[DarkroomPath], read: ReadFolder) -> bool:
        """Bring *paths* up to date in what is known, and note them for the
        readings under way; ``False`` when nothing is known. Only under
        ``_swapping``."""
        paths = tuple(paths)
        with self._state:
            self._note(paths)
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
        tree = tree.remembering(self._tree)
        if tree == self._tree:
            return
        if self._tree is not None:
            self._version += 1
        self._tree = tree
        for area in self._areas:
            present = set(area.folders(tree))
            area.found = {p: a for p, a in area.found.items() if p in present}
            area.asked &= present
        self._state.notify_all()

    def _everything(self) -> FolderView:
        """A reading of everything begun from now on, shared by who asks
        before it begins."""
        with self._state:
            wanted = self._readings + 1
            while True:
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
                    _, forgotten, result = finished
                    if forgotten == self._forgotten:
                        failed = isinstance(result, Exception)
                        self._problem = _words(result) if failed else None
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
                    if self._noted is not None:
                        self._noted.add(DARKROOM)
                    self._keep(tree)
                    return tree


def _words(error: object) -> str:
    return str(error) or type(error).__name__


def _answer(area: _Area | None, path: DarkroomPath) -> AreaFolder:
    return area.found.get(path, _NOT_LOOKED_AT) if area else _NOT_LOOKED_AT


def _batches(tree: FolderView | None) -> Iterator[FolderView]:
    """The batches of the whole tree of the darkroom."""
    for year in tree.children if tree else ():
        yield from (f for f in year.children if f.kind is FolderKind.BATCH)


def _overlap(one: DarkroomPath, other: DarkroomPath) -> bool:
    """Whether the two are the same folder, or one is in the other."""
    return one == other or one in other.parents or other in one.parents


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
