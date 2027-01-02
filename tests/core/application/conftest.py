"""Fakes of the ports the use cases are given, and a darkroom on disk.

The fakes record what they are asked; ``FakeTransfer`` moves files for
real (a plain rename), so a run can be planned again afterwards.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePath
from typing import Any

import pytest

from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.settings import Settings
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.ports.file_transfer import (
    RunWatch,
    TransferFailure,
    TransferResult,
)
from photo_darkroom_manager.core.ports.run_log import RunLogger
from photo_darkroom_manager.core.ports.settings_store import (
    SettingsUnreadable,
    StoredTexts,
)


class FakeTransfer:
    """A ``FileTransfer`` that renames files, fails the sources in *fail*,
    and stops when the watch says so."""

    def __init__(self) -> None:
        self.fail: dict[str, str] = {}
        self.runs: list[list[Move]] = []
        self.removed_under: list[Path] = []
        self.kept: list[Path] = []

    def run(
        self, moves: Sequence[Move], watch: RunWatch, run_log: RunLogger
    ) -> TransferResult:
        self.runs.append(list(moves))
        result = TransferResult()
        for index, move in enumerate(moves):
            if watch.cancelled():
                watch.progress(index, len(moves), None)
                result.not_reached.extend(moves[index:])
                return replace(result, cancelled=True)
            watch.progress(index, len(moves), move.source)
            waited = {f.move.source for f in result.failed} & set(move.needs)
            if waited or move.source.name in self.fail:
                reason = self.fail.get(move.source.name, "kept with a failed file")
                failure = TransferFailure(move, reason)
                result.failed.append(failure)
            else:
                move.target.parent.mkdir(parents=True, exist_ok=True)
                if move.target.exists() and not move.replace:
                    move.source.unlink()  # identical: finished
                else:
                    move.source.replace(move.target)
                (result.replaced if move.replace else result.moved).append(move)
        watch.progress(len(moves), len(moves), None)
        return result

    def remove_empty_folders(self, under: Path, run_log: RunLogger) -> list[Path]:
        self.removed_under.append(under)
        for folder in sorted(under.rglob("*"), reverse=True) + [under]:
            empty = folder.is_dir() and not any(folder.iterdir())
            if empty and folder not in self.kept:
                folder.rmdir()
        return list(self.kept)

    @property
    def moves(self) -> list[Move]:
        """Every move of every run."""
        return [m for run in self.runs for m in run]


class FakeStore:
    """A ``SettingsStore`` in memory."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings
        self.unreadable: SettingsUnreadable | None = None
        self.saved: list[Settings] = []

    @property
    def location(self) -> Path:
        return Path("config.yaml")

    def read_texts(self) -> StoredTexts | None:
        if self.unreadable:
            return StoredTexts(problems=self.unreadable.problems)
        return None if self.settings is None else StoredTexts()

    def load(self) -> Settings | None:
        if self.unreadable:
            raise self.unreadable
        return self.settings

    def save(self, settings: Settings) -> None:
        self.saved.append(settings)
        self.settings = settings


@dataclass
class FakeRunLog:
    """A ``RunLog`` that keeps every run's lines in memory."""

    folder: Path
    lines: Any
    started: list[tuple[str, PurePath]] = field(default_factory=list)

    @contextmanager
    def start(self, action: str, path: PurePath) -> Iterator[RunLogger]:
        self.started.append((action, path))
        yield RunLogger(self.lines, self.folder / f"{action}.log")


@dataclass(frozen=True)
class Areas:
    """A darkroom, showroom and archive in temporary folders."""

    darkroom: Path
    showroom: Path
    archive: Path
    app: Path


@pytest.fixture
def areas(tmp_path: Path) -> Areas:
    names = ("darkroom", "showroom", "archive", "app")
    for name in names:
        (tmp_path / name).mkdir()
    return Areas(*(tmp_path / n for n in names))


@pytest.fixture
def darkroom(areas: Areas) -> Darkroom:
    return Darkroom(areas.darkroom)


@pytest.fixture
def transfer() -> FakeTransfer:
    return FakeTransfer()


@pytest.fixture
def fake_run_log(areas: Areas, lines: Any) -> FakeRunLog:
    """A run log writing into the ``lines`` fixture."""
    return FakeRunLog(areas.app / "runs", lines)


@pytest.fixture
def run_lock(areas: Areas) -> RunLock:
    return RunLock(areas.app)


def write(path: Path, content: str = "x") -> Path:
    """Create *path* with *content*, and its folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def every_file(areas: Areas) -> dict[Path, bytes | None]:
    """Every file and folder of all areas, files with their content."""
    return {
        path: path.read_bytes() if path.is_file() else None
        for root in (areas.darkroom, areas.showroom, areas.archive)
        for path in root.rglob("*")
    }
