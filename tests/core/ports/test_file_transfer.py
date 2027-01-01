"""The transfer contract suite: the promises every FileTransfer adapter keeps.

Each test runs against every adapter in ``ADAPTERS``; an adapter is done
when it passes them all (9i). What only one adapter does (how it copies,
its temporary files) is tested with that adapter, in ``tests/core/adapters``.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.filesystem.content import size_and_date
from photo_darkroom_manager.core.ports.file_transfer import (
    FileTransfer,
    TransferResult,
)
from photo_darkroom_manager.core.ports.run_log import RunLogger

ADAPTERS = [pytest.param(BuiltinTransfer, id="builtin")]


@pytest.fixture(params=ADAPTERS)
def transfer(request: pytest.FixtureRequest) -> FileTransfer:
    return request.param()


def _file(path: Path, content: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _rewrite(file: Path, content: bytes) -> None:
    """New content of the same size, written a moment later."""
    assert len(content) == file.stat().st_size
    written = file.stat().st_mtime_ns
    file.write_bytes(content)
    os.utime(file, ns=(written, written + 1_000_000_000))


def _touch(file: Path) -> None:
    written = file.stat().st_mtime_ns
    os.utime(file, ns=(written, written + 1_000_000_000))


def _sources(folder: Path, *names: str) -> list[Path]:
    return [_file(folder / name, name.encode()) for name in names]


def _into(folder: Path, sources: list[Path]) -> list[Move]:
    return [Move(source, folder / source.name) for source in sources]


# -- moving --------------------------------------------------------------------


def test_every_file_lands_at_its_target_and_nothing_else_is_left(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    sources = _sources(tmp_path / "src", "a.jpg", "b.mov")
    target = tmp_path / "dst" / "2026" / "deep"
    moves = _into(target, sources)

    result = transfer.run(moves, watch, run_log)

    assert result == TransferResult(moved=moves)
    assert not any(source.exists() for source in sources)
    assert (target / "a.jpg").read_bytes() == b"a.jpg"
    assert (target / "b.mov").read_bytes() == b"b.mov"
    assert sorted(p.name for p in target.iterdir()) == ["a.jpg", "b.mov"]


def test_progress_counts_every_file(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    moves = _into(tmp_path / "dst", _sources(tmp_path, "a.jpg", "b.jpg", "c.jpg"))
    transfer.run(moves, watch, run_log)
    assert watch.seen[-1] == (3, 3)
    assert [done for done, _ in watch.seen] == sorted(d for d, _ in watch.seen)


def _told(watch) -> list[tuple[int, int, str | None]]:
    """What the watch was told, with each file by its name."""
    return [
        (done, total, current.name if current else None)
        for (done, total), current in zip(watch.seen, watch.current, strict=True)
    ]


def test_progress_names_each_file_before_it_is_moved(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger, monkeypatch
) -> None:
    moves = _into(tmp_path / "dst", _sources(tmp_path, "a.jpg", "b.jpg"))
    still_there: list[bool] = []
    told = watch.progress

    def look(done: int, total: int, current: Path | None) -> None:
        if current is not None:
            still_there.append(current.is_file())
        told(done, total, current)

    monkeypatch.setattr(watch, "progress", look)

    transfer.run(moves, watch, run_log)

    assert still_there == [True, True]
    assert _told(watch) == [(0, 2, "a.jpg"), (1, 2, "b.jpg"), (2, 2, None)]


def test_progress_of_one_file(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    transfer.run(_into(tmp_path / "dst", _sources(tmp_path, "a.jpg")), watch, run_log)
    assert _told(watch) == [(0, 1, "a.jpg"), (1, 1, None)]


def test_progress_of_no_files(
    transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    transfer.run([], watch, run_log)
    assert _told(watch) == [(0, 0, None)]


def test_progress_with_a_failure_in_the_middle(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    first, last = _into(tmp_path / "dst", _sources(tmp_path, "a.jpg", "c.jpg"))
    gone = Move(tmp_path / "gone.jpg", tmp_path / "dst" / "gone.jpg")

    transfer.run([first, gone, last], watch, run_log)

    assert _told(watch) == [
        (0, 3, "a.jpg"),
        (1, 3, "gone.jpg"),
        (2, 3, "c.jpg"),
        (3, 3, None),
    ]


def test_progress_of_a_stopped_run_ends_with_what_is_finished(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    watch.cancel_after = 1
    moves = _into(tmp_path / "dst", _sources(tmp_path, "a.jpg", "b.jpg"))

    transfer.run(moves, watch, run_log)

    assert _told(watch) == [(0, 2, "a.jpg"), (1, 2, None)]


def test_no_moves_is_an_empty_result(
    transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    assert transfer.run([], watch, run_log) == TransferResult()


def test_each_file_is_written_to_the_run_log(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger, lines
) -> None:
    moves = _into(tmp_path / "dst", _sources(tmp_path, "a.jpg", "b.jpg"))
    transfer.run(moves, watch, run_log)
    logged = " ".join(str(f) for _, _, fields in lines.lines for f in fields.values())
    assert all(str(move.source) in logged for move in moves)


# -- a target already there ----------------------------------------------------


def test_an_identical_target_finishes_the_move(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    (source,) = _sources(tmp_path / "src", "a.jpg")
    target = _file(tmp_path / "dst" / "a.jpg", b"a.jpg")
    move = Move(source, target)

    result = transfer.run([move], watch, run_log)

    assert result == TransferResult(moved=[move])
    assert not source.exists()
    assert target.read_bytes() == b"a.jpg"


def test_another_file_at_the_target_is_a_failure_never_an_overwrite(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    (source,) = _sources(tmp_path / "src", "a.jpg")
    target = _file(tmp_path / "dst" / "a.jpg", b"someone else's")
    move = Move(source, target)

    result = transfer.run([move], watch, run_log)

    (failure,) = result.failed
    assert failure.move == move
    assert failure.reason
    assert result.moved == result.replaced == []
    assert source.read_bytes() == b"a.jpg"
    assert target.read_bytes() == b"someone else's"


def test_replace_writes_over_the_target(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    (source,) = _sources(tmp_path / "src", "a.jpg")
    target = _file(tmp_path / "dst" / "a.jpg", b"older edit")
    move = Move(source, target, replace=True)

    result = transfer.run([move], watch, run_log)

    assert result == TransferResult(replaced=[move])
    assert not source.exists()
    assert target.read_bytes() == b"a.jpg"


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda file: _rewrite(file, b"another one"), id="content"),
        pytest.param(lambda file: _touch(file), id="date alone"),
    ],
)
def test_a_target_changed_since_it_was_agreed_to_is_not_replaced(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger, change
) -> None:
    (source,) = _sources(tmp_path / "src", "a.jpg")
    target = _file(tmp_path / "dst" / "a.jpg", b"theirs, old")
    move = Move(source, target, replace=True, replacing=size_and_date(target))
    change(target)
    theirs = target.read_bytes()

    result = transfer.run([move], watch, run_log)

    (failure,) = result.failed
    assert "changed" in failure.reason
    assert source.read_bytes() == b"a.jpg"
    assert target.read_bytes() == theirs


def test_the_file_agreed_to_is_replaced(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    (source,) = _sources(tmp_path / "src", "a.jpg")
    target = _file(tmp_path / "dst" / "a.jpg", b"older edit")
    move = Move(source, target, replace=True, replacing=size_and_date(target))

    assert transfer.run([move], watch, run_log) == TransferResult(replaced=[move])
    assert target.read_bytes() == b"a.jpg"


def test_a_read_only_target_is_not_replaced(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    (source,) = _sources(tmp_path / "src", "a.jpg")
    target = _file(tmp_path / "dst" / "a.jpg", b"kept")
    target.chmod(stat.S_IREAD)
    move = Move(source, target, replace=True, replacing=size_and_date(target))
    try:
        result = transfer.run([move], watch, run_log)
    finally:
        target.chmod(stat.S_IREAD | stat.S_IWRITE)

    (failure,) = result.failed
    assert "read-only" in failure.reason
    assert source.read_bytes() == b"a.jpg"
    assert target.read_bytes() == b"kept"


@pytest.mark.skipif(os.name != "nt", reason="only Windows holds an open file")
def test_a_target_open_in_another_program_is_not_replaced(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    (source,) = _sources(tmp_path / "src", "a.jpg")
    target = _file(tmp_path / "dst" / "a.jpg", b"kept")
    move = Move(source, target, replace=True, replacing=size_and_date(target))

    with target.open("rb"):
        result = transfer.run([move], watch, run_log)

    (failure,) = result.failed
    assert "another program" in failure.reason
    assert source.read_bytes() == b"a.jpg"
    assert target.read_bytes() == b"kept"


# -- failures and stopping -----------------------------------------------------


def test_a_failure_holds_full_paths_and_never_stops_the_others(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    gone = Move(tmp_path / "src" / "gone.jpg", tmp_path / "dst" / "gone.jpg")
    others = _into(tmp_path / "dst", _sources(tmp_path / "src", "a.jpg", "b.jpg"))

    result = transfer.run([gone, *others], watch, run_log)

    (failure,) = result.failed
    assert failure.move == gone
    assert failure.move.source.is_absolute() and failure.move.target.is_absolute()
    assert result.moved == others
    assert not gone.target.exists()


def test_a_move_that_needs_a_failed_one_is_not_tried(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    gone = Move(tmp_path / "src" / "gone.xmp", tmp_path / "dst" / "gone.xmp")
    image, after, free = _sources(tmp_path / "src", "gone.jpg", "gone.tif", "b.jpg")
    waiting = Move(image, tmp_path / "dst" / image.name, needs=(gone.source,))
    behind = Move(after, tmp_path / "dst" / after.name, needs=(image,))
    (other,) = _into(tmp_path / "dst", [free])

    result = transfer.run([gone, waiting, behind, other], watch, run_log)

    assert [f.move for f in result.failed] == [gone, waiting, behind]
    assert "gone.xmp" in result.failed[1].reason
    assert result.moved == [other]
    assert image.exists() and after.exists()
    assert not waiting.target.exists()


def test_a_move_whose_needed_one_was_made_is_made(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    sidecar, image = _sources(tmp_path / "src", "a.xmp", "a.jpg")
    first = Move(sidecar, tmp_path / "dst" / sidecar.name)
    then = Move(image, tmp_path / "dst" / image.name, needs=(sidecar,))

    result = transfer.run([first, then], watch, run_log)

    assert result == TransferResult(moved=[first, then])


def test_cancel_stops_between_files_and_leaves_the_rest_untouched(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    sources = _sources(tmp_path / "src", "a.jpg", "b.jpg", "c.jpg")
    target = tmp_path / "dst"
    moves = _into(target, sources)
    watch.cancel_after = 1

    result = transfer.run(moves, watch, run_log)

    assert result == TransferResult(
        moved=moves[:1], not_reached=moves[1:], cancelled=True
    )
    assert all(source.read_bytes() == source.name.encode() for source in sources[1:])
    assert sorted(p.name for p in target.iterdir()) == ["a.jpg"]


def test_a_cancel_before_the_first_file_moves_nothing(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    moves = _into(tmp_path / "dst", _sources(tmp_path / "src", "a.jpg"))
    watch.cancel_after = 0

    result = transfer.run(moves, watch, run_log)

    assert result == TransferResult(not_reached=moves, cancelled=True)
    assert moves[0].source.exists()


# -- removing emptied folders --------------------------------------------------


def test_empty_folders_are_removed_up_to_the_one_given(
    tmp_path: Path, transfer: FileTransfer, run_log: RunLogger
) -> None:
    under = tmp_path / "batch"
    (under / "PHOTOS" / "Day1").mkdir(parents=True)
    (under / "VIDEOS").mkdir()

    assert transfer.remove_empty_folders(under, run_log) == []
    assert not under.exists()
    assert tmp_path.is_dir()


def test_folders_with_anything_in_them_stay(
    tmp_path: Path, transfer: FileTransfer, run_log: RunLogger
) -> None:
    under = tmp_path / "batch"
    _file(under / "PHOTOS" / "late.jpg", b"late")
    (under / "VIDEOS" / "empty").mkdir(parents=True)

    assert transfer.remove_empty_folders(under, run_log) == []
    assert (under / "PHOTOS" / "late.jpg").is_file()
    assert not (under / "VIDEOS").exists()


def test_a_missing_folder_is_nothing_to_remove(
    tmp_path: Path, transfer: FileTransfer, run_log: RunLogger
) -> None:
    assert transfer.remove_empty_folders(tmp_path / "gone", run_log) == []
