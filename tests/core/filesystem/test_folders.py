"""Tests for creating and renaming folders, on real temporary folders."""

import os
from pathlib import Path

import pytest

from photo_darkroom_manager.core.filesystem import folders


def _names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


def test_create_makes_missing_parents(tmp_path: Path) -> None:
    folder = tmp_path / "2026" / "2026-10 Walk" / "Camera"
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
    old = tmp_path / "2026" / "2026-10 Walk" / "Camera"
    old.mkdir(parents=True)
    new = tmp_path / "2025" / "2025-10 Walk" / "Camera"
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


def test_a_finder_finds_a_folder_in_another_letter_case(tmp_path: Path) -> None:
    (tmp_path / "2026" / "2026-10 walk").mkdir(parents=True)
    found = folders.FolderFinder(tmp_path).find(tmp_path / "2026" / "2026-10 Walk")
    assert found == folders.FoundFolder(tmp_path / "2026" / "2026-10 walk")


def test_a_finder_finds_nothing_where_there_is_nothing(tmp_path: Path) -> None:
    found = folders.FolderFinder(tmp_path).find(tmp_path / "2026" / "Walk")
    assert found == folders.FoundFolder(None)


def test_a_finder_names_the_file_in_the_way(tmp_path: Path) -> None:
    (tmp_path / "2026").write_text("x")
    found = folders.FolderFinder(tmp_path).find(tmp_path / "2026" / "Walk")
    assert found == folders.FoundFolder(None, tmp_path / "2026")


def test_a_finder_lists_each_folder_once(tmp_path: Path) -> None:
    (tmp_path / "2026" / "a").mkdir(parents=True)
    finder = folders.FolderFinder(tmp_path)
    assert finder.find(tmp_path / "2026" / "a").folder is not None
    (tmp_path / "2026" / "b").mkdir()
    assert finder.find(tmp_path / "2026" / "b").folder is None


def test_a_finder_cannot_search_a_folder_it_cannot_list(tmp_path: Path) -> None:
    finder = folders.FolderFinder(tmp_path / "gone")
    for _ in range(2):  # remembered, and raised again
        with pytest.raises(FileNotFoundError):
            finder.find(tmp_path / "gone" / "2026")


def test_a_failed_rename_leaves_no_new_parent_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "2026" / "batch").mkdir(parents=True)

    def refuse(old, new):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(os, "rename", refuse)
    with pytest.raises(PermissionError):
        folders.rename(tmp_path / "2026" / "batch", tmp_path / "2027" / "batch")

    assert (tmp_path / "2026" / "batch").is_dir()
    assert not (tmp_path / "2027").exists()
