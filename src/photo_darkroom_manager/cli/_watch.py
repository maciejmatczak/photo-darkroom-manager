"""The console's RunWatch: shows the file a run is on, and stops it between
files when the user presses Ctrl+C."""

from __future__ import annotations

import itertools
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

__all__ = ["ConsoleWatch", "stop_on_interrupt"]

_WIDTH = 120


class ConsoleWatch:
    """Follows one run on a terminal.

    Args:
        stream: Where progress is drawn; nothing is drawn when it is not a
            terminal (an agent's pipe gets no control characters).
        what: What is running, e.g. ``"archive Camera/2026/2026-10 Walk"``.
    """

    def __init__(self, stream: TextIO, what: str) -> None:
        isatty = getattr(stream, "isatty", None)
        self._stream = stream
        self._show = bool(isatty and isatty())
        self._what = what
        self._stop = False
        self._drawn = 0
        self._frames = itertools.cycle("|/-\\")

    @property
    def stopped(self) -> bool:
        """True once the user asked to stop."""
        return self._stop

    def progress(self, done: int, total: int, current: Path | None) -> None:
        """Draw how far the run is and the file it just finished."""
        line = f"{self._what}: {done}/{total}"
        if current is not None:
            line += f"  {current.name}"
        if self._stop:
            line += "  (stopping)"
        self._write(line)

    def cancelled(self) -> bool:
        """True once the user pressed Ctrl+C; asked between files."""
        return self._stop

    def stop(self) -> None:
        """Ask the run to stop after the file it is on."""
        self._stop = True
        self._write(f"{self._what}: stopping after this file…")

    def clear(self) -> None:
        """Wipe the progress line."""
        if self._drawn:
            self._stream.write("\r" + " " * self._drawn + "\r")
            self._stream.flush()
            self._drawn = 0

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
    """Make Ctrl+C ask *watch*'s run to stop between files, not raise.

    Outside the main thread, where signals cannot be taken, Ctrl+C is left
    as it is.
    """
    try:
        previous = signal.signal(signal.SIGINT, lambda *_: watch.stop())
    except ValueError:
        yield
        return
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)
        watch.clear()
