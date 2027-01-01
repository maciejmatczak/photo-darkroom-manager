"""Tests for the darkroom: kinds, batches and paths, both ways."""

from pathlib import Path, PurePosixPath

import pytest

from photo_darkroom_manager.core.domain.batch import Batch, BatchDate, InvalidName
from photo_darkroom_manager.core.domain.darkroom import (
    BatchFolder,
    Darkroom,
    NotABatch,
    OutsideDarkroom,
    folder_kind,
    is_reserved_name,
)
from photo_darkroom_manager.core.domain.darkroom_path import (
    DARKROOM,
    DarkroomPath,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.folder_view import FolderKind

WALK = Batch("Camera", BatchDate(2026, 10), "Walk")


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("", FolderKind.DARKROOM),
        ("Camera", FolderKind.DEVICE),
        ("Camera/2026", FolderKind.YEAR),
        ("Camera/notes", FolderKind.UNRECOGNISED),
        ("Camera/abcd", FolderKind.UNRECOGNISED),
        ("Camera/202", FolderKind.UNRECOGNISED),
        ("Camera/20260", FolderKind.UNRECOGNISED),
        ("Camera/notes/2026", FolderKind.UNRECOGNISED),
        ("Camera/2026/Undated", FolderKind.UNRECOGNISED),
        ("Camera/2026/2026-10 Walk", FolderKind.BATCH),
        ("Camera/2026/2026-10 Walk/PUBLISH", FolderKind.PUBLISH),
        ("Camera/2026/2026-10 Walk/PHOTOS", FolderKind.BUCKET),
        ("Camera/2026/2026-10 Walk/iPhone/VIDEOS", FolderKind.BUCKET),
        ("Camera/2026/2026-10 Walk/PHOTOS/PHOTOS", FolderKind.SUBFOLDER),
        ("Camera/2026/2026-10 Walk/PUBLISH/PHOTOS", FolderKind.SUBFOLDER),
        ("Camera/2026/2026-10 Walk/Selects/PUBLISH", FolderKind.SUBFOLDER),
    ],
)
def test_a_kind_is_recognised_from_the_path(path: str, kind: FolderKind) -> None:
    assert folder_kind(darkroom_path(path)) is kind


def test_the_darkrooms_own_names_are_reserved_ignoring_case() -> None:
    assert is_reserved_name("publish")
    assert is_reserved_name("Photos")
    assert not is_reserved_name("Phone")


def test_a_batch_and_its_path_go_both_ways(tmp_path: Path) -> None:
    darkroom = Darkroom(tmp_path)
    path = darkroom_path("Camera/2026/2026-10 Walk")
    assert darkroom.batch_at(path) == WALK
    assert darkroom.path_for(WALK) == path
    assert darkroom.on_disk(path) == tmp_path / "Camera" / "2026" / "2026-10 Walk"
    assert darkroom.publish_folder(WALK) == darkroom.on_disk(path) / "PUBLISH"


def test_a_folder_in_a_batch_keeps_its_subfolder(tmp_path: Path) -> None:
    folder = Darkroom(tmp_path).folder_at(
        darkroom_path("Camera/2026/2026-10 Walk/Selects/Day1")
    )
    assert folder == BatchFolder(WALK, PurePosixPath("Selects/Day1"))


@pytest.mark.parametrize(
    "path",
    [
        "",
        "Camera",
        "Camera/2026",
        "Camera/2026/Undated",
        "Camera/2025/2026-10 Walk",
    ],
)
def test_a_path_that_is_not_in_a_batch_is_refused(tmp_path: Path, path: str) -> None:
    with pytest.raises(NotABatch):
        Darkroom(tmp_path).folder_at(darkroom_path(path))


def test_a_folder_in_a_batch_is_not_the_batch(tmp_path: Path) -> None:
    with pytest.raises(NotABatch, match="not the batch"):
        Darkroom(tmp_path).batch_at(darkroom_path("Camera/2026/2026-10 Walk/PHOTOS"))


def test_a_device_with_a_reserved_name_has_no_place(tmp_path: Path) -> None:
    with pytest.raises(InvalidName):
        Darkroom(tmp_path).path_for(Batch("photos", BatchDate(2026, 10)))


def test_on_disk_refuses_a_path_that_climbs_out(tmp_path: Path) -> None:
    with pytest.raises(OutsideDarkroom):
        Darkroom(tmp_path).on_disk(DarkroomPath(PurePosixPath("../x")))


def test_id_of_spells_folders_as_on_disk(tmp_path: Path) -> None:
    (tmp_path / "Camera" / "2026").mkdir(parents=True)
    darkroom = Darkroom(tmp_path)
    typed = tmp_path / "camera" / "2026" / "." / "new"
    assert darkroom.id_of(typed) == darkroom_path("Camera/2026/new")
    assert darkroom.id_of(tmp_path) == DARKROOM


def test_an_id_finder_answers_like_id_of_from_one_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch = tmp_path / "Camera" / "2026" / "2026-10 Walk"
    (batch / "PHOTOS").mkdir(parents=True)
    darkroom = Darkroom(tmp_path)
    paths = [batch / "photos" / f"{n}.jpg" for n in range(50)] + [batch / "a.jpg"]
    expected = [darkroom.id_of(path) for path in paths]
    listed: list[Path] = []
    listing = Path.iterdir
    monkeypatch.setattr(
        Path, "iterdir", lambda folder: (listed.append(folder), listing(folder))[1]
    )

    id_of = darkroom.id_finder()

    assert [id_of(path) for path in paths] == expected
    assert len(listed) == len(set(listed))


def test_id_of_refuses_a_path_outside(tmp_path: Path) -> None:
    with pytest.raises(OutsideDarkroom, match="outside the darkroom"):
        Darkroom(tmp_path / "dr").id_of(tmp_path / "other")


def test_a_device_is_found_by_the_same_name_rule(tmp_path: Path) -> None:
    (tmp_path / "Phone").mkdir()
    darkroom = Darkroom(tmp_path)
    assert darkroom.device_named("phone ") == "Phone"
    assert darkroom.device_named("Camera") is None


def test_a_new_batch_gets_its_folder_and_publish(tmp_path: Path) -> None:
    folder = tmp_path / "Camera" / "2026" / "2026-10 Walk"
    assert Darkroom(tmp_path).new_batch_folders(WALK) == [folder, folder / "PUBLISH"]
    assert list(tmp_path.iterdir()) == []


def test_id_of_collapses_dots_and_stays_inside(tmp_path: Path) -> None:
    (tmp_path / "Camera" / "2026-x").mkdir(parents=True)
    darkroom = Darkroom(tmp_path)
    climbing = tmp_path / "Camera" / "2026-x" / ".."
    assert darkroom.id_of(climbing) == darkroom_path("Camera")
    with pytest.raises(OutsideDarkroom):
        darkroom.id_of(tmp_path / "..")


def test_a_sibling_named_like_the_root_with_more_is_outside(tmp_path: Path) -> None:
    root = tmp_path / "darkroom"
    root.mkdir()
    with pytest.raises(OutsideDarkroom):
        Darkroom(root).id_of(tmp_path / "darkroom-old" / "Camera")


def test_a_folder_typed_in_lower_case_gets_its_name_on_disk(tmp_path: Path) -> None:
    (tmp_path / "Camera" / "2026" / "2026-10 Walk" / "PUBLISH").mkdir(parents=True)
    typed = tmp_path / "camera" / "2026" / "2026-10 walk" / "publish"
    assert Darkroom(tmp_path).id_of(typed) == darkroom_path(
        "Camera/2026/2026-10 Walk/PUBLISH"
    )


@pytest.mark.parametrize(
    ("typed", "spelled"),
    [
        ("", ""),
        ("camera/2026/2026-10 walk", "Camera/2026/2026-10 Walk"),
        ("CAMERA/2026/2026-10 walk/publish", "Camera/2026/2026-10 Walk/PUBLISH"),
        ("camera/2027/new", "Camera/2027/new"),
    ],
)
def test_existing_folders_take_their_spelling_on_disk(
    tmp_path: Path, typed: str, spelled: str
) -> None:
    (tmp_path / "Camera" / "2026" / "2026-10 Walk" / "PUBLISH").mkdir(parents=True)
    path = Darkroom(tmp_path).spelled_as_on_disk(darkroom_path(typed))
    assert path.as_posix() == darkroom_path(spelled).as_posix()


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("Camera/2026/2026-10 Walk/publish", FolderKind.PUBLISH),
        ("Camera/2026/2026-10 Walk/Photos", FolderKind.BUCKET),
        ("Camera/2026/2026-10 Walk/day 1/videos", FolderKind.BUCKET),
    ],
)
def test_the_darkrooms_own_folders_are_known_in_any_letter_case(
    path: str, kind: FolderKind
) -> None:
    assert folder_kind(darkroom_path(path)) is kind


def test_the_publish_folder_is_spelled_as_on_disk(tmp_path: Path) -> None:
    folder = tmp_path / "Camera/2026/2026-10 Walk/publish"
    folder.mkdir(parents=True)
    batch = Batch.named("Camera", "2026-10 Walk")
    assert str(Darkroom(tmp_path).publish_folder(batch)) == str(folder)


def test_batch_folders_are_those_shown_as_batches(tmp_path: Path) -> None:
    for folder in (
        "Phone/2026/2026-10 Walk",
        "Camera/2026/2026-10-12 Walk/PHOTOS",
        "Camera/2026/2026-10 Łąka",
        "Camera/2026/holiday pics",
        "Camera/misc/2026-10 Not in a year",
    ):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "Camera" / "2026" / "2026-11 a file").write_text("x")

    assert [p.as_posix() for p in Darkroom(tmp_path).batch_folders()] == [
        "Camera/2026/2026-10 Łąka",
        "Camera/2026/2026-10-12 Walk",
        "Phone/2026/2026-10 Walk",
    ]
