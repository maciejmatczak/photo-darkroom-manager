"""Archive: move a batch or subfolder to its mapped place in the archive.

The engine's archive, kept for the CLI until it moves to the core's front
door (migration step M5): the work is ``application/archiving``'s. This
module only turns its preview and report into the engine's plan,
questions and result.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.application.archiving import (
    ArchiveBlocker,
    Archiving,
)
from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NotABatch
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import StopOrSkip
from photo_darkroom_manager.core.file_utils import collect_leaf_paths
from photo_darkroom_manager.core.filesystem.names import name_key
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.jobs import Job, JobCancelled
from photo_darkroom_manager.core.ports.file_transfer import FileTransfer

from ._base import ActionPlan, ActionRefusedError, ActionResult, Answers, Question
from ._library import require_available_roots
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

BLOCKED = "a file in the archive is where a folder must go"
"""Why a file below an archive blocker stays in the darkroom."""

EXISTING_QUESTION = "existing"
"""The question an archive with files already archived asks; one choice:
``skip``. A file already in the archive is never overwritten."""


@dataclass(frozen=True)
class ArchivePlan(ActionPlan):
    """What archiving a folder will move, and where.

    Args:
        source: The batch or subfolder archived; also the input to prepare
            it again.
        target: Its mapped folder in the archive.
        darkroom_root: The darkroom root the source is under.
        archive_root: The archive root the target is under.
        moves: Files whose target in the archive is free, or holds the same
            content (an interrupted run, finished by the move).
        conflicts: Files already in the archive, and files below a file in
            the archive where a folder must go; they stay in the darkroom.
        agreed: The use case's fingerprint of its plan, which ``run`` hands
            back; it is this plan's fingerprint too.
    """

    source: Path
    target: Path
    darkroom_root: Path
    archive_root: Path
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
class ArchiveResult(ActionResult):
    """What archiving moved and what is left in the darkroom.

    Args:
        source: The folder archived.
        moves: What happened to each planned file.
        remaining: Files still in the source folder afterwards.
        source_removed: True when the source folder was emptied and removed.
        cleanup_problem: Why emptied folders were not all removed (e.g. one
            is held open); ``None`` when they were.
    """

    source: Path
    moves: MoveReport
    remaining: tuple[Path, ...] = ()
    source_removed: bool = False
    cleanup_problem: str | None = None


def _archiving(
    darkroom: Darkroom,
    archive: Archive,
    run_lock: RunLock,
    transfer: FileTransfer,
    job: Job | None = None,
) -> Archiving:
    run_log = JobRunLog(job) if job is not None else NO_RUN_LOG
    return Archiving(darkroom, archive, transfer, run_log, run_lock)


def _keys(path: Path) -> list[str]:
    return [name_key(part) for part in path.parts]


def _blocked(target: Path, blockers: tuple[ArchiveBlocker, ...]) -> bool:
    """True if a blocker stands where a folder above *target* must go."""
    keys = _keys(target)
    return any(keys[: len(k)] == k for k in (_keys(b.archive_file) for b in blockers))


def prepare(
    source: Path, darkroom: Darkroom, archive: Archive, run_lock: RunLock
) -> ArchivePlan:
    """Plan archiving *source*, a batch or a folder in one; change nothing.

    The source lands at its mapped archive path, keeping its nested tail and
    merging into folders already there.

    Raises:
        ActionRefusedError: A root is unavailable, *source* is not in a
            batch, or it is not a folder.
    """
    require_available_roots(darkroom=darkroom.root, archive=archive.root)
    if not source.is_dir():
        raise ActionRefusedError(f"Source directory does not exist: {source}")
    try:
        preview = _archiving(darkroom, archive, run_lock, NO_TRANSFER).prepare(
            darkroom.id_of(source)
        )
    except NotABatch:
        raise ActionRefusedError("Could not recognize batch for this path") from None
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    target = preview.archive_path
    clashes = {darkroom.on_disk(c.file): c.taken_by for c in preview.clashes}
    moves: list[FileMove] = []
    conflicts: list[FileMove] = []
    for leaf in collect_leaf_paths(source):
        place = target / leaf.relative_to(source)
        if leaf in clashes:
            conflicts.append(FileMove(leaf, clashes[leaf], CONFLICT_EXISTS))
        elif _blocked(place, preview.blockers):
            conflicts.append(FileMove(leaf, place, BLOCKED))
        else:
            moves.append(FileMove(leaf, place))
    questions = {}
    if conflicts:
        questions[EXISTING_QUESTION] = Question(
            f"{len(conflicts)} file(s) already in the archive stay in the darkroom",
            ("skip",),
        )
    return ArchivePlan(
        source,
        target,
        darkroom.root,
        archive.root,
        tuple(moves),
        tuple(conflicts),
        str(preview.fingerprint),
        questions=questions,
    )


def run(
    plan: ArchivePlan,
    answers: Answers,
    job: Job,
    darkroom: Darkroom,
    archive: Archive,
    run_lock: RunLock,
) -> ArchiveResult:
    """Move the planned files, then remove the folders left empty.

    Files already in the archive are skipped and stay in the darkroom;
    none is overwritten.

    Raises:
        ActionRefusedError: The folder changed since the plan, or another
            run is going on; nothing moved.
        JobCancelled: A cancel stopped the moves; its result is what was done.
    """
    skip = EXISTING_QUESTION in answers
    transfer = job_transfer()
    archiving = _archiving(darkroom, archive, run_lock, transfer, job)
    try:
        report = archiving.run(
            darkroom.id_of(plan.source),
            Fingerprint(plan.agreed),
            StopOrSkip.SKIP if skip else StopOrSkip.STOP,
            JobWatch(job),
        )
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    moves = transfer_report(transfer.result, plan.conflicts if skip else ())
    cleanup_problem = None
    if report.kept_folders:
        names = ", ".join(str(folder) for folder in report.kept_folders)
        cleanup_problem = (
            "Emptied folders not removed: could not remove "
            f"{len(report.kept_folders)} empty folder(s): {names}"
        )
    source = plan.source
    remaining = tuple(collect_leaf_paths(source)) if source.is_dir() else ()
    planned = len(plan.moves) + len(plan.conflicts)
    message = moves_message("Archived", moves, planned)
    if remaining:
        message += f"; {len(remaining)} file(s) left in the darkroom"
    result = ArchiveResult(
        outcome=moves.outcome,
        message=message,
        source=source,
        moves=moves,
        remaining=remaining,
        source_removed=not source.is_dir(),
        cleanup_problem=cleanup_problem,
    )
    if moves.cancelled:
        raise JobCancelled(result)
    return result
