"""New batch: create a batch, and its device and year when missing.

The engine's new batch, kept for the CLI until it moves to the core's
front door (migration step M5): the work is ``application/
starting_batch``'s. This module only turns its preview and report into
the engine's plan and result.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.application.starting_batch import StartingBatch
from photo_darkroom_manager.core.domain.batch import BatchDate
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NameTaken
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.jobs import Job

from ._base import ActionPlan, ActionRefusedError, ActionResult, Answers
from ._library import require_available_roots


@dataclass(frozen=True)
class NewBatchPlan(ActionPlan):
    """What creating a batch will create; it asks no questions.

    Args:
        darkroom_root: The darkroom root; with the inputs below, what
            prepares it again.
        device: The device name given.
        date: The batch date given, ``YYYY-MM[-DD]``.
        title: The batch title given, or ``None``.
        batch_folder: The batch folder to create.
        folders_to_create: Every missing folder, parents first: device,
            year, the batch and its ``PUBLISH/``.
        agreed: The use case's fingerprint of its plan, which ``run`` hands
            back; it is this plan's fingerprint too.
    """

    darkroom_root: Path
    device: str
    date: str
    title: str | None
    batch_folder: Path
    folders_to_create: tuple[Path, ...]
    agreed: str = ""

    @property
    def nothing_to_do(self) -> bool:
        return False

    @property
    def fingerprint(self) -> str:
        return self.agreed


@dataclass(frozen=True, kw_only=True)
class NewBatchResult(ActionResult):
    """What creating a batch did.

    Args:
        batch_folder: The batch folder, created or not.
        created: The folders created, parents first.
    """

    batch_folder: Path
    created: tuple[Path, ...] = ()


def _taken(taken: NameTaken, darkroom: Darkroom) -> str:
    if len(taken.path.parts) < 3:
        return f"Not a folder: {darkroom.on_disk(taken.taken_by)}"
    return f"Batch folder already exists: {darkroom.on_disk(taken.taken_by)}"


def prepare(
    darkroom: Darkroom,
    run_lock: RunLock,
    device: str,
    *,
    date: str,
    title: str | None = None,
) -> NewBatchPlan:
    """Plan creating a batch dated *date* for *device*; change nothing.

    Raises:
        ActionRefusedError: The darkroom is unavailable, a name is invalid,
            a file stands where a folder must go, the batch would land
            outside the darkroom, or it exists.
    """
    require_available_roots(darkroom=darkroom.root)
    try:
        preview = StartingBatch(darkroom, run_lock).prepare(
            device, BatchDate.parse(date), title
        )
    except NameTaken as taken:
        raise ActionRefusedError(_taken(taken, darkroom)) from None
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    batch_folder, publish_folder = darkroom.new_batch_folders(preview.batch)
    if not batch_folder.resolve().is_relative_to(darkroom.root.resolve()):
        raise ActionRefusedError("Batch path must remain inside darkroom")
    year_folder = batch_folder.parent
    batch_folders = (year_folder.parent, year_folder, batch_folder, publish_folder)
    return NewBatchPlan(
        darkroom.root,
        device,
        date,
        title,
        batch_folder,
        tuple(f for f in batch_folders if not f.exists()),
        str(preview.fingerprint),
    )


def run(
    plan: NewBatchPlan,
    answers: Answers,
    job: Job,
    darkroom: Darkroom,
    run_lock: RunLock,
) -> NewBatchResult:
    """Create the folders; one step, so no progress and no cancel.

    A batch folder that appeared since the plan was checked is left as it
    is, reported as failed.

    Raises:
        ActionRefusedError: The plan changed, or another run is going on;
            nothing was created.
    """
    try:
        StartingBatch(darkroom, run_lock).run(
            plan.device,
            BatchDate.parse(plan.date),
            plan.title,
            Fingerprint(plan.agreed),
        )
    except NameTaken as taken:
        return NewBatchResult(
            outcome="failed",
            message=_taken(taken, darkroom),
            batch_folder=plan.batch_folder,
        )
    except Refusal as refused:
        raise ActionRefusedError(str(refused)) from None
    except OSError as error:
        created = tuple(f for f in plan.folders_to_create if f.is_dir())
        return NewBatchResult(
            outcome="failed",
            message=f"Could not create folder: {error}",
            batch_folder=plan.batch_folder,
            created=created,
        )
    for folder in plan.folders_to_create:
        job.log.info("step_done", folder=str(folder))
    return NewBatchResult(
        outcome="ok",
        message=f"Created batch: {plan.batch_folder.name}",
        batch_folder=plan.batch_folder,
        created=plan.folders_to_create,
    )
