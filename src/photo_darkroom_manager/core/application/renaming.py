"""Renaming: giving a batch a new date or title, in the darkroom, for all its
devices at once.

A rename is a folder change, not a file transfer: one rename of the
batch's folder, into another year folder when the year changes (created
if missing). The batch owns its name format; the darkroom says where a
batch belongs.

Promises: ``plan`` changes nothing; it refuses a path that is not a
batch (``NotABatch``), a batch that is not there (``NoSuchFolder``), a
name that cannot be a batch's (``InvalidName``), and a name another
folder or file has, ignoring case
(``NameTaken``); changing only the letter case of the batch's own name is
allowed. The fingerprint is of the darkroom and the two paths. Asking for
the name the batch has changes nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import structlog

from photo_darkroom_manager.core.domain.batch import Batch, NameChange
from photo_darkroom_manager.core.domain.changes import Rename
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NameTaken,
    NoSuchFolder,
)
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint, fingerprint
from photo_darkroom_manager.core.domain.runs import (
    Outcome,
    Planned,
    RunWatch,
)
from photo_darkroom_manager.core.domain.unreadable import refusing_unreadable
from photo_darkroom_manager.core.filesystem import folders
from photo_darkroom_manager.core.filesystem.names import find_same_name, same_name

__all__ = ["RenamePreview", "RenameReport", "Renaming"]

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class RenamePreview:
    """What renaming a batch will do: the whole plan, two paths.

    Args:
        path: The batch now.
        new_path: The batch after the rename.
        batch: The batch as its name reads now.
        devices: The devices whose folders are in it, and move along.
        change: What was asked.
        fingerprint: Of the darkroom and the two paths; a job needs it back.
        needs_confirmation: True when the name changes.
    """

    path: DarkroomPath
    new_path: DarkroomPath
    batch: Batch
    devices: tuple[str, ...]
    change: NameChange
    fingerprint: Fingerprint
    needs_confirmation: bool

    @property
    def unchanged(self) -> bool:
        """True when the batch already has the name asked for."""
        return self.new_path == self.path


@dataclass(frozen=True)
class RenameReport:
    """What a rename did.

    Args:
        path: The batch before.
        new_path: The batch now, for whatever referred to it to follow.
        changed: The folders to read again: the old and the new year; none
            when nothing changed.
    """

    path: DarkroomPath
    new_path: DarkroomPath
    changed: tuple[DarkroomPath, ...]

    @property
    def outcome(self) -> Outcome:
        """A rename is one step: once it reports, it is done."""
        return Outcome.DONE


class Renaming:
    """Renames batches of one darkroom.

    Args:
        darkroom: The darkroom: its batches and where each belongs.
    """

    def __init__(self, darkroom: Darkroom) -> None:
        self.darkroom = darkroom

    @refusing_unreadable()
    def plan(self, change: Rename) -> Planned[RenamePreview, RenameReport]:
        """What *change* would do; nothing changes.

        Raises:
            NotABatch: The path is not a batch.
            NoSuchFolder: No folder is at it.
            InvalidName: The new name cannot be a batch's.
            NameTaken: Another folder or file has the new name.
            Unreadable: The batch or its year cannot be listed, so what is in
                it cannot be told.

        Carrying it out raises ``OSError`` when the folder could not be
        renamed; it keeps its name.
        """
        path = self.darkroom.spelled_as_on_disk(change.path)
        batch = self.darkroom.batch_at(path)
        if not self.darkroom.on_disk(path).is_dir():
            raise NoSuchFolder(path)
        new_path = self.darkroom.path_for(batch.renamed(change.change))
        self._refuse_taken(path, new_path)
        preview = RenamePreview(
            path=path,
            new_path=new_path,
            batch=batch,
            devices=tuple(self.darkroom.devices_in(path)),
            change=change.change,
            fingerprint=fingerprint(self.darkroom.root, path, new_path),
            needs_confirmation=new_path != path,
        )
        return Planned(preview, lambda _, watch: self._do(preview, watch))

    def _do(self, preview: RenamePreview, watch: RunWatch) -> RenameReport:
        path, new_path = preview.path, preview.new_path
        if preview.unchanged:
            return RenameReport(path, path, ())
        watch.progress(0, 0, None)
        folders.rename(self.darkroom.on_disk(path), self.darkroom.on_disk(new_path))
        log.info("renamed", path=path.as_posix(), new_path=new_path.as_posix())
        years = dict.fromkeys(
            (DarkroomPath(path.parent), DarkroomPath(new_path.parent))
        )
        return RenameReport(path, new_path, tuple(years))

    def _refuse_taken(self, path: DarkroomPath, new_path: DarkroomPath) -> None:
        """Refuse *new_path* when anything but the batch itself has its name,
        or a file sits where its year folder must be."""
        year_name = new_path.parent.name
        found_year = find_same_name(_names(self.darkroom.root), year_name)
        if found_year is None:
            return
        year = self.darkroom.root / found_year
        if not year.is_dir():
            raise NameTaken(DarkroomPath(new_path.parent), self.darkroom.id_of(year))
        found = find_same_name(_names(year), new_path.name)
        if found is None:
            return
        own = new_path.parent == path.parent and same_name(found, path.name)
        if not own:
            raise NameTaken(new_path, self.darkroom.id_of(year / found))


def _names(folder: Path) -> list[str]:
    try:
        return [p.name for p in folder.iterdir()]
    except FileNotFoundError:
        return []
