"""Closing the window while a run goes on: ask first, then stop between files.

Owns the question and its answer. The window says the user wants to close
and is told to close at once or not yet; the page shows the question and
answers it; the window is closed when the run has stopped.

Promises: with no run under way the window closes at once; a change of one
step (rename, new batch, add devices) is not asked about, and ends before the
program does. Stopping is always between two files. The page is not needed to
close: asking to close a second time, a moment after the first, means yes. The
window stays open when something could not be done, so the result can be read.

May import: ``photo_darkroom_manager.core`` (the front door only).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Literal

from photo_darkroom_manager.core import (
    Archive,
    Job,
    JobOutcome,
    Jobs,
    Phase,
    Publish,
    Tidy,
)

__all__ = ["Closing", "ClosingState"]

ClosingState = Literal["no", "asking", "stopping"]
"""``asking``: the page should ask; ``stopping``: closing after this file."""

SECOND_ASK_AFTER_S = 1.0
"""Sooner, a second click on the window's close button is the same click."""


class Closing:
    """The question of one server's window.

    Args:
        jobs: Where the run the question is about is found.
        clock: Seconds, for tests.
    """

    def __init__(self, jobs: Jobs, clock: Callable[[], float] = time.monotonic) -> None:
        self._jobs = jobs
        self._clock = clock
        self._lock = threading.Lock()
        self._state: ClosingState = "no"
        self._asked_at = 0.0
        self._asked_about = ""
        """The id of the run."""
        self.close_window: Callable[[], None] = lambda: None
        """Closes the window; the window sets it."""

    @property
    def state(self) -> ClosingState:
        with self._lock:
            if self._state == "asking" and not self._goes_on(self._asked_about):
                self._state = "no"
            return self._state

    def window_wants_to_close(self) -> bool:
        """The user asked to close the window; returns True to close now."""
        job = self._jobs.current()
        if job is None or not isinstance(job.change, Tidy | Publish | Archive):
            return True
        if job.phase is Phase.ENDED:
            return True
        with self._lock:
            if self._state == "no":
                self._state, self._asked_at = "asking", self._clock()
                self._asked_about = job.id
                return False
            insisted = self._clock() - self._asked_at >= SECOND_ASK_AFTER_S
        if insisted:
            self.stop_and_close()
        return False

    def keep_running(self) -> None:
        with self._lock:
            if self._state == "asking":
                self._state = "no"

    def stop_and_close(self) -> None:
        """Stop the run after its file, then close the window."""
        with self._lock:
            if self._state != "asking":
                return
            self._state = "stopping"
            job_id = self._asked_about
        self._jobs.stop(job_id)
        threading.Thread(
            target=self._close_when_stopped,
            args=(job_id,),
            name="darkroom-closing",
            daemon=True,
        ).start()

    def _goes_on(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        return job is not None and job.phase is not Phase.ENDED

    def _close_when_stopped(self, job_id: str) -> None:
        if _went_wrong(self._jobs.wait(job_id)):
            with self._lock:
                self._state = "no"
        else:
            self.close_window()


def _went_wrong(job: Job) -> bool:
    """True when something the user asked for could not be done."""
    return job.outcome is JobOutcome.FAILED or bool(getattr(job.report, "failed", ()))
