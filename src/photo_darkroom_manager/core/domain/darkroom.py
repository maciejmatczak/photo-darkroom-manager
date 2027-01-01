"""The darkroom: its layout, ``DEVICE/YEAR/BATCH``, and what is where in it.

Owns the darkroom's own folder names (``PUBLISH``, ``PHOTOS``,
``VIDEOS``), what kind each folder is, and the way between a batch and
its folder, in both directions.

Promises: a ``DarkroomPath`` handed out is relative to the darkroom and
spelled as on disk where the folders exist; a path typed by a client is
given that spelling by ``spelled_as_on_disk``, which every use case does
first, so another letter case never reaches an area or a report; its own
folder names are recognised in any letter case, as Windows treats them; a path
that is not a batch, or not in one, is refused with ``NotABatch`` and
never guessed. A batch filed under a year folder other than its date's
is not a batch.
Recognising a kind reads nothing; the rest reads folder listings and
never changes the disk.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path, PurePosixPath

from photo_darkroom_manager.core.domain.batch import (
    DEVICE_NAME_RULE,
    Batch,
    InvalidName,
)
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.folder_view import FolderKind
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.filesystem.names import find_same_name, same_name

__all__ = [
    "BUCKETS",
    "DARKROOM",
    "PHOTOS_FOLDER",
    "PUBLISH_FOLDER",
    "VIDEOS_FOLDER",
    "BatchFolder",
    "Darkroom",
    "DarkroomPath",
    "InvalidName",
    "LinkedOutside",
    "NameTaken",
    "NoSuchFolder",
    "NotABatch",
    "OutsideDarkroom",
    "folder_kind",
    "is_publish_name",
    "is_reserved_name",
    "kind_of_child",
    "own_folder_in",
]

PUBLISH_FOLDER = "PUBLISH"
"""In a batch: the edits ready for the showroom."""
PHOTOS_FOLDER = "PHOTOS"
VIDEOS_FOLDER = "VIDEOS"
BUCKETS = (PHOTOS_FOLDER, VIDEOS_FOLDER)
"""Where tidy sorts photos and videos, in any folder of a batch."""

_BATCH_START = re.compile(r"^\d{4}-\d{2}")
"""Enough of a name to show a folder as a batch; ``batch_at`` reads it all."""


class NotABatch(Refusal):
    """The path is not a batch, or not a folder in one; nothing changed."""

    def __init__(self, path: DarkroomPath, reason: str) -> None:
        super().__init__(f"not a batch: {path.as_posix() or '.'}: {reason}")
        self.path = path
        self.reason = reason


class NameTaken(Refusal):
    """A folder or file already has the name a batch needs; nothing changed.

    Args:
        path: Where the batch, or a folder above it, would be.
        taken_by: What is there already.
    """

    def __init__(self, path: DarkroomPath, taken_by: DarkroomPath) -> None:
        # Above a batch (device or year) only a file is in the way.
        super().__init__(
            f"the name is taken: {taken_by.as_posix()} is already there"
            if len(path.parts) >= 3
            else f"{taken_by.as_posix()} is a file, and a folder must go there"
        )
        self.path = path
        self.taken_by = taken_by


class NoSuchFolder(Refusal):
    """There is no folder at the path; nothing changed."""

    def __init__(self, path: DarkroomPath) -> None:
        super().__init__(f"no such folder: {path.as_posix() or 'the darkroom'}")
        self.path = path


class LinkedOutside(Refusal):
    """A folder on the way to the path is a link that leads out of the
    darkroom; nothing changed."""

    def __init__(self, path: DarkroomPath, leads_to: Path) -> None:
        super().__init__(f"{path.as_posix()}: leads out of the darkroom, to {leads_to}")
        self.path = path
        self.leads_to = leads_to


class OutsideDarkroom(ValueError):
    """A full path given for the darkroom is not inside it."""

    def __init__(self, path: Path, root: Path) -> None:
        super().__init__(f"path is outside the darkroom {root}: {path}")
        self.path = path
        self.root = root


@dataclass(frozen=True)
class BatchFolder:
    """A folder in a batch: the batch, and the path below it.

    Args:
        batch: The batch the folder is in.
        subfolder: The folder's path inside the batch; empty for the batch.
    """

    batch: Batch
    subfolder: PurePosixPath = PurePosixPath()


def is_reserved_name(name: str) -> bool:
    """True if *name* is the same name as one of the darkroom's own folders.

    A device may not take one: it would read as part of a batch.
    """
    return any(same_name(name, own) for own in (PUBLISH_FOLDER, *BUCKETS))


def is_publish_name(name: str) -> bool:
    """True if a folder called *name* counts as ``PUBLISH``, in any letter case."""
    return same_name(name, PUBLISH_FOLDER)


def own_folder_in(parent: Path, own_name: str) -> Path:
    """The full path of the darkroom's own folder *own_name* inside *parent*:
    the one that is there, spelled as on disk, else where it would be made."""
    return parent / (find_same_name(_folder_names(parent), own_name) or own_name)


def kind_of_child(parent: FolderKind, name: str) -> FolderKind:
    """The kind of a folder called *name* inside a folder of kind *parent*."""
    if parent is FolderKind.DARKROOM:
        return FolderKind.DEVICE
    if parent is FolderKind.DEVICE:
        is_year = name.isdigit() and len(name) == 4
        return FolderKind.YEAR if is_year else FolderKind.UNRECOGNISED
    if parent is FolderKind.YEAR:
        is_batch = _BATCH_START.match(name) is not None
        return FolderKind.BATCH if is_batch else FolderKind.UNRECOGNISED
    if parent is FolderKind.UNRECOGNISED:
        return FolderKind.UNRECOGNISED
    if parent is FolderKind.BATCH and is_publish_name(name):
        return FolderKind.PUBLISH
    if parent in (FolderKind.BATCH, FolderKind.SUBFOLDER) and any(
        same_name(name, bucket) for bucket in BUCKETS
    ):
        return FolderKind.BUCKET
    return FolderKind.SUBFOLDER


def folder_kind(path: DarkroomPath) -> FolderKind:
    """The kind of the folder at *path*, from its path alone."""
    kind = FolderKind.DARKROOM
    for name in path.parts:
        kind = kind_of_child(kind, name)
    return kind


def _folder_names(folder: Path) -> list[str]:
    try:
        return [p.name for p in folder.iterdir() if p.is_dir()]
    except OSError:
        return []


class Darkroom:
    """The darkroom at *root*: from a path to a batch, and back.

    Args:
        root: The darkroom's folder, a full path.
    """

    def __init__(self, root: Path) -> None:
        self.root = root

    def on_disk(self, path: DarkroomPath) -> Path:
        """The full path of *path*.

        Raises:
            OutsideDarkroom: *path* is absolute or climbs out with ``..``.
        """
        if path.is_absolute() or ".." in path.parts:
            raise OutsideDarkroom(Path(path), self.root)
        return self.root.joinpath(*path.parts)

    def spelled_as_on_disk(self, path: DarkroomPath) -> DarkroomPath:
        """*path* with each existing folder spelled as on disk.

        A part that is the same name as a folder on disk takes that folder's
        spelling; a part with no such folder, and all below it, stay as given.

        Raises:
            OutsideDarkroom: As ``on_disk``.
        """
        return self._spelled(path, _folder_names)

    def _spelled(
        self, path: DarkroomPath, names_in: Callable[[Path], list[str]]
    ) -> DarkroomPath:
        self.on_disk(path)
        folder = self.root
        spelled: list[str] = []
        for part in path.parts:
            name = find_same_name(names_in(folder), part) or part
            spelled.append(name)
            folder = folder / name
        return DarkroomPath(PurePosixPath(*spelled))

    def require_folder(self, path: DarkroomPath) -> Path:
        """The full path of the folder at *path*.

        Raises:
            NoSuchFolder: There is no folder at *path*.
        """
        folder = self.on_disk(path)
        if not folder.is_dir():
            raise NoSuchFolder(path)
        return folder

    def batch_folders(self) -> list[DarkroomPath]:
        """Every folder shown as a batch (``DEVICE/YEAR/BATCH``), by path;
        ``batch_at`` says whether its name is a batch's."""
        found: list[DarkroomPath] = []
        for device in sorted(_folder_names(self.root)):
            for year in sorted(_folder_names(self.root / device)):
                if kind_of_child(FolderKind.DEVICE, year) is not FolderKind.YEAR:
                    continue
                for name in sorted(_folder_names(self.root / device / year)):
                    if kind_of_child(FolderKind.YEAR, name) is FolderKind.BATCH:
                        found.append(DarkroomPath(PurePosixPath(device, year, name)))
        return found

    def require_inside(self, path: DarkroomPath) -> None:
        """Refuse *path* when a folder on the way is a link leading out of
        the darkroom, so nothing is ever made outside it.

        Raises:
            LinkedOutside: The folders of *path* that exist lead out.
        """
        resolved = self.on_disk(path).resolve()
        if not resolved.is_relative_to(self.root.resolve()):
            raise LinkedOutside(path, resolved)

    def id_of(self, path: Path) -> DarkroomPath:
        """The darkroom path of the full *path*, spelled as on disk.

        It lists every folder on the way; for many paths use ``id_finder``.

        *path* is made absolute and normalised (``.`` and ``..`` collapsed)
        without following links, and compared with the root ignoring case
        where the system does. Each part that names a folder on disk takes
        that folder's spelling (the same-name rule); others stay as given.

        Raises:
            OutsideDarkroom: *path* is not the darkroom or inside it.
        """
        return self._id_of(path, _folder_names)

    def id_finder(self) -> Callable[[Path], DarkroomPath]:
        """``id_of`` for many paths: it lists each folder only once, so its
        answers are from one reading. Get a new one for each plan or report.
        """
        names_in = cache(_folder_names)
        return lambda path: self._id_of(path, names_in)

    def _id_of(self, path: Path, names_in: Callable[[Path], list[str]]) -> DarkroomPath:
        root_parts = Path(os.path.normpath(os.path.abspath(self.root))).parts
        path_parts = Path(os.path.normpath(os.path.abspath(path))).parts
        head = path_parts[: len(root_parts)]
        if len(head) < len(root_parts) or [os.path.normcase(p) for p in head] != [
            os.path.normcase(p) for p in root_parts
        ]:
            raise OutsideDarkroom(path, self.root)
        below = PurePosixPath(*path_parts[len(root_parts) :])
        return self._spelled(DarkroomPath(below), names_in)

    def folder_at(self, path: DarkroomPath) -> BatchFolder:
        """The batch folder at *path*: a batch, or a folder in one.

        Raises:
            NotABatch: *path* is above a batch, its batch's name is not a
                batch name, or the batch sits under another year than its
                date's.
        """
        if len(path.parts) < 3:
            raise NotABatch(path, "a batch is DEVICE/YEAR/BATCH")
        device, year, name, *below = path.parts
        try:
            batch = Batch.named(device, name)
        except InvalidName as error:
            raise NotABatch(path, str(error)) from None
        if batch.year != year:
            raise NotABatch(path, f"a batch of {batch.year} is filed under {year}")
        return BatchFolder(batch, PurePosixPath(*below))

    def batch_at(self, path: DarkroomPath) -> Batch:
        """The batch at *path*.

        Raises:
            NotABatch: As ``folder_at``, or *path* is a folder in a batch.
        """
        folder = self.folder_at(path)
        if folder.subfolder.parts:
            raise NotABatch(path, "a folder in a batch, not the batch")
        return folder.batch

    def path_for(self, batch: Batch) -> DarkroomPath:
        """Where *batch* belongs: ``DEVICE/YEAR/BATCH``.

        Raises:
            InvalidName: The device has the name of a darkroom folder.
        """
        if is_reserved_name(batch.device):
            raise InvalidName("device", DEVICE_NAME_RULE)
        return DarkroomPath(PurePosixPath(batch.device, batch.year, batch.name))

    def publish_folder(self, batch: Batch) -> Path:
        """The full path of *batch*'s ``PUBLISH`` folder, spelled as on disk."""
        return own_folder_in(self.on_disk(self.path_for(batch)), PUBLISH_FOLDER)

    def device_named(self, name: str) -> str | None:
        """The device folder that is the same name as *name*, as spelled on
        disk; ``None`` when there is none (or several)."""
        return find_same_name(_folder_names(self.root), name.strip())

    def new_batch_folders(self, batch: Batch) -> list[Path]:
        """The folders a new batch gets, full paths: itself and ``PUBLISH``."""
        folder = self.on_disk(self.path_for(batch))
        return [folder, folder / PUBLISH_FOLDER]
