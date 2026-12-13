"""Tests for the run lock, across threads and processes."""

import subprocess
import sys
import textwrap
import threading
from datetime import datetime
from pathlib import Path

import pytest

from photo_darkroom_manager.core.filesystem.run_lock import RunInProgress, RunLock

_HOLDER = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    from photo_darkroom_manager.core.filesystem.run_lock import RunLock

    with RunLock(Path(sys.argv[1])).held("archive"):
        print("held", flush=True)
        sys.stdin.readline()
    """
)


def _refusal_of_a_second_run(folder: Path) -> RunInProgress:
    with pytest.raises(RunInProgress) as refused, RunLock(folder).held("tidy"):
        raise AssertionError("the second run must not start")
    return refused.value


def test_held_creates_its_folder(tmp_path: Path) -> None:
    folder = tmp_path / "app" / "data"
    with RunLock(folder).held("tidy"):
        assert folder.is_dir()


def test_a_second_run_is_refused_and_told_who_holds_it(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    before = datetime.now().astimezone()
    with lock.held("archive"):
        refused = _refusal_of_a_second_run(tmp_path)
    assert refused.action == "archive"
    assert refused.since is not None
    assert refused.since >= before.replace(microsecond=0)
    assert "archive" in str(refused)


def test_the_lock_is_free_after_the_run(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    with lock.held("archive"):
        pass
    with lock.held("tidy"):
        pass


def test_the_lock_is_free_after_a_failed_run(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    with pytest.raises(ValueError), lock.held("archive"):
        raise ValueError("run failed")
    with lock.held("tidy"):
        pass


def test_another_thread_is_refused(tmp_path: Path) -> None:
    refused: list[RunInProgress] = []

    def second_run() -> None:
        try:
            with RunLock(tmp_path).held("tidy"):
                pass
        except RunInProgress as error:
            refused.append(error)

    with RunLock(tmp_path).held("publish"):
        thread = threading.Thread(target=second_run)
        thread.start()
        thread.join()
    assert [error.action for error in refused] == ["publish"]


def _start_holder(folder: Path) -> subprocess.Popen[str]:
    holder = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(folder)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert holder.stdout is not None
    assert holder.stdout.readline().strip() == "held"
    return holder


def test_another_process_is_refused(tmp_path: Path) -> None:
    holder = _start_holder(tmp_path)
    try:
        assert _refusal_of_a_second_run(tmp_path).action == "archive"
    finally:
        holder.communicate("\n", timeout=30)
    with RunLock(tmp_path).held("tidy"):
        pass


def test_a_killed_holder_leaves_no_stale_lock(tmp_path: Path) -> None:
    holder = _start_holder(tmp_path)
    holder.kill()
    holder.communicate(timeout=30)
    with RunLock(tmp_path).held("tidy"):
        pass
