"""Following a job in a terminal: shows the file it is on, and asks it to stop
between files when the user presses Ctrl+C."""

from __future__ import annotations

import signal
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TextIO

from photo_darkroom_manager.core import Job, Jobs, Phase

__all__ = ["ConsoleWatch", "stop_on_interrupt"]

_WIDTH = 120
_LOOK_EVERY_S = 0.05


class ConsoleWatch:
    """Follows one job on a terminal.

    Args:
        stream: Where progress is drawn; nothing is drawn when it is not a
            terminal (an agent's pipe gets no control characters).
        what: What is running, e.g. ``"archive 2026/2026-10 Walk/Camera"``.
    """

    def __init__(self, stream: TextIO, what: str) -> None:
        isatty = getattr(stream, "isatty", None)
        self._stream = stream
        self._show = bool(isatty and isatty())
        self._what = what
        self._interrupted = False
        self._drawn = 0

    def interrupt(self) -> None:
        """Have the job asked to stop. Safe to call from a signal handler: it
        only takes note."""
        self._interrupted = True

    def follow(self, jobs: Jobs, job: Job) -> Job:
        """Draw how *job* goes until it has ended, and return it then."""
        asked, shown = False, None
        try:
            while job.phase is not Phase.ENDED:
                if self._interrupted and not asked:
                    asked = True
                    jobs.stop(job.id)
                    when = " after this file" if job.total else ""
                    self._write(f"{self._what}: stopping{when}…")
                job = jobs.wait(job.id, timeout=_LOOK_EVERY_S)
                progress = (job.done, job.total, job.current)
                if job.total and progress != shown:
                    shown = progress
                    self._draw(job)
        finally:
            jobs.wait(job.id)  # never leave a job behind
        return job

    def clear(self) -> None:
        """Wipe the progress line."""
        if self._drawn:
            self._stream.write("\r" + " " * self._drawn + "\r")
            self._stream.flush()
            self._drawn = 0

    def _draw(self, job: Job) -> None:
        line = f"{self._what}: {job.done}/{job.total}"
        if job.current is not None:
            line += f"  {job.current.name}"
        if self._interrupted:
            line += "  (stopping)"
        self._write(line)

    def _write(self, text: str) -> None:
        if not self._show:
            return
        text = text[:_WIDTH]
        pad = max(self._drawn - len(text), 0)
        self._stream.write("\r" + text + " " * pad)
        self._stream.flush()
        self._drawn = len(text)


@contextmanager
def stop_on_interrupt(watch: ConsoleWatch) -> Iterator[None]:
    """Make Ctrl+C ask *watch*'s job to stop between files, not raise.

    Outside the main thread, where signals cannot be taken, Ctrl+C is left
    as it is.
    """
    try:
        previous = signal.signal(signal.SIGINT, lambda *_: watch.interrupt())
    except ValueError:
        yield
        return
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)
        watch.clear()
