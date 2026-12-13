"""Tests for creating and renaming folders, on real temporary folders."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.filesystem import folders


def _names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


def test_create_makes_missing_parents(tmp_path: Path) -> None:
    folder = tmp_path / "Camera" / "2026" / "2026-10 Walk"
    folders.create(folder)
    assert folder.is_dir()


def test_create_refuses_an_existing_folder(tmp_path: Path) -> None:
    (tmp_path / "Camera").mkdir()
    with pytest.raises(FileExistsError):
        folders.create(tmp_path / "Camera")


def test_create_accepts_an_existing_folder_when_asked(tmp_path: Path) -> None:
    (tmp_path / "Camera" / "keep").mkdir(parents=True)
    folders.create(tmp_path / "Camera", exist_ok=True)
    assert _names(tmp_path / "Camera") == ["keep"]


def test_create_never_replaces_a_file(tmp_path: Path) -> None:
    blocking = tmp_path / "Camera"
    blocking.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        folders.create(blocking, exist_ok=True)
    assert blocking.read_bytes() == b"keep"


def test_rename_keeps_the_content(tmp_path: Path) -> None:
    old = tmp_path / "2026-10 Walk"
    (old / "PUBLISH").mkdir(parents=True)
    (old / "IMG_1.jpg").write_bytes(b"photo")
    new = tmp_path / "2026-10 Lisbon"
    folders.rename(old, new)
    assert _names(tmp_path) == ["2026-10 Lisbon"]
    assert _names(new) == ["IMG_1.jpg", "PUBLISH"]
    assert (new / "IMG_1.jpg").read_bytes() == b"photo"


def test_rename_creates_a_missing_parent(tmp_path: Path) -> None:
    old = tmp_path / "Camera" / "2026" / "2026-10 Walk"
    old.mkdir(parents=True)
    new = tmp_path / "Camera" / "2025" / "2025-10 Walk"
    folders.rename(old, new)
    assert new.is_dir()
    assert not old.exists()


def test_rename_changes_only_the_case(tmp_path: Path) -> None:
    old = tmp_path / "2026-10 walk"
    (old / "PUBLISH").mkdir(parents=True)
    folders.rename(old, tmp_path / "2026-10 Walk")
    assert _names(tmp_path) == ["2026-10 Walk"]
    assert _names(tmp_path / "2026-10 Walk") == ["PUBLISH"]


def test_rename_to_the_same_path_does_nothing(tmp_path: Path) -> None:
    old = tmp_path / "Walk"
    old.mkdir()
    folders.rename(old, old)
    assert _names(tmp_path) == ["Walk"]


@pytest.mark.parametrize("empty", [True, False])
def test_rename_never_replaces_a_folder(tmp_path: Path, empty: bool) -> None:
    old = tmp_path / "Walk"
    (old / "a").mkdir(parents=True)
    taken = tmp_path / "Lisbon"
    taken.mkdir()
    if not empty:
        (taken / "b").mkdir()
    with pytest.raises(FileExistsError):
        folders.rename(old, taken)
    assert _names(old) == ["a"]
    assert _names(taken) == ([] if empty else ["b"])


def test_rename_never_replaces_a_file(tmp_path: Path) -> None:
    old = tmp_path / "Walk"
    old.mkdir()
    taken = tmp_path / "Lisbon"
    taken.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        folders.rename(old, taken)
    assert taken.read_bytes() == b"keep"
    assert old.is_dir()


def test_rename_of_a_missing_folder_fails(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        folders.rename(tmp_path / "gone", tmp_path / "new")
    with pytest.raises(FileNotFoundError):
        folders.rename(tmp_path / "gone", tmp_path / "GONE")
    assert _names(tmp_path) == []
