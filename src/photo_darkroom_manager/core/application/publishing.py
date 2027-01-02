"""Publishing: carrying the finished edits of a batch, or of one device in it,
into the showroom.

The publish recipe plans the work; this use case shows it as a preview, and
carries out exactly that plan, settling clashes as the user chose: stop, skip
them, or replace the showroom's copy.

Promises: ``plan`` changes nothing, and refuses a path that is not a batch or a
device folder (``NotABatch``, ``NotADeviceFolder``) or a showroom that is not
reachable (``AreaUnreachable``). Its ``do`` raises ``StoppedOnClashes`` before
changing anything when the plan has clashes and the choice is ``STOP``. The
fingerprint is of the darkroom and the plan. A clash is in it with the size and
date of both its files, so a plan made after either changed is another one; a
file that changes while the run goes on is not replaced, and fails (see
``ports/file_transfer.py`` for how far that reaches). Files already in the
showroom with the same content are finished by removing our copy. A report's
counts add up to the preview's files. The preview of one device folder names
the batch's other devices, which share the album, as ``shared_with``; that is
no part of the fingerprint.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from photo_darkroom_manager.core.domain.changes import Publish
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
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
    Failure,
    LeftAlone,
    OnClash,
    Outcome,
    Planned,
    RunWatch,
    StoppedOnClashes,
    outcome_of,
)
from photo_darkroom_manager.core.domain.settings import (
    require_apart_from_darkroom,
    require_reachable,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.domain.unreadable import refusing_unreadable
from photo_darkroom_manager.core.ports.file_transfer import (
    FileTransfer,
    TransferResult,
)
from photo_darkroom_manager.core.ports.run_log import RunLog

__all__ = ["PublishPreview", "PublishReport", "Publishing"]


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
        shared_with: When one device folder is published, the other devices in
            its batch, whose photos go to the same album; empty for a batch.
        fingerprint: The darkroom's and the plan's; a job needs it back.
        needs_confirmation: True when anything would move or be replaced.
    """

    path: DarkroomPath
    devices: tuple[str, ...]
    showroom_path: Path
    new: int
    already_there: int
    clashes: tuple[PublishClash, ...]
    left_alone: tuple[LeftAlone, ...]
    shared_with: tuple[str, ...]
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
        outcome: How the run ended.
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
    outcome: Outcome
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
    """

    def __init__(
        self,
        darkroom: Darkroom,
        showroom: Showroom,
        recipe: PublishRecipe,
        transfer: FileTransfer,
        run_log: RunLog,
    ) -> None:
        self.darkroom = darkroom
        self.showroom = showroom
        self.recipe = recipe
        self.transfer = transfer
        self.run_log = run_log

    @refusing_unreadable()
    def plan(
        self, change: Publish, cancelled: Callable[[], bool] = lambda: False
    ) -> Planned[PublishPreview, PublishReport]:
        """What *change* would do; nothing changes.

        Args:
            change: What to publish.
            cancelled: True once planning is to stop.

        Raises:
            NotADeviceFolder, NotABatch: The path is neither.
            NoSuchFolder: There is no folder at it.
            AreaUnreachable: The showroom is not reachable.
            Unreadable: A batch, device folder, ``PUBLISH`` or showroom folder
                cannot be read, or a file that must be compared.
            ComparisonStopped: *cancelled* said so.

        Carrying it out raises ``StoppedOnClashes``, or ``OSError`` when the
        run log cannot be created.
        """
        path = self.darkroom.spelled_as_on_disk(change.path)
        plan = self._plan(path, cancelled)
        preview = PublishPreview(
            path=path,
            devices=tuple(f.device for f in plan.device_folders),
            showroom_path=plan.showroom_path,
            new=len(plan.new),
            already_there=len(plan.already_there),
            clashes=plan.clashes,
            left_alone=plan.left_alone,
            shared_with=self.darkroom.beside(path)[0],
            # With only clashes no path of the plan says which darkroom it is.
            fingerprint=fingerprint(self.darkroom.root, plan),
            needs_confirmation=bool(plan.new or plan.already_there or plan.clashes),
        )
        return Planned(
            preview, lambda on_clash, watch: self._do(path, plan, on_clash, watch)
        )

    def _do(
        self,
        path: DarkroomPath,
        plan: PublishPlan,
        on_clash: OnClash,
        watch: RunWatch,
    ) -> PublishReport:
        if plan.clashes and on_clash is OnClash.STOP:
            raise StoppedOnClashes(path)
        moves = list(plan.new + plan.already_there)
        skipped = plan.clashes
        if on_clash is OnClash.REPLACE:
            moves += [clash.replacing(self.darkroom) for clash in plan.clashes]
            skipped = ()
        if not moves:
            return self._report(path, plan, TransferResult(), skipped=len(skipped))
        with self.run_log.start(Publish.action, path) as run_log:
            run_log.info(
                "publish_started",
                showroom=str(plan.showroom_path),
                new=len(plan.new),
                already_there=len(plan.already_there),
                clashes=len(plan.clashes),
                choice=on_clash.name,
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
        return self._report(path, plan, result, skipped=len(skipped), log=run_log.path)

    def _plan(self, path: DarkroomPath, cancelled: Callable[[], bool]) -> PublishPlan:
        device_folders = self.darkroom.device_folders_at(path)
        self.darkroom.require_folder(path)
        require_reachable("showroom", self.showroom.root)
        require_apart_from_darkroom("showroom", self.showroom.root, self.darkroom.root)
        batch = self.darkroom.batch_of(path)
        plan = self.recipe.plan(batch, device_folders, cancelled)
        if self.darkroom.kind_of(path) is not FolderKind.BATCH:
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
        skipped: int = 0,
        log: Path | None = None,
    ) -> PublishReport:
        not_reached = len(result.not_reached)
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
            outcome=outcome_of(
                cancelled=result.cancelled,
                not_reached=not_reached,
                failed=len(result.failed),
            ),
            left_alone=plan.left_alone,
            log=log,
            changed=(path,),
        )
