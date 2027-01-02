"""The vocabulary every changing run shares: choices, outcomes, failures,
refusals, and running one at a time.

Promises: the values here read and change nothing; ``outcome_of`` alone says
how a run that moves files ended; ``exclusive`` holds the
run lock for its block, and a run that finds it taken is refused with
``RunInProgress`` before anything changes. ``run_going_on`` only asks the
lock who holds it, and never gets a run refused.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import datetime
from enum import Enum, StrEnum

from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.filesystem.run_lock import LockHeld, RunLock

__all__ = [
    "Failure",
    "LeftAlone",
    "Outcome",
    "PlanChanged",
    "RunGoingOn",
    "RunInProgress",
    "StopOrSkip",
    "StopSkipOrReplace",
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


class StopOrSkip(Enum):
    """The user's answer to clashes when nothing may be replaced."""

    STOP = "stop"
    SKIP = "skip"


class StopSkipOrReplace(Enum):
    """The user's answer to clashes when replacing is allowed (publish)."""

    STOP = "stop"
    SKIP = "skip"
    REPLACE = "replace"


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
