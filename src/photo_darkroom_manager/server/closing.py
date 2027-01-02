"""Closing the window while a run goes on: ask first, then stop between files.

Owns the question and its answer. The window says the user wants to close
and is told to close at once or not yet; the page shows the question and
answers it; the window is closed when the run has stopped.

Promises: with no run under way the window closes at once. Stopping is
always between two files. The page is not needed to close: asking to close
a second time, a moment after the first, means yes. The window stays open
when something could not be done, so the result can be read.

May import: ``photo_darkroom_manager.core`` (the front door only),
``followed_run``.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Literal

from photo_darkroom_manager.core import Job, JobOutcome
from photo_darkroom_manager.server.followed_run import FollowedRun

__all__ = ["Closing", "ClosingState"]

ClosingState = Literal["no", "asking", "stopping"]
"""``asking``: the page should ask; ``stopping``: closing after this file."""

SECOND_ASK_AFTER_S = 1.0
"""Sooner, a second click on the window's close button is the same click."""


class Closing:
    """The question of one server's window.

    Args:
        run: The run the question is about.
        clock: Seconds, for tests.
    """

    def __init__(
        self, run: FollowedRun, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._run = run
        self._clock = clock
        self._lock = threading.Lock()
        self._state: ClosingState = "no"
        self._asked_at = 0.0
        self.close_window: Callable[[], None] = lambda: None
        """Closes the window; the window sets it."""

    @property
    def state(self) -> ClosingState:
        with self._lock:
            if self._state == "asking" and not self._run.is_running():
                self._state = "no"
            return self._state

    def window_wants_to_close(self) -> bool:
        """The user asked to close the window; returns True to close now."""
        if not self._run.is_running():
            return True
        with self._lock:
            if self._state == "no":
                self._state, self._asked_at = "asking", self._clock()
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
        job = self._run.job()
        if job:
            self._run.stop(job.id)
        threading.Thread(
            target=self._close_when_stopped, name="darkroom-closing", daemon=True
        ).start()

    def _close_when_stopped(self) -> None:
        self._run.wait_until_ended()
        job = self._run.job()
        if job and _went_wrong(job):
            with self._lock:
                self._state = "no"
        else:
            self.close_window()


def _went_wrong(job: Job) -> bool:
    """True when something the user asked for could not be done."""
    return job.outcome is JobOutcome.FAILED or bool(getattr(job.report, "failed", ()))
