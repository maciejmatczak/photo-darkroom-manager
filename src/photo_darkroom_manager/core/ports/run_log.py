"""The run log: one record per run, for the user, about that run.

A run log is not the app log: it lives for one run, is handed to whoever
writes about the run as an argument, and changes no global logging
config. Its reader is the user, after the run (7d).

Promises: ``RunLog.start`` opens a new, separate record for each run, so
two runs at once never write into each other's; every line is kept as
soon as it is written, so a run that stops halfway leaves what it did;
the record is closed when the block ends, also on an error.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Any, Protocol

__all__ = ["LineLogger", "RunLog", "RunLogger"]


class LineLogger(Protocol):
    """Writes one line per event, with fields; structlog's loggers fit."""

    def info(self, event: str, **fields: Any) -> Any: ...

    def warning(self, event: str, **fields: Any) -> Any: ...


@dataclass(frozen=True)
class RunLogger:
    """One run's record, open for writing.

    Args:
        lines: Where the lines go.
        path: Where the user finds the record; ``None`` when it is kept
            only with the app's own logs.
    """

    lines: LineLogger
    path: Path | None = None

    def info(self, event: str, **fields: object) -> None:
        """Record that *event* happened, with *fields*."""
        self.lines.info(event, **fields)

    def warning(self, event: str, **fields: object) -> None:
        """Record that *event* went wrong, with *fields*."""
        self.lines.warning(event, **fields)


class RunLog(Protocol):
    """Opens a record for each run."""

    def start(self, action: str, path: PurePath) -> AbstractContextManager[RunLogger]:
        """Open the record of one run of *action* on *path*; close it after.

        Args:
            action: What the run does, e.g. ``"tidy"``.
            path: What it works on, as a path in the darkroom; names the record.

        Raises:
            OSError: The record cannot be created.
        """
        ...
