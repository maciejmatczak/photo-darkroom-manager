"""The publish recipe: which files of a batch go to the showroom, and how.

The files directly in the ``PUBLISH`` of a device folder go to its batch's
album in the showroom, which the batch's other devices share. One plan is for
some of the device folders of one batch: one, or all. Each file is
compared with the showroom by the same-name rule: a free name is new; the
same name with the same content is already there (an earlier run was
interrupted after copying); the same name with other content is a clash,
replaced only if the user chooses: it is an older version of the photo, or
another device's photo. A clash holds the size and date of both files, so
the plan, and with it the agreement to replace, is about those two files as
they were: one that changes gives another plan.

Promises: ``plan`` never changes the disk; a subfolder of ``PUBLISH``, and
files with the same name, in it or in the ``PUBLISH`` of another device of the
plan, are left alone with a reason, never guessed; content is read only for
names that match, and comparing it can be stopped (``ComparisonStopped``); a
missing ``PUBLISH`` or showroom folder is an empty plan or all new, not an
error.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.domain.batch import Batch, DeviceFolder
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.runs import LeftAlone
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.content import (
    SizeAndDate,
    same_content,
    size_and_date,
)
from photo_darkroom_manager.core.filesystem.names import name_key

__all__ = ["PublishClash", "PublishPlan", "PublishRecipe"]


@dataclass(frozen=True)
class PublishClash:
    """A file whose name is taken in the showroom by a file with other content.

    Args:
        file: Ours, in ``PUBLISH``.
        folder: The device folder it is in.
        name: Our file's name; with ``folder`` it is how a client asks to open
            either side.
        taken_by: The file in the showroom, a full path.
        ours: Our file's size and date.
        theirs: The size and date of the file in the showroom.
    """

    file: DarkroomPath
    folder: DarkroomPath
    name: str
    taken_by: Path
    ours: SizeAndDate
    theirs: SizeAndDate

    def replacing(self, darkroom: Darkroom) -> Move:
        """The move that replaces ``taken_by`` with our file, writing over the
        showroom's own spelling of the name."""
        return Move(
            darkroom.on_disk(self.file),
            self.taken_by,
            replace=True,
            replacing=self.theirs,
        )


@dataclass(frozen=True)
class PublishPlan:
    """The work of publishing device folders of one batch, file by file.

    Args:
        device_folders: The device folders published.
        showroom_path: The batch's album in the showroom, a full path.
        new: Files whose name is free in the showroom.
        already_there: Files the showroom holds with the same content: an
            interrupted earlier run, finished by removing our copy.
        clashes: Files whose name is taken by other content.
        left_alone: Subfolders of ``PUBLISH``, and files with the same name.
    """

    device_folders: tuple[DeviceFolder, ...]
    showroom_path: Path
    new: tuple[Move, ...] = ()
    already_there: tuple[Move, ...] = ()
    clashes: tuple[PublishClash, ...] = ()
    left_alone: tuple[LeftAlone, ...] = ()


def _entries(folder: Path) -> list[Path]:
    try:
        return sorted(folder.iterdir())
    except FileNotFoundError:
        return []


def _same_name_in(others: list[DeviceFolder], own: DeviceFolder) -> str:
    """Why a file of *own* stays: *others* hold one with the same name."""
    if own in others:
        return "another file in PUBLISH has the same name"
    devices = " and ".join(dict.fromkeys(other.device for other in others))
    return f"the PUBLISH of {devices} has a file with the same name"


class PublishRecipe:
    """Plans publishing device folders of *darkroom* to *showroom*."""

    def __init__(self, darkroom: Darkroom, showroom: Showroom) -> None:
        self.darkroom = darkroom
        self.showroom = showroom

    def plan(
        self,
        batch: Batch,
        device_folders: tuple[DeviceFolder, ...],
        cancelled: Callable[[], bool] = lambda: False,
    ) -> PublishPlan:
        """The plan for publishing *device_folders*, all of *batch*.

        Raises:
            OSError: ``PUBLISH`` or the showroom folder exists but cannot
                be read, or a file whose name matches cannot be read.
            ComparisonStopped: *cancelled* said so while files were compared.
        """
        showroom_path = self.showroom.path_for(batch)
        entries = [
            (entry, folder)
            for folder in device_folders
            for entry in _entries(self.darkroom.publish_folder(folder))
        ]
        in_showroom = {name_key(p.name): p for p in _entries(showroom_path)}
        holders: dict[str, list[DeviceFolder]] = {}
        for entry, folder in entries:
            holders.setdefault(name_key(entry.name), []).append(folder)

        id_of = self.darkroom.id_finder()
        new: list[Move] = []
        already_there: list[Move] = []
        clashes: list[PublishClash] = []
        left_alone: list[LeftAlone] = []
        for entry, folder in entries:
            file = id_of(entry)
            others = list(holders[name_key(entry.name)])
            others.remove(folder)
            if entry.is_dir():
                left_alone.append(LeftAlone(file, "a folder; only files are published"))
            elif others:
                left_alone.append(LeftAlone(file, _same_name_in(others, folder)))
            elif (there := in_showroom.get(name_key(entry.name))) is None:
                new.append(Move(entry, showroom_path / entry.name))
            elif there.is_file() and same_content(entry, there, cancelled):
                already_there.append(Move(entry, there))
            else:
                clashes.append(
                    PublishClash(
                        file,
                        self.darkroom.path_for_device(folder),
                        entry.name,
                        there,
                        size_and_date(entry),
                        size_and_date(there),
                    )
                )
        return PublishPlan(
            device_folders,
            showroom_path,
            tuple(new),
            tuple(already_there),
            tuple(clashes),
            tuple(left_alone),
        )
