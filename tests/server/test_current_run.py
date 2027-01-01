"""The followed run, with made-up work in place of a use case."""

import threading
from dataclasses import dataclass
from pathlib import Path

import pytest

from photo_darkroom_manager.core import (
    PlanChanged,
    RunWatch,
    darkroom_path,
)
from photo_darkroom_manager.server.current_run import CurrentRun, RunsClosed

WALK = darkroom_path("2026/2026-10 Walk/Camera")


@dataclass(frozen=True)
class Report:
    moved: int = 0
    not_reached: int = 0
    failed: tuple[object, ...] = ()


class Work:
    """Moves *total* made-up files, each only when let through."""

    def __init__(self, total: int = 3) -> None:
        self.total = total
        self.turns = threading.Semaphore(0)
        self.finish = threading.Event()

    def __call__(self, watch: RunWatch) -> Report:
        watch.progress(0, self.total, None)
        for index in range(self.total):
            assert self.turns.acquire(timeout=10)
            if watch.cancelled():
                return Report(index, self.total - index)
            watch.progress(index + 1, self.total, Path(f"D:/x/{index}.jpg"))
        return Report(self.total)

    def let_through(self, files: int = 100) -> None:
        self.turns.release(files)


@pytest.fixture
def runs():
    runs = CurrentRun()
    yield runs
    runs.close()


def test_start_answers_once_the_work_has_begun(runs):
    work = Work()

    run = runs.start("tidy", WALK, work)

    assert (run.phase, run.done, run.total, run.current) == ("running", 0, 3, None)
    work.let_through()
    runs.wait_until_ended()
    ended = runs.snapshot()
    assert ended.phase == "finished"
    assert (ended.done, ended.current, ended.report) == (3, "2.jpg", Report(3))
    assert not ended.went_wrong


@pytest.mark.parametrize(("before_stop", "moved"), [(0, 0), (2, 2), (3, 3)])
def test_stopping(runs, before_stop, moved):
    work = Work()
    run = runs.start("tidy", WALK, work)
    seen = threading.Event()
    if before_stop:
        work.let_through(before_stop)
        while runs.snapshot().done < before_stop:
            seen.wait(0.005)

    runs.stop(run.id)
    work.let_through()
    runs.wait_until_ended()

    ended = runs.snapshot()
    assert ended.report == Report(moved, 3 - moved)
    assert not ended.stopping


def test_a_refusal_before_the_start_reaches_the_caller(runs):
    def refused(watch: RunWatch) -> Report:
        raise PlanChanged(WALK)

    with pytest.raises(PlanChanged):
        runs.start("tidy", WALK, refused)

    assert runs.snapshot() is None


def test_a_refused_start_keeps_the_result_before_it(runs):
    first = runs.start("tidy", WALK, lambda watch: Report(1))

    def refused(watch: RunWatch) -> Report:
        raise PlanChanged(WALK)

    with pytest.raises(PlanChanged):
        runs.start("tidy", WALK, refused)

    assert runs.snapshot().id == first.id


def test_a_run_that_breaks_ends_with_what_it_said(runs):
    def broken(watch: RunWatch) -> Report:
        watch.progress(0, 5, None)
        watch.progress(2, 5, Path("D:/x/b.jpg"))
        raise OSError("the drive is gone")

    runs.start("tidy", WALK, broken)
    runs.wait_until_ended()

    ended = runs.snapshot()
    assert (ended.phase, ended.error) == ("failed", "the drive is gone")
    assert (ended.done, ended.total) == (2, 5)
    assert ended.went_wrong


def test_a_run_that_breaks_before_its_first_file_is_shown_too(runs):
    def broken(watch: RunWatch) -> Report:
        raise KeyError("a bug")

    run = runs.start("tidy", WALK, broken)

    assert run.phase == "failed"
    assert runs.snapshot().id == run.id


def test_the_next_run_replaces_the_result_and_dismissing_drops_it(runs):
    first = runs.start("tidy", WALK, lambda watch: Report(1))
    runs.wait_until_ended()
    second = runs.start("tidy", WALK, lambda watch: Report(2))
    runs.wait_until_ended()

    runs.dismiss(first.id)  # a page that is behind
    assert runs.snapshot().id == second.id
    runs.dismiss(second.id)
    assert runs.snapshot() is None


def test_a_running_run_cannot_be_dismissed(runs):
    work = Work()
    run = runs.start("tidy", WALK, work)

    runs.dismiss(run.id)

    assert runs.snapshot().id == run.id
    work.let_through()


def test_closing_ends_the_run_between_files_and_starts_nothing(runs):
    work = Work()
    runs.start("tidy", WALK, work)
    closing = threading.Thread(target=runs.close)
    closing.start()
    while not runs.closed:
        closing.join(0.005)

    work.let_through()
    closing.join(timeout=10)

    assert not closing.is_alive()
    assert runs.snapshot().report == Report(0, 3)
    with pytest.raises(RunsClosed):
        runs.start("tidy", WALK, Work())
