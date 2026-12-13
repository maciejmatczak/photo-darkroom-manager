"""Publish: move a batch's ``PUBLISH/`` files to its showroom device folder.

The engine's publish, kept for the CLI until it moves to the core's front
door (migration step M5): the work is ``application/publishing``'s,
planned by the domain's publish recipe. This module only turns its
preview and report into the engine's plan, questions and result.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.application.publishing import Publishing
from photo_darkroom_manager.core.domain.darkroom import PUBLISH_FOLDER, Darkroom
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.publish_recipe import PublishRecipe
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import StopSkipOrReplace
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.jobs import Job, JobCancelled
from photo_darkroom_manager.core.ports.file_transfer import FileTransfer

from ._base import ActionPlan, ActionRefusedError, ActionResult, Answers, Question
from ._moves import (
    CONFLICT_EXISTS,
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

EXISTING_QUESTION = "existing"
"""The question a republish asks about files already in the showroom:
``replace`` or ``skip``."""


@dataclass(frozen=True)
class PublishPlan(ActionPlan):
    """What publishing a batch will move to the showroom.

    Args:
        batch: The batch published; also the input to prepare it again.
        publish_folder: Its ``PUBLISH/`` folder, whose files are published.
        target: The batch's device folder in the showroom.
        darkroom_root: The darkroom root the batch is under.
        showroom_root: The showroom root the target is under.
        moves: Files new to the showroom.
        replacements: Files already in the showroom; replaced or skipped as
            the user answers.
        agreed: The use case's fingerprint of its plan, which ``run`` hands
            back; it is this plan's fingerprint too.
    """

    batch: Path
    publish_folder: Path
    target: Path
    darkroom_root: Path
    showroom_root: Path
    moves: tuple[FileMove, ...]
    replacements: tuple[FileMove, ...] = ()
    agreed: str = ""

    @property
    def nothing_to_do(self) -> bool:
        return not self.moves and not self.replacements

    @property
    def fingerprint(self) -> str:
        return self.agreed


@dataclass(frozen=True, kw_only=True)
class PublishResult(ActionResult):
    """What publishing moved.

    Args:
        batch: The batch published.
        moves: What happened to each file; ``replaced`` lists the files put
            in place of old ones.
    """

    batch: Path
    moves: MoveReport


def _publishing(
    darkroom: Darkroom,
    showroom: Showroom,
    run_lock: RunLock,
    transfer: FileTransfer,
    job: Job | None = None,
) -> Publishing:
    recipe = PublishRecipe(darkroom, showroom)
    run_log = JobRunLog(job) if job is not None else NO_RUN_LOG
    return Publishing(darkroom, showroom, recipe, transfer, run_log, run_lock)


def prepare(
    batch: Path, darkroom: Darkroom, showroom: Showroom, run_lock: RunLock
) -> PublishPlan:
    """Plan publishing the files directly in *batch*'s ``PUBLISH/``; change nothing.

    Files the showroom holds with the same content (an interrupted run)
    are moves; files whose name it holds with other content are
    replacements, which the user replaces or skips.

    Raises:
        ActionRefusedError: The showroom is unavailable, *batch* is not a
            batch, or ``PUBLISH/`` is missing or holds folders or two
            files of one name; the core leaves those alone, which this
            plan cannot show.
    """
    publish_folder = batch / PUBLISH_FOLDER
    try:
        preview = _publishing(darkroom, showroom, run_lock, NO_TRANSFER).prepare(
            darkroom.id_of(batch)
        )
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    if not publish_folder.is_dir():
        raise ActionRefusedError("PUBLISH directory does not exist")
    if any(darkroom.on_disk(left.file).is_dir() for left in preview.left_alone):
        raise ActionRefusedError("PUBLISH directory contains subdirectories")
    if preview.left_alone:
        names = ", ".join(left.file.name for left in preview.left_alone)
        raise ActionRefusedError(f"PUBLISH holds files of the same name: {names}")
    target = preview.showroom_path
    replacing = {darkroom.on_disk(c.file) for c in preview.clashes}
    files = sorted(p for p in publish_folder.iterdir() if p.is_file())
    moves = tuple(FileMove(f, target / f.name) for f in files if f not in replacing)
    replacements = tuple(
        FileMove(darkroom.on_disk(c.file), c.taken_by, CONFLICT_EXISTS)
        for c in preview.clashes
    )
    questions = {}
    if replacements:
        questions[EXISTING_QUESTION] = Question(
            f"{len(replacements)} file(s) already in the showroom",
            ("replace", "skip"),
        )
    return PublishPlan(
        batch,
        publish_folder,
        target,
        darkroom.root,
        showroom.root,
        moves,
        replacements,
        str(preview.fingerprint),
        questions=questions,
    )


def run(
    plan: PublishPlan,
    answers: Answers,
    job: Job,
    darkroom: Darkroom,
    showroom: Showroom,
    run_lock: RunLock,
) -> PublishResult:
    """Move the files; replace or skip the ones already there as answered.

    A replaced file is put in place only once the new one is complete.

    Raises:
        ActionRefusedError: The batch changed since the plan, or another
            run is going on; nothing moved.
        JobCancelled: A cancel stopped the moves; its result is what was done.
    """
    answer = answers.get(EXISTING_QUESTION)
    choice = StopSkipOrReplace(answer) if answer else StopSkipOrReplace.STOP
    transfer = job_transfer()
    publishing = _publishing(darkroom, showroom, run_lock, transfer, job)
    try:
        publishing.run(
            darkroom.id_of(plan.batch), Fingerprint(plan.agreed), choice, JobWatch(job)
        )
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    skipped = plan.replacements if choice is StopSkipOrReplace.SKIP else ()
    report = transfer_report(transfer.result, skipped)
    planned = len(plan.moves) + len(plan.replacements)
    result = PublishResult(
        outcome=report.outcome,
        message=moves_message("Published", report, planned),
        batch=plan.batch,
        moves=report,
    )
    if report.cancelled:
        raise JobCancelled(result)
    return result
