"""The followed run: the job the page is shown, the last run it started.

Owns which job that is, until it is dismissed or the darkroom changes. The job
itself is the core's: its progress, stop and result. This memory is the
page's, so the core does not have it.

Promises: a job that was refused, or stopped before it changed anything, is not
followed, and what was followed before stays. A running one cannot be
dismissed. The last state seen of the followed job stays when the core no
longer remembers it.

May import: ``photo_darkroom_manager.core`` (the front door only).
"""

from __future__ import annotations

import threading

from photo_darkroom_manager.core import Job, JobOutcome, Jobs, Phase

__all__ = ["FollowedRun"]


class FollowedRun:
    """The one job of *jobs* that the page follows."""

    def __init__(self, jobs: Jobs) -> None:
        self.jobs = jobs
        self._lock = threading.Lock()
        self._job: Job | None = None

    def follow(self, job: Job) -> None:
        """Show *job* from now on, unless it came to nothing."""
        stopped_before = job.outcome is JobOutcome.STOPPED and job.report is None
        if job.outcome is JobOutcome.REFUSED or stopped_before:
            return
        with self._lock:
            self._job = job

    def job(self) -> Job | None:
        """The followed job as it is now; ``None`` when there is none."""
        with self._lock:
            return self._now()

    def is_running(self) -> bool:
        job = self.job()
        return job is not None and job.phase is not Phase.ENDED

    def stop(self, job_id: str) -> None:
        """Ask the followed job, if it is *job_id*, to stop before its next
        file."""
        job = self.job()
        if job and job.id == job_id:
            self.jobs.stop(job_id)

    def dismiss(self, job_id: str) -> None:
        """Forget the ended job *job_id*; a newer or running one stays."""
        with self._lock:
            job = self._now()
            if job and job.id == job_id and job.phase is Phase.ENDED:
                self._job = None

    def forget_ended(self) -> None:
        """Forget the followed job if it has ended."""
        with self._lock:
            job = self._now()
            if job and job.phase is Phase.ENDED:
                self._job = None

    def wait_until_ended(self) -> None:
        """Block until the followed job is not under way."""
        job = self.job()
        if job and job.phase is not Phase.ENDED:
            self.jobs.wait(job.id)

    def _now(self) -> Job | None:
        """The followed job, read again; the lock is held."""
        if self._job:
            self._job = self.jobs.get(self._job.id) or self._job
        return self._job
