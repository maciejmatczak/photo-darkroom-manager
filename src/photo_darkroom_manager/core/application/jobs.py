"""Jobs: changes under way, one at a time, and the last results.

Owns taking the turn (the run lock), holding a change to what was agreed to (the
fingerprint), its progress and stop, and what it came to. It does not know what
a change does, nor the tree or the settings: it is given the function that plans
a change and what follows one. One ``Jobs`` lives as long as its program, and
may be used from any thread.

A job is ``checking`` while its change is planned again and the plan compared
with the one agreed to, and ``working`` from the first progress report of what
carries the plan out, which comes after every refusal: a job that is refused
never shows as working.

Promises: ``start`` refuses on the caller's thread, and starts nothing, when the
answer to clashes is not one the change takes (``AnswerNotAllowed``) or any
program holds the turn (``RunInProgress``): jobs never wait for one another. The
plan is made after the turn is taken. After a job that began to change things,
whatever its end, what follows it is called; then the turn is given back, and
only then does the job show as ``ended``, so that who reacts to the end at once
is not refused. An error in what follows is logged and changes nothing. An
unexpected error ends the job as ``failed`` and is logged once. The last 20 jobs
are remembered. The threads are not daemons, so a program never ends in the
middle of a file; ``close`` asks them to stop between two files and returns when
they have ended.
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any

import structlog

from photo_darkroom_manager.core.domain.changes import Change, require_allowed
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import (
    OnClash,
    PlanChanged,
    Planned,
    RunGoingOn,
    exclusive,
    run_going_on,
)
from photo_darkroom_manager.core.filesystem.content import ComparisonStopped
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

__all__ = ["Job", "JobOutcome", "Jobs", "JobsClosed", "Phase"]

log = structlog.get_logger(__name__)

_REMEMBERED = 20

Planner = Callable[[Change, Callable[[], bool]], Planned[Any, Any]]
"""Plans a change, changing nothing; the function says when to stop planning."""


class Phase(StrEnum):
    """How far a job is; the order is the order it goes through."""

    CHECKING = "checking"
    WORKING = "working"
    ENDED = "ended"


_ORDER = tuple(Phase)


class JobOutcome(StrEnum):
    """How a job ended. A report's ``Outcome`` is one of the first three."""

    DONE = "done"
    STOPPED = "stopped"
    """The user stopped it: files were not reached, or nothing was changed."""
    FAILED = "failed"
    """Some files could not be moved, or an unexpected error ended it."""
    REFUSED = "refused"
    """The core said no, and nothing changed."""


class JobsClosed(Exception):
    """The program is ending: no job is started any more."""


@dataclass(frozen=True)
class Job:
    """One change under way or ended, as it was at one moment.

    Args:
        id: Tells this job from every other.
        change: What was asked for.
        phase: How far it is.
        done: Files finished, failed ones included.
        total: Files to move; 0 before the first report, and for a change that
            moves none.
        current: The file being moved.
        stopping: A stop was asked for, and the job has not ended yet.
        outcome: How it ended; ``None`` until it has.
        report: What was done; ``None`` when it ended before saying.
        error: The ``Refusal``, when refused; what went wrong, when it failed
            with no report.
    """

    id: str
    change: Change
    phase: Phase = Phase.CHECKING
    done: int = 0
    total: int = 0
    current: Path | None = None
    stopping: bool = False
    outcome: JobOutcome | None = None
    report: Any = None
    error: Exception | None = None

    @property
    def changed(self) -> tuple[DarkroomPath, ...]:
        """The folders to read again: those its report names, or the whole
        darkroom when an unexpected error left none."""
        if self.report is not None:
            return self.report.changed
        return (DARKROOM,) if self.outcome is JobOutcome.FAILED else ()


class _Followed:
    """One remembered job. Replaced only under its ``Jobs``' condition."""

    def __init__(self, job: Job) -> None:
        self.job = job


class _Watch:
    """The ``RunWatch`` of one job."""

    def __init__(self, jobs: Jobs, followed: _Followed) -> None:
        self._jobs = jobs
        self._followed = followed
        self.begun = False
        """True from the first report: things are being changed."""

    def progress(self, done: int, total: int, current: Path | None) -> None:
        self.begun = True
        self._jobs._update(
            self._followed,
            phase=Phase.WORKING,
            done=done,
            total=total,
            current=current,
        )

    def cancelled(self) -> bool:
        return self._followed.job.stopping


class Jobs:
    """Starts changes on threads of their own and remembers what became of them.

    Args:
        run_lock: The turn: the lock every changing run holds, in any program.
    """

    def __init__(self, run_lock: RunLock) -> None:
        self.run_lock = run_lock
        self._changed = threading.Condition()
        self._jobs: dict[str, _Followed] = {}
        """The remembered jobs, the latest started last."""
        self._threads: list[threading.Thread] = []
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def start(
        self,
        change: Change,
        agreed: Fingerprint,
        on_clash: OnClash,
        plan: Planner,
        after: Callable[[Job], None],
    ) -> Job:
        """Take the turn, and carry out *change* on a thread of its own.

        Args:
            change: What to do.
            agreed: The fingerprint of the plan agreed to.
            on_clash: The answer to clashes.
            plan: Plans the change, on the job's thread.
            after: Called with the job so far once it has changed things, and
                before it gives the turn back.

        Returns:
            The job, ``checking``.

        Raises:
            AnswerNotAllowed: *change* does not take *on_clash*.
            RunInProgress: A job of this or another program holds the turn.
            JobsClosed: The program is ending.
            OSError: The lock file cannot be created or opened.
        """
        require_allowed(change, on_clash)
        followed = _Followed(Job(uuid.uuid4().hex, change))
        with self._changed:
            if self._closed:
                raise JobsClosed
            turn = ExitStack()
            turn.enter_context(exclusive(self.run_lock, change.action))
            try:
                thread = threading.Thread(
                    target=self._do,
                    args=(followed, agreed, on_clash, plan, after, turn),
                    name=f"darkroom-job-{change.kind}",
                    daemon=False,
                )
                thread.start()
            except BaseException:
                turn.close()
                raise
            self._threads = [t for t in self._threads if t.is_alive()]
            self._threads.append(thread)
            self._jobs[followed.job.id] = followed
            while len(self._jobs) > _REMEMBERED:
                del self._jobs[next(iter(self._jobs))]
            return followed.job

    def current(self) -> Job | None:
        """The job under way, else the last one; ``None`` before any."""
        with self._changed:
            latest = next(reversed(self._jobs.values()), None)
            return latest.job if latest else None

    def get(self, job_id: str) -> Job | None:
        """The job *job_id*, if it is still remembered."""
        with self._changed:
            followed = self._jobs.get(job_id)
            return followed.job if followed else None

    def remembered(self) -> tuple[Job, ...]:
        """Every job still remembered, the latest started last."""
        with self._changed:
            return tuple(followed.job for followed in self._jobs.values())

    def stop(self, job_id: str) -> Job | None:
        """Ask the job *job_id* to stop: before it changes anything, or between
        two files. Nothing happens to an ended one."""
        with self._changed:
            followed = self._jobs.get(job_id)
            if followed is None:
                return None
            if followed.job.phase is not Phase.ENDED:
                self._update(followed, stopping=True)
            return followed.job

    def wait(
        self, job_id: str, until: Phase = Phase.ENDED, timeout: float | None = None
    ) -> Job:
        """The job *job_id*, once it is in the phase *until* or a later one, or
        after *timeout* seconds.

        Raises:
            KeyError: No such job is remembered.
        """
        with self._changed:
            followed = self._jobs[job_id]
            self._changed.wait_for(
                lambda: _ORDER.index(followed.job.phase) >= _ORDER.index(until),
                timeout,
            )
            return followed.job

    def going_on(self) -> RunGoingOn | None:
        """The run that holds the turn, of any program, if one does."""
        return run_going_on(self.run_lock)

    def close(self) -> None:
        """Start nothing any more, stop what runs between two files, and return
        when it has ended."""
        with self._changed:
            self._closed = True
            for followed in self._jobs.values():
                if followed.job.phase is not Phase.ENDED:
                    self._update(followed, stopping=True)
            threads = list(self._threads)
        for thread in threads:
            thread.join()

    def _update(self, followed: _Followed, **changes: Any) -> None:
        with self._changed:
            followed.job = replace(followed.job, **changes)
            self._changed.notify_all()

    def _do(
        self,
        followed: _Followed,
        agreed: Fingerprint,
        on_clash: OnClash,
        plan: Planner,
        after: Callable[[Job], None],
        turn: ExitStack,
    ) -> None:
        """The job's thread: check, do, follow up, give the turn back."""
        change = followed.job.change
        watch = _Watch(self, followed)
        outcome, report, error = JobOutcome.FAILED, None, None
        doing = False
        try:
            planned = plan(change, watch.cancelled)
            if planned.preview.fingerprint != agreed:
                raise PlanChanged(planned.preview.path)
            if watch.cancelled():
                outcome = JobOutcome.STOPPED
            else:
                doing = True
                report = planned.do(on_clash, watch)
                outcome = JobOutcome(report.outcome.value)
        except ComparisonStopped:
            outcome = JobOutcome.STOPPED
        except Refusal as refusal:
            outcome, error = JobOutcome.REFUSED, refusal
        except Exception as unexpected:
            error = unexpected
            log.exception("job_failed", kind=change.kind, change=str(change))
        finally:
            # Still FAILED with neither: something that is no Exception ended it.
            if outcome is JobOutcome.FAILED and report is None and error is None:
                error = RuntimeError("the job ended unexpectedly; see the app's log")
            refused = outcome is JobOutcome.REFUSED
            changed_things = doing and (watch.begun or not refused)
            end: dict[str, Any] = {
                "outcome": outcome,
                "report": report,
                "error": error,
            }
            try:
                if changed_things:
                    after(replace(followed.job, **end))
            except Exception:
                log.exception("after_job_failed", kind=change.kind)
            finally:
                try:
                    turn.close()
                except Exception:
                    log.exception("turn_not_given_back", kind=change.kind)
                finally:
                    self._update(followed, phase=Phase.ENDED, stopping=False, **end)
