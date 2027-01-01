"""The darkroom: its layout, ``YEAR/BATCH/DEVICE``, and what is where in it.

Owns the darkroom's own folder names (``PUBLISH``, ``PHOTOS``,
``VIDEOS``), what kind each folder is, and the way between a batch or a
device folder and its path, in both directions. Any folder directly in a batch
is a device folder, whatever its name, except one named as the darkroom's own.

Promises: a ``DarkroomPath`` handed out is relative to the darkroom and
spelled as on disk where the folders exist; a path typed by a client is
given that spelling by ``spelled_as_on_disk``, which every use case does
first, so another letter case never reaches an area or a report; its own
folder names are recognised in any letter case, as Windows treats them; a path
that is not a batch is refused with ``NotABatch``, one that is not in a device
folder with ``NotADeviceFolder``, and never guessed. A batch filed under a
year folder other than its date's is not a batch.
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
    DeviceFolder,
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
    "Darkroom",
    "DarkroomPath",
    "DeviceFolder",
    "InvalidName",
    "LinkedOutside",
    "NameTaken",
    "NoSuchFolder",
    "NotABatch",
    "NotADeviceFolder",
    "OutsideDarkroom",
    "WorkFolder",
    "folder_kind",
    "is_publish_name",
    "is_reserved_name",
    "kind_of_child",
    "own_folder_in",
    "title_of",
]

PUBLISH_FOLDER = "PUBLISH"
"""In a device folder: the edits ready for the showroom."""
PHOTOS_FOLDER = "PHOTOS"
VIDEOS_FOLDER = "VIDEOS"
BUCKETS = (PHOTOS_FOLDER, VIDEOS_FOLDER)
"""Where tidy sorts photos and videos, in any folder of a device."""

_BATCH_START = re.compile(r"^\d{4}-\d{2}")
"""Enough of a name to show a folder as a batch; ``batch_at`` reads it all."""


class NotABatch(Refusal):
    """The path is not a batch; nothing changed."""

    def __init__(self, path: DarkroomPath, reason: str) -> None:
        super().__init__(f"not a batch: {path.as_posix() or '.'}: {reason}")
        self.path = path
        self.reason = reason


class NotADeviceFolder(Refusal):
    """The path is not a device's folder in a batch, or not in one where that
    would do; nothing changed."""

    def __init__(self, path: DarkroomPath, reason: str) -> None:
        super().__init__(
            f"not a device's folder in a batch: {path.as_posix() or '.'}: {reason}"
        )
        self.path = path
        self.reason = reason


class NameTaken(Refusal):
    """A folder or file already has the name a batch needs; nothing changed.

    Args:
        path: Where the batch, or the year or a device folder, would be.
        taken_by: What is there already.
    """

    def __init__(self, path: DarkroomPath, taken_by: DarkroomPath) -> None:
        # Of a year or a device folder, only a file is in the way.
        super().__init__(
            f"the name is taken: {taken_by.as_posix()} is already there"
            if len(path.parts) == 2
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
class WorkFolder:
    """A device folder, or a folder in one: where work is done.

    Args:
        device_folder: The device folder it is, or is in.
        subfolder: The path inside the device folder; empty for itself.
    """

    device_folder: DeviceFolder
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
        is_year = name.isdigit() and len(name) == 4
        return FolderKind.YEAR if is_year else FolderKind.UNRECOGNISED
    if parent is FolderKind.YEAR:
        is_batch = _BATCH_START.match(name) is not None
        return FolderKind.BATCH if is_batch else FolderKind.UNRECOGNISED
    if parent is FolderKind.BATCH:
        # The darkroom's own folders belong in a device folder, not beside one.
        is_device = not is_reserved_name(name)
        return FolderKind.DEVICE if is_device else FolderKind.UNRECOGNISED
    if parent is FolderKind.UNRECOGNISED:
        return FolderKind.UNRECOGNISED
    if parent is FolderKind.DEVICE and is_publish_name(name):
        return FolderKind.PUBLISH
    if parent in (FolderKind.DEVICE, FolderKind.SUBFOLDER) and any(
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


def title_of(path: DarkroomPath) -> str:
    """What to call the folder at *path* where it stands alone: its name, and
    for a folder in a batch the batch first (``2026-10 Walk / Camera``)."""
    return " / ".join(path.parts[1:]) if len(path.parts) > 2 else path.name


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
        """Every folder shown as a batch (``YEAR/BATCH``), by path;
        ``batch_at`` says whether its name is a batch's."""
        found: list[DarkroomPath] = []
        for year in sorted(_folder_names(self.root)):
            if kind_of_child(FolderKind.DARKROOM, year) is not FolderKind.YEAR:
                continue
            for name in sorted(_folder_names(self.root / year)):
                if kind_of_child(FolderKind.YEAR, name) is FolderKind.BATCH:
                    found.append(DarkroomPath(PurePosixPath(year, name)))
        return found

    def devices_in(self, batch: DarkroomPath) -> list[str]:
        """The devices with a folder in the batch at *batch*, by name."""
        return [
            name
            for name in sorted(_folder_names(self.on_disk(batch)))
            if kind_of_child(FolderKind.BATCH, name) is FolderKind.DEVICE
        ]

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

    def batch_at(self, path: DarkroomPath) -> Batch:
        """The batch at *path*.

        Raises:
            NotABatch: *path* is above a batch or in one, its name is not a
                batch's, or it sits under another year than its date's.
        """
        if len(path.parts) > 2:
            raise NotABatch(path, "a folder in a batch, not the batch")
        return self.batch_of(path)

    def batch_of(self, path: DarkroomPath) -> Batch:
        """The batch that *path* is, or is in.

        Raises:
            NotABatch: As ``batch_at``, but a folder in a batch is fine.
        """
        if len(path.parts) < 2:
            raise NotABatch(path, "a batch is YEAR/BATCH")
        year, name = path.parts[:2]
        try:
            batch = Batch.named(name)
        except InvalidName as error:
            raise NotABatch(path, str(error)) from None
        if batch.year != year:
            raise NotABatch(path, f"a batch of {batch.year} is filed under {year}")
        return batch

    def work_folder_at(self, path: DarkroomPath) -> WorkFolder:
        """The device folder at *path*, or the folder in one.

        Raises:
            NotABatch: The folder that should be the batch is not one.
            NotADeviceFolder: *path* is a batch or above one, or the folder
                in the batch is not a device's.
        """
        if len(path.parts) < 3:
            raise NotADeviceFolder(path, "a device's folder is YEAR/BATCH/DEVICE")
        batch = self.batch_of(path)
        device, *below = path.parts[2:]
        if is_reserved_name(device):
            raise NotADeviceFolder(path, f"{device} belongs in a device's folder")
        try:
            device_folder = DeviceFolder(batch, device)
        except InvalidName as error:
            raise NotADeviceFolder(path, str(error)) from None
        return WorkFolder(device_folder, PurePosixPath(*below))

    def device_folder_at(self, path: DarkroomPath) -> DeviceFolder:
        """The device folder at *path*.

        Raises:
            NotABatch: As ``work_folder_at``.
            NotADeviceFolder: As ``work_folder_at``, or *path* is a folder in
                a device folder.
        """
        folder = self.work_folder_at(path)
        if folder.subfolder.parts:
            raise NotADeviceFolder(path, "a folder in one, not the device's own")
        return folder.device_folder

    def device_folders_at(self, path: DarkroomPath) -> tuple[DeviceFolder, ...]:
        """The device folders an action on *path* works on: all those of the
        batch there, by name, or the one device folder that *path* is.

        Raises:
            NotABatch: *path* is above a batch, or its batch is not one.
            NotADeviceFolder: *path* is in a device folder, or the name of a
                folder in the batch cannot be a device's.
        """
        if len(path.parts) > 2:
            return (self.device_folder_at(path),)
        self.batch_at(path)
        return tuple(
            self.device_folder_at(DarkroomPath(path / name))
            for name in self.devices_in(path)
        )

    def path_for(self, batch: Batch) -> DarkroomPath:
        """Where *batch* belongs: ``YEAR/BATCH``."""
        return DarkroomPath(PurePosixPath(batch.year, batch.name))

    def path_for_device(self, folder: DeviceFolder) -> DarkroomPath:
        """Where *folder* belongs: ``YEAR/BATCH/DEVICE``.

        Raises:
            InvalidName: The device has the name of a darkroom folder.
        """
        if is_reserved_name(folder.device):
            raise InvalidName("device", DEVICE_NAME_RULE)
        return DarkroomPath(self.path_for(folder.batch) / folder.device)

    def publish_folder(self, folder: DeviceFolder) -> Path:
        """The full path of *folder*'s ``PUBLISH``, spelled as on disk."""
        return own_folder_in(self.on_disk(self.path_for_device(folder)), PUBLISH_FOLDER)

    def device_named(self, name: str) -> str | None:
        """The device that is the same name as *name*, as spelled in the newest
        batch that has it; ``None`` when no batch does."""
        for batch in reversed(self.batch_folders()):
            if found := find_same_name(self.devices_in(batch), name.strip()):
                return found
        return None

    def new_device_folders(self, path: DarkroomPath) -> list[Path]:
        """The folders a new device folder at *path* gets, full paths: itself
        and ``PUBLISH``."""
        folder = self.on_disk(path)
        return [folder, folder / PUBLISH_FOLDER]
