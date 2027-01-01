"""Starting a batch: creating a new batch folder for a device.

The batch is what the user asked for: a device, a date and maybe a
title. A device name that is an existing device's, ignoring case, is
that device, spelled as on disk; any other name is a new device, a
folder at the top of the darkroom that every device list shows from then
on, so the user is asked first. A new batch gets its ``PUBLISH`` folder.

Promises: ``prepare`` changes nothing; it refuses a name that cannot be
a batch's (``InvalidName``), and a batch name already taken in its year,
or a file where the device or year folder must go (``NameTaken``),
names compared ignoring case. ``run`` holds the run lock, plans again
under it, and refuses with ``PlanChanged`` before changing anything
when the plan is not the one agreed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import structlog

from photo_darkroom_manager.core.domain.batch import Batch, BatchDate
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NameTaken
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint, fingerprint
from photo_darkroom_manager.core.domain.runs import PlanChanged, exclusive
from photo_darkroom_manager.core.filesystem import folders
from photo_darkroom_manager.core.filesystem.names import find_same_name
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

__all__ = ["NewBatchPreview", "NewBatchReport", "StartingBatch"]

log = structlog.get_logger(__name__)

ACTION = "new_batch"
"""The name of a new batch run, in the run lock."""


@dataclass(frozen=True)
class NewBatchPreview:
    """What starting a batch will do: the whole plan.

    Args:
        path: Where the batch will be.
        new_device: True when the device folder does not exist yet.
        batch: What was asked, under the device's spelling on disk.
        fingerprint: Of the path and ``new_device``; ``run`` needs it back.
        needs_confirmation: True when a new device would be created.
    """

    path: DarkroomPath
    new_device: bool
    batch: Batch
    fingerprint: Fingerprint
    needs_confirmation: bool


@dataclass(frozen=True)
class NewBatchReport:
    """What starting a batch did.

    Args:
        path: The new batch.
        changed: The folder to read again: the year, or the device when
            the year is new, or the darkroom when the device is new.
    """

    path: DarkroomPath
    changed: tuple[DarkroomPath, ...]


class StartingBatch:
    """Starts batches in one darkroom.

    Args:
        darkroom: The darkroom: its devices and its layout.
        run_lock: Keeps changing runs from overlapping.
    """

    def __init__(self, darkroom: Darkroom, run_lock: RunLock) -> None:
        self.darkroom = darkroom
        self.run_lock = run_lock

    def prepare(
        self, device: str, date: BatchDate, title: str | None = None
    ) -> NewBatchPreview:
        """Where a batch of *device* on *date* would be; nothing changes.

        Raises:
            InvalidName: The device or title cannot be part of a path, or
                the device has the name of a darkroom folder.
            NameTaken: The batch's name is taken in its year, or a file is
                where the device or year folder must go.
            LinkedOutside: The device or year folder is a link leading out
                of the darkroom.
        """
        known = self.darkroom.device_named(device)
        batch = Batch.new(known or device, date, title)
        path = self.darkroom.path_for(batch)
        self._refuse_taken(path)
        self.darkroom.require_inside(path)
        new_device = known is None
        return NewBatchPreview(
            path=path,
            new_device=new_device,
            batch=batch,
            fingerprint=fingerprint(path, new_device),
            needs_confirmation=new_device,
        )

    def run(
        self,
        device: str,
        date: BatchDate,
        title: str | None,
        agreed: Fingerprint,
    ) -> NewBatchReport:
        """Create the batch asked for, as agreed.

        Raises:
            RunInProgress: Another changing run is going on.
            InvalidName, NameTaken: As ``prepare``.
            PlanChanged: The plan is no longer the one *agreed* to.
            OSError: A folder could not be created.
        """
        with exclusive(self.run_lock, ACTION):
            preview = self.prepare(device, date, title)
            if preview.fingerprint != agreed:
                raise PlanChanged(preview.path)
            changed = self._changed(preview)
            for folder in self.darkroom.new_batch_folders(preview.batch):
                folders.create(folder)
        log.info("new_batch", path=preview.path.as_posix())
        return NewBatchReport(preview.path, (changed,))

    def _changed(self, preview: NewBatchPreview) -> DarkroomPath:
        if preview.new_device:
            return DARKROOM
        year = DarkroomPath(preview.path.parent)
        if self.darkroom.on_disk(year).is_dir():
            return year
        return DarkroomPath(year.parent)

    def _refuse_taken(self, path: DarkroomPath) -> None:
        """Refuse *path* when its name is taken, or a file stands where its
        device or year folder must go."""
        folder = self.darkroom.root
        for depth, name in enumerate(path.parts, start=1):
            found = find_same_name(_names(folder), name)
            if found is None:
                return
            here = folder / found
            if depth == len(path.parts) or not here.is_dir():
                taken = DarkroomPath(PurePosixPath(*path.parts[:depth]))
                raise NameTaken(taken, self.darkroom.id_of(here))
            folder = here


def _names(folder: Path) -> list[str]:
    try:
        return [p.name for p in folder.iterdir()]
    except FileNotFoundError:
        return []
