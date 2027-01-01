"""Tests for the darkroom: kinds, batches and paths, both ways."""

from pathlib import Path, PurePosixPath

import pytest

from photo_darkroom_manager.core.domain.batch import (
    Batch,
    BatchDate,
    DeviceFolder,
    InvalidName,
)
from photo_darkroom_manager.core.domain.darkroom import (
    BatchPart,
    Darkroom,
    NotABatch,
    NotADeviceFolder,
    OutsideDarkroom,
    is_reserved_name,
    title_of,
)
from photo_darkroom_manager.core.domain.darkroom_path import (
    DARKROOM,
    DarkroomPath,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.folder_view import FolderKind

WALK = Batch(BatchDate(2026, 10), "Walk")
CAMERA = DeviceFolder(WALK, "Camera")


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("", FolderKind.DARKROOM),
        ("2026", FolderKind.YEAR),
        ("Camera", FolderKind.UNRECOGNISED),
        ("202", FolderKind.UNRECOGNISED),
        ("20260", FolderKind.UNRECOGNISED),
        ("notes/2026", FolderKind.UNRECOGNISED),
        ("2026/Undated", FolderKind.UNRECOGNISED),
        ("2026/Undated/Camera", FolderKind.UNRECOGNISED),
        ("2026/2026-10 Walk", FolderKind.BATCH),
        ("2026/2026-10 Walk/Camera", FolderKind.DEVICE),
        ("2026/2026-10 Walk/PUBLISH", FolderKind.UNRECOGNISED),
        ("2026/2026-10 Walk/photos", FolderKind.UNRECOGNISED),
        ("2026/2026-10 Walk/PHOTOS/Camera", FolderKind.UNRECOGNISED),
        ("2026/2026-10 Walk/Camera/PUBLISH", FolderKind.PUBLISH),
        ("2026/2026-10 Walk/Camera/PHOTOS", FolderKind.BUCKET),
        ("2026/2026-10 Walk/Camera/iPhone/VIDEOS", FolderKind.BUCKET),
        ("2026/2026-10 Walk/Camera/PHOTOS/PHOTOS", FolderKind.SUBFOLDER),
        ("2026/2026-10 Walk/Camera/PUBLISH/PHOTOS", FolderKind.SUBFOLDER),
        ("2026/2026-10 Walk/Camera/Selects/PUBLISH", FolderKind.SUBFOLDER),
    ],
)
def test_a_kind_is_recognised_from_the_path(path: str, kind: FolderKind) -> None:
    assert Darkroom(Path()).kind_of(darkroom_path(path)) is kind


def test_the_darkrooms_own_names_are_reserved_ignoring_case() -> None:
    assert is_reserved_name("publish")
    assert is_reserved_name("Photos")
    assert not is_reserved_name("Phone")


@pytest.mark.parametrize(
    ("path", "title"),
    [
        ("", ""),
        ("2026", "2026"),
        ("2026/2026-10 Walk", "2026-10 Walk"),
        ("2026/2026-10 Walk/Camera", "2026-10 Walk / Camera"),
        ("2026/2026-10 Walk/Camera/PHOTOS", "2026-10 Walk / Camera / PHOTOS"),
    ],
)
def test_a_folder_in_a_batch_is_called_by_the_batch_too(path: str, title: str) -> None:
    assert title_of(darkroom_path(path)) == title


def test_a_batch_and_its_path_go_both_ways(tmp_path: Path) -> None:
    darkroom = Darkroom(tmp_path)
    path = darkroom_path("2026/2026-10 Walk")
    assert darkroom.batch_at(path) == WALK
    assert darkroom.path_for(WALK) == path
    assert darkroom.on_disk(path) == tmp_path / "2026" / "2026-10 Walk"


def test_a_device_folder_and_its_path_go_both_ways(tmp_path: Path) -> None:
    darkroom = Darkroom(tmp_path)
    path = darkroom_path("2026/2026-10 Walk/Camera")
    assert darkroom.device_folder_at(path) == CAMERA
    assert darkroom.part_at(path) == BatchPart(WALK, PurePosixPath("Camera"))
    assert darkroom.path_for_device(CAMERA) == path
    assert darkroom.publish_folder(CAMERA) == darkroom.on_disk(path) / "PUBLISH"


def test_a_folder_in_a_device_folder_keeps_its_subfolder(tmp_path: Path) -> None:
    darkroom = Darkroom(tmp_path)
    path = darkroom_path("2026/2026-10 Walk/Camera/Selects/Day1")
    assert darkroom.batch_of(path) == WALK
    assert darkroom.part_at(path) == BatchPart(
        WALK, PurePosixPath("Camera/Selects/Day1")
    )
    with pytest.raises(NotADeviceFolder, match="a folder in one"):
        darkroom.device_folder_at(path)


@pytest.mark.parametrize(
    "path",
    ["", "2026", "2026/Undated", "2025/2026-10 Walk", "2025/2026-10 Walk/Camera"],
)
def test_a_path_that_is_not_in_a_batch_is_refused(tmp_path: Path, path: str) -> None:
    with pytest.raises(NotABatch):
        Darkroom(tmp_path).batch_of(darkroom_path(path))


def test_a_folder_in_a_batch_is_not_the_batch(tmp_path: Path) -> None:
    with pytest.raises(NotABatch, match="not the batch"):
        Darkroom(tmp_path).batch_at(darkroom_path("2026/2026-10 Walk/Camera"))


@pytest.mark.parametrize("path", ["", "2026", "2026/2026-10 Walk"])
def test_a_batch_or_a_year_is_no_place_to_work(tmp_path: Path, path: str) -> None:
    with pytest.raises(NotADeviceFolder, match="YEAR/BATCH/DEVICE"):
        Darkroom(tmp_path).part_at(darkroom_path(path))


@pytest.mark.parametrize("name", ["PUBLISH", "photos", "Videos"])
def test_the_darkrooms_own_folders_are_no_device(tmp_path: Path, name: str) -> None:
    darkroom = Darkroom(tmp_path)
    with pytest.raises(NotADeviceFolder, match="belongs in a device's folder"):
        darkroom.part_at(darkroom_path(f"2026/2026-10 Walk/{name}/a"))
    with pytest.raises(InvalidName):
        darkroom.path_for_device(DeviceFolder(WALK, name))


def test_on_disk_refuses_a_path_that_climbs_out(tmp_path: Path) -> None:
    with pytest.raises(OutsideDarkroom):
        Darkroom(tmp_path).on_disk(DarkroomPath(PurePosixPath("../x")))


def test_id_of_spells_folders_as_on_disk(tmp_path: Path) -> None:
    (tmp_path / "2026" / "2026-10 Walk").mkdir(parents=True)
    darkroom = Darkroom(tmp_path)
    typed = tmp_path / "2026" / "2026-10 walk" / "." / "new"
    assert darkroom.id_of(typed) == darkroom_path("2026/2026-10 Walk/new")
    assert darkroom.id_of(tmp_path) == DARKROOM


def test_an_id_finder_answers_like_id_of_from_one_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch = tmp_path / "2026" / "2026-10 Walk" / "Camera"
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


def test_a_device_is_found_in_any_batch_by_the_same_name_rule(tmp_path: Path) -> None:
    (tmp_path / "2026" / "2026-10 Walk" / "phone").mkdir(parents=True)
    (tmp_path / "2026" / "2026-11 Lake" / "Phone").mkdir(parents=True)
    (tmp_path / "2026" / "2026-11 Lake" / "PUBLISH").mkdir()
    (tmp_path / "Camera").mkdir()
    darkroom = Darkroom(tmp_path)
    # As the newest batch spells it.
    assert darkroom.device_named("PHONE ") == "Phone"
    assert darkroom.device_named("Camera") is None
    assert darkroom.device_named("publish") is None


def test_a_new_device_folder_comes_with_publish(tmp_path: Path) -> None:
    folder = tmp_path / "2026" / "2026-10 Walk" / "Camera"
    path = darkroom_path("2026/2026-10 Walk/Camera")
    assert Darkroom(tmp_path).new_device_folders(path) == [folder, folder / "PUBLISH"]
    assert list(tmp_path.iterdir()) == []


def test_id_of_collapses_dots_and_stays_inside(tmp_path: Path) -> None:
    (tmp_path / "2026" / "2026-x").mkdir(parents=True)
    darkroom = Darkroom(tmp_path)
    climbing = tmp_path / "2026" / "2026-x" / ".."
    assert darkroom.id_of(climbing) == darkroom_path("2026")
    with pytest.raises(OutsideDarkroom):
        darkroom.id_of(tmp_path / "..")


def test_a_sibling_named_like_the_root_with_more_is_outside(tmp_path: Path) -> None:
    root = tmp_path / "darkroom"
    root.mkdir()
    with pytest.raises(OutsideDarkroom):
        Darkroom(root).id_of(tmp_path / "darkroom-old" / "2026")


def test_a_folder_typed_in_lower_case_gets_its_name_on_disk(tmp_path: Path) -> None:
    (tmp_path / "2026" / "2026-10 Walk" / "Camera" / "PUBLISH").mkdir(parents=True)
    typed = tmp_path / "2026" / "2026-10 walk" / "camera" / "publish"
    assert Darkroom(tmp_path).id_of(typed) == darkroom_path(
        "2026/2026-10 Walk/Camera/PUBLISH"
    )


@pytest.mark.parametrize(
    ("typed", "spelled"),
    [
        ("", ""),
        ("2026/2026-10 walk/camera", "2026/2026-10 Walk/Camera"),
        ("2026/2026-10 walk/CAMERA/publish", "2026/2026-10 Walk/Camera/PUBLISH"),
        ("2026/2026-10 walk/new", "2026/2026-10 Walk/new"),
    ],
)
def test_existing_folders_take_their_spelling_on_disk(
    tmp_path: Path, typed: str, spelled: str
) -> None:
    (tmp_path / "2026" / "2026-10 Walk" / "Camera" / "PUBLISH").mkdir(parents=True)
    path = Darkroom(tmp_path).spelled_as_on_disk(darkroom_path(typed))
    assert path.as_posix() == darkroom_path(spelled).as_posix()


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("2026/2026-10 Walk/Camera/publish", FolderKind.PUBLISH),
        ("2026/2026-10 Walk/Camera/Photos", FolderKind.BUCKET),
        ("2026/2026-10 Walk/Camera/day 1/videos", FolderKind.BUCKET),
    ],
)
def test_the_darkrooms_own_folders_are_known_in_any_letter_case(
    path: str, kind: FolderKind
) -> None:
    assert Darkroom(Path()).kind_of(darkroom_path(path)) is kind


def test_the_publish_folder_is_spelled_as_on_disk(tmp_path: Path) -> None:
    folder = tmp_path / "2026/2026-10 Walk/Camera/publish"
    folder.mkdir(parents=True)
    assert str(Darkroom(tmp_path).publish_folder(CAMERA)) == str(folder)


def test_batch_folders_are_those_shown_as_batches(tmp_path: Path) -> None:
    for folder in (
        "2026/2026-10 Walk/Phone",
        "2026/2026-10 Walk/Camera",
        "2026/2026-10 Walk/PHOTOS",
        "2026/2026-10-12 Walk",
        "2026/2026-10 Łąka/Camera",
        "2026/holiday pics",
        "misc/2026-10 Not in a year",
    ):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "2026" / "2026-11 a file").write_text("x")
    (tmp_path / "2026" / "2026-10 Walk" / "a.jpg").write_text("x")
    darkroom = Darkroom(tmp_path)

    assert [p.as_posix() for p in darkroom.batch_folders()] == [
        "2026/2026-10 Walk",
        "2026/2026-10 Łąka",
        "2026/2026-10-12 Walk",
    ]
    assert darkroom.devices_in(darkroom_path("2026/2026-10 Walk")) == [
        "Camera",
        "Phone",
    ]
    assert darkroom.devices_in(darkroom_path("2026/2026-12 Gone")) == []


def test_an_action_on_a_batch_works_on_every_device_folder(tmp_path: Path) -> None:
    for name in ("Phone", "Camera", "PHOTOS"):
        (tmp_path / "2026" / "2026-10 Walk" / name).mkdir(parents=True)
    darkroom = Darkroom(tmp_path)
    walk = darkroom_path("2026/2026-10 Walk")

    assert darkroom.device_folders_at(walk) == (CAMERA, DeviceFolder(WALK, "Phone"))
    assert darkroom.device_folders_at(darkroom_path(f"{walk}/Camera")) == (CAMERA,)
    with pytest.raises(NotABatch):
        darkroom.device_folders_at(darkroom_path("2026"))
    with pytest.raises(NotADeviceFolder):
        darkroom.device_folders_at(darkroom_path(f"{walk}/Camera/PHOTOS"))


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Camera", FolderKind.DEVICE),
        ("phone", FolderKind.DEVICE),
        ("Resolve", FolderKind.PROJECT),
        ("Camera 2", FolderKind.PROJECT),
        ("photos", FolderKind.UNRECOGNISED),
        ("PUBLISH", FolderKind.UNRECOGNISED),
    ],
)
def test_the_users_devices_decide_what_a_folder_in_a_batch_is(
    name: str, kind: FolderKind
) -> None:
    darkroom = Darkroom(Path(), ["Camera", "Phone"])
    path = darkroom_path(f"2026/2026-10 Walk/{name}")
    assert darkroom.kind_of(path) is kind


def test_everything_in_a_project_folder_belongs_to_it() -> None:
    darkroom = Darkroom(Path(), ["Camera"])
    for below in ("PHOTOS", "PUBLISH", "Camera/PHOTOS"):
        path = darkroom_path(f"2026/2026-10 Walk/Resolve/{below}")
        assert darkroom.kind_of(path) is FolderKind.PROJECT


def test_what_leaves_with_a_batch_is_its_devices_and_project_folders(
    tmp_path: Path,
) -> None:
    for name in ("Resolve", "Camera", "PHOTOS"):
        (tmp_path / "2026" / "2026-10 Walk" / name).mkdir(parents=True)
    darkroom = Darkroom(tmp_path, ["Camera"])
    walk = darkroom_path("2026/2026-10 Walk")
    assert [p.inside.as_posix() for p in darkroom.parts_at(walk)] == [
        "Camera",
        "Resolve",
    ]
    assert darkroom.device_folders_at(walk) == (CAMERA,)
    with pytest.raises(NotADeviceFolder, match="not one of your devices"):
        darkroom.device_folder_at(darkroom_path(f"{walk}/Resolve"))
