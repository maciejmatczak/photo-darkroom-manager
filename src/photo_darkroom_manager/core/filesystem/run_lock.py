"""One changing run at a time, across threads and processes.

Promises: while one ``RunLock.held`` block runs, any other attempt on the
same folder, from this process or another, is refused at once with
``LockHeld``, which names the holder's action and start when they can
be read; nothing waits. ``RunLock.holder`` asks who holds it without taking
it, so asking never gets a run refused. The lock is the OS's (``msvcrt.locking`` on
Windows, ``flock`` elsewhere), so the OS releases it when the holding
process dies: a crash never leaves a stale lock behind, only a stale note.

Two files: ``run.lock`` is the lock itself, which only runs ever take, and
holds the holder's note. ``run.live`` is locked by the holder for as long as
it runs; asking tests that one, to tell a live note from one a crash left.

What asking does not promise: a run that has just taken the lock and not yet
written its note, or one that is ending, reads as no run. A note left by a
crash can read as live to a process that asks at the very instant another
process is asking too.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

__all__ = ["LIVE_FILE_NAME", "LOCK_FILE_NAME", "LockHeld", "RunLock"]

LOCK_FILE_NAME = "run.lock"
LIVE_FILE_NAME = "run.live"

_ASKING = threading.Lock()
"""Askers in one process take turns: two testing ``run.live`` at once would
take each other for a holder."""
_LIVE_ATTEMPTS = 1000
_LIVE_PAUSE_S = 0.001

_LOCKED_BYTE = 1 << 30
"""Where Windows locks one byte: past the holder's note, which stays readable."""


class LockHeld(Exception):
    """Another run holds the lock; the domain refuses with ``RunInProgress``.

    Args:
        action: What the holder is doing, e.g. ``"archive"``; ``None`` if
            its note could not be read.
        since: When the holder started, or ``None`` likewise.
    """

    def __init__(self, action: str | None, since: datetime | None) -> None:
        what = action or "another run"
        when = f" since {since:%Y-%m-%d %H:%M:%S}" if since else ""
        super().__init__(f"{what} is already running{when}")
        self.action = action
        self.since = since


class RunLock:
    """The lock for changing runs, kept as a file in *folder*.

    The folder is created when the lock is first taken.
    """

    def __init__(self, folder: Path) -> None:
        self.path = folder / LOCK_FILE_NAME
        self.live_path = folder / LIVE_FILE_NAME

    @contextmanager
    def held(self, action: str) -> Iterator[None]:
        """Hold the lock for *action* while the block runs.

        Raises:
            LockHeld: Another run holds it.
            OSError: The lock file cannot be created or opened.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            if not _try_lock(fd):
                raise _refusal(fd)
            try:
                with _marked_live(self.live_path):
                    try:
                        _write_note(fd, action, datetime.now().astimezone())
                        yield
                    finally:
                        _write_note(fd, None, None)
            finally:
                _unlock(fd)
        finally:
            os.close(fd)

    def holder(self) -> tuple[str, datetime] | None:
        """The action and start of the run that holds the lock, or ``None``.

        Creates no file or folder, writes nothing, and never takes the lock,
        so a run starting at this moment is not refused. See the module for
        what a moment of a run's start or end can look like.
        """
        note = _read_note_at(self.path)
        if note is None or not _is_marked_live(self.live_path):
            return None
        # Read again: the run that holds it now may be newer than the note.
        return _read_note_at(self.path) or note


@contextmanager
def _marked_live(path: Path) -> Iterator[None]:
    """Hold ``run.live`` for the block; only the holder of the lock does this.

    Only an asker can be in the way, for an instant, so this tries again. A
    run goes on unmarked rather than wait for ever: it is still exclusive.
    """
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        locked = _try_lock(fd)
        for _ in range(_LIVE_ATTEMPTS):
            if locked:
                break
            time.sleep(_LIVE_PAUSE_S)
            locked = _try_lock(fd)
        try:
            yield
        finally:
            if locked:
                _unlock(fd)
    finally:
        os.close(fd)


def _is_marked_live(path: Path) -> bool:
    with _ASKING:
        try:
            fd = os.open(path, os.O_RDWR)
        except OSError:
            return False
        try:
            if not _try_lock(fd):
                return True
            _unlock(fd)
            return False
        finally:
            os.close(fd)


def _read_note_at(path: Path) -> tuple[str, datetime] | None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return None
    try:
        return _read_note(fd)
    finally:
        os.close(fd)


def _read_note(fd: int) -> tuple[str, datetime] | None:
    """The holder's note; ``None`` when there is none, or only part of one."""
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        text = os.read(fd, 4096).decode()
        if not text.endswith("\n"):
            return None
        action, since, *_ = text.splitlines()
        return action, datetime.fromisoformat(since)
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _write_note(fd: int, action: str | None, since: datetime | None) -> None:
    os.ftruncate(fd, 0)
    if action is not None and since is not None:
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, f"{action}\n{since.isoformat()}\n".encode())


def _refusal(fd: int) -> LockHeld:
    # Without a note, the holder has not written it yet, or is clearing it.
    return LockHeld(*(_read_note(fd) or (None, None)))


if sys.platform == "win32":
    import msvcrt

    def _try_lock(fd: int) -> bool:
        os.lseek(fd, _LOCKED_BYTE, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    def _unlock(fd: int) -> None:
        os.lseek(fd, _LOCKED_BYTE, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _try_lock(fd: int) -> bool:
        # flock, not lockf: a second open in the same process is refused too.
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def _unlock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)
