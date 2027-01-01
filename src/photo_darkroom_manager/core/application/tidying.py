"""Tidying: putting a device's photos and videos into their buckets, in one
folder and all below it.

The tidy recipe plans the work; this use case shows it as a preview,
and carries it out when the user agrees, settling clashes as the user
chose (stop, or skip them). Tidy never replaces a file.

Promises: ``prepare`` changes nothing. ``run`` holds the run lock, plans
again under it, and refuses with ``PlanChanged`` before changing anything
when the plan is not the one agreed; with clashes and ``STOP`` it moves
nothing and opens no run log. A photo or video is one thing of one or more
files, and previews and reports say which of the two they count. A
report's files add up: moved, failed and not reached are the preview's
``files``, and with ``STOP`` on clashes the clashing files are not reached
too.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint, fingerprint
from photo_darkroom_manager.core.domain.move import Move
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
        photos: How many photos will move.
        videos: How many videos will move.
        files: How many files those are, sidecars included.
        clashes: Photos and videos that stay, as a target is not free.
        left_alone: What the recipe could not look into.
        fingerprint: The plan's; ``run`` needs it back.
        needs_confirmation: True when anything would move.
    """

    path: DarkroomPath
    photos: int
    videos: int
    files: int
    clashes: tuple[TidyClash, ...]
    left_alone: tuple[LeftAlone, ...]
    fingerprint: Fingerprint
    needs_confirmation: bool


@dataclass(frozen=True)
class TidyReport:
    """What a tidy run did.

    Args:
        path: The folder tidied.
        photos_moved: Photos whose files are all in a ``PHOTOS`` folder now.
        videos_moved: Videos whose files are all in a ``VIDEOS`` folder now.
        files_moved: Files moved, also those of a photo or video that did
            not move whole.
        failed: Files that could not be moved, with why; each stays.
        skipped: Photos and videos left for their clash, as the user chose.
        not_reached: Files the run did not get to.
        stopped: Why files were not reached; ``None`` when all were.
        left_alone: What the preview left alone, again.
        log: This run's record; ``None`` when nothing ran.
        changed: The folders to read again: the folder tidied, or the one it
            is in when files went beside it (a ``PHOTOS`` folder's videos
            go to the ``VIDEOS`` folder next to it).
    """

    path: DarkroomPath
    photos_moved: int
    videos_moved: int
    files_moved: int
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
            files=len(plan.moves),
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
            moves = plan.moves
            if not moves:
                return self._report(plan, TransferResult(), skipped=len(plan.clashes))
            with self.run_log.start(ACTION, plan.path) as run_log:
                run_log.info(
                    "tidy_started",
                    photos=len(plan.photos),
                    videos=len(plan.videos),
                    files=len(moves),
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

    def _changed_by(self, plan: TidyPlan) -> DarkroomPath:
        """The nearest folder that holds everything the plan's moves touch."""
        folder = self.darkroom.on_disk(plan.path)
        if all(folder in move.target.parents for move in plan.moves):
            return plan.path
        return DarkroomPath(plan.path.parent)

    def _log_skipped(self, clashes: tuple[TidyClash, ...], run_log: RunLogger) -> None:
        """A line for every file a clash keeps where it is."""
        on_disk = self.darkroom.on_disk
        for clash in clashes:
            taken = {t.file: t for t in clash.taken}
            for file in clash.files:
                if file in taken:
                    run_log.info(
                        "step_skipped",
                        reason=taken[file].reason,
                        source=str(on_disk(file)),
                        target=str(on_disk(taken[file].target)),
                    )
                else:
                    run_log.info(
                        "step_skipped",
                        reason=f"kept with its {clash.kind.value}",
                        source=str(on_disk(file)),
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
            clashing = sum(len(c.files) for c in plan.clashes)
            not_reached = len(plan.moves) + clashing
            stopped: str | None = STOPPED_ON_CLASHES
        else:
            not_reached = len(result.not_reached)
            stopped = STOPPED_BY_USER if result.cancelled else None
        moved = set(result.moved)

        def whole(things: tuple[tuple[Move, ...], ...]) -> int:
            return sum(all(m in moved for m in thing) for thing in things)

        id_of = self.darkroom.id_finder()
        return TidyReport(
            path=plan.path,
            photos_moved=whole(plan.photos),
            videos_moved=whole(plan.videos),
            files_moved=len(result.moved),
            failed=tuple(
                Failure(id_of(f.move.source), f.reason) for f in result.failed
            ),
            skipped=skipped,
            not_reached=not_reached,
            stopped=stopped,
            left_alone=plan.left_alone,
            log=log,
            changed=(self._changed_by(plan),),
        )
