"""Tests for BuiltinTransfer beyond the transfer contract suite: the copy
across drives, its temporary files, and what the OS may refuse.

The contract suite (``tests/core/ports/test_file_transfer.py``) covers the
port's promises; these cover how this adapter keeps them.
"""

from __future__ import annotations

import errno
import os
import shutil
import stat
import sys
from pathlib import Path

import pytest

from photo_darkroom_manager.core.adapters import builtin_transfer
from photo_darkroom_manager.core.adapters.builtin_transfer import (
    PARTIAL_MARK,
    BuiltinTransfer,
    partial_path,
)
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.filesystem.content import size_and_date
from photo_darkroom_manager.core.ports.file_transfer import TransferResult
from photo_darkroom_manager.core.ports.run_log import RunLogger


def _file(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _partials(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if PARTIAL_MARK in p.name]


def _run(moves: list[Move], watch, run_log: RunLogger) -> TransferResult:
    return BuiltinTransfer().run(moves, watch, run_log)


@pytest.fixture
def other_drive(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Make every move of a source file look like a move to another drive.

    The rename of the copy into place stays a same-drive rename. Returns the
    temporary copies seen, as they were renamed into place.
    """
    real = builtin_transfer._rename
    seen: list[Path] = []

    def rename(source: Path, target: Path, **options) -> None:
        if PARTIAL_MARK not in source.name:
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        seen.append(source)
        real(source, target, **options)

    monkeypatch.setattr(builtin_transfer, "_rename", rename)
    return seen


# -- the temporary file --------------------------------------------------------


def test_the_temporary_name_is_hidden_and_has_no_image_extension() -> None:
    partial = partial_path(Path("/nas/2026/IMG_1.jpg"), "1a2b3c4d")
    assert partial == Path("/nas/2026/.IMG_1.jpg.partial-1a2b3c4d")


def test_a_copy_across_drives_goes_through_a_hidden_file(
    tmp_path: Path, other_drive: list[Path], watch, run_log: RunLogger
) -> None:
    source = _file(tmp_path / "d" / "clip.mov", "video")
    target = tmp_path / "e" / "clip.mov"

    result = _run([Move(source, target)], watch, run_log)

    assert result.moved == [Move(source, target)]
    assert target.read_text(encoding="utf-8") == "video"
    assert not source.exists()
    ((partial),) = other_drive
    assert partial.parent == target.parent
    assert partial.name.startswith(".clip.mov.partial-")
    assert _partials(tmp_path) == []


def test_one_run_uses_one_run_id(
    tmp_path: Path, other_drive: list[Path], watch, run_log: RunLogger
) -> None:
    moves = [Move(_file(tmp_path / "d" / n, n), tmp_path / "e" / n) for n in ("a", "b")]
    _run(moves, watch, run_log)
    ids = {p.name.rsplit(PARTIAL_MARK, 1)[1] for p in other_drive}
    assert len(ids) == 1


def test_leftovers_of_an_interrupted_run_are_removed_and_logged(
    tmp_path: Path, watch, run_log: RunLogger, lines
) -> None:
    target = tmp_path / "e"
    old = _file(target / ".a.jpg.partial-0badf00d", "half")
    older = _file(target / ".b.jpg.darkroom-partial", "half")
    kept = _file(target / ".hidden-but-mine", "keep")
    source = _file(tmp_path / "d" / "c.jpg", "c")

    _run([Move(source, target / "c.jpg")], watch, run_log)

    assert not old.exists() and not older.exists()
    assert kept.read_text(encoding="utf-8") == "keep"
    removed = {f["file"] for f in lines.events("leftover_removed")}
    assert removed == {str(old), str(older)}


# -- across drives -------------------------------------------------------------


@pytest.mark.usefixtures("other_drive")
def test_a_short_copy_keeps_the_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, watch, run_log: RunLogger
) -> None:
    source = _file(tmp_path / "d" / "clip.mov", "full video")
    target = tmp_path / "e" / "clip.mov"

    def short_copy(source: Path, copy: Path) -> None:
        Path(copy).write_text("full", encoding="utf-8")

    monkeypatch.setattr(shutil, "copyfile", short_copy)
    result = _run([Move(source, target)], watch, run_log)

    (failure,) = result.failed
    assert "source kept" in failure.reason
    assert source.read_text(encoding="utf-8") == "full video"
    assert not target.exists()
    assert _partials(tmp_path) == []


@pytest.mark.usefixtures("other_drive")
def test_a_failing_copy_keeps_the_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, watch, run_log: RunLogger
) -> None:
    source = _file(tmp_path / "d" / "clip.mov", "video")
    target = tmp_path / "e" / "clip.mov"

    def disk_full(source: Path, copy: Path) -> None:
        Path(copy).write_text("vi", encoding="utf-8")
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(shutil, "copyfile", disk_full)
    result = _run([Move(source, target)], watch, run_log)

    (failure,) = result.failed
    assert "No space left" in failure.reason
    assert source.exists()
    assert not target.exists()
    assert _partials(tmp_path) == []


@pytest.mark.usefixtures("other_drive")
def test_a_failing_replace_keeps_the_old_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, watch, run_log: RunLogger
) -> None:
    source = _file(tmp_path / "publish" / "a.jpg", "new")
    target = _file(tmp_path / "showroom" / "a.jpg", "old")

    def broken(source: Path, copy: Path) -> None:
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(shutil, "copyfile", broken)
    result = _run([Move(source, target, replace=True)], watch, run_log)

    assert len(result.failed) == 1
    assert target.read_text(encoding="utf-8") == "old"
    assert source.read_text(encoding="utf-8") == "new"


@pytest.mark.usefixtures("other_drive")
def test_a_replace_across_drives(tmp_path: Path, watch, run_log: RunLogger) -> None:
    source = _file(tmp_path / "publish" / "a.jpg", "new")
    target = _file(tmp_path / "showroom" / "a.jpg", "old")
    move = Move(source, target, replace=True)

    result = _run([move], watch, run_log)

    assert result.replaced == [move]
    assert target.read_text(encoding="utf-8") == "new"
    assert not source.exists()


@pytest.mark.usefixtures("other_drive")
def test_refused_timestamps_do_not_fail_the_move(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, watch, run_log: RunLogger
) -> None:
    source = _file(tmp_path / "d" / "a.jpg", "data")
    target = tmp_path / "e" / "a.jpg"

    def refuse(source: Path, copy: Path) -> None:
        raise PermissionError(errno.EPERM, "Operation not permitted")

    monkeypatch.setattr(shutil, "copystat", refuse)
    result = _run([Move(source, target)], watch, run_log)

    assert result.moved == [Move(source, target)]
    assert target.read_text(encoding="utf-8") == "data"


@pytest.mark.usefixtures("other_drive")
def test_the_swap_in_retries_while_the_copy_is_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, watch, run_log: RunLogger
) -> None:
    source = _file(tmp_path / "d" / "a.jpg", "data")
    target = tmp_path / "e" / "a.jpg"
    monkeypatch.setattr(builtin_transfer, "_RENAME_PAUSE_S", 0)
    real_rename = os.rename
    attempts: list[str] = []

    def held_twice(source: str | Path, target: str | Path) -> None:
        if PARTIAL_MARK in str(source) and len(attempts) < 2:
            attempts.append(str(source))
            raise PermissionError(errno.EACCES, "being used by another process")
        real_rename(source, target)

    monkeypatch.setattr(os, "rename", held_twice)
    result = _run([Move(source, target)], watch, run_log)

    assert result.moved == [Move(source, target)]
    assert len(attempts) == 2
    assert target.read_text(encoding="utf-8") == "data"


# -- a target taken while running ----------------------------------------------


def test_a_target_taken_during_the_run_is_a_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, watch, run_log: RunLogger
) -> None:
    moves = [
        Move(_file(tmp_path / n, n), tmp_path / "out" / n) for n in ("a.txt", "b.txt")
    ]
    real = watch.progress

    def someone_writes_b(done: int, total: int, current: Path | None) -> None:
        real(done, total, current)
        if done == 1:
            _file(tmp_path / "out" / "b.txt", "late")

    monkeypatch.setattr(watch, "progress", someone_writes_b)
    result = _run(moves, watch, run_log)

    assert result.moved == moves[:1]
    (failure,) = result.failed
    assert failure.move == moves[1]
    assert failure.reason == "target already exists"
    assert (tmp_path / "out" / "b.txt").read_text(encoding="utf-8") == "late"
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "b.txt"


def test_each_outcome_is_logged_with_both_paths(
    tmp_path: Path, watch, run_log: RunLogger, lines
) -> None:
    moved = Move(_file(tmp_path / "a", "a"), tmp_path / "out" / "a")
    there = Move(_file(tmp_path / "b", "b"), _file(tmp_path / "out" / "b", "b"))
    taken = Move(_file(tmp_path / "c", "c"), _file(tmp_path / "out" / "c", "x"))

    _run([moved, there, taken], watch, run_log)

    done = lines.events("step_done")
    assert [d["source"] for d in done] == [str(moved.source), str(there.source)]
    assert done[1]["already_there"] is True
    (failed,) = lines.events("step_failed")
    assert failed["target"] == str(taken.target)


# -- removing emptied folders --------------------------------------------------


def test_an_empty_folder_held_open_is_kept_and_returned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, run_log: RunLogger, lines
) -> None:
    under = tmp_path / "batch"
    held = under / "PHOTOS"
    held.mkdir(parents=True)
    real_rmdir = Path.rmdir

    def rmdir(self: Path) -> None:
        if self == held:
            raise PermissionError(errno.EACCES, "folder is in use")
        real_rmdir(self)

    monkeypatch.setattr(Path, "rmdir", rmdir)
    kept = BuiltinTransfer().remove_empty_folders(under, run_log)

    assert kept == [held]
    assert held.is_dir()
    assert lines.events("folder_kept")[0]["folder"] == str(held)


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows locks open files")
def test_a_file_open_elsewhere_is_explained_in_words(
    tmp_path: Path, watch, run_log: RunLogger
) -> None:
    source = _file(tmp_path / "a.jpg", "photo")

    with source.open(encoding="utf-8"):
        result = _run([Move(source, tmp_path / "out" / "a.jpg")], watch, run_log)

    (failure,) = result.failed
    assert failure.reason == "another program is using the file"


def test_a_system_error_is_given_without_the_paths(
    tmp_path: Path, watch, run_log: RunLogger
) -> None:
    missing = tmp_path / "gone.jpg"

    result = _run([Move(missing, tmp_path / "out" / "gone.jpg")], watch, run_log)

    (failure,) = result.failed
    assert failure.reason
    assert str(tmp_path) not in failure.reason


# -- the file to replace changes while its successor is copied -----------------


@pytest.mark.parametrize("read_only_source", [False, True])
def test_a_target_changed_during_a_long_copy_is_not_replaced(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    other_drive: list[Path],
    watch,
    run_log: RunLogger,
    read_only_source: bool,
) -> None:
    source = _file(tmp_path / "src" / "a.jpg", "ours")
    target = _file(tmp_path / "dst" / "a.jpg", "theirs")
    move = Move(source, target, replace=True, replacing=size_and_date(target))
    copy = shutil.copyfile

    def someone_writes_during_the_copy(a: Path, b: Path) -> None:
        copy(a, b)
        target.write_text("theirs, edited meanwhile", encoding="utf-8")

    monkeypatch.setattr(
        builtin_transfer.shutil, "copyfile", someone_writes_during_the_copy
    )
    if read_only_source:
        source.chmod(stat.S_IREAD)
    try:
        result = _run([move], watch, run_log)
    finally:
        source.chmod(stat.S_IREAD | stat.S_IWRITE)

    (failure,) = result.failed
    assert "changed" in failure.reason
    assert source.read_text(encoding="utf-8") == "ours"
    assert target.read_text(encoding="utf-8") == "theirs, edited meanwhile"
    assert [p.name for p in target.parent.iterdir()] == ["a.jpg"]
