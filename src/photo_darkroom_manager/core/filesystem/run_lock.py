"""One changing run at a time, across threads and processes.

Promises: while one ``RunLock.held`` block runs, any other attempt on the
same folder, from this process or another, is refused at once with
``LockHeld``, which names the holder's action and start when they can
be read; nothing waits. The lock is the OS's (``msvcrt.locking`` on
Windows, ``flock`` elsewhere), so the OS releases it when the holding
process dies: a crash never leaves a stale lock behind.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

__all__ = ["LOCK_FILE_NAME", "LockHeld", "RunLock"]

LOCK_FILE_NAME = "run.lock"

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
                _write_note(fd, action, datetime.now().astimezone())
                yield
            finally:
                _write_note(fd, None, None)
                _unlock(fd)
        finally:
            os.close(fd)


def _write_note(fd: int, action: str | None, since: datetime | None) -> None:
    os.ftruncate(fd, 0)
    if action is not None and since is not None:
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, f"{action}\n{since.isoformat()}\n".encode())


def _refusal(fd: int) -> LockHeld:
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        action, since, *_ = os.read(fd, 4096).decode().splitlines()
        return LockHeld(action, datetime.fromisoformat(since))
    except (OSError, UnicodeDecodeError, ValueError):
        # The holder has not written its note yet, or is clearing it.
        return LockHeld(None, None)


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
