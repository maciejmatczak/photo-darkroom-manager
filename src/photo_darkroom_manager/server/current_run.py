"""The one run being followed: the run that was started from here.

Owns that run's thread, progress, stop request and result; the core keeps
none of them, and a page that reloads or asks late needs them. It knows
nothing about what a run does: it is given the work as a function of a
``RunWatch``, and the words the page shows it by.

Promises: it never decides whether a run may start. ``start`` returns once
the work has reported its first progress (the core has then taken its lock
and accepted the plan) or has ended; a ``Refusal`` before that is raised to
the caller, and what was followed before stays. Any other exception ends the
run as ``failed``, with what it said, and is logged: a run never looks as if
it went on for ever. The result stays until dismissed or the next run
starts. ``close`` asks every run to stop between two files and returns when
their threads have ended; the threads are not daemons, so the program never
ends in the middle of a file.

May import: ``photo_darkroom_manager.core`` (the front door only), structlog.
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import structlog

from photo_darkroom_manager.core import DarkroomPath, Refusal, RunWatch

__all__ = [
    "CurrentRun",
    "MovingReport",
    "Phase",
    "RunSnapshot",
    "RunsClosed",
]

log = structlog.get_logger(__name__)

Phase = Literal["running", "finished", "failed"]
"""``failed``: the run ended with an error and has no report."""


class MovingReport(Protocol):
    """What every report of a run that moves files has."""

    @property
    def failed(self) -> tuple[object, ...]: ...


class RunsClosed(Exception):
    """The program is ending: no run is started any more."""


@dataclass(frozen=True)
class RunSnapshot:
    """The followed run, as it is at one moment.

    Args:
        id: Tells this run from the next one.
        action: What it does, e.g. ``"tidy"``.
        path: The folder it works on.
        done: Files finished, failed ones included.
        total: Files the run was given; 0 before the first report.
        current: The name of the file being moved.
        stopping: The user asked to stop, and the run has not ended yet.
        report: What the run did, once ``finished``.
        error: Why it ``failed``.
    """

    id: str
    action: str
    path: DarkroomPath
    phase: Phase
    done: int
    total: int
    current: str | None
    stopping: bool
    report: MovingReport | None
    error: str | None

    @property
    def went_wrong(self) -> bool:
        """True when something the user asked for could not be done."""
        return self.phase == "failed" or bool(self.report and self.report.failed)


class _Run:
    """One started run. Changed only under its ``CurrentRun``'s lock."""

    def __init__(self, action: str, path: DarkroomPath) -> None:
        self.id = uuid.uuid4().hex
        self.action = action
        self.path = path
        self.phase: Phase = "running"
        self.done = 0
        self.total = 0
        self.current: str | None = None
        self.stop_requested = False
        self.report: MovingReport | None = None
        self.error: str | None = None
        self.refusal: Refusal | None = None
        self.answered = threading.Event()
        """Set once ``start`` can answer: accepted, refused or ended."""
        self.thread: threading.Thread | None = None

    def snapshot(self) -> RunSnapshot:
        return RunSnapshot(
            id=self.id,
            action=self.action,
            path=self.path,
            phase=self.phase,
            done=self.done,
            total=self.total,
            current=self.current,
            stopping=self.stop_requested and self.phase == "running",
            report=self.report,
            error=self.error,
        )


class _FollowingWatch:
    """The ``RunWatch`` a followed run reports to."""

    def __init__(self, runs: CurrentRun, run: _Run) -> None:
        self._runs = runs
        self._run = run

    def progress(self, done: int, total: int, current: Path | None) -> None:
        with self._runs._lock:
            self._run.done, self._run.total = done, total
            self._run.current = current.name if current else None
            if not self._run.answered.is_set():
                self._runs._follow_from_now_on(self._run)

    def cancelled(self) -> bool:
        return self._run.stop_requested or self._runs.closed


class CurrentRun:
    """Starts changing runs on their own threads and remembers the last one."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._followed: _Run | None = None
        self._threads: list[threading.Thread] = []
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def start(
        self,
        action: str,
        path: DarkroomPath,
        work: Callable[[RunWatch], MovingReport],
    ) -> RunSnapshot:
        """Run *work* on a thread of its own, and follow it once accepted.

        Returns:
            The run as it is when accepted.

        Raises:
            Refusal: The core refused before the run began.
            RunsClosed: The program is ending.
        """
        run = _Run(action, path)
        run.thread = threading.Thread(
            target=self._do, args=(run, work), name=f"darkroom-run-{action}"
        )
        with self._lock:
            if self._closed:
                raise RunsClosed
            self._threads = [t for t in self._threads if t.is_alive()]
            self._threads.append(run.thread)
            run.thread.start()
        run.answered.wait()
        with self._lock:
            if run.refusal:
                raise run.refusal
            return run.snapshot()

    def snapshot(self) -> RunSnapshot | None:
        """The followed run, running or ended; ``None`` when there is none."""
        with self._lock:
            return self._followed.snapshot() if self._followed else None

    def is_running(self) -> bool:
        with self._lock:
            return bool(self._followed and self._followed.phase == "running")

    def stop(self, run_id: str) -> None:
        """Ask the run *run_id* to stop before its next file."""
        with self._lock:
            if self._followed and self._followed.id == run_id:
                self._followed.stop_requested = True

    def dismiss(self, run_id: str) -> None:
        """Forget the ended run *run_id*; a newer or running one stays."""
        with self._lock:
            run = self._followed
            if run and run.id == run_id and run.phase != "running":
                self._followed = None

    def forget_ended(self) -> None:
        """Forget the followed run if it has ended."""
        with self._lock:
            if self._followed and self._followed.phase != "running":
                self._followed = None

    def wait_until_ended(self) -> None:
        """Block until no run is under way."""
        with self._lock:
            threads = list(self._threads)
        for thread in threads:
            thread.join()

    def close(self) -> None:
        """Start nothing any more, and end every run between two files."""
        with self._lock:
            self._closed = True
        self.wait_until_ended()

    def _follow_from_now_on(self, run: _Run) -> None:
        """Make the accepted *run* the followed one; the lock is held."""
        self._followed = run
        run.answered.set()

    def _do(self, run: _Run, work: Callable[[RunWatch], MovingReport]) -> None:
        phase: Phase = "failed"
        report: MovingReport | None = None
        error: str | None = "the run ended unexpectedly; see the app's log"
        try:
            report = work(_FollowingWatch(self, run))
            phase, error = "finished", None
        except Refusal as refusal:
            if not run.answered.is_set():
                run.refusal = refusal
            error = str(refusal)
        except Exception as unexpected:
            log.exception("run_failed", action=run.action, path=str(run.path))
            error = str(unexpected) or type(unexpected).__name__
        finally:
            with self._lock:
                if not run.refusal:
                    run.phase, run.report, run.error = phase, report, error
                    if not run.answered.is_set():
                        self._follow_from_now_on(run)
                run.answered.set()
