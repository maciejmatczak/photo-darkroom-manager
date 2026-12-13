"""Rename: give a batch a new date or title; omitted parts are kept.

The engine's rename, kept for the CLI until it moves to the core's front
door (migration step M5): the work is ``application/renaming``'s. This
module only turns its preview and report into the engine's plan and
result.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.application.renaming import Renaming
from photo_darkroom_manager.core.domain.batch import BatchDate, NameChange
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NameTaken,
    NotABatch,
)
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.jobs import Job

from ._base import ActionPlan, ActionRefusedError, ActionResult, Answers
from ._library import require_available_roots


@dataclass(frozen=True)
class RenamePlan(ActionPlan):
    """What renaming a batch will change; it asks no questions.

    Args:
        folder: The batch folder renamed; with the inputs below, what
            prepares it again.
        darkroom_root: The darkroom root the batch is under.
        date: The new date given, or ``None`` to keep the current one.
        title: The new title given, or ``None`` to keep the current one.
        clear_title: True to drop the title.
        new_folder: The folder's path after the rename.
        agreed: The use case's fingerprint of its plan, which ``run`` hands
            back; it is this plan's fingerprint too.
    """

    folder: Path
    darkroom_root: Path
    date: str | None
    title: str | None
    clear_title: bool
    new_folder: Path
    agreed: str = ""

    @property
    def nothing_to_do(self) -> bool:
        return self.new_folder.name == self.folder.name

    @property
    def fingerprint(self) -> str:
        return self.agreed


@dataclass(frozen=True, kw_only=True)
class RenameResult(ActionResult):
    """What renaming did.

    Args:
        folder: Where the batch is now: the new folder, or the old one when
            the rename failed.
    """

    folder: Path


def _change(date: str | None, title: str | None, clear_title: bool) -> NameChange:
    """What the user asked, as the use case takes it."""
    new_date = BatchDate.parse(date) if date is not None else None
    return NameChange(new_date, None if clear_title else title, clear_title)


def _taken(taken: NameTaken) -> str:
    return f"A folder named '{taken.path.name}' already exists"


def prepare(
    folder: Path,
    darkroom: Darkroom,
    run_lock: RunLock,
    *,
    date: str | None = None,
    title: str | None = None,
    clear_title: bool = False,
) -> RenamePlan:
    """Plan renaming the batch *folder*; change nothing.

    Args:
        folder: The batch folder.
        darkroom: The darkroom.
        run_lock: The lock a rename runs under.
        date: New date, ``YYYY-MM[-DD]``; ``None`` keeps the current one.
        title: New title; ``None`` keeps the current one.
        clear_title: Drop the title.

    Raises:
        ActionRefusedError: The darkroom is unavailable, *folder* is not a
            batch, the new name is invalid or another folder has it.
    """
    require_available_roots(darkroom=darkroom.root)
    try:
        preview = Renaming(darkroom, run_lock).prepare(
            darkroom.id_of(folder), _change(date, title, clear_title)
        )
    except NotABatch:
        raise ActionRefusedError("Could not recognize batch") from None
    except NameTaken as taken:
        raise ActionRefusedError(_taken(taken)) from None
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    return RenamePlan(
        folder,
        darkroom.root,
        date,
        title,
        clear_title,
        darkroom.on_disk(preview.new_path),
        str(preview.fingerprint),
    )


def run(
    plan: RenamePlan,
    answers: Answers,
    job: Job,
    darkroom: Darkroom,
    run_lock: RunLock,
) -> RenameResult:
    """Rename the folder; one step, so no progress and no cancel.

    A folder that took the new name since the plan was checked leaves the
    batch as it is, reported as failed.

    Raises:
        ActionRefusedError: The batch changed since the plan, or another
            run is going on; nothing changed.
    """
    folder = plan.folder
    try:
        report = Renaming(darkroom, run_lock).run(
            darkroom.id_of(folder),
            _change(plan.date, plan.title, plan.clear_title),
            Fingerprint(plan.agreed),
        )
    except NameTaken as taken:
        return RenameResult(outcome="failed", message=_taken(taken), folder=folder)
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    except OSError as error:
        return RenameResult(
            outcome="failed",
            message=f"Could not rename {folder.name}: {error}",
            folder=folder,
        )
    new_folder = darkroom.on_disk(report.new_path)
    job.log.info("step_done", source=str(folder), target=str(new_folder))
    return RenameResult(
        outcome="ok", message=f"Renamed to {new_folder.name}", folder=new_folder
    )
