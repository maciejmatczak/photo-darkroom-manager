"""Asking to close the window: at once without a run, asked first with one."""

import threading

import pytest
from core.conftest import AGREED, WORK_CHANGE, FakeReport, FakeWork

from photo_darkroom_manager.core import OnClash, Phase, open_jobs
from photo_darkroom_manager.server.closing import Closing
from photo_darkroom_manager.server.followed_run import FollowedRun


class Window:
    def __init__(self) -> None:
        self.closed = threading.Event()


@pytest.fixture
def jobs(tmp_path):
    jobs = open_jobs(tmp_path / "data")
    yield jobs
    jobs.close()


@pytest.fixture
def run(jobs):
    return FollowedRun(jobs)


@pytest.fixture
def clock():
    return [100.0]


@pytest.fixture
def window():
    return Window()


@pytest.fixture
def closing(run, clock, window):
    closing = Closing(run, lambda: clock[0])
    closing.close_window = window.closed.set
    return closing


def start(jobs, run, work=None):
    """Start and follow a job, as a start request does."""
    work = work or FakeWork()
    job = jobs.start(WORK_CHANGE, AGREED, OnClash.STOP, work.plan, lambda job: None)
    run.follow(jobs.wait(job.id, Phase.WORKING, timeout=10))
    return work


def test_without_a_run_the_window_closes_at_once(closing):
    assert closing.window_wants_to_close()


def test_after_a_run_the_window_closes_at_once(closing, jobs, run):
    start(jobs, run, FakeWork(total=0))
    run.wait_until_ended()

    assert closing.window_wants_to_close()


def test_during_a_run_the_page_is_asked(closing, jobs, run):
    work = start(jobs, run)

    assert not closing.window_wants_to_close()
    assert closing.state == "asking"
    closing.keep_running()
    assert closing.state == "no"
    work.let_through()


def test_stop_and_close_closes_after_the_file(closing, jobs, run, window):
    work = start(jobs, run)
    closing.window_wants_to_close()

    closing.stop_and_close()

    assert closing.state == "stopping"
    assert not window.closed.is_set()
    work.let_through()
    assert window.closed.wait(10)
    assert run.job().report == FakeReport(0, 3)


def test_asking_twice_means_yes_without_the_page(closing, jobs, run, window, clock):
    work = start(jobs, run)

    closing.window_wants_to_close()
    closing.window_wants_to_close()  # a double click
    assert closing.state == "asking"
    clock[0] += 2
    assert not closing.window_wants_to_close()

    assert closing.state == "stopping"
    work.let_through()
    assert window.closed.wait(10)


@pytest.mark.parametrize("how", ["a file failed", "it broke off"])
def test_the_window_stays_open_when_something_went_wrong(
    closing, jobs, run, window, how
):
    work = FakeWork()
    if how == "a file failed":
        work.failed = ("a.jpg",)
    else:
        work.error_at_the_end = OSError("the drive is gone")
    start(jobs, run, work)
    closing.window_wants_to_close()
    closing.stop_and_close()
    work.let_through()
    run.wait_until_ended()

    assert not window.closed.wait(0.3)
    assert closing.state == "no"
    assert closing.window_wants_to_close()


def test_the_question_ends_with_the_run(closing, jobs, run):
    work = start(jobs, run)
    closing.window_wants_to_close()

    work.let_through()
    run.wait_until_ended()

    assert closing.state == "no"
    closing.stop_and_close()
    assert closing.state == "no"
