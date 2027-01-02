"""Which job the page follows: real jobs, with made-up work in place of a use
case."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from core.conftest import AGREED, WORK_CHANGE, FakeReport, FakeWork

from photo_darkroom_manager.core import (
    Fingerprint,
    Job,
    JobOutcome,
    Jobs,
    OnClash,
    Phase,
    open_jobs,
)
from photo_darkroom_manager.server.followed_run import FollowedRun


@pytest.fixture
def jobs(tmp_path: Path) -> Iterator[Jobs]:
    jobs = open_jobs(tmp_path / "data")
    yield jobs
    jobs.close()


@pytest.fixture
def followed(jobs: Jobs) -> FollowedRun:
    return FollowedRun(jobs)


def _start(jobs: Jobs, work: FakeWork, agreed: Fingerprint = AGREED) -> Job:
    return jobs.start(WORK_CHANGE, agreed, OnClash.STOP, work.plan, lambda job: None)


def _done(jobs: Jobs) -> Job:
    """A job that has ended well."""
    work = FakeWork(total=0)
    return jobs.wait(_start(jobs, work).id, timeout=10)


def _now(followed: FollowedRun) -> Job:
    job = followed.job()
    assert job is not None
    return job


def _working(jobs: Jobs, followed: FollowedRun, work: FakeWork) -> Job:
    job = jobs.wait(_start(jobs, work).id, Phase.WORKING, timeout=10)
    followed.follow(job)
    return job


def test_the_followed_job_is_read_as_it_is_now(
    jobs: Jobs, followed: FollowedRun
) -> None:
    assert followed.job() is None
    work = FakeWork()
    job = _working(jobs, followed, work)
    assert followed.is_running()

    work.let_through()
    followed.wait_until_ended()

    now = _now(followed)
    assert (now.id, now.outcome, now.report) == (job.id, JobOutcome.DONE, FakeReport(3))
    assert not followed.is_running()


@pytest.mark.parametrize("came_to_nothing", ["refused", "stopped before"])
def test_a_job_that_came_to_nothing_leaves_the_result_before_it(
    jobs: Jobs, followed: FollowedRun, came_to_nothing: str
) -> None:
    first = _done(jobs)
    followed.follow(first)
    work = FakeWork()
    if came_to_nothing == "refused":
        job = _start(jobs, work, Fingerprint("older"))
    else:
        work.plan_may_end.clear()
        job = _start(jobs, work)
        jobs.stop(job.id)
        work.plan_may_end.set()

    followed.follow(jobs.wait(job.id, timeout=10))

    assert followed.job() == first


def test_a_job_that_broke_before_its_first_file_is_followed(
    jobs: Jobs, followed: FollowedRun
) -> None:
    work = FakeWork()
    work.plan_error = OSError("the drive is gone")

    followed.follow(jobs.wait(_start(jobs, work).id, timeout=10))

    job = followed.job()
    assert job is not None and job.outcome is JobOutcome.FAILED


def test_the_next_job_replaces_the_result_and_dismissing_drops_it(
    jobs: Jobs, followed: FollowedRun
) -> None:
    first = _done(jobs)
    followed.follow(first)
    second = _done(jobs)
    followed.follow(second)

    followed.dismiss(first.id)  # a page that is behind
    assert followed.job() == second
    followed.dismiss(second.id)
    assert followed.job() is None


def test_a_running_job_cannot_be_dismissed_or_forgotten(
    jobs: Jobs, followed: FollowedRun
) -> None:
    work = FakeWork()
    job = _working(jobs, followed, work)

    followed.dismiss(job.id)
    followed.forget_ended()

    assert followed.job() is not None
    work.let_through()
    followed.wait_until_ended()
    followed.forget_ended()
    assert followed.job() is None


def test_only_the_followed_job_is_stopped_by_its_id(
    jobs: Jobs, followed: FollowedRun
) -> None:
    work = FakeWork()
    job = _working(jobs, followed, work)

    followed.stop("another")
    assert not _now(followed).stopping
    followed.stop(job.id)
    assert _now(followed).stopping
    work.let_through()


def test_the_result_stays_when_the_jobs_no_longer_remember_it(
    jobs: Jobs, followed: FollowedRun
) -> None:
    work = FakeWork()
    _working(jobs, followed, work)
    work.let_through()
    followed.wait_until_ended()
    ended = _now(followed)

    for _ in range(25):
        _done(jobs)

    assert jobs.get(ended.id) is None
    assert followed.job() == ended
