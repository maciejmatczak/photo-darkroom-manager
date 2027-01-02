"""Fakes of what a client and a use case hand the core: a watch and a run
logger that record what they are told, and a use case with made-up work for the
jobs. ``carry_out`` carries a change out as a client does."""

from __future__ import annotations

import errno
import os
import sys
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from photo_darkroom_manager.core import (
    Change,
    Core,
    DarkroomPath,
    Fingerprint,
    OnClash,
    Outcome,
    Phase,
    Tidy,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.runs import Planned, RunWatch
from photo_darkroom_manager.core.ports.run_log import RunLogger


def carry_out(core: Core, change: Change, on_clash: OnClash = OnClash.STOP) -> Any:
    """Preview *change*, carry it out as a job, and return its report.

    Raises:
        Exception: What the job ended with, when it has no report.
    """
    agreed = core.preview(change).fingerprint
    job = core.jobs.wait(core.start_job(change, agreed, on_clash).id, timeout=30)
    assert job.phase is Phase.ENDED
    if job.error:
        raise job.error
    return job.report


@pytest.fixture
def unlistable(monkeypatch: pytest.MonkeyPatch) -> set[Path]:
    """The folders put in it cannot be listed, as with no permission to read
    them, on every system and as every user."""
    denied: set[Path] = set()
    scandir = os.scandir

    def refusing(path: Any = ".") -> Any:
        if isinstance(path, str | os.PathLike) and Path(path) in denied:
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(path))
        return scandir(path)

    monkeypatch.setattr(os, "scandir", refusing)
    return denied


@pytest.fixture
def locked() -> Iterator[Callable[[Path, int], None]]:
    """Take permissions from a folder or file, until the test ends."""
    if sys.platform == "win32" or os.geteuid() == 0:
        # As tests/conftest.py does: ty reads pytest.skip's signature wrong.
        raise pytest.skip.Exception("permissions do not stop this user")
    modes: list[tuple[Path, int]] = []

    def lock(path: Path, mode: int = 0) -> None:
        modes.append((path, path.stat().st_mode))
        path.chmod(mode)

    yield lock
    for path, mode in reversed(modes):
        path.chmod(mode)


WORK_PATH = darkroom_path("2026/2026-10 Walk/Camera")
WORK_CHANGE = Tidy(WORK_PATH)
AGREED = Fingerprint("agreed")


@dataclass(frozen=True)
class FakeReport:
    moved: int = 0
    not_reached: int = 0
    failed: tuple[object, ...] = ()
    changed: tuple[DarkroomPath, ...] = (WORK_PATH,)

    @property
    def outcome(self) -> Outcome:
        if self.not_reached:
            return Outcome.STOPPED
        return Outcome.FAILED if self.failed else Outcome.DONE


@dataclass(frozen=True)
class FakePreview:
    path: DarkroomPath
    fingerprint: Fingerprint


class FakeWork:
    """Stands in for a use case: plans a change of *total* made-up files, each
    moved only when let through.

    Give ``plan`` to ``Jobs.start``. Clear ``plan_may_end`` to keep the job
    checking. The errors are raised where their names say.
    """

    def __init__(self, total: int = 3) -> None:
        self.total = total
        self.planning = threading.Event()
        """Set once ``plan`` was called."""
        self.plan_may_end = threading.Event()
        self.plan_may_end.set()
        self.turns = threading.Semaphore(0)
        self.answers: list[OnClash] = []
        """The answer to clashes of each ``do``."""
        self.plan_error: BaseException | None = None
        self.error_before_progress: Exception | None = None
        self.error_at_the_end: Exception | None = None
        self.failed: tuple[object, ...] = ()
        self.on_plan: Callable[[Callable[[], bool]], None] = lambda cancelled: None

    def plan(
        self, change: Change, cancelled: Callable[[], bool]
    ) -> Planned[FakePreview, FakeReport]:
        self.planning.set()
        assert self.plan_may_end.wait(10)
        self.on_plan(cancelled)
        if self.plan_error:
            raise self.plan_error
        return Planned(FakePreview(WORK_PATH, AGREED), self.do)

    def do(self, on_clash: OnClash, watch: RunWatch) -> FakeReport:
        self.answers.append(on_clash)
        if self.error_before_progress:
            raise self.error_before_progress
        watch.progress(0, self.total, None)
        moved = 0
        while moved < self.total:
            assert self.turns.acquire(timeout=10)
            if watch.cancelled():
                break
            watch.progress(moved + 1, self.total, Path(f"/x/{moved}.jpg"))
            moved += 1
        if self.error_at_the_end:
            raise self.error_at_the_end
        return FakeReport(moved, self.total - moved, self.failed)

    def let_through(self, files: int = 100) -> None:
        self.turns.release(files)


class RecordingWatch:
    """A ``RunWatch`` that records progress and says stop once *cancel_after*
    files are done (never, when ``None``)."""

    def __init__(self, cancel_after: int | None = None) -> None:
        self.cancel_after = cancel_after
        self.seen: list[tuple[int, int]] = []
        self.current: list[Path | None] = []

    def progress(self, done: int, total: int, current: Path | None) -> None:
        self.seen.append((done, total))
        self.current.append(current)

    def cancelled(self) -> bool:
        done = self.seen[-1][0] if self.seen else 0
        # Asked between files: the one last named is finished by then.
        done += bool(self.current) and self.current[-1] is not None
        return self.cancel_after is not None and done >= self.cancel_after


class RecordingLines:
    """A ``LineLogger`` that keeps each line as (level, event, fields)."""

    def __init__(self) -> None:
        self.lines: list[tuple[str, str, dict[str, Any]]] = []

    def info(self, event: str, **fields: Any) -> None:
        self.lines.append(("info", event, fields))

    def warning(self, event: str, **fields: Any) -> None:
        self.lines.append(("warning", event, fields))

    def events(self, event: str) -> list[dict[str, Any]]:
        """The fields of every line about *event*."""
        return [fields for _, name, fields in self.lines if name == event]


@pytest.fixture
def watch() -> RecordingWatch:
    return RecordingWatch()


@pytest.fixture
def lines() -> RecordingLines:
    return RecordingLines()


@pytest.fixture
def run_log(lines: RecordingLines) -> RunLogger:
    return RunLogger(lines)
