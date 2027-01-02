"""Asking to close the window: at once without a run, asked first with one."""

import threading
import time
from typing import cast

import pytest
from core.conftest import AGREED, WORK_CHANGE, WORK_PATH, FakeReport, FakeWork

from photo_darkroom_manager.core import (
    Job,
    Jobs,
    NameChange,
    OnClash,
    Phase,
    Rename,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.gui.closing import Closing


class Window:
    def __init__(self) -> None:
        self.closed = threading.Event()
        self.told: list[str] = []
        """The state at each call of ``changed``."""

    def wait_to_be_told(self, state: str) -> None:
        deadline = time.monotonic() + 10
        while self.told[-1:] != [state]:
            assert time.monotonic() < deadline, self.told
            time.sleep(0.01)


@pytest.fixture
def jobs(tmp_path):
    jobs = Jobs(RunLock(tmp_path / "data"))
    yield jobs
    jobs.close()


@pytest.fixture
def clock():
    return [100.0]


@pytest.fixture
def window():
    return Window()


@pytest.fixture
def closing(jobs, clock, window):
    closing = Closing(
        jobs,
        window.closed.set,
        lambda: window.told.append(closing.state),
        lambda: clock[0],
    )
    return closing


def start(jobs, work=None, phase=Phase.WORKING, change=WORK_CHANGE):
    """Start a run, and wait until it is in *phase*."""
    work = work or FakeWork()
    job = jobs.start(change, AGREED, OnClash.STOP, work.plan, lambda job: None)
    jobs.wait(job.id, phase, timeout=10)
    return work


def ended(jobs):
    return jobs.wait(jobs.current().id, timeout=10)


def test_without_a_run_the_window_closes_at_once(closing):
    assert closing.window_wants_to_close()


def test_after_a_run_the_window_closes_at_once(closing, jobs):
    start(jobs, FakeWork(total=0))
    ended(jobs)

    assert closing.window_wants_to_close()


def test_during_a_run_the_page_is_asked(closing, jobs):
    work = start(jobs)

    assert not closing.window_wants_to_close()
    assert closing.state == "asking"
    closing.keep_running()
    assert closing.state == "no"
    work.let_through()


def test_stop_and_close_closes_after_the_file(closing, jobs, window):
    work = start(jobs)
    closing.window_wants_to_close()

    closing.stop_and_close()

    assert closing.state == "stopping"
    assert not window.closed.is_set()
    work.let_through()
    assert window.closed.wait(10)
    assert ended(jobs).report == FakeReport(0, 3)


def test_asking_twice_means_yes_without_the_page(closing, jobs, window, clock):
    work = start(jobs)

    closing.window_wants_to_close()
    closing.window_wants_to_close()  # a double click
    assert closing.state == "asking"
    clock[0] += 2
    assert not closing.window_wants_to_close()

    assert closing.state == "stopping"
    work.let_through()
    assert window.closed.wait(10)


@pytest.mark.parametrize("how", ["a file failed", "it broke off"])
def test_the_window_stays_open_when_something_went_wrong(closing, jobs, window, how):
    work = FakeWork()
    if how == "a file failed":
        work.failed = ("a.jpg",)
    else:
        work.error_at_the_end = OSError("the drive is gone")
    start(jobs, work)
    closing.window_wants_to_close()
    closing.stop_and_close()
    work.let_through()
    ended(jobs)

    assert not window.closed.wait(0.3)
    assert closing.state == "no"
    assert closing.window_wants_to_close()


def test_the_question_ends_with_the_run(closing, jobs):
    work = start(jobs)
    closing.window_wants_to_close()

    work.let_through()
    ended(jobs)

    assert closing.state == "no"
    closing.stop_and_close()
    assert closing.state == "no"


def test_a_run_still_checking_is_asked_about_and_stopped(closing, jobs, window):
    work = FakeWork()
    work.plan_may_end.clear()
    start(jobs, work, Phase.CHECKING)

    assert not closing.window_wants_to_close()
    closing.stop_and_close()
    work.plan_may_end.set()

    assert window.closed.wait(10)
    assert work.answers == []


def test_a_change_of_one_step_closes_the_window_without_asking(closing, jobs):
    rename = Rename(WORK_PATH, NameChange(None, "Hike"))
    work = start(jobs, change=rename)

    assert closing.window_wants_to_close()
    assert closing.state == "no"
    work.let_through()


def test_every_change_of_the_state_is_told(closing, jobs, window):
    work = start(jobs)

    closing.window_wants_to_close()
    closing.keep_running()
    closing.window_wants_to_close()
    closing.stop_and_close()

    assert window.told == ["asking", "no", "asking", "stopping"]
    work.let_through()


def test_the_end_of_the_run_is_told_while_the_question_shows(closing, jobs, window):
    work = start(jobs)
    closing.window_wants_to_close()

    work.let_through()

    window.wait_to_be_told("no")
    assert window.told == ["asking", "no"]
    assert not window.closed.is_set()


def test_staying_open_is_told(closing, jobs, window):
    work = FakeWork()
    work.failed = ("a.jpg",)
    start(jobs, work)
    closing.window_wants_to_close()
    closing.stop_and_close()

    work.let_through()

    window.wait_to_be_told("no")
    assert window.told == ["asking", "stopping", "no"]
    assert not window.closed.is_set()


class NoEnd:
    """Jobs whose ``wait`` never returns, as while the end is not yet heard of."""

    def __init__(self, jobs: Jobs) -> None:
        self.current, self.get, self.stop = jobs.current, jobs.get, jobs.stop

    def wait(self, job_id: str) -> Job:
        threading.Event().wait()
        raise AssertionError


def test_a_question_about_an_ended_run_does_not_answer_for_the_next(
    jobs, window, clock
):
    closing = Closing(
        cast(Jobs, NoEnd(jobs)), window.closed.set, clock=lambda: clock[0]
    )
    first = start(jobs)
    closing.window_wants_to_close()
    first.let_through()
    ended(jobs)
    second = start(jobs)
    clock[0] += 2

    assert not closing.window_wants_to_close()

    assert closing.state == "asking"
    assert not jobs.current().stopping
    second.let_through()
