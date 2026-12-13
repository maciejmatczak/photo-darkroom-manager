"""Tests for comparing file content."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.filesystem.content import same_content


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
