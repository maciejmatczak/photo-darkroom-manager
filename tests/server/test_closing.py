"""Asking to close the window: at once without a run, asked first with one."""

import threading

import pytest

from photo_darkroom_manager.server.closing import Closing
from photo_darkroom_manager.server.current_run import CurrentRun

from .test_current_run import WALK, Report, Work


class Window:
    def __init__(self) -> None:
        self.closed = threading.Event()


@pytest.fixture
def runs():
    runs = CurrentRun()
    yield runs
    runs.close()


@pytest.fixture
def clock():
    return [100.0]


@pytest.fixture
def window():
    return Window()


@pytest.fixture
def closing(runs, clock, window):
    closing = Closing(runs, lambda: clock[0])
    closing.close_window = window.closed.set
    return closing


def test_without_a_run_the_window_closes_at_once(closing):
    assert closing.window_wants_to_close()


def test_after_a_run_the_window_closes_at_once(closing, runs):
    runs.start("tidy", WALK, lambda watch: Report())
    runs.wait_until_ended()

    assert closing.window_wants_to_close()


def test_during_a_run_the_page_is_asked(closing, runs):
    work = Work()
    runs.start("tidy", WALK, work)

    assert not closing.window_wants_to_close()
    assert closing.state == "asking"
    closing.keep_running()
    assert closing.state == "no"
    work.let_through()


def test_stop_and_close_closes_after_the_file(closing, runs, window):
    work = Work()
    runs.start("tidy", WALK, work)
    closing.window_wants_to_close()

    closing.stop_and_close()

    assert closing.state == "stopping"
    assert not window.closed.is_set()
    work.let_through()
    assert window.closed.wait(10)
    assert runs.snapshot().report == Report(0, 3)


def test_asking_twice_means_yes_without_the_page(closing, runs, window, clock):
    work = Work()
    runs.start("tidy", WALK, work)

    closing.window_wants_to_close()
    closing.window_wants_to_close()  # a double click
    assert closing.state == "asking"
    clock[0] += 2
    assert not closing.window_wants_to_close()

    assert closing.state == "stopping"
    work.let_through()
    assert window.closed.wait(10)


def test_the_window_stays_open_when_a_file_failed(closing, runs, window):
    work = Work()

    def with_a_failure(watch):
        work(watch)
        return Report(failed=("a.jpg",))

    runs.start("tidy", WALK, with_a_failure)
    closing.window_wants_to_close()
    closing.stop_and_close()
    work.let_through()
    runs.wait_until_ended()

    assert not window.closed.wait(0.3)
    assert closing.state == "no"
    assert closing.window_wants_to_close()


def test_the_question_ends_with_the_run(closing, runs):
    work = Work()
    runs.start("tidy", WALK, work)
    closing.window_wants_to_close()

    work.let_through()
    runs.wait_until_ended()

    assert closing.state == "no"
    closing.stop_and_close()
    assert closing.state == "no"
