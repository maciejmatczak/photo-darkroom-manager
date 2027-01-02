"""Tests for jobs: the turn, the agreement, progress, stop and the results.

A ``FakeWork`` stands in for the use case, so that each test decides when the
plan and each file's move end.
"""

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from photo_darkroom_manager.core.application import jobs as jobs_module
from photo_darkroom_manager.core.application.jobs import (
    Job,
    JobOutcome,
    Jobs,
    JobsClosed,
    Phase,
)
from photo_darkroom_manager.core.domain.changes import AnswerNotAllowed
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import (
    OnClash,
    PlanChanged,
    RunInProgress,
    StoppedOnClashes,
)
from photo_darkroom_manager.core.filesystem.content import ComparisonStopped
from photo_darkroom_manager.core.filesystem.run_lock import LockHeld, RunLock

from ..conftest import AGREED, WORK_CHANGE, WORK_PATH, FakeReport, FakeWork


class Followed:
    """An ``after`` that keeps each job it was given."""

    def __init__(self) -> None:
        self.jobs: list[Job] = []

    def __call__(self, job: Job) -> None:
        self.jobs.append(job)


@pytest.fixture
def tracebacks(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The event of each line the jobs log with a traceback."""
    events: list[str] = []

    class Log:
        def exception(self, event: str, **fields: object) -> None:
            events.append(event)

    # Replaced, not captured: how the app log is set up differs between tests.
    monkeypatch.setattr(jobs_module, "log", Log())
    return events


@pytest.fixture
def lock_folder(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def jobs(lock_folder: Path) -> Iterator[Jobs]:
    jobs = Jobs(RunLock(lock_folder))
    yield jobs
    jobs.close()


@pytest.fixture
def work() -> FakeWork:
    return FakeWork()


@pytest.fixture
def after() -> Followed:
    return Followed()


def _start(
    jobs: Jobs,
    work: FakeWork,
    after: Callable[[Job], None] = lambda job: None,
    on_clash: OnClash = OnClash.STOP,
) -> Job:
    return jobs.start(WORK_CHANGE, AGREED, on_clash, work.plan, after)


def _end(jobs: Jobs, job: Job) -> Job:
    ended = jobs.wait(job.id, timeout=10)
    assert ended.phase is Phase.ENDED
    return ended


def _turn_is_taken(lock_folder: Path) -> bool:
    try:
        with RunLock(lock_folder).held("someone else"):
            return False
    except LockHeld:
        return True


def test_start_answers_at_once_while_the_plan_is_made(
    jobs: Jobs, work: FakeWork
) -> None:
    work.plan_may_end.clear()

    job = _start(jobs, work)

    assert (job.phase, job.done, job.total, job.outcome) == (
        Phase.CHECKING,
        0,
        0,
        None,
    )
    assert jobs.get(job.id) == job == jobs.current()
    work.plan_may_end.set()
    work.let_through()


def test_a_job_from_start_to_report(
    jobs: Jobs, work: FakeWork, after: Followed
) -> None:
    job = _start(jobs, work, after, OnClash.SKIP)
    working = jobs.wait(job.id, Phase.WORKING, timeout=10)
    assert (working.phase, working.total, working.current) == (Phase.WORKING, 3, None)

    work.let_through()
    ended = _end(jobs, job)

    assert (ended.outcome, ended.report, ended.error) == (
        JobOutcome.DONE,
        FakeReport(3),
        None,
    )
    assert (ended.done, ended.total, ended.current) == (3, 3, Path("/x/2.jpg"))
    assert work.answers == [OnClash.SKIP]
    assert ended.changed == (WORK_PATH,)
    (followed,) = after.jobs
    assert (followed.outcome, followed.report) == (JobOutcome.DONE, FakeReport(3))
    assert followed.phase is not Phase.ENDED


def test_a_report_with_failed_files_ends_the_job_as_failed(
    jobs: Jobs, work: FakeWork
) -> None:
    work.failed = ("a.jpg",)
    work.let_through()

    ended = _end(jobs, _start(jobs, work))

    assert (ended.outcome, ended.error) == (JobOutcome.FAILED, None)


def test_the_turn_is_held_while_checking_working_and_following_up(
    jobs: Jobs, work: FakeWork, lock_folder: Path
) -> None:
    work.plan_may_end.clear()
    during_after: list[bool] = []
    job = _start(jobs, work, lambda _: during_after.append(_turn_is_taken(lock_folder)))
    assert work.planning.wait(10)
    assert _turn_is_taken(lock_folder)
    work.plan_may_end.set()
    jobs.wait(job.id, Phase.WORKING, timeout=10)
    assert _turn_is_taken(lock_folder)
    work.let_through()
    _end(jobs, job)

    assert during_after == [True]
    assert not _turn_is_taken(lock_folder)


def test_the_turn_is_given_back_before_the_job_shows_as_ended(
    lock_folder: Path, work: FakeWork
) -> None:
    phases: list[Phase] = []

    class Watched(RunLock):
        @contextmanager
        def held(self, action: str):
            with super().held(action):
                yield
            current = jobs.current()
            assert current is not None
            phases.append(current.phase)

    jobs = Jobs(Watched(lock_folder))
    work.let_through()
    _end(jobs, _start(jobs, work))

    assert phases == [Phase.WORKING]
    jobs.close()


@pytest.mark.parametrize("where", ["checking", "working"])
def test_a_second_job_is_refused_rather_than_queued(
    jobs: Jobs, work: FakeWork, where: str
) -> None:
    if where == "checking":
        work.plan_may_end.clear()
    first = _start(jobs, work)
    if where == "working":
        jobs.wait(first.id, Phase.WORKING, timeout=10)
    other = FakeWork()

    with pytest.raises(RunInProgress, match="tidy"):
        _start(jobs, other)

    assert not other.planning.is_set()
    current = jobs.current()
    assert current is not None and current.id == first.id
    work.plan_may_end.set()
    work.let_through()


def test_another_program_s_turn_is_refused(
    jobs: Jobs, work: FakeWork, lock_folder: Path
) -> None:
    with (
        RunLock(lock_folder).held("archive"),
        pytest.raises(RunInProgress, match="archive"),
    ):
        _start(jobs, work)

    assert not work.planning.is_set()
    assert jobs.current() is None


def test_an_answer_the_change_does_not_take_is_refused_first(
    jobs: Jobs, work: FakeWork, lock_folder: Path
) -> None:
    with (
        RunLock(lock_folder).held("archive"),
        pytest.raises(AnswerNotAllowed, match="replace"),
    ):
        _start(jobs, work, on_clash=OnClash.REPLACE)

    assert not work.planning.is_set()
    assert jobs.current() is None


def test_a_plan_that_was_not_agreed_to_is_refused(
    jobs: Jobs, work: FakeWork, after: Followed
) -> None:
    job = jobs.start(WORK_CHANGE, Fingerprint("older"), OnClash.STOP, work.plan, after)

    ended = _end(jobs, job)

    assert ended.outcome is JobOutcome.REFUSED
    assert isinstance(ended.error, PlanChanged)
    assert (work.answers, after.jobs, ended.changed) == ([], [], ())


def test_the_plan_is_made_after_the_turn_is_taken(
    jobs: Jobs, work: FakeWork, lock_folder: Path
) -> None:
    taken: list[bool] = []
    work.on_plan = lambda _: taken.append(_turn_is_taken(lock_folder))
    work.let_through()

    _end(jobs, _start(jobs, work))

    assert taken == [True]


@pytest.mark.parametrize(
    "refusal",
    [StoppedOnClashes(WORK_PATH), Refusal("the settings cannot be written")],
)
def test_a_refusal_before_any_change_never_shows_the_job_as_working(
    jobs: Jobs, work: FakeWork, after: Followed, refusal: Refusal
) -> None:
    work.error_before_progress = refusal

    job = _start(jobs, work, after)
    ended = jobs.wait(job.id, Phase.WORKING, timeout=10)

    assert (ended.phase, ended.outcome, ended.error) == (
        Phase.ENDED,
        JobOutcome.REFUSED,
        refusal,
    )
    assert after.jobs == []


def test_stop_while_checking_changes_nothing(
    jobs: Jobs, work: FakeWork, after: Followed
) -> None:
    work.plan_may_end.clear()
    job = _start(jobs, work, after)

    stopping = jobs.stop(job.id)
    assert stopping is not None and stopping.stopping
    work.plan_may_end.set()
    ended = _end(jobs, job)

    assert (ended.outcome, ended.report, ended.error) == (
        JobOutcome.STOPPED,
        None,
        None,
    )
    assert (work.answers, after.jobs, ended.stopping) == ([], [], False)


def test_a_plan_can_end_itself_when_asked_to_stop(
    jobs: Jobs, work: FakeWork, after: Followed
) -> None:
    def compare(cancelled: Callable[[], bool]) -> None:
        assert not cancelled()
        current = jobs.current()
        assert current is not None
        jobs.stop(current.id)
        assert cancelled()
        raise ComparisonStopped

    work.on_plan = compare

    ended = _end(jobs, _start(jobs, work, after))

    assert (ended.outcome, ended.error) == (JobOutcome.STOPPED, None)
    assert after.jobs == []


@pytest.mark.parametrize("before_stop", [0, 2])
def test_stop_while_working_ends_between_two_files(
    jobs: Jobs, work: FakeWork, after: Followed, before_stop: int
) -> None:
    job = _start(jobs, work, after)
    jobs.wait(job.id, Phase.WORKING, timeout=10)
    if before_stop:
        work.let_through(before_stop)
    while jobs.wait(job.id, timeout=0.005).done < before_stop:
        pass

    jobs.stop(job.id)
    work.let_through()
    ended = _end(jobs, job)

    assert ended.outcome is JobOutcome.STOPPED
    assert ended.report == FakeReport(before_stop, 3 - before_stop)
    assert len(after.jobs) == 1


def test_stop_after_the_end_does_nothing(jobs: Jobs, work: FakeWork) -> None:
    work.let_through()
    ended = _end(jobs, _start(jobs, work))

    assert jobs.stop(ended.id) == ended
    assert jobs.stop("no such job") is None


def test_an_unexpected_error_while_planning_fails_the_job_and_is_logged_once(
    jobs: Jobs,
    work: FakeWork,
    after: Followed,
    lock_folder: Path,
    tracebacks: list[str],
) -> None:
    work.plan_error = OSError("the drive is gone")

    ended = _end(jobs, _start(jobs, work, after))

    assert (ended.outcome, ended.error) == (JobOutcome.FAILED, work.plan_error)
    assert after.jobs == []
    assert tracebacks == ["job_failed"]
    assert not _turn_is_taken(lock_folder)


@pytest.mark.parametrize("fault", ["error_before_progress", "error_at_the_end"])
def test_after_an_unexpected_error_in_the_work_everything_is_to_be_read(
    jobs: Jobs, work: FakeWork, after: Followed, fault: str
) -> None:
    setattr(work, fault, KeyError("a bug"))
    work.let_through()

    ended = _end(jobs, _start(jobs, work, after))

    assert (ended.outcome, ended.report) == (JobOutcome.FAILED, None)
    assert isinstance(ended.error, KeyError)
    assert ended.changed == (DARKROOM,)
    assert [j.changed for j in after.jobs] == [(DARKROOM,)]


def test_a_thread_that_dies_does_not_leave_the_job_going(
    jobs: Jobs, work: FakeWork, lock_folder: Path
) -> None:
    work.plan_error = SystemExit()

    ended = _end(jobs, _start(jobs, work))

    assert ended.outcome is JobOutcome.FAILED
    assert isinstance(ended.error, RuntimeError)
    assert not _turn_is_taken(lock_folder)


def test_an_error_in_what_follows_changes_nothing(
    jobs: Jobs, work: FakeWork, lock_folder: Path, tracebacks: list[str]
) -> None:
    def broken(job: Job) -> None:
        raise OSError("cannot read the folder")

    work.let_through()
    ended = _end(jobs, _start(jobs, work, broken))

    assert (ended.outcome, ended.error) == (JobOutcome.DONE, None)
    assert tracebacks == ["after_job_failed"]
    assert not _turn_is_taken(lock_folder)


def test_a_thread_that_cannot_start_gives_the_turn_back(
    jobs: Jobs,
    work: FakeWork,
    lock_folder: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(self: threading.Thread) -> None:
        raise RuntimeError("can't start new thread")

    with monkeypatch.context() as patched:
        patched.setattr(threading.Thread, "start", refuse)
        with pytest.raises(RuntimeError, match="new thread"):
            _start(jobs, work)

    assert not _turn_is_taken(lock_folder)
    assert jobs.current() is None


def test_the_last_twenty_jobs_are_remembered(jobs: Jobs) -> None:
    ran = []
    for _ in range(21):
        work = FakeWork(total=0)
        ran.append(_end(jobs, _start(jobs, work)))

    assert jobs.get(ran[0].id) is None
    assert [jobs.get(job.id) for job in ran[1:]] == ran[1:]
    assert jobs.current() == ran[-1]


def test_the_remembered_jobs_come_in_the_order_started(
    jobs: Jobs, work: FakeWork
) -> None:
    assert jobs.remembered() == ()
    work.total = 0
    ids = []
    for _ in range(3):
        ids.append(_start(jobs, work).id)
        jobs.wait(ids[-1], timeout=10)

    assert [job.id for job in jobs.remembered()] == ids


def test_waiting_ends_at_the_timeout(jobs: Jobs, work: FakeWork) -> None:
    work.plan_may_end.clear()
    job = _start(jobs, work)

    assert jobs.wait(job.id, Phase.WORKING, timeout=0.01).phase is Phase.CHECKING
    work.plan_may_end.set()
    assert jobs.wait(job.id, Phase.WORKING, timeout=10).phase is Phase.WORKING
    work.let_through()
    assert jobs.wait(job.id).phase is Phase.ENDED
    with pytest.raises(KeyError):
        jobs.wait("no such job")


def test_the_run_going_on_is_any_program_s(
    jobs: Jobs, work: FakeWork, lock_folder: Path
) -> None:
    assert jobs.going_on() is None
    with RunLock(lock_folder).held("publish"):
        going_on = jobs.going_on()
        assert going_on is not None and going_on.action == "publish"

    job = _start(jobs, work)
    going_on = jobs.going_on()
    assert going_on is not None and going_on.action == "tidy"
    work.let_through()
    _end(jobs, job)
    assert jobs.going_on() is None


@pytest.mark.parametrize("where", ["checking", "working"])
def test_closing_stops_what_runs_and_starts_nothing_more(
    jobs: Jobs, work: FakeWork, where: str, lock_folder: Path
) -> None:
    if where == "checking":
        work.plan_may_end.clear()
    job = _start(jobs, work)
    if where == "working":
        jobs.wait(job.id, Phase.WORKING, timeout=10)
    closing = threading.Thread(target=jobs.close)
    closing.start()
    asked = jobs.wait(job.id, timeout=0.005)
    while not asked.stopping:
        asked = jobs.wait(job.id, timeout=0.005)
    assert closing.is_alive()

    work.plan_may_end.set()
    work.let_through()
    closing.join(timeout=10)

    assert not closing.is_alive()
    ended = jobs.get(job.id)
    assert ended is not None
    assert (ended.phase, ended.outcome) == (Phase.ENDED, JobOutcome.STOPPED)
    assert not _turn_is_taken(lock_folder)
    with pytest.raises(JobsClosed):
        _start(jobs, FakeWork())
    assert not issubclass(JobsClosed, Refusal)


def test_of_many_starts_at_once_exactly_one_wins(jobs: Jobs) -> None:
    work = FakeWork()
    work.plan_may_end.clear()
    together = threading.Barrier(16)
    won: list[Job] = []
    refused: list[RunInProgress] = []

    def start() -> None:
        together.wait(10)
        try:
            won.append(_start(jobs, work))
        except RunInProgress as busy:
            refused.append(busy)

    threads = [threading.Thread(target=start) for _ in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert (len(won), len(refused)) == (1, 15)
    work.plan_may_end.set()
    work.let_through()
