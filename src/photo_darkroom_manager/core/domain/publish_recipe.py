"""The publish recipe: which of a device's files go to the showroom, and how.

The files directly in the ``PUBLISH`` of a device folder go to its batch's
album in the showroom, which the batch's other devices share. Each is
compared with the showroom by the same-name rule: a free name is new; the
same name with the same content is already there (an earlier run was
interrupted after copying); the same name with other content is a clash,
replaced only if the user chooses: it is an older version of the photo, or
another device's photo. A clash holds the size and date of both files, so
the plan, and with it the agreement to replace, is about those two files as
they were: one that changes gives another plan.

Promises: ``plan`` never changes the disk; a subfolder of ``PUBLISH``, or
two files in it with the same name, is left alone with a reason, never
guessed; content is read only for names that match; a missing ``PUBLISH``
or showroom folder is an empty plan or all new, not an error.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.domain.batch import DeviceFolder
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
        name: Our file's name; with the device folder it is how a client asks to
            open either side.
        taken_by: The file in the showroom, a full path.
        ours: Our file's size and date.
        theirs: The size and date of the file in the showroom.
    """

    file: DarkroomPath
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
    """The work of publishing a device folder, file by file.

    Args:
        device_folder: The device folder published.
        showroom_path: Its batch's album in the showroom, a full path.
        new: Files whose name is free in the showroom.
        already_there: Files the showroom holds with the same content: an
            interrupted earlier run, finished by removing our copy.
        clashes: Files whose name is taken by other content.
        left_alone: Subfolders of ``PUBLISH`` and same-name pairs in it.
    """

    device_folder: DeviceFolder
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


class PublishRecipe:
    """Plans publishing device folders of *darkroom* to *showroom*."""

    def __init__(self, darkroom: Darkroom, showroom: Showroom) -> None:
        self.darkroom = darkroom
        self.showroom = showroom

    def plan(self, device_folder: DeviceFolder) -> PublishPlan:
        """The plan for publishing *device_folder*.

        Raises:
            OSError: ``PUBLISH`` or the showroom folder exists but cannot
                be read, or a file whose name matches cannot be read.
        """
        showroom_path = self.showroom.path_for(device_folder.batch)
        entries = _entries(self.darkroom.publish_folder(device_folder))
        in_showroom = {name_key(p.name): p for p in _entries(showroom_path)}
        names: dict[str, int] = {}
        for entry in entries:
            names[name_key(entry.name)] = names.get(name_key(entry.name), 0) + 1

        id_of = self.darkroom.id_finder()
        new: list[Move] = []
        already_there: list[Move] = []
        clashes: list[PublishClash] = []
        left_alone: list[LeftAlone] = []
        for entry in entries:
            file = id_of(entry)
            if entry.is_dir():
                left_alone.append(LeftAlone(file, "a folder; only files are published"))
            elif names[name_key(entry.name)] > 1:
                left_alone.append(
                    LeftAlone(file, "another file in PUBLISH has the same name")
                )
            elif (there := in_showroom.get(name_key(entry.name))) is None:
                new.append(Move(entry, showroom_path / entry.name))
            elif there.is_file() and same_content(entry, there):
                already_there.append(Move(entry, there))
            else:
                clashes.append(
                    PublishClash(
                        file,
                        entry.name,
                        there,
                        size_and_date(entry),
                        size_and_date(there),
                    )
                )
        return PublishPlan(
            device_folder,
            showroom_path,
            tuple(new),
            tuple(already_there),
            tuple(clashes),
            tuple(left_alone),
        )
