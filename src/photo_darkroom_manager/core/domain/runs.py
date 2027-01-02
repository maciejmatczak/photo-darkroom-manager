"""The vocabulary every changing run shares: the answer to clashes, outcomes,
failures, refusals, what a use case hands over to have its plan carried out
(``Planned``, ``RunWatch``), and running one at a time.

Promises: the values here read and change nothing; ``outcome_of`` alone says
how a run that moves files ended; ``exclusive`` holds the
run lock for its block, and a run that finds it taken is refused with
``RunInProgress`` before anything changes. ``run_going_on`` only asks the
lock who holds it, and never gets a run refused.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import datetime
from enum import Enum, StrEnum
from pathlib import Path
from typing import Protocol

from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.filesystem.run_lock import LockHeld, RunLock

__all__ = [
    "Failure",
    "LeftAlone",
    "OnClash",
    "Outcome",
    "PlanChanged",
    "Planned",
    "RunGoingOn",
    "RunInProgress",
    "RunWatch",
    "StoppedOnClashes",
    "exclusive",
    "outcome_of",
    "run_going_on",
]


class Outcome(StrEnum):
    """How a run that moves files ended."""

    DONE = "done"
    STOPPED = "stopped"
    """The user stopped it, and files were not reached."""
    FAILED = "failed"
    """Some files could not be moved."""


def outcome_of(*, cancelled: bool, not_reached: int, failed: int) -> Outcome:
    """How a run ended; stopped wins over failed.

    Args:
        cancelled: The watch said stop.
        not_reached: Files the run did not get to.
        failed: Files that could not be moved.
    """
    if cancelled and not_reached:
        return Outcome.STOPPED
    return Outcome.FAILED if failed else Outcome.DONE


class OnClash(Enum):
    """The user's answer to clashes; which a change allows, the change says."""

    STOP = "stop"
    SKIP = "skip"
    REPLACE = "replace"


class RunWatch(Protocol):
    """How a run that is being carried out is followed and stopped."""

    def progress(self, done: int, total: int, current: Path | None) -> None:
        """*done* of *total* files are finished; *current* is next.

        Called before each move is begun, and once after the last one, so
        that the file a long copy is working on can be named. A change that
        moves no files calls it once, with nothing to count, as it begins.

        Args:
            done: How many moves are finished, failed ones included.
            total: How many moves the run was given.
            current: The source of the move about to be made; ``None`` when
                no more will be: all are finished, or the run was stopped.
        """
        ...

    def cancelled(self) -> bool:
        """True once the user asked to stop; asked between files."""
        ...


@dataclass(frozen=True)
class Planned[P, R]:
    """A change planned and not made.

    Args:
        preview: What it will do; it carries the ``fingerprint`` of the plan.
        do: Carries out exactly that plan, with the answer to clashes, and
            reports what it did. It raises every refusal before its first
            progress report, and reports progress before it makes a folder or
            moves a file: from that report on, the change is being made.
    """

    preview: P
    do: Callable[[OnClash, RunWatch], R]


@dataclass(frozen=True)
class Failure:
    """A file a run could not handle, and why; it stays where it was.

    The transfer's own failures, with full paths, are its port's type.
    """

    file: DarkroomPath
    reason: str


@dataclass(frozen=True)
class LeftAlone:
    """A file a recipe will not place, or the folder of several, and why;
    never guessed."""

    file: DarkroomPath
    reason: str


@dataclass(frozen=True)
class RunGoingOn:
    """A changing run under way, in this process or another.

    Args:
        action: What it is doing, e.g. ``"archive"``.
        since: When it started.
    """

    action: str
    since: datetime


def run_going_on(lock: RunLock) -> RunGoingOn | None:
    """The run that holds *lock*, or ``None``; see ``RunLock.holder``."""
    holder = lock.holder()
    return RunGoingOn(*holder) if holder else None


class PlanChanged(Refusal):
    """Planning again at run time gave another fingerprint; nothing changed."""

    def __init__(self, path: DarkroomPath) -> None:
        super().__init__(f"the plan for {path} changed since the preview")
        self.path = path


class StoppedOnClashes(Refusal):
    """The plan holds files that cannot be moved, and the user chose to stop
    then; nothing changed."""

    def __init__(self, path: DarkroomPath) -> None:
        super().__init__(f"{path} has clashes, and the choice was to stop")
        self.path = path


class RunInProgress(Refusal):
    """Another changing run is going on, in this process or another.

    Args:
        action: What it is doing, e.g. ``"archive"``; ``None`` if unknown.
        since: When it started, or ``None`` likewise.
    """

    def __init__(self, action: str | None, since: datetime | None) -> None:
        what = action or "another run"
        when = f" since {since:%Y-%m-%d %H:%M:%S}" if since else ""
        super().__init__(f"{what} is already running{when}")
        self.action = action
        self.since = since


@contextmanager
def exclusive(lock: RunLock, action: str) -> Iterator[None]:
    """Run the block as the only changing run, holding *lock* for *action*.

    Only taking the lock is refused: an error inside the block passes
    through unchanged.

    Raises:
        RunInProgress: Another run holds the lock.
        OSError: The lock file cannot be created or opened.
    """
    with ExitStack() as stack:
        try:
            stack.enter_context(lock.held(action))
        except LockHeld as held:
            raise RunInProgress(held.action, held.since) from None
        yield
