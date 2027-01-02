"""Closing the window while a run goes on: ask first, then stop between files.

Owns the question and its answer. The window says the user wants to close
and is told to close at once or not yet; the page shows the question and
answers it; the window is closed when the run has stopped.

Promises: with no run under way the window closes at once; a change of one
step (rename, new batch, add devices) is not asked about, and ends before the
program does. Stopping is always between two files. The page is not needed to
close: asking to close a second time, a moment after the first, means yes. The
window stays open when something could not be done, so the result can be read.
``changed`` is called after every change of ``state``, from the thread that
made it.

May import: ``photo_darkroom_manager.core`` (the front door only).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Literal, Protocol

from photo_darkroom_manager.core import Job, JobOutcome, Phase

__all__ = ["Closing", "ClosingState", "WatchedJobs"]

ClosingState = Literal["no", "asking", "stopping"]
"""``asking``: the page should ask; ``stopping``: closing after this file."""

SECOND_ASK_AFTER_S = 1.0
"""Sooner, a second click on the window's close button is the same click."""


class WatchedJobs(Protocol):
    """What the question needs of the jobs; the core's ``Jobs`` fits."""

    def current(self) -> Job | None: ...

    def get(self, job_id: str) -> Job | None: ...

    def stop(self, job_id: str) -> object: ...

    def wait(self, job_id: str) -> Job:
        """The job, once it has ended."""
        ...


class Closing:
    """The question of one window.

    Args:
        jobs: Where the run the question is about is found.
        close_window: Closes the window.
        changed: Called when ``state`` has changed.
        clock: Seconds, for tests.
    """

    def __init__(
        self,
        jobs: WatchedJobs,
        close_window: Callable[[], None],
        changed: Callable[[], None] = lambda: None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._jobs = jobs
        self._close_window = close_window
        self._changed = changed
        self._clock = clock
        self._lock = threading.Lock()
        self._state: ClosingState = "no"
        self._asked_at = 0.0
        self._asked_about = ""
        """The id of the run."""
        self._question = 0
        """Tells the question on show from earlier ones."""

    @property
    def state(self) -> ClosingState:
        with self._lock:
            if self._state == "asking" and not self._goes_on(self._asked_about):
                return "no"
            return self._state

    def window_wants_to_close(self) -> bool:
        """The user asked to close the window; returns True to close now."""
        job = self._jobs.current()
        if job is None or not job.change.file_by_file or job.phase is Phase.ENDED:
            return True
        with self._lock:
            # A question about an earlier run that has ended is not this one.
            new = self._state == "no" or (
                self._state == "asking" and self._asked_about != job.id
            )
            if new:
                self._state, self._asked_at = "asking", self._clock()
                self._asked_about = job.id
                self._question += 1
                question = self._question
            insisted = self._clock() - self._asked_at >= SECOND_ASK_AFTER_S
        if new:
            threading.Thread(
                target=self._follow,
                args=(job.id, question),
                name="darkroom-closing",
                daemon=True,
            ).start()
            self._changed()
        elif insisted:
            self.stop_and_close()
        return False

    def keep_running(self) -> None:
        with self._lock:
            if self._state != "asking":
                return
            self._state = "no"
        self._changed()

    def stop_and_close(self) -> None:
        """Stop the run after its file, then close the window."""
        with self._lock:
            if self._state != "asking" or not self._goes_on(self._asked_about):
                return
            self._state = "stopping"
            job_id = self._asked_about
        self._changed()
        self._jobs.stop(job_id)

    def _goes_on(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        return job is not None and job.phase is not Phase.ENDED

    def _follow(self, job_id: str, question: int) -> None:
        """Settle the question once its run has ended."""
        job = self._jobs.wait(job_id)
        with self._lock:
            if question != self._question or self._state == "no":
                return
            close = self._state == "stopping" and not _went_wrong(job)
            if not close:
                self._state = "no"
        if close:
            self._close_window()
        else:
            self._changed()


def _went_wrong(job: Job) -> bool:
    """True when something the user asked for could not be done."""
    return job.outcome is JobOutcome.FAILED or bool(getattr(job.report, "failed", ()))
