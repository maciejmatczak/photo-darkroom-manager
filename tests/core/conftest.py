"""Fakes of what a client and a use case hand the core's ports: a watch and a
run logger that record what they are told."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from photo_darkroom_manager.core.ports.run_log import RunLogger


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
