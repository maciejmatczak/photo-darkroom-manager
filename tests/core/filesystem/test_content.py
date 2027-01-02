"""Tests for comparing file content."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.filesystem import content
from photo_darkroom_manager.core.filesystem.content import (
    ComparisonStopped,
    same_content,
)


def _file(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


def test_identical_files(tmp_path: Path) -> None:
    data = bytes(range(256)) * 10_000
    a = _file(tmp_path / "a.jpg", data)
    b = _file(tmp_path / "b.jpg", data)
    assert same_content(a, b)


def test_same_size_different_bytes(tmp_path: Path) -> None:
    a = _file(tmp_path / "a.jpg", b"photo-1")
    b = _file(tmp_path / "b.jpg", b"photo-2")
    assert not same_content(a, b)


def test_different_sizes(tmp_path: Path) -> None:
    a = _file(tmp_path / "a.jpg", b"photo")
    b = _file(tmp_path / "b.jpg", b"photo, longer")
    assert not same_content(a, b)


def test_empty_files(tmp_path: Path) -> None:
    assert same_content(_file(tmp_path / "a", b""), _file(tmp_path / "b", b""))


def test_files_are_left_unchanged(tmp_path: Path) -> None:
    a = _file(tmp_path / "a.jpg", b"photo")
    b = _file(tmp_path / "b.jpg", b"photo")
    same_content(a, b)
    assert a.read_bytes() == b.read_bytes() == b"photo"


def test_missing_file_raises(tmp_path: Path) -> None:
    a = _file(tmp_path / "a.jpg", b"photo")
    with pytest.raises(FileNotFoundError):
        same_content(a, tmp_path / "gone.jpg")


def test_a_comparison_asked_to_stop_reads_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    a = _file(tmp_path / "a.jpg", b"photo")
    b = _file(tmp_path / "b.jpg", b"photo")

    def no_reading(*_: object, **__: object) -> None:
        raise AssertionError("opened a file")

    monkeypatch.setattr(Path, "open", no_reading)
    with pytest.raises(ComparisonStopped):
        same_content(a, b, lambda: True)


def test_a_large_comparison_stops_between_chunks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(content, "_CHUNK", 4)
    a = _file(tmp_path / "a.jpg", b"0123456789" * 10)
    b = _file(tmp_path / "b.jpg", b"0123456789" * 10)
    asked: list[None] = []

    def on_the_third_question() -> bool:
        asked.append(None)
        return len(asked) == 3

    with pytest.raises(ComparisonStopped):
        same_content(a, b, on_the_third_question)
    assert len(asked) == 3
    assert same_content(a, b)
