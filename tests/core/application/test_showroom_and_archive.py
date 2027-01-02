"""Tests for which of the darkroom's folders are in the showroom and archive."""

from dataclasses import dataclass
from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.showroom_and_archive import (
    ShowroomAndArchive,
)
from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import (
    DarkroomPath,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.folder_view import AreaFolder
from photo_darkroom_manager.core.domain.showroom import Showroom

from .conftest import Areas, write

YES = AreaFolder(True)
NO = AreaFolder(False)


@dataclass
class Batch:
    album: AreaFolder
    archive_folder: AreaFolder
    devices: dict[str, AreaFolder]


@pytest.fixture
def query(areas: Areas, darkroom: Darkroom) -> ShowroomAndArchive:
    return ShowroomAndArchive(
        darkroom, Showroom(areas.showroom), Archive(areas.archive)
    )


def _batches(areas: Areas, *paths: str) -> None:
    for path in paths:
        (areas.darkroom / path).mkdir(parents=True)


def _by_path(query: ShowroomAndArchive, darkroom: Darkroom) -> dict[str, Batch]:
    """Every batch asked about, as the known darkroom asks."""
    batches = darkroom.batch_folders()
    devices = {
        batch: [DarkroomPath(batch / name) for name in darkroom.devices_in(batch)]
        for batch in batches
    }
    albums = query.albums(batches)
    kept = query.archive_folders(
        [path for batch in batches for path in (batch, *devices[batch])]
    )
    return {
        batch.as_posix(): Batch(
            albums[batch],
            kept[batch],
            {path.name: kept[path] for path in devices[batch]},
        )
        for batch in batches
    }


def test_present_and_absent_in_any_letter_case(
    areas: Areas, query: ShowroomAndArchive, darkroom: Darkroom
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera", "2026/2026-11 Lake/Camera")
    (areas.showroom / "2026" / "2026-10 WALK").mkdir(parents=True)
    (areas.archive / "2026" / "2026-10 walk" / "camera").mkdir(parents=True)

    found = _by_path(query, darkroom)

    walk = found["2026/2026-10 Walk"]
    assert (walk.album, walk.archive_folder) == (YES, YES)
    assert walk.devices == {"Camera": YES}
    lake = found["2026/2026-11 Lake"]
    assert (lake.album, lake.archive_folder) == (NO, NO)
    assert lake.devices == {"Camera": NO}


def test_a_batch_is_archived_as_soon_as_one_device_is(
    areas: Areas, query: ShowroomAndArchive, darkroom: Darkroom
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera", "2026/2026-10 Walk/Drone")
    for device in ("Drone", "Phone"):  # Phone is no longer in the darkroom
        (areas.archive / "2026" / "2026-10 Walk" / device).mkdir(parents=True)

    (walk,) = _by_path(query, darkroom).values()

    assert walk.archive_folder == YES
    assert walk.devices == {"Camera": NO, "Drone": YES}


def test_only_what_is_asked_about_is_answered(
    areas: Areas, query: ShowroomAndArchive
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera", "2026/2026-11 Lake/Camera")
    walk = darkroom_path("2026/2026-10 Walk")

    assert list(query.albums([walk])) == [walk]
    assert list(query.archive_folders([walk / "Camera"])) == [walk / "Camera"]


@pytest.mark.parametrize("gone", ["showroom", "archive"])
def test_an_unreachable_area_is_unknown_and_the_other_is_answered(
    areas: Areas, query: ShowroomAndArchive, darkroom: Darkroom, gone: str
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera")
    (areas.showroom / "2026" / "2026-10 Walk").mkdir(parents=True)
    (areas.archive / "2026" / "2026-10 Walk" / "Camera").mkdir(parents=True)
    root: Path = getattr(areas, gone)
    root.rename(root.with_name("away"))

    (walk,) = _by_path(query, darkroom).values()

    unknown, known = walk.album, walk.archive_folder
    if gone == "archive":
        unknown, known = known, unknown
    assert unknown.there is None
    assert unknown.problem == f"the {gone} is not reachable: {root}"
    assert known == YES
    assert walk.devices == {"Camera": walk.archive_folder}


def test_an_area_that_is_a_file_is_unreachable(
    areas: Areas, query: ShowroomAndArchive, darkroom: Darkroom
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera")
    areas.showroom.rmdir()
    write(areas.showroom)
    (walk,) = _by_path(query, darkroom).values()
    assert walk.album.there is None
    assert walk.archive_folder == NO


def test_a_file_where_a_folder_should_be_is_no_folder(
    areas: Areas, query: ShowroomAndArchive, darkroom: Darkroom
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera")
    write(areas.showroom / "2026" / "2026-10 Walk")
    write(areas.archive / "2026")
    (walk,) = _by_path(query, darkroom).values()
    assert (walk.album, walk.archive_folder) == (NO, NO)


def test_folders_that_are_not_batches(
    areas: Areas, query: ShowroomAndArchive, darkroom: Darkroom
) -> None:
    _batches(
        areas,
        "2026/holiday pics",
        "misc/x",
        "2025/2026-10 Walk/Camera",  # filed under another year
        "2026/2026-10 Trip & Co/Camera",
    )

    found = _by_path(query, darkroom)

    # Shown as batches, but with names the areas have no place for.
    assert sorted(found) == ["2025/2026-10 Walk", "2026/2026-10 Trip & Co"]
    for batch in found.values():
        assert batch.album.there is None
        assert batch.album.problem and "not a batch" in batch.album.problem
        assert batch.devices == {"Camera": batch.album}
