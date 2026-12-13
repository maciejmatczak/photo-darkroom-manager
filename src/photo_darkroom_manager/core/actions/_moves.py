"""Moving planned files, for the actions that move them (tidy, archive, publish).

An action plans its moves and the conflicts it found; :func:`run_moves`
re-checks every target, follows the user's answer for conflicts, and hands
the moves to the file transfer (``adapters/builtin_transfer``), which
reports progress and each move to the job, stops between files on a cancel
and returns what it did as a :class:`MoveReport`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.jobs import Job
from photo_darkroom_manager.core.ports.run_log import RunLogger

from ._base import Outcome

ConflictAnswer = Literal["skip", "replace"]
"""What the user chose for files whose target is taken."""

CONFLICT_EXISTS = "target already exists"
CONFLICT_SAME_TARGET = "same target as another file"


@dataclass(frozen=True)
class FileMove:
    """One file and where it goes; *reason* says why it failed or was skipped.

    Args:
        source: The file to move.
        target: Where it goes.
        reason: Why a move failed or was skipped, or why a planned move
            conflicts; ``None`` for a move that is free or was done.
    """

    source: Path
    target: Path
    reason: str | None = None


@dataclass(frozen=True)
class MoveReport:
    """What moving the planned files did.

    Args:
        moved: Files moved to a free target.
        replaced: Files moved in place of an existing file, by the user's
            answer.
        failed: Files that could not be moved, with the reason; each stays
            where it was.
        skipped: Files left where they are because their target is taken.
        left: Files a cancel left undone.
    """

    moved: tuple[FileMove, ...] = ()
    replaced: tuple[FileMove, ...] = ()
    failed: tuple[FileMove, ...] = ()
    skipped: tuple[FileMove, ...] = ()
    left: tuple[FileMove, ...] = ()

    @property
    def cancelled(self) -> bool:
        """True when a cancel stopped the moves before the last file."""
        return bool(self.left)

    @property
    def outcome(self) -> Outcome:
        if self.cancelled:
            return "cancelled"
        return "failed" if self.failed else "ok"

    @property
    def done(self) -> int:
        """Files moved, replacements included."""
        return len(self.moved) + len(self.replaced)


def target_taken(source: Path, target: Path) -> bool:
    """True if *target* holds a file other than *source* itself."""
    if not (target.exists() or target.is_symlink()):
        return False
    try:
        return not target.samefile(source)
    except OSError:
        return True


class _JobWatch:
    """The job as the transfer's watch: progress, with the file's name, and cancel."""

    def __init__(self, job: Job, moves: Sequence[Move]) -> None:
        self._job = job
        self._moves = moves

    def progress(self, done: int, total: int) -> None:
        current = self._moves[done - 1].source.name if done else None
        self._job.progress(done, total, current)

    def cancelled(self) -> bool:
        return self._job.cancelled


def run_moves(
    moves: Sequence[FileMove],
    conflicts: Sequence[FileMove],
    *,
    on_conflict: ConflictAnswer | None,
    job: Job,
) -> MoveReport:
    """Move the planned files; follow *on_conflict* for taken targets.

    Every free move's target is checked again first: one taken since the
    plan is a conflict like the planned ones. With ``replace``, files whose
    target exists replace it (two files for one target are still skipped);
    otherwise conflicting files are skipped. A target taken while moving is
    a failure; one taken by a copy of the same file finishes the move.
    *job* hears each move and how far the run got; a cancel stops the run
    between files.

    Args:
        moves: Planned moves to a free target.
        conflicts: Planned moves whose target was taken, with the reason.
        on_conflict: The user's answer for conflicts; ``None`` when the plan
            asked nothing, which skips any found while running.
        job: The job the moves belong to.
    """
    free: list[FileMove] = []
    found: list[FileMove] = list(conflicts)
    for move in moves:
        if target_taken(move.source, move.target):
            found.append(FileMove(move.source, move.target, CONFLICT_EXISTS))
        else:
            free.append(move)

    def replaces(conflict: FileMove) -> bool:
        return on_conflict == "replace" and conflict.reason == CONFLICT_EXISTS

    replacing = [Move(c.source, c.target, replace=True) for c in found if replaces(c)]
    skipped = [c for c in found if not replaces(c)]
    for conflict in skipped:
        job.log.info(
            "step_skipped",
            reason=conflict.reason,
            source=str(conflict.source),
            target=str(conflict.target),
        )

    planned = [Move(m.source, m.target) for m in free] + replacing
    result = BuiltinTransfer().run(
        planned, _JobWatch(job, planned), RunLogger(job.log, job.log_path)
    )
    return MoveReport(
        moved=tuple(FileMove(m.source, m.target) for m in result.moved),
        replaced=tuple(FileMove(m.source, m.target) for m in result.replaced),
        failed=tuple(
            FileMove(f.move.source, f.move.target, f.reason) for f in result.failed
        ),
        skipped=tuple(skipped),
        left=tuple(FileMove(m.source, m.target) for m in result.not_reached),
    )


def moves_message(verb: str, report: MoveReport, planned: int) -> str:
    """One line for a move run, e.g. ``Archived 90 of 100 file(s); 10 skipped``."""
    message = f"{verb} {report.done} of {planned} file(s)"
    if report.skipped:
        message += f"; {len(report.skipped)} skipped as conflicts"
    if report.cancelled:
        message += f"; cancelled with {len(report.left)} not moved"
    return message
