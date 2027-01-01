"""Publishing: carrying the finished edits of a batch, or of one device in it,
into the showroom.

The publish recipe plans the work; this use case shows it as a preview,
and carries it out when the user agrees, settling clashes as the user
chose: stop, skip them, or replace the showroom's copy.

Promises: ``prepare`` changes nothing, and refuses a path that is not a batch
or a device folder (``NotABatch``, ``NotADeviceFolder``) or a showroom that is
not reachable (``AreaUnreachable``). ``run`` holds the run lock, plans again
under it, and refuses with ``PlanChanged`` before changing anything when the
plan is not the one agreed; with clashes and ``STOP`` it moves nothing and
opens no run log. A clash is agreed to with the size and date of both its
files: a run whose clashing file changed on either side since is refused with
``PlanChanged``; one that changes while the run goes on is not replaced, and
fails (see ``ports/file_transfer.py`` for how far that reaches). Files already
in the showroom with the same content are finished by removing our copy. A
report's counts add up to the preview's files.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    folder_kind,
    is_publish_name,
)
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint, fingerprint
from photo_darkroom_manager.core.domain.folder_view import FolderKind
from photo_darkroom_manager.core.domain.no_device import without_device
from photo_darkroom_manager.core.domain.publish_recipe import (
    PublishClash,
    PublishPlan,
    PublishRecipe,
)
from photo_darkroom_manager.core.domain.runs import (
    STOPPED_BY_USER,
    STOPPED_ON_CLASHES,
    Failure,
    LeftAlone,
    PlanChanged,
    StopSkipOrReplace,
    exclusive,
)
from photo_darkroom_manager.core.domain.settings import (
    require_apart_from_darkroom,
    require_reachable,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.ports.file_transfer import (
    FileTransfer,
    RunWatch,
    TransferResult,
)
from photo_darkroom_manager.core.ports.run_log import RunLog

__all__ = ["PublishPreview", "PublishReport", "Publishing"]

ACTION = "publish"
"""The name of a publish run, in the run lock and the run log."""


@dataclass(frozen=True)
class PublishPreview:
    """What publishing a batch or a device folder will do, for the user to
    agree to.

    Args:
        path: The batch or the device folder, in the darkroom.
        devices: The devices whose ``PUBLISH`` is published.
        showroom_path: Where its files land, a full path.
        new: Files whose name is free in the showroom.
        already_there: Files the showroom holds with the same content: an
            interrupted earlier run; the run removes our copies.
        clashes: Files whose name the showroom holds with other content;
            replaced only if the user chooses.
        left_alone: Subfolders of ``PUBLISH``, files with the same name in
            it or in another device's, and what has no device.
        fingerprint: The plan's; ``run`` needs it back.
        needs_confirmation: True when anything would move or be replaced.
    """

    path: DarkroomPath
    devices: tuple[str, ...]
    showroom_path: Path
    new: int
    already_there: int
    clashes: tuple[PublishClash, ...]
    left_alone: tuple[LeftAlone, ...]
    fingerprint: Fingerprint
    needs_confirmation: bool


@dataclass(frozen=True)
class PublishReport:
    """What a publish run did.

    Args:
        path: The batch or the device folder, in the darkroom.
        showroom_path: Where its files landed, a full path.
        published: Files now in the showroom, none replaced.
        replaced: Files that replaced the showroom's copy.
        failed: Files that could not be moved, with why; each stays.
        skipped: Clashes left where they are, as the user chose.
        not_reached: Files the run did not get to.
        stopped: Why files were not reached; ``None`` when all were.
        left_alone: The files the preview left alone, again.
        log: This run's record; ``None`` when nothing ran.
        changed: The folders to read again: the folder published.
    """

    path: DarkroomPath
    showroom_path: Path
    published: int
    replaced: int
    failed: tuple[Failure, ...]
    skipped: int
    not_reached: int
    stopped: str | None
    left_alone: tuple[LeftAlone, ...]
    log: Path | None
    changed: tuple[DarkroomPath, ...]


class Publishing:
    """Publishes batches, or single device folders, of one darkroom to one
    showroom.

    Args:
        darkroom: The darkroom, to recognise device folders and name files.
        showroom: The showroom, to check it is reachable.
        recipe: Plans the work.
        transfer: Moves the files.
        run_log: Opens each run's record.
        run_lock: Keeps changing runs from overlapping.
    """

    def __init__(
        self,
        darkroom: Darkroom,
        showroom: Showroom,
        recipe: PublishRecipe,
        transfer: FileTransfer,
        run_log: RunLog,
        run_lock: RunLock,
    ) -> None:
        self.darkroom = darkroom
        self.showroom = showroom
        self.recipe = recipe
        self.transfer = transfer
        self.run_log = run_log
        self.run_lock = run_lock

    def prepare(self, path: DarkroomPath) -> PublishPreview:
        """What publishing the batch or the device folder at *path* would do;
        nothing changes.

        Raises:
            NotADeviceFolder, NotABatch: *path* is neither.
            NoSuchFolder: There is no folder at *path*.
            AreaUnreachable: The showroom is not reachable.
            OSError: ``PUBLISH`` or the showroom folder cannot be read.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        plan = self._plan(path)
        return PublishPreview(
            path=path,
            devices=tuple(f.device for f in plan.device_folders),
            showroom_path=plan.showroom_path,
            new=len(plan.new),
            already_there=len(plan.already_there),
            clashes=plan.clashes,
            left_alone=plan.left_alone,
            fingerprint=fingerprint(plan),
            needs_confirmation=bool(plan.new or plan.already_there or plan.clashes),
        )

    def run(
        self,
        path: DarkroomPath,
        agreed: Fingerprint,
        choice: StopSkipOrReplace,
        watch: RunWatch,
    ) -> PublishReport:
        """Publish the batch or the device folder at *path* as agreed; clashes
        as *choice* says.

        Raises:
            RunInProgress: Another changing run is going on.
            NotADeviceFolder, NotABatch: *path* is neither.
            NoSuchFolder: There is no folder at *path*.
            AreaUnreachable: The showroom is not reachable.
            PlanChanged: The plan is no longer the one *agreed* to.
            OSError: The run log cannot be created.
        """
        with exclusive(self.run_lock, ACTION):
            path = self.darkroom.spelled_as_on_disk(path)
            plan = self._plan(path)
            if fingerprint(plan) != agreed:
                raise PlanChanged(path)
            if plan.clashes and choice is StopSkipOrReplace.STOP:
                return self._report(path, plan, TransferResult(), stopped=True)
            moves = list(plan.new + plan.already_there)
            skipped = plan.clashes
            if choice is StopSkipOrReplace.REPLACE:
                moves += [clash.replacing(self.darkroom) for clash in plan.clashes]
                skipped = ()
            if not moves:
                return self._report(path, plan, TransferResult(), skipped=len(skipped))
            with self.run_log.start(ACTION, path) as run_log:
                run_log.info(
                    "publish_started",
                    showroom=str(plan.showroom_path),
                    new=len(plan.new),
                    already_there=len(plan.already_there),
                    clashes=len(plan.clashes),
                    choice=choice.name,
                )
                for clash in skipped:
                    run_log.info(
                        "step_skipped",
                        reason="taken in the showroom",
                        source=str(self.darkroom.on_disk(clash.file)),
                        target=str(clash.taken_by),
                    )
                result = self.transfer.run(moves, watch, run_log)
                run_log.info(
                    "publish_finished",
                    moved=len(result.moved),
                    replaced=len(result.replaced),
                    failed=len(result.failed),
                    not_reached=len(result.not_reached),
                )
            return self._report(
                path, plan, result, skipped=len(skipped), log=run_log.path
            )

    def _plan(self, path: DarkroomPath) -> PublishPlan:
        device_folders = self.darkroom.device_folders_at(path)
        self.darkroom.require_folder(path)
        require_reachable("showroom", self.showroom.root)
        require_apart_from_darkroom("showroom", self.showroom.root, self.darkroom.root)
        plan = self.recipe.plan(self.darkroom.batch_of(path), device_folders)
        if folder_kind(path) is not FolderKind.BATCH:
            return plan
        # A PUBLISH directly in the batch would else be passed over in silence.
        misplaced = tuple(
            left
            for left in without_device(self.darkroom, path)
            if is_publish_name(left.file.name)
        )
        return replace(plan, left_alone=plan.left_alone + misplaced)

    def _report(
        self,
        path: DarkroomPath,
        plan: PublishPlan,
        result: TransferResult,
        *,
        stopped: bool = False,
        skipped: int = 0,
        log: Path | None = None,
    ) -> PublishReport:
        if stopped:
            files = len(plan.new) + len(plan.already_there) + len(plan.clashes)
            not_reached, why = files, STOPPED_ON_CLASHES
        else:
            not_reached = len(result.not_reached)
            why = STOPPED_BY_USER if result.cancelled else None
        id_of = self.darkroom.id_finder()
        return PublishReport(
            path=path,
            showroom_path=plan.showroom_path,
            published=len(result.moved),
            replaced=len(result.replaced),
            failed=tuple(
                Failure(id_of(f.move.source), f.reason) for f in result.failed
            ),
            skipped=skipped,
            not_reached=not_reached,
            stopped=why,
            left_alone=plan.left_alone,
            log=log,
            changed=(path,),
        )
