"""Tests for the run lock, across threads and processes."""

import os
import subprocess
import sys
import textwrap
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest

from photo_darkroom_manager.core.filesystem import run_lock
from photo_darkroom_manager.core.filesystem.run_lock import LockHeld, RunLock

_HOLDER = textwrap.dedent(
    """
    import os
    import sys
    from pathlib import Path
    from photo_darkroom_manager.core.filesystem.run_lock import RunLock

    with RunLock(Path(sys.argv[1])).held("archive"):
        print("held", flush=True)
        if sys.stdin.readline() == "crash\\n":
            os._exit(1)  # dies holding the lock: nothing is cleaned up
    """
)


def _refusal_of_a_second_run(folder: Path) -> LockHeld:
    with pytest.raises(LockHeld) as refused, RunLock(folder).held("tidy"):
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
    refused: list[LockHeld] = []

    def second_run() -> None:
        try:
            with RunLock(tmp_path).held("tidy"):
                pass
        except LockHeld as error:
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


def test_nobody_holds_a_lock_never_taken_and_asking_creates_nothing(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "data"

    assert RunLock(folder).holder() is None
    assert not folder.exists()


def test_asking_while_this_process_runs(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    before = datetime.now().astimezone()
    with lock.held("tidy"):
        # Twice: asking must not disturb the run it asks about.
        for _ in range(2):
            holder = RunLock(tmp_path).holder()
            assert holder is not None
            assert holder[0] == "tidy"
            assert holder[1] >= before.replace(microsecond=0)
        _refusal_of_a_second_run(tmp_path)
    assert lock.holder() is None


def test_asking_while_another_process_runs(tmp_path: Path) -> None:
    holder = _start_holder(tmp_path)
    try:
        asked = RunLock(tmp_path).holder()
        assert asked is not None
        assert asked[0] == "archive"
    finally:
        holder.communicate("\n", timeout=30)
    assert RunLock(tmp_path).holder() is None


def test_asking_after_a_crash_says_no_and_leaves_the_files_alone(
    tmp_path: Path,
) -> None:
    _start_holder(tmp_path).communicate("crash\n", timeout=30)
    lock = RunLock(tmp_path)
    left_behind = lock.path.read_bytes()
    assert b"archive" in left_behind

    assert lock.holder() is None
    assert lock.path.read_bytes() == left_behind
    with lock.held("tidy"):
        assert lock.holder() is not None


@pytest.mark.parametrize("stale_note", [False, True])
def test_a_run_starts_while_someone_is_asking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stale_note: bool
) -> None:
    """The run starts at the instant an asker holds what it tests."""
    lock = RunLock(tmp_path)
    with lock.held("archive"):
        pass
    if stale_note:
        lock.path.write_text("archive\n2026-10-12T14:02:00+02:00\n")
    asker = os.open(lock.live_path, os.O_RDWR)
    assert run_lock._try_lock(asker)
    pause = time.sleep

    def asker_lets_go(seconds: float) -> None:
        run_lock._unlock(asker)
        pause(seconds)

    monkeypatch.setattr(run_lock.time, "sleep", asker_lets_go)
    try:
        with lock.held("tidy"):
            assert lock.holder() is not None
    finally:
        os.close(asker)


def test_asking_all_the_time_never_refuses_a_run(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    done = threading.Event()

    def ask() -> None:
        while not done.is_set():
            lock.holder()

    askers = [threading.Thread(target=ask) for _ in range(3)]
    for asker in askers:
        asker.start()
    try:
        for _ in range(300):
            with lock.held("tidy"):
                pass
    finally:
        done.set()
        for asker in askers:
            asker.join()


def test_a_half_written_note_is_no_run(tmp_path: Path) -> None:
    lock = RunLock(tmp_path)
    with lock.held("tidy"):
        lock.path.write_text("tidy\n2026-10-1")
        assert lock.holder() is None
