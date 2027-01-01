"""Run status: what is answered while a run goes on, and while none does."""

from photo_darkroom_manager.core.application.run_status import RunStatus
from photo_darkroom_manager.core.filesystem.run_lock import RunLock


def test_no_run(run_lock: RunLock) -> None:
    assert RunStatus(run_lock).going_on() is None


def test_says_what_runs_and_since_when(run_lock: RunLock) -> None:
    with run_lock.held("archive"):
        going_on = RunStatus(run_lock).going_on()

    assert going_on is not None
    assert going_on.action == "archive"
    assert going_on.since.tzinfo is not None
    assert RunStatus(run_lock).going_on() is None
