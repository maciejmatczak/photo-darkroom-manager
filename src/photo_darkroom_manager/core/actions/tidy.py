"""Tidy: move misplaced photos and videos into their ``PHOTOS/`` or ``VIDEOS/``.

The engine's tidy, kept for the CLI until it moves to the core's front
door (migration step M5): the work is ``application/tidying``'s, planned
by the domain's tidy recipe. This module only turns its preview and
report into the engine's plan, questions and result.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.application.tidying import Tidying
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import StopOrSkip
from photo_darkroom_manager.core.domain.tidy_recipe import (
    TAKEN,
    TidyClash,
    TidyRecipe,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.jobs import Job, JobCancelled

from ._base import ActionPlan, ActionRefusedError, ActionResult, Answers, Question
from ._moves import (
    CONFLICT_EXISTS,
    CONFLICT_SAME_TARGET,
    NO_RUN_LOG,
    NO_TRANSFER,
    FileMove,
    JobRunLog,
    JobWatch,
    MoveReport,
    job_transfer,
    moves_message,
    transfer_report,
)

CONFLICTS_QUESTION = "conflicts"
"""The question a tidy with conflicts asks; its one choice is ``skip``."""


@dataclass(frozen=True)
class TidyPlan(ActionPlan):
    """What tidying a folder will move.

    Args:
        folder: The folder tidied, with all its subfolders; also the input to
            prepare it again.
        moves: Misplaced files and the free target each one goes to.
        conflicts: Misplaced files that cannot move: their target holds
            another file, or another file needs the same target.
        agreed: The use case's fingerprint of its plan, which ``run`` hands
            back; it is this plan's fingerprint too.
    """

    folder: Path
    moves: tuple[FileMove, ...]
    conflicts: tuple[FileMove, ...] = ()
    agreed: str = ""

    @property
    def nothing_to_do(self) -> bool:
        return not self.moves and not self.conflicts

    @property
    def fingerprint(self) -> str:
        return self.agreed


@dataclass(frozen=True, kw_only=True)
class TidyResult(ActionResult):
    """What tidying moved.

    Args:
        folder: The folder tidied.
        moves: What happened to each planned file.
    """

    folder: Path
    moves: MoveReport


def _conflict(darkroom: Darkroom, clash: TidyClash) -> FileMove:
    reason = CONFLICT_EXISTS if clash.reason == TAKEN else CONFLICT_SAME_TARGET
    return FileMove(
        darkroom.on_disk(clash.file), darkroom.on_disk(clash.target), reason
    )


def prepare(folder: Path, darkroom: Darkroom, run_lock: RunLock) -> TidyPlan:
    """Plan tidying *folder* and its subfolders; change nothing.

    Each misplaced file goes to the ``PHOTOS/`` or ``VIDEOS/`` of its own
    folder (``iPhone/IMG.jpg`` to ``iPhone/PHOTOS/``), or to the sibling
    bucket when it sits in the wrong one; the files of a group (a photo
    and its ``.xmp``) go together, to the group's bucket.

    Raises:
        ActionRefusedError: *folder* is not a folder.
    """
    if not folder.is_dir():
        raise ActionRefusedError(f"Not a directory: {folder}")
    path = darkroom.id_of(folder)
    recipe = TidyRecipe(darkroom)
    preview = Tidying(darkroom, recipe, NO_TRANSFER, NO_RUN_LOG, run_lock).prepare(path)
    plan = recipe.plan(path)
    moves = tuple(FileMove(m.source, m.target) for m in plan.photos + plan.videos)
    conflicts = tuple(_conflict(darkroom, c) for c in preview.clashes)
    questions = {}
    if conflicts:
        questions[CONFLICTS_QUESTION] = Question(
            f"{len(conflicts)} file(s) cannot be moved: their target is taken",
            ("skip",),
        )
    return TidyPlan(
        folder, moves, conflicts, str(preview.fingerprint), questions=questions
    )


def run(
    plan: TidyPlan, answers: Answers, job: Job, darkroom: Darkroom, run_lock: RunLock
) -> TidyResult:
    """Move the planned files; skip conflicts as the user answered.

    Raises:
        ActionRefusedError: The folder changed since the plan, or another
            run is going on; nothing moved.
        JobCancelled: A cancel stopped the moves; its result is what was done.
    """
    transfer = job_transfer()
    tidying = Tidying(
        darkroom, TidyRecipe(darkroom), transfer, JobRunLog(job), run_lock
    )
    skip = CONFLICTS_QUESTION in answers
    try:
        tidying.run(
            darkroom.id_of(plan.folder),
            Fingerprint(plan.agreed),
            StopOrSkip.SKIP if skip else StopOrSkip.STOP,
            JobWatch(job),
        )
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    report = transfer_report(transfer.result, plan.conflicts if skip else ())
    planned = len(plan.moves) + len(plan.conflicts)
    result = TidyResult(
        outcome=report.outcome,
        message=moves_message("Tidied", report, planned),
        folder=plan.folder,
        moves=report,
    )
    if report.cancelled:
        raise JobCancelled(result)
    return result
