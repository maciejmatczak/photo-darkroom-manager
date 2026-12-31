"""Tidying: putting a folder's photos and videos into their buckets.

The tidy recipe plans the work; this use case shows it as a preview,
and carries it out when the user agrees, settling clashes as the user
chose (stop, or skip them). Tidy never replaces a file.

Promises: ``prepare`` changes nothing. ``run`` holds the run lock, plans
again under it, and refuses with ``PlanChanged`` before changing anything
when the plan is not the one agreed; with clashes and ``STOP`` it moves
nothing and opens no run log. A report's counts add up to the preview's
files: moved, failed, skipped and not reached.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint, fingerprint
from photo_darkroom_manager.core.domain.runs import (
    STOPPED_BY_USER,
    STOPPED_ON_CLASHES,
    Failure,
    LeftAlone,
    PlanChanged,
    StopOrSkip,
    exclusive,
)
from photo_darkroom_manager.core.domain.tidy_recipe import (
    TidyClash,
    TidyPlan,
    TidyRecipe,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.ports.file_transfer import (
    FileTransfer,
    RunWatch,
    TransferResult,
)
from photo_darkroom_manager.core.ports.run_log import RunLog, RunLogger

__all__ = ["TidyPreview", "TidyReport", "Tidying"]

ACTION = "tidy"
"""The name of a tidy run, in the run lock and the run log."""


@dataclass(frozen=True)
class TidyPreview:
    """What tidying a folder will do, for the user to agree to.

    Args:
        path: The folder tidied, with every folder below it.
        photos: Photos (and the files that go with them) to move.
        videos: Videos (and the files that go with them) to move.
        clashes: Files that cannot move: their target is not free.
        left_alone: Files the recipe does not know where to put.
        fingerprint: The plan's; ``run`` needs it back.
        needs_confirmation: True when anything would move.
    """

    path: DarkroomPath
    photos: int
    videos: int
    clashes: tuple[TidyClash, ...]
    left_alone: tuple[LeftAlone, ...]
    fingerprint: Fingerprint
    needs_confirmation: bool


@dataclass(frozen=True)
class TidyReport:
    """What a tidy run did.

    Args:
        path: The folder tidied.
        photos_moved: Photos (and their files) now in a ``PHOTOS`` folder.
        videos_moved: Videos (and their files) now in a ``VIDEOS`` folder.
        failed: Files that could not be moved, with why; each stays.
        skipped: Clashes left where they are, as the user chose.
        not_reached: Files the run did not get to.
        stopped: Why files were not reached; ``None`` when all were.
        left_alone: The files the preview left alone, again.
        log: This run's record; ``None`` when nothing ran.
        changed: The folders to read again.
    """

    path: DarkroomPath
    photos_moved: int
    videos_moved: int
    failed: tuple[Failure, ...]
    skipped: int
    not_reached: int
    stopped: str | None
    left_alone: tuple[LeftAlone, ...]
    log: Path | None
    changed: tuple[DarkroomPath, ...]


class Tidying:
    """Tidies folders of one darkroom.

    Args:
        darkroom: The darkroom, to name failed files by their path in it.
        recipe: Plans the work.
        transfer: Moves the files.
        run_log: Opens each run's record.
        run_lock: Keeps changing runs from overlapping.
    """

    def __init__(
        self,
        darkroom: Darkroom,
        recipe: TidyRecipe,
        transfer: FileTransfer,
        run_log: RunLog,
        run_lock: RunLock,
    ) -> None:
        self.darkroom = darkroom
        self.recipe = recipe
        self.transfer = transfer
        self.run_log = run_log
        self.run_lock = run_lock

    def prepare(self, path: DarkroomPath) -> TidyPreview:
        """What tidying *path* would do; nothing changes."""
        plan = self.recipe.plan(path)
        photos, videos = len(plan.photos), len(plan.videos)
        return TidyPreview(
            path=plan.path,
            photos=photos,
            videos=videos,
            clashes=plan.clashes,
            left_alone=plan.left_alone,
            fingerprint=fingerprint(plan),
            needs_confirmation=photos + videos > 0,
        )

    def run(
        self,
        path: DarkroomPath,
        agreed: Fingerprint,
        choice: StopOrSkip,
        watch: RunWatch,
    ) -> TidyReport:
        """Tidy *path* as agreed; clashes as *choice* says.

        Raises:
            RunInProgress: Another changing run is going on.
            PlanChanged: The plan is no longer the one *agreed* to.
            OSError: The run log cannot be created.
        """
        with exclusive(self.run_lock, ACTION):
            plan = self.recipe.plan(path)
            if fingerprint(plan) != agreed:
                raise PlanChanged(plan.path)
            if plan.clashes and choice is StopOrSkip.STOP:
                return self._report(plan, TransferResult(), stopped_on_clashes=True)
            moves = plan.photos + plan.videos
            if not moves:
                return self._report(plan, TransferResult(), skipped=len(plan.clashes))
            with self.run_log.start(ACTION, plan.path) as run_log:
                run_log.info(
                    "tidy_started",
                    photos=len(plan.photos),
                    videos=len(plan.videos),
                    clashes=len(plan.clashes),
                    choice=choice.name,
                )
                self._log_skipped(plan.clashes, run_log)
                result = self.transfer.run(moves, watch, run_log)
                run_log.info(
                    "tidy_finished",
                    moved=len(result.moved),
                    failed=len(result.failed),
                    not_reached=len(result.not_reached),
                )
            return self._report(
                plan, result, skipped=len(plan.clashes), log=run_log.path
            )

    def _log_skipped(self, clashes: tuple[TidyClash, ...], run_log: RunLogger) -> None:
        for clash in clashes:
            run_log.info(
                "step_skipped",
                reason=clash.reason,
                source=str(self.darkroom.on_disk(clash.file)),
                target=str(self.darkroom.on_disk(clash.target)),
            )

    def _report(
        self,
        plan: TidyPlan,
        result: TransferResult,
        *,
        stopped_on_clashes: bool = False,
        skipped: int = 0,
        log: Path | None = None,
    ) -> TidyReport:
        if stopped_on_clashes:
            not_reached = len(plan.photos) + len(plan.videos) + len(plan.clashes)
            stopped: str | None = STOPPED_ON_CLASHES
        else:
            not_reached = len(result.not_reached)
            stopped = STOPPED_BY_USER if result.cancelled else None
        photos = set(plan.photos)
        return TidyReport(
            path=plan.path,
            photos_moved=sum(1 for m in result.moved if m in photos),
            videos_moved=sum(1 for m in result.moved if m not in photos),
            failed=tuple(
                Failure(self.darkroom.id_of(f.move.source), f.reason)
                for f in result.failed
            ),
            skipped=skipped,
            not_reached=not_reached,
            stopped=stopped,
            left_alone=plan.left_alone,
            log=log,
            changed=(plan.path,),
        )
