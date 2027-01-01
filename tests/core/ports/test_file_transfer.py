"""The transfer contract suite: the promises every FileTransfer adapter keeps.

Each test runs against every adapter in ``ADAPTERS``; an adapter is done
when it passes them all (9i). What only one adapter does (how it copies,
its temporary files) is tested with that adapter, in ``tests/core/adapters``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.domain.move import Move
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


def test_progress_names_the_file_just_finished(
    tmp_path: Path, transfer: FileTransfer, watch, run_log: RunLogger
) -> None:
    moves = _into(tmp_path / "dst", _sources(tmp_path, "a.jpg", "b.jpg"))
    transfer.run(moves, watch, run_log)
    named = [c for c in watch.current if c is not None]
    assert named == [moves[0].source, moves[1].source]
    assert watch.current[-1] == moves[1].source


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
